---
name: IstiFactory
description: Software factory workflow with two modes. Manager mode (the main session) bootstraps gh, the repository and the GitHub Project, registers every request as a board issue, MUST create a sub-agent and run it in agent mode, coordinates it and alone pushes, opens PRs and merges. Agent mode (the sub-agent) works the board by priority, then smallest size, then oldest on one local branch under the code standards. Always follows the Karpathy guidelines. Apply when implementation is requested, an agent is invoked, or manually with /IstiFactory.
---

# IstiFactory

## Step 0: freshness check (manager mode only; skip in agent mode)

Before anything else, run `bash "<this skill's directory>/../../scripts/check-update.sh"` and read its `STATUS:` line:

- `UP_TO_DATE`, `DEV_CHECKOUT` or `CHECK_SKIPPED`: continue silently.
- `UPDATE_AVAILABLE`: a newer version exists and was already downloaded, but it only loads after a restart. For this session, read the latest `SKILL.md`, `manager.md`, `agent.md`, `standards.md`, `pipeline.md` and `design.md` with the `READ_LATEST` command it printed (one `gh api` call per file) instead of the local copies, and follow those. Tell the user in one line to restart Claude Code. When you start the sub-agent, tell it to read `agent.md` and `standards.md` the same way.

Never block the work because the check failed.

IstiFactory is a two-mode workflow for building software with a manager and a worker agent. Pick your mode first:

- **Manager mode (default).** You are the main session talking to the user. Read `manager.md` in this skill's directory and follow it. You never resolve issues yourself: you MUST create a sub-agent (Agent tool, in the background) and run it in agent mode.
- **Agent mode.** You are a worker sub-agent (your prompt says so, or the skill was invoked with the argument `agent`, e.g. `/IstiFactory agent`). Read `agent.md` in this skill's directory and follow it. You never push, open PRs, merge or touch CI.

Files of this skill (same directory as this file):

| File | Used by | Content |
|---|---|---|
| `SKILL.md` | both | mode selection, Karpathy rule, board fields and rules, local-rules rule |
| `manager.md` | manager | kickoff and bootstrap, the manager role, concurrency, merge triggers, working agreements |
| `agent.md` | agent | the agent loop, rules for creating issues, hard rules |
| `standards.md` | agent | Phase 1: code standards (Standards 1-4) |
| `pipeline.md` | manager | Phase 2: CI/CD, release and verification steps |
| `design.md` + `design/` | both | UI and layout directives, render-and-review loop, tokens, `DESIGN.md` template, references |

## Always follow the Karpathy guidelines (both modes)

Always follow the `andrej-karpathy-skills:karpathy-guidelines` skill. Invoke it with the Skill tool at the start of the session (manager) and at the start of every issue (agent), and apply it:

1. **Think before coding / deciding:** state assumptions, surface trade-offs, ask (the manager asks the user, the agent asks the manager) instead of guessing when something is unclear.
2. **Simplicity first:** the minimum that solves the problem; nothing speculative, no abstractions for single use.
3. **Surgical changes:** touch only what the issue needs, match the existing style, mention unrelated problems (as new issues) instead of fixing them in passing.
4. **Goal-driven execution:** every issue has verifiable success criteria and is only done when they are verified; loop until verified.

For the manager these rules govern how it writes issues (acceptance criteria that can be verified), plans and reviews; for the agent they govern every code change.

## Board fields and rules

- Fields: Type (the real GitHub issue type), Priority, Title, Assignees, Status (Deferred, Backlog, Ready, In progress, In review, Done), Size, Iteration, Session. Reuse the fields that exist; inspect them (ids and options) before writing, never invent values.
- **Fill every field on every new issue, with no exceptions: Type, Priority, Status, Size, Iteration and (once an agent works on it) Session.** The **Type is the issue's own GitHub issue type** (Bug, Task or Feature, defined at organization or account level), not a project field and not a label: it does not appear in `gh project field-list`. Set it right after creating the issue with `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -f type=Bug` (or `Feature`, `Task`), and create issues **without** `--label`: never use labels (`bug`, `enhancement`, ...) as a stand-in for the type. **Assume every field exists** and look for it in both places before concluding anything is missing: as a **project field** (`gh project field-list`) and as a **native field** of the issue or of the account/organization (the issue type: `gh api orgs/<org>/issue-types`, `gh api repos/<owner>/<repo>/issues/<n>`); open one or two existing cards to see how they are filled. The only field you ever create when it does not exist is **Session** (a text project field, `gh project field-create <number> --owner <owner> --name Session --data-type TEXT`): it is mandatory and always created if absent. For any other field that is still not found after searching both places, report it to the user instead of creating or duplicating it or substituting labels. After filling the fields, read the issue back (`gh api repos/<owner>/<repo>/issues/<n> --jq '.type.name'` and `gh project item-list --limit 10000`) and fix anything empty before reporting.
- Every new issue gets Priority **P2** unless the user says otherwise. Titles name the class of problem, never the reported example.
- `Session` controls concurrency: set when work starts, cleared when it stops. Do not work on an issue that holds another session's id, and never overwrite or clear another session's value without the manager's approval.
- Status: **In progress** while an agent works on it; **In review** once committed on the integration branch and waiting for the merge; **Done** only after the merge to the default branch.
- **Deferred is the owner's.** It holds issues set aside for a future release with no date.
  - Agents never work on a Deferred issue.
  - Neither the manager nor an agent moves an issue into or out of Deferred without the owner's authorization.
  - Before creating a requested issue, look for a very similar one in Deferred; if there is one, tell the owner and ask whether to resume from it.
  - **Create the status on any board that lacks it.** `updateProjectV2Field` replaces the whole option list, so send every existing option with its `id`, `name`, `color` and `description` plus the new `Deferred` option (without an id); then read the items back and check that none lost its status. Never add `Deferred` to `eligibleStatuses`.
- **Blocked means Backlog.** An issue the agent cannot deliver yet (missing data, a decision only the owner can make) goes back to **Backlog** with a comment that says what was searched and what is missing. It is not left in Ready, where the stop guard would keep the agent on it.
- Assign every issue to the **repository owner**: `gh repo view --json owner -q .owner.login` (if that login is a personal account, use it; if it is an organization, which cannot be assigned, use the authenticated user when `gh api orgs/<org>/memberships/<user> -q .role` is `admin`, otherwise the first login from `gh api 'orgs/<org>/members?role=admin' -q '.[0].login'`), never to an agent.

## Board config and the stop guard

A project that wants the agent to keep working until the board is empty adds `.istifactory/board.json` (template: `skills/istifactory/board-config.example.json`). It holds the owner and project number, the issues the owner has blocked (the agent must not touch them), and optionally the statuses that count as eligible (default `["Ready"]`). The plugin's `SubagentStop` hook (`scripts/agent-stop-guard.sh`) reads it: while an eligible issue remains (status eligible, no Session, not owner-blocked), the hook refuses the agent's stop and lists the remaining issues. It allows the stop when no config exists, when the queue is empty, when the board cannot be read, or after five forced continuations in a row (then the run is reported instead of looping). The guard never runs outside a project with that file. The project keeps its counter in `.istifactory/guard-state.json`, its stop log in `.istifactory/events.jsonl`, and the agents' telemetry in `.istifactory/run-status/`, `.istifactory/gates/` (see `scripts/run_status.py`, in the IstiFactory plugin folder: `<skill directory>/../../scripts/`; `<IstiFactory>` in the commands below means that folder). Add `.istifactory/` to `.gitignore`, except `board.json` if the project wants to version it.

## UI and layout work (both modes)

Any issue that creates or changes something a person looks at (pages, components, CSS or themes, layouts, native views) must follow `design.md`: read the product's `DESIGN.md` and tokens first (create them from `design/DESIGN.template.md` when missing), use tokens only, render at 360, 768 and 1440 with `scripts/design/check-web.cjs`, review the screenshots, fix and re-verify. Do not mark such an issue done without that evidence.

## Keep local and project rules

- Follow the project's own `CLAUDE.md` and memory: they are more specific than this skill.
- Do not stage unrelated pre-existing changes or files the project says must not be committed; stage only task-owned paths.
- Never paste secrets into issues, comments, commits or requests to outside services.

---
