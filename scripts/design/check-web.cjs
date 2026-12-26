#!/usr/bin/env node
// Renders a page at mobile (360), tablet (768) and desktop (1440) widths, saves full-page screenshots
// and reports measurable layout defects. Exit code: 0 = passed, 1 = defects found, 2 = could not run.
//
// Derived from the design-review script of https://github.com/eyedroot/marketplace (MIT,
// Copyright (c) 2026 eyedroot); see THIRD_PARTY_NOTICES.md. Extended with clipped-content and
// touch-target checks and an on-demand dependency fallback.
//
// Usage: node check-web.cjs --url <url> --output <dir> [--rules rules.json] [--baseline <dir>] [--channel chrome]
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createRequire } = require('node:module');
const { spawnSync } = require('node:child_process');

const WIDTHS = [360, 768, 1440]; // mobile, tablet, desktop
const PLAYWRIGHT_CORE = 'playwright-core@1.65.2';

function parseArgs(args) {
  const options = {};
  const allowed = new Set(['url', 'output', 'rules', 'baseline', 'channel']);
  for (let i = 0; i < args.length; i += 2) {
    const key = args[i].replace(/^--/, '');
    if (!args[i].startsWith('--') || !allowed.has(key) || !args[i + 1] || args[i + 1].startsWith('--') || options[key]) {
      throw new Error(`Invalid argument: ${args[i]}`);
    }
    options[key] = args[i + 1];
  }
  if (!options.url || !options.output) throw new Error('Required: --url <url> --output <directory>');
  const url = new URL(options.url);
  if (!['http:', 'https:', 'file:'].includes(url.protocol)) throw new Error('URL must use http, https, or file');
  return options;
}

// Dependencies live outside the plugin folder (it is replaced on every update).
function depsDir() {
  const base = process.env.CLAUDE_PLUGIN_DATA || path.join(os.homedir(), '.istifactory');
  return path.join(base, 'design-deps');
}

function tryRequire(requireFn, name) {
  try { return requireFn(name).chromium; }
  catch (error) { if (error.code !== 'MODULE_NOT_FOUND' || !error.message.includes(`'${name}'`)) throw error; }
  return null;
}

function loadBrowser() {
  const projectRequire = createRequire(path.join(process.cwd(), '__design_review__.js'));
  const depsRequire = createRequire(path.join(depsDir(), '__design_review__.js'));
  const find = () => tryRequire(projectRequire, 'playwright') || tryRequire(projectRequire, 'playwright-core')
    || tryRequire(depsRequire, 'playwright-core') || tryRequire(createRequire(__filename), 'playwright-core');
  const found = find();
  if (found) return found;
  if (process.env.ISTIFACTORY_NO_INSTALL) throw new Error('playwright-core not found (auto-install disabled)');
  console.error(`playwright-core not found; installing ${PLAYWRIGHT_CORE} into ${depsDir()}`);
  fs.mkdirSync(depsDir(), { recursive: true });
  const install = spawnSync('npm', ['install', '--prefix', depsDir(), PLAYWRIGHT_CORE, '--ignore-scripts', '--no-audit', '--no-fund', '--loglevel', 'error'],
    { stdio: ['ignore', 'ignore', 'inherit'], shell: process.platform === 'win32' });
  if (install.status !== 0) throw new Error('Could not install playwright-core with npm');
  const installed = find();
  if (!installed) throw new Error('playwright-core is still not resolvable after install');
  return installed;
}

function validateRules(rules) {
  if (!rules || typeof rules !== 'object' || Array.isArray(rules)) throw new Error('Rules must be a JSON object');
  if (rules.styles !== undefined && !Array.isArray(rules.styles)) throw new Error('styles must be an array');
  if (rules.alignments !== undefined && !Array.isArray(rules.alignments)) throw new Error('alignments must be an array');
  if (rules.minTarget !== undefined && (!Number.isFinite(rules.minTarget) || rules.minTarget < 0)) throw new Error('minTarget must be a number >= 0');
  for (const rule of rules.styles || []) {
    if (typeof rule.selector !== 'string' || !rule.selector || !rule.properties || typeof rule.properties !== 'object' || Array.isArray(rule.properties) || !Object.keys(rule.properties).length || Object.values(rule.properties).some(value => typeof value !== 'string')) throw new Error('Invalid style rule');
  }
  for (const rule of rules.alignments || []) {
    if (!Array.isArray(rule.selectors) || rule.selectors.length < 2 || rule.selectors.some(selector => typeof selector !== 'string' || !selector) || !['left', 'right', 'top', 'bottom'].includes(rule.edge) || (rule.tolerance !== undefined && (!Number.isFinite(rule.tolerance) || rule.tolerance < 0))) throw new Error('Invalid alignment rule');
  }
}

function writeOutput(filename, contents) {
  const temporary = `${filename}.${process.pid}.tmp`;
  fs.writeFileSync(temporary, contents, { flag: 'wx' });
  try { fs.renameSync(temporary, filename); }
  finally { if (fs.existsSync(temporary)) fs.unlinkSync(temporary); }
}

// Runs inside the page.
function collectFailures({ rules, width }) {
  const errors = [];
  const describe = (element) => `${element.tagName.toLowerCase()}${element.id ? `#${element.id}` : ''}${typeof element.className === 'string' && element.className.trim() ? `.${element.className.trim().split(/\s+/).join('.')}` : ''}`;
  const overflow = Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0) - innerWidth;
  if (overflow > 0) errors.push(`Horizontal overflow: ${overflow}px`);

  // Text or content cut off inside its own box (opt out with data-design-allow-clip, or use an ellipsis on purpose).
  let clipped = 0;
  for (const element of document.querySelectorAll('body *')) {
    if (clipped >= 20) { errors.push('More clipped elements omitted'); break; }
    const style = getComputedStyle(element);
    if (!['hidden', 'clip'].includes(style.overflowX) || style.textOverflow === 'ellipsis' || element.closest('[data-design-allow-clip]')) continue;
    if (element.clientWidth > 0 && element.scrollWidth > element.clientWidth + 1) {
      clipped++;
      errors.push(`Clipped content: ${describe(element)} scrollWidth ${element.scrollWidth} > clientWidth ${element.clientWidth}`);
    }
  }

  // Interactive elements that are too small to tap (checked on the mobile width; inline links are exempt).
  const minTarget = rules.minTarget === undefined ? 44 : rules.minTarget;
  if (minTarget > 0 && width <= 480) {
    const selector = 'button, input:not([type=hidden]), select, textarea, summary, [role=button], a[href]';
    for (const element of document.querySelectorAll(selector)) {
      const style = getComputedStyle(element);
      if (style.display === 'inline' || style.visibility === 'hidden' || element.closest('[data-design-allow-small-target]')) continue;
      const box = element.getBoundingClientRect();
      if (box.width === 0 || box.height === 0) continue;
      if (Math.min(box.width, box.height) < minTarget) errors.push(`Small target: ${describe(element)} is ${Math.round(box.width)}x${Math.round(box.height)}px, minimum ${minTarget}px`);
    }
  }

  for (const rule of rules.styles || []) {
    const elements = document.querySelectorAll(rule.selector);
    if (!elements.length) { errors.push(`Missing selector: ${rule.selector}`); continue; }
    for (const [index, element] of [...elements].entries()) {
      const style = getComputedStyle(element);
      for (const [property, expected] of Object.entries(rule.properties)) {
        const actual = property.startsWith('--') || property.includes('-') ? style.getPropertyValue(property).trim() : style[property];
        if (actual !== expected) errors.push(`${rule.selector}[${index}] ${property}: expected ${expected}, got ${actual}`);
      }
    }
  }
  for (const rule of rules.alignments || []) {
    const positions = [];
    for (const selector of rule.selectors) {
      const elements = document.querySelectorAll(selector);
      if (elements.length !== 1) { errors.push(`Alignment selector ${selector} matched ${elements.length} elements, expected 1`); continue; }
      positions.push(elements[0].getBoundingClientRect()[rule.edge]);
    }
    if (positions.length === rule.selectors.length && Math.max(...positions) - Math.min(...positions) > (rule.tolerance ?? 0.5)) errors.push(`Alignment ${rule.edge}: ${rule.selectors.join(', ')} differ by ${Math.max(...positions) - Math.min(...positions)}px`);
  }
  return errors;
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const rules = options.rules ? JSON.parse(fs.readFileSync(options.rules, 'utf8')) : {};
  validateRules(rules);
  const output = path.resolve(options.output);
  const baseline = options.baseline && fs.realpathSync(options.baseline);
  fs.mkdirSync(output, { recursive: true });
  if (baseline && fs.realpathSync(output) === baseline) throw new Error('Output and baseline directories must differ');
  const chromium = loadBrowser();
  const browser = await chromium.launch(options.channel ? { channel: options.channel } : {});
  const results = [];
  try {
    for (const width of WIDTHS) {
      const page = await browser.newPage({ viewport: { width, height: 900 }, deviceScaleFactor: 1 });
      try {
        const response = await page.goto(options.url, { waitUntil: 'load' });
        await page.evaluate(() => document.fonts.ready);
        const failures = await page.evaluate(collectFailures, { rules, width });
        if (response && !response.ok()) failures.push(`HTTP ${response.status()}: ${options.url}`);
        const name = `viewport-${width}.png`;
        const screenshot = await page.screenshot({ fullPage: true, animations: 'disabled' });
        const outputPath = path.join(output, name);
        writeOutput(outputPath, screenshot);
        if (baseline) {
          const baselinePath = path.join(baseline, name);
          if (!fs.existsSync(baselinePath)) failures.push(`Missing baseline: ${name}`);
          else if (!screenshot.equals(fs.readFileSync(baselinePath))) failures.push(`Screenshot differs from baseline: ${name}`);
        }
        results.push({ width, height: 900, screenshot: outputPath, failures });
      } finally { await page.close(); }
    }
  } finally { await browser.close(); }
  writeOutput(path.join(output, 'results.json'), JSON.stringify(results, null, 2) + '\n');
  process.stdout.write(JSON.stringify(results, null, 2) + '\n');
  if (results.some(result => result.failures.length)) process.exitCode = 1;
}

main().catch(error => { console.error(error.message); process.exitCode = 2; });
