// Runs check-web.cjs against the design fixture: passes when correct, fails (with the expected messages)
// when layout is broken on purpose, passes again after the fix. Needs Node 20+ and Chrome (or pass CHANNEL="").
// Derived from the test in https://github.com/eyedroot/marketplace (MIT); see THIRD_PARTY_NOTICES.md.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');
const { pathToFileURL } = require('node:url');

const repo = path.resolve(__dirname, '../..');
const script = path.join(repo, 'scripts/design/check-web.cjs');
const tokens = pathToFileURL(path.join(repo, 'skills/istifactory/design/tokens.css')).href;
const rulesFile = path.join(repo, 'tests/fixtures/design/rules.json');
const good = fs.readFileSync(path.join(repo, 'tests/fixtures/design/dashboard.html'), 'utf8').replace('../../../skills/istifactory/design/tokens.css', tokens);
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'design-check-'));
const fixture = path.join(root, 'dashboard.html');
const url = pathToFileURL(fixture).href;
const channel = process.env.CHANNEL === undefined ? ['--channel', 'chrome'] : (process.env.CHANNEL ? ['--channel', process.env.CHANNEL] : []);
const run = (target, ...args) => spawnSync(process.execPath, [script, '--url', target, ...channel, ...args], { cwd: repo, encoding: 'utf8' });
const breakIt = (html) => html.replace('</head>', `<style>
  .title { white-space: nowrap; }               /* page-level horizontal overflow */
  .card { overflow: hidden; padding: 10px; }    /* wrong padding */
  .ref { white-space: nowrap; overflow-wrap: normal; font-size: 1.5rem; } /* clipped inside the card */
  .btn { min-height: 28px; min-width: 28px; padding: 0 6px; } /* small target */
  .description { margin-left: 3px; }            /* misaligned */
</style></head>`);
let server;
try {
  fs.writeFileSync(fixture, good);
  const baseline = path.join(root, 'baseline');
  let result = run(url, '--output', baseline, '--rules', rulesFile);
  assert.equal(result.status, 0, result.stderr + result.stdout);
  const report = JSON.parse(result.stdout);
  assert.deepEqual(report.map(r => r.width), [360, 768, 1440]);
  for (const r of report) assert.ok(fs.statSync(r.screenshot).size > 1000, `screenshot ${r.width} is empty`);
  const original = fs.readFileSync(path.join(baseline, 'viewport-360.png'));

  result = run(url, '--output', path.join(root, 'matching'), '--rules', rulesFile, '--baseline', baseline);
  assert.equal(result.status, 0, result.stderr + result.stdout);

  fs.writeFileSync(fixture, breakIt(good));
  result = run(url, '--output', path.join(root, 'broken'), '--rules', rulesFile, '--baseline', baseline);
  assert.equal(result.status, 1, result.stderr + result.stdout);
  const mobile = JSON.parse(result.stdout)[0].failures.join('\n');
  for (const expected of [/Horizontal overflow/, /Clipped content: article\.card/, /Small target: .*btn/, /paddingLeft: expected 16px, got 10px/, /Alignment left/, /Screenshot differs/]) assert.match(mobile, expected);
  assert.deepEqual(fs.readFileSync(path.join(baseline, 'viewport-360.png')), original, 'baseline must not be modified');

  fs.writeFileSync(fixture, good); // the fix
  result = run(url, '--output', path.join(root, 'fixed'), '--rules', rulesFile);
  assert.equal(result.status, 0, result.stderr + result.stdout);

  result = run(url, '--output', baseline, '--baseline', baseline);
  assert.equal(result.status, 2, 'output and baseline must differ');

  fs.writeFileSync(path.join(root, 'bad-rules.json'), JSON.stringify({ alignments: [{ selectors: ['.title', '.absent'], edge: 'left' }] }));
  result = run(url, '--output', path.join(root, 'missing'), '--rules', path.join(root, 'bad-rules.json'));
  assert.equal(result.status, 1);
  assert.match(result.stdout, /matched 0 elements/);

  const portFile = path.join(root, 'port');
  server = spawn(process.execPath, ['-e', `const http=require('node:http'),fs=require('node:fs');const s=http.createServer((q,r)=>{r.writeHead(q.url==='/500'?500:404);r.end('error')});s.listen(0,'127.0.0.1',()=>fs.writeFileSync(process.argv[1],String(s.address().port)))`, portFile], { stdio: 'ignore' });
  for (let i = 0; i < 100 && !fs.existsSync(portFile); i++) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50);
  assert.ok(fs.existsSync(portFile), 'test server failed to start');
  const port = fs.readFileSync(portFile, 'utf8');
  for (const status of [404, 500]) {
    result = run(`http://127.0.0.1:${port}/${status}`, '--output', path.join(root, `http-${status}`));
    assert.equal(result.status, 1, result.stderr + result.stdout);
    assert.match(result.stdout, new RegExp(`HTTP ${status}`));
  }
  console.log('check-web tests passed; evidence screenshots in', path.join(root, 'baseline'));
  process.exitCode = 0;
} catch (error) { console.error(error); process.exitCode = 1; }
finally { if (server) server.kill(); if (!process.env.KEEP_EVIDENCE && process.exitCode === 0) { /* keep screenshots for the report */ } }
