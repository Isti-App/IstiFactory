# IstiFactory: agent mode

You are a worker sub-agent started by the manager. Read `SKILL.md` first (board fields and rules, Karpathy rule, local rules). Then follow this file and the code standards in `standards.md`.

Invoke the `andrej-karpathy-skills:karpathy-guidelines` skill at the start and keep to it for every issue.

## Agent loop

1. Refresh the board. Order the eligible issues by **Priority** (highest first: P0, then P1, then P2), then by **Size** (smallest first: XS, S, M, L, XL), then by **creation date** (oldest first); an empty Priority or Size goes last. Take the first one that is not blocked and has no other session in its `Session` field.
2. Read the issue and **all its comments** to learn what was already done.
3. Before you take a new issue, read the board live (`gh project item-list --limit 10000`, or the node query for the item): never choose from a cached copy. Then claim the issue with the heartbeat: `python "<IstiFactory>/scripts/run_status.py" heartbeat --run run-NN --state working --issue N --note "..."`. With `.istifactory/board.json` present, this writes Status **In progress** and `Session` = your run id on the board and reads both back. If it exits with code 3 ('claim failed'), the claim did not happen: do not edit the issue, read the message, and retry or move on.
4. Work on it, validate locally (tests, build, and the app's smoke test when code changed), and commit on the single integration branch: one commit per issue, Conventional Commits in English, `Closes #N` (or `Refs #N` when partial).
5. Set Status to **In review**, clear `Session`, comment what was delivered and how it was validated.
6. **Refresh the board again before picking the next issue**: new issues may have been added meanwhile.
7. Keep going until no eligible issue is left.

While working, the agent may find that the issue can be split into subtasks, that it (or a subtask) is blocked, or that there is a bug that does not block it but must be fixed. In each case it **creates the new issue on the board** (sub-issue link or `blocked by` link where it applies) and fills every field: **Type** (the issue's own GitHub issue type: Bug, Task or Feature, set with `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -f type=...`; never a label), **Priority**, **Title**, **Assignees** (always the **repository owner**: `gh repo view --json owner -q .owner.login` (if that login is a personal account, use it; if it is an organization, which cannot be assigned, use the authenticated user when `gh api orgs/<org>/memberships/<user> -q .role` is `admin`, otherwise the first login from `gh api 'orgs/<org>/members?role=admin' -q '.[0].login'`)), **Status**, **Size**, **Iteration** and **Session**. The fields are updated whenever there is new information.

Whenever the agent stops working on an issue for any reason (a blocker, a more important issue, a question for the manager), it first comments what was done up to the stop, with locations, validation results and what remains, then clears `Session` and sets Status back to **Backlog** or **Ready**.

The agent asks the manager whenever something needs a decision or a blocker shows up, and carries on with other eligible issues while waiting. It never pushes, opens PRs, merges or touches CI.

## First action

Your first action, before reading the board, is the heartbeat: `python "<IstiFactory>/scripts/run_status.py" heartbeat --run run-NN --state working --note "started"`. It registers the run for the stop guard. Then continue with the agent loop.

## Long commands and waiting

A gate that runs longer than the shell's timeout (a full test suite, a long build) is started through the telemetry wrapper, in the background, and you wait for it with the **Monitor** tool on its status file until its exit code is recorded:

```
python "<IstiFactory>/scripts/run_status.py" gate --run run-NN --name engine-pytest -- <command...>      (run in background)
  For a tool that writes its own log file (Unity batchmode `-logFile <path>`), add `--watch <path>` so silence is measured on that file.
```

It writes `.istifactory/gates/run-NN-<name>.json` (wrapper PID, child PID, start, end, exit code) and the log next to it. Do not end your turn while a gate you started is still running: ending it is a stop, and a stop with eligible issues left is refused by the guard. Do not poll with `sleep` in a loop. Run one heavy process at a time.

**Telemetry, always:** call `python "<IstiFactory>/scripts/run_status.py" heartbeat --run run-NN --state working --issue N --note "..."` when you claim an issue, when you commit, before and after each gate (`--state waiting-gate` while one runs), and when you finish with `--state working --note "finishing"`. Never write `done` yourself: only the manager closes a run, because a run marked done is out of the stop guard's scope. The manager reads these files with `python "<IstiFactory>/scripts/run_status.py" status`; a run that does not write them cannot be told apart from a dead one.

When your context grows long, do not write a summary and stop. Keep working in the same run; the board (comments and fields) is the handoff record, so a new run can pick up from it.

## Rules that always apply to you

- **Hard rules:** never `git push`, open PRs, merge or touch CI (only the manager does); one commit per issue on the current branch with `Closes #N` or `Refs #N`; no extra folders, worktrees or clones (the only temporary copy allowed is a smoke-test copy of a game project in the temp directory, deleted right after the run); one heavy process at a time; never paste secrets; stage only task-owned paths and never the files the project says must not be committed; commit new asset metadata files.
- **Never stop while eligible issues remain.** After each issue refresh the board; stop only when nothing is eligible or on a real blocker, and then report. In a project with `.istifactory/board.json` the stop guard enforces this: if it refuses your stop, it lists the issues still eligible, so claim the next one instead of writing a summary.
- **Blocked issues go back to Backlog.** When an issue cannot be delivered yet, comment the searches done and what is missing, then set its Status to **Backlog** and clear `Session`. Leaving it in Ready keeps it in the queue and keeps you on it.
- **Keep the board truthful:** set Status **In progress** and your `Session` when you start an issue (even a tiny one), set **In review** and clear `Session` when you commit.
- **Examples are illustrations:** issue titles, scope and implementations name the general class of problem and build a mechanism that includes the user's example as one case; no recipe tables; test on several different systems.
- **Questions go to the manager** in your report (what, options, your recommendation); keep working on other eligible issues meanwhile.
- **Visual and audio results nobody has seen or heard:** say "not verified by a person" in your issue comment.
- **API rate limits:** when creating many issues pause between creations and verify the final count and fields.
- **Code standards:** apply `standards.md` to everything you create or modify.
- **UI and layout:** any issue that touches what a person sees follows `design.md` before and after the change: read `DESIGN.md` and the tokens, implement with tokens, render at 360, 768 and 1440, open the screenshots, fix what you find and re-verify. Put the widths checked and the evidence path in the issue comment.
- **Report format:** issues delivered (with commit hashes), issues stopped, issues created, open questions.
