# IstiFactory: code standards (Phase 1, agents)

## PHASE 1: Code Standards

Apply these standards to every program created or modified in this session. Check whether each standard is already present — only add what is missing.

---

### Standard 1: Auto-Install Dependencies at Startup (ALL programs)

Every program must check and install its dependencies automatically when it runs, so the user never has to install anything manually.

**Python** — add this near the top of the entry-point file (before other imports):

```python
import subprocess, sys
from pathlib import Path

def _ensure_deps():
    req = Path(__file__).parent / "requirements.txt"
    if not req.exists():
        return
    try:
        import pkg_resources
        pkg_resources.require(req.read_text().splitlines())
    except Exception:
        print("Installing dependencies from requirements.txt ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(req), "-q"])
        print("Done.")

_ensure_deps()
```

**Node.js** — add to the entry point:

```javascript
const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

if (!fs.existsSync(path.join(__dirname, 'node_modules'))) {
  console.log('Installing dependencies...');
  execSync('npm install', { stdio: 'inherit', cwd: __dirname });
}
```

---

### Standard 2: VSCode Debug Configuration

Create or update these files whenever there is a runnable program:

**.vscode/launch.json**

*Python:*
```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Run / Debug",
      "type": "debugpy",
      "request": "launch",
      "program": "${workspaceFolder}/main.py",
      "args": [],
      "console": "integratedTerminal",
      "justMyCode": false,
      "envFile": "${workspaceFolder}/.env"
    }
  ]
}
```

*Node.js:*
```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Run / Debug",
      "type": "node",
      "request": "launch",
      "program": "${workspaceFolder}/index.js",
      "console": "integratedTerminal",
      "envFile": "${workspaceFolder}/.env"
    }
  ]
}
```

**.vscode/settings.json** (when the project uses environment variables):
```json
{
  "python.envFile": "${workspaceFolder}/.env",
  "terminal.integrated.env.windows": { "PYTHONPATH": "${workspaceFolder}" },
  "terminal.integrated.env.linux": { "PYTHONPATH": "${workspaceFolder}" },
  "terminal.integrated.env.osx": { "PYTHONPATH": "${workspaceFolder}" }
}
```

Always add `.env` and `.cache/` to `.gitignore` if not already present.

---

### Standard 3: Heavy-Processing Optimizations

Apply this standard whenever the program does any of the following:
- Downloads files from the internet
- Processes files larger than ~10 MB
- Generates embeddings, vectors, or ML model outputs
- Runs batch operations over many items
- Does CPU/GPU-intensive computation (image processing, transcoding, inference, etc.)

If the program qualifies, ALL four sub-standards below are REQUIRED.

#### 3A — Resumable Processing with Per-Stage Checkpoints

Each distinct processing stage must have its own cache subfolder under `.cache/`. Items already processed must be skipped on re-run unless `--no-cache` or `--clean-cache` is passed.

```python
import hashlib, json, shutil
from pathlib import Path

CACHE_DIR = Path(".cache")

def _item_key(item_id: str) -> str:
    return hashlib.md5(str(item_id).encode()).hexdigest()[:12]

def is_done(stage: str, item_id: str) -> bool:
    return (CACHE_DIR / stage / (_item_key(item_id) + ".done")).exists()

def mark_done(stage: str, item_id: str, payload=None):
    p = CACHE_DIR / stage / (_item_key(item_id) + ".done")
    p.parent.mkdir(parents=True, exist_ok=True)
    if payload is not None:
        p.with_suffix(".json").write_text(json.dumps(payload))
    p.touch()

def load_result(stage: str, item_id: str):
    p = CACHE_DIR / stage / (_item_key(item_id) + ".json")
    return json.loads(p.read_text()) if p.exists() else None
```

Required CLI flags (add via `argparse`):
```python
parser.add_argument("--no-cache",    action="store_true", help="Ignore existing cache, reprocess everything")
parser.add_argument("--clean-cache", action="store_true", help="Delete .cache/ before starting")
parser.add_argument("--cache-dir",   default=".cache",    help="Custom cache directory")
```

Apply them at startup:
```python
if args.clean_cache:
    shutil.rmtree(CACHE_DIR, ignore_errors=True)
    print("Cache cleared.")
if args.no_cache:
    # Pass skip_cache=True into processing functions; they must ignore is_done()
    pass
```

#### 3B — Multi-Threading Based on Available CPU Cores

```python
import os
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

def worker_count(override: int = None, fraction: float = 0.75) -> int:
    cores = os.cpu_count() or 1
    return min(override, cores) if override else max(1, int(cores * fraction))
```

Required CLI flag:
```python
parser.add_argument("--workers", "-j", type=int, default=None,
                    help="Number of parallel workers (default: 75%% of CPU cores)")
```

Usage:
```python
with ThreadPoolExecutor(max_workers=worker_count(args.workers)) as pool:
    results = list(tqdm(pool.map(process_one, items), total=len(items), desc="Processing"))
```

Use `ProcessPoolExecutor` instead of `ThreadPoolExecutor` for CPU-bound work (numpy, image processing, etc.).

#### 3C — Graceful CTRL+C / Signal Handling

```python
import signal, sys, platform

_stop = False

def _on_signal(sig, frame):
    global _stop
    if _stop:
        print("\nForce-quitting.")
        sys.exit(1)
    print("\n[Ctrl+C] Finishing current item and saving progress. Press again to force-quit.")
    _stop = True

signal.signal(signal.SIGINT, _on_signal)
if platform.system() != "Windows":
    signal.signal(signal.SIGTERM, _on_signal)
```

In every processing loop, check `_stop` and exit cleanly:
```python
for item in tqdm(items, desc="..."):
    if _stop:
        print("Interrupted — progress saved to .cache/. Re-run to continue.")
        sys.exit(0)
    # ... process item ...
    mark_done("stage_name", item.id)
```

#### 3D — Progress Bars and Structured Console Output

Add `tqdm` to `requirements.txt` if not present.

```python
from tqdm import tqdm
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)
```

Usage patterns:
```python

---

### Standard 4: UI Layout and Design (every UI change)

Applies to any program that has a screen. Follow `design.md` (same folder): the product's `DESIGN.md` and design tokens are read first and created from `design/DESIGN.template.md` when missing; spacing, type, color, radius, shadow, target size and breakpoints come from tokens only; every UI change is rendered at 360, 768 and 1440 px, the screenshots are reviewed, defects are fixed and the check is rerun. For web, the check is `node "<IstiFactory>/scripts/design/check-web.cjs" --url <url> --output .cache/design/<issue>`. It needs Node 20+ and Chrome or Playwright Chromium; it installs `playwright-core` on first use outside the project (set `ISTIFACTORY_NO_INSTALL=1` to disable). A program with a screen that cannot be rendered is reported as "not rendered".
