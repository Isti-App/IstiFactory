# IstiFactory

Software factory workflow: a **manager** session coordinates a **worker** agent that resolves GitHub Project issues under strict code standards.

## Claude Code

```
/plugin marketplace add Isti-App/IstiFactory
/plugin install istifactory@istifactory
```

Update after a `git push`: `/plugin marketplace update istifactory` (or enable auto-update for the marketplace).

## Codex

Repo-level: `AGENTS.md` is read automatically (it also tells the model to fetch the newest skill files with `gh`). User-level skill install:

```
scripts/install-skill.sh            # ~/.agents/skills (older Codex: pass ~/.codex/skills)
scripts/install-skill.ps1           # Windows
```

## Copilot / Gemini / Cursor / others

`AGENTS.md`, `.github/copilot-instructions.md` and `GEMINI.md` point to `skills/istifactory/`. Copy or clone the repo into your project.

## Layout

`skills/istifactory/` is the only copy of the workflow; everything else is a thin adapter.

## Auto-update

No `version` is set in the manifests, so the commit SHA is the version: every `git push` is an update. A `SessionStart` hook (`hooks/hooks.json` → `scripts/self-update.sh`) refreshes the marketplace and plugin in the background, at most once per hour. New versions apply the next time Claude Code starts. Force it now with `/plugin marketplace update istifactory`.
