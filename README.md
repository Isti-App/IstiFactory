# IstiFactory

Software factory workflow: a **manager** session coordinates a **worker** agent that resolves GitHub Project issues under strict code standards.

## Claude Code

```
/plugin marketplace add Isti-App/IstiFactory
/plugin install istifactory@istifactory
```

Update after a `git push`: `/plugin marketplace update istifactory` (or enable auto-update for the marketplace).

## Keeping agents working (stop guard)

Add `.istifactory/board.json` to a project (template: `skills/istifactory/board-config.example.json`). The plugin's `SubagentStop` hook then refuses an agent's stop while the board still has eligible issues, and lists them so the agent continues. It needs `gh` authenticated for the project and Python 3 on the PATH. It does nothing in projects without that file, and it allows the stop when the board cannot be read or after five forced continuations in a row. Tests: `python -m unittest discover -s tests`.

## Codex

Repo-level: `AGENTS.md` is read automatically (it also tells the model to fetch the newest skill files with `gh`). User-level skill install:

```
scripts/install-skill.sh            # ~/.agents/skills (older Codex: pass ~/.codex/skills)
scripts/install-skill.ps1           # Windows
```

## Antigravity

The repository is also an Antigravity plugin (`.antigravity-plugin/plugin.json`; `skills/istifactory/` is its skill). Install it globally from a clone:

```
scripts/install-antigravity.sh      # ~/.gemini/config/plugins/istifactory
scripts/install-antigravity.ps1     # Windows
```

Then restart Antigravity or refresh Customizations > Plugins. The Claude auto-update hook is not part of this plugin (Antigravity has no equivalent): to update, `git pull` and re-run the script. The skill's Step 0 reports `UPDATE_AVAILABLE` when the installed commit (`.istifactory-version`) is behind `main`.

## Copilot / Gemini / Cursor / others

`AGENTS.md`, `.github/copilot-instructions.md` and `GEMINI.md` point to `skills/istifactory/`. Copy or clone the repo into your project.

## Layout

`skills/istifactory/` is the only copy of the workflow; everything else is a thin adapter.

## Update every tool at once

```
scripts/update-all.sh      # or scripts/update-all.ps1 on Windows
```

Pulls the clone, then updates whatever is present on the machine: Codex and opencode (`~/.agents/skills`), Copilot (`~/.copilot/skills`), Antigravity (`~/.gemini/config/plugins`) and the Claude Code plugin. It prints what was updated and what was skipped. Restart the tools afterwards.

## Auto-update

No `version` is set in the manifests, so the commit SHA is the version: every `git push` is an update. A `SessionStart` hook (`hooks/hooks.json` → `scripts/self-update.sh`) refreshes the marketplace and plugin in the background, at most once per hour. New versions apply the next time Claude Code starts. Force it now with `/plugin marketplace update istifactory`.

## Design and layout

Any UI work follows `skills/istifactory/design.md`: product `DESIGN.md` and tokens first, tokens only, render at 360 / 768 / 1440 with `scripts/design/check-web.cjs`, review the screenshots, fix, re-verify. The directives come from Apple HIG, Material 3, Fluent 2 and Carbon (`skills/istifactory/design/references.md`). Test the checker with `node tests/design/check-web.test.cjs` (Node 20+, Chrome). The checker derives from the MIT-licensed `design` plugin of eyedroot/marketplace; see `THIRD_PARTY_NOTICES.md`.
