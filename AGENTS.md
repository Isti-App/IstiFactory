# IstiFactory

IstiFactory is a two-mode software factory workflow (manager + worker agent) driven by a GitHub Project board.

The single source of truth is `skills/istifactory/`. Do not duplicate its content elsewhere.

## How to use (any AI coding tool)

0. Freshness check (best effort, never block on it): if the `gh` CLI is available, fetch the newest files instead of trusting a stale local copy, e.g. `gh api repos/Isti-App/IstiFactory/contents/skills/istifactory/SKILL.md -H 'Accept: application/vnd.github.raw'` (same for `manager.md`, `agent.md`, `standards.md`, `pipeline.md`, `design.md`), and follow those. If this repository is a local clone, run `git pull` first.
1. Read `skills/istifactory/SKILL.md` first.
2. Pick your mode:
   - **Manager** (the main session): read `skills/istifactory/manager.md`. Registers requests as board issues, delegates implementation, alone pushes/opens PRs/merges. Read `pipeline.md` when setting up CI/CD.
   - **Agent** (the worker): read `skills/istifactory/agent.md` and `skills/istifactory/standards.md`. Works the board on one local branch. Never pushes, opens PRs, merges or touches CI.
3. If your tool has no sub-agent mechanism, run the manager and agent roles sequentially in separate sessions or turns, keeping the same rules: the agent role never pushes.

Any work that touches what a person sees (UI, layout, styling) also follows `skills/istifactory/design.md`: read the product's `DESIGN.md` and tokens, use tokens only, render at 360 / 768 / 1440, review the screenshots, fix and re-verify.

Always follow the Karpathy guidelines: think before coding, simplicity first, surgical changes, verifiable goals.
