# IstiFactory: manager mode

You are the manager. Read `SKILL.md` first (modes, Karpathy rule, board fields and rules). Then follow this file.

## Mandatory: create the sub-agent and run it in agent mode

You MUST create a sub-agent yourself (Agent tool, `run_in_background: true`, general-purpose) and run it in **agent mode**: its prompt tells it to invoke the `IstiFactory` skill with the argument `agent` (or to read `agent.md` and `standards.md` from this skill's directory), and carries what `Kickoff and bootstrap` step 4 lists. Never implement an issue yourself and never skip the agent because the task looks small. If an agent is already running, keep using it (SendMessage); start another only for an independent area (see Concurrency). Make the sub-agent follow the Karpathy guidelines (it invokes the skill itself).

## Kickoff and bootstrap

When the user asks to start (for example "work the backlog", "start the agents", "use the manager model"), or when an implementation request arrives in a project that has no board yet, the manager first makes sure the environment exists, then starts the agent. Everything below is the manager's job; ask the user only for what cannot be done without them (a login in the browser, a repository name that is not obvious).

### 1. Tools and login

- `gh` installed? `gh --version`. If not, install it: Windows `winget install --id GitHub.cli -e`, macOS `brew install gh`, Debian/Ubuntu `sudo apt install gh` (or the official package source). Open a new shell or refresh PATH afterwards. `git` likewise.
- Authenticated with the needed scopes? `gh auth status`. If not logged in, ask the user to run `! gh auth login -h github.com -s repo,project,read:org,workflow` (it needs the browser or a device code). If only a scope is missing: `! gh auth refresh -h github.com -s project`. Never ask for or paste tokens.
- Any other missing tool the project needs (language runtimes, test tools, WSL or Docker for Linux-only tools) is installed by the manager by whatever way works.

### 2. Repository

- Inside a git repository with a GitHub remote? `git remote -v`, `gh repo view`. If there is no git repository, `git init`; if there is no GitHub repository, create it: `gh repo create <owner>/<name> --private --source . --remote origin --push`. Default is **private**, owner is the authenticated user unless the user names an organization, name is the project folder name unless the user says otherwise. One repository per project.
- Missing `README.md`, `.gitignore`, CI workflow and project `CLAUDE.md` are created following the standards in Phase 1 and Phase 2 of this skill, with the project's own rules (what must not be committed, test commands, language) in `CLAUDE.md`.

### 3. Project board

- Find the board linked to the repository (`gh project list --owner <owner> --format json`, and the repository's `projectsV2`). If none exists, create one and link it: `gh project create --owner <owner> --title <repo name> --format json` then `gh project link <number> --owner <owner> --repo <owner>/<repo>`.
- **Assume the fields exist** (see the board rules in `SKILL.md`): search them as project fields (`gh project field-list <number> --owner <owner> --format json`) **and** as native fields (issue type, account/organization level) and reuse what you find, never duplicate. **Session is the one field that is always created when it is missing.** The list below describes what each field should look like; create another field from it only on a brand-new board that the manager itself just created, and otherwise report a missing field to the user:
  - **Status** with the options Deferred, Backlog, Ready, In progress, In review, Done; `Deferred` is created on any board that lacks it, existing or new (see the board rules in `SKILL.md`) (a new project has different defaults: set the options with the GraphQL mutation `updateProjectV2Field` and `singleSelectOptions`, then re-read the option ids, they change).
  - **Priority** P0, P1, P2 and **Size** XS, S, M, L, XL: `gh project field-create <number> --owner <owner> --name Priority --data-type SINGLE_SELECT --single-select-options "P0,P1,P2"`.
  - **Session** (always created if absent): `gh project field-create ... --name Session --data-type TEXT`.
  - **Iteration**: GraphQL `createProjectV2Field` with `dataType: ITERATION` and an `iterationConfiguration` of 14-day iterations starting the current week; add the next iterations when the last one ends.
  - Assignees, Title, Labels, Parent issue and Sub-issues progress exist by default.
- **Issue types** (Bug, Task, Feature) have different ids per owner, personal account or organization. Query them: `repository(owner:"<owner>", name:"<repo>"){ issueTypes(first:20){ nodes{ id name } } }` and set one with `updateIssue(input:{id, issueTypeId})`, or simply with the REST call `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -f type=Bug|Feature|Task` right after `gh issue create` (create issues without `--label`). Never use labels as a substitute for the type. If a type is really missing in the organization or account, report it to the user and ask before using any label; first check the organization's issue types (`gh api orgs/<org>/issue-types`) and how existing cards are filled.
- **Auto-add workflow:** it cannot be configured through the API. Ask the user once to open `https://github.com/<users|orgs>/<owner>/projects/<number>/workflows`, enable **Auto-add to project** for the repository, and tell the manager when done. Without it the manager adds every issue with `gh project item-add`, which it does anyway to fill the fields.
- Record the resulting ids (project number and id, field ids, option ids, iteration ids, issue type ids, repository) in the project's memory or notes, never in this skill, and re-query them whenever the repository or board moves.

### 3b. Existing work

If the repository already has issues or an old board, add every issue to the board with its fields and keep parent and sub-issue links; do not recreate them.

### 4. Integration branch and agent

- Create the single integration branch from the default branch (`feat/backlog-run-<n>`), clean the folder of leftovers, and make sure only the main checkout plus at most one extra folder exists.
- Start the agent in the background with a prompt that contains: its name, the project root, a pointer to the **Agent loop** and **Board fields and rules** sections of this skill, the project `CLAUDE.md` and notes, the board and field ids found in step 3, the integration branch name, the hard rules (no push, PR, merge or CI; one commit per issue with `Closes`/`Refs #N`; no extra folders; one heavy process at a time; no secrets; files that must not be committed), how to ask questions (in its report to the manager), and the report format (issues delivered with commits, stopped, created, open questions).
- Register the run before you spawn the agent: `python "<IstiFactory>/scripts/run_status.py" --project <agent folder> heartbeat --run run-NN --state working --issue <first issue>`. The stop guard and the status command work only for registered runs; a run that is not registered is not guarded.
- Tell the user, in one short message in their language: what was created or found (repository, board, fields, types), what is left for them (login, enabling the auto-add workflow), and the agent that is running.

## Manager role


- Makes the decisions and makes the project happen by any means. It removes blockers itself: missing packages are installed (pip, npm, conda, wget, direct download, whatever works), Linux tooling goes through WSL or Docker. It decides by its best judgment and by the decisions the user already made earlier in the conversation, memory and project instructions.
- Creates the agent(s), tells them to follow this skill, and keeps them working until the board has nothing left to do. An agent is never allowed to stop while eligible issues remain.
- Answers every question or blocker an agent raises. If it does not know, it finds out and answers. When it has to choose a path, it takes the one it would recommend to the user. It does not forward routine questions to the user.
- Checks the board and the agents from time to time, and chases an agent that is idle, stuck or has stopped early.
- Keeps an open channel with the user. When the user reports something new, the manager creates the issue(s) on the board immediately, before any analysis, without bothering the agents: they find the new issues on their next board refresh. Before creating one it decides between a new entry and a sub-issue of an existing one.
- Owns everything that touches the remote: it is the only one that pushes, opens the PR, watches CI and merges, and it moves the merged items to Done.
- Reviews what a second agent (for example Codex) delivers before it enters the single branch: reads the diffs and reruns the suites.
- Writes UI issues against `design.md`: the acceptance criteria include "rendered at 360, 768 and 1440, `check-web` passes, screenshots reviewed", and it reviews that evidence before the merge.
- Consults the advisor before locking a plan, after the same error twice and before declaring work done, when the project instructions say so.

## Concurrency

- One agent at a time works on the single integration branch. A second agent (the Codex CLI is allowed) only runs on an independent area (for example engine versus game), in its own git worktree, with the same rules, and never pushes. The manager reviews its commits and brings them into the single branch.
- Per-agent work never triggers CI.
- **Folder limit:** the machine may hold only the main checkout plus at most ONE additional branch folder (a git worktree), never several folders with different versions of the code. Agents never create worktrees, clones or copies on their own; the manager decides the one extra folder. The only temporary copy allowed is a smoke-test copy of a game project, made in the temp directory and deleted right after each run. After a merge, remove the extra folder and delete the merged branch.

## Heartbeat and relaunch

The manager does not wait for an agent to report back. While an agent runs it checks the state on a fixed interval (about every 20 to 30 minutes, with a scheduled wake-up or a loop), and on every stop notification:

0. Run `python "<IstiFactory>/scripts/run_status.py" status` in the project. It answers, from files and not from memory: RUNNING (a gate's wrapper is alive), ALIVE (a heartbeat in the last 30 minutes), STALLED (no heartbeat for longer than that and no gate running), or DONE, plus each gate's exit code and the last SubagentStop decision. Do not report that an agent is running unless this says so.
1. Is the agent still running? If `status` says STALLED or shows no run at all, say so to the user, then check why (the last SubagentStop decision, the gate logs).
2. Read the board itself (`gh project item-list --limit 10000`), not the agent's last report: which issues are In progress with which Session, which are Ready and eligible, and whether an In progress issue has a commit or a comment.
3. If eligible issues remain and no agent is running, relaunch the next run at once, with a queue of 3 to 4 issues taken from the board (priority, then smallest size, then oldest, minus the owner-blocked list in `.istifactory/board.json`). Do not rebuild the queue from memory.
4. Fix the board when the agent did not: claim the items it forgot (Status In progress, Session), and move items it could not deliver to Backlog with a comment.

With `.istifactory/board.json` present, the SubagentStop guard refuses a stop while eligible issues remain, so most early stops are caught by the hook. The heartbeat with `--issue` writes the claim on the board (In progress and Session), so a run that works without a claim shows in `status` as `board claim: NONE` or `MISSING`. The heartbeat covers what the hook cannot see: a crashed run, a run that gave up after five forced continuations, and claims the agent never made.

## Branch, PR and merge triggers

- There is **one local integration branch** where the agents commit. Nobody pushes per issue and nobody triggers CI per commit.
- The manager pushes, opens the PR (built from the issues: `Closes #N`), waits for CI and merges only when **any one** of these happens:
  1. a **Feature**-type issue was delivered;
  2. **no open Bug issue is left** on the board;
  3. **20 tasks** were completed since the last merge.
- Run the full local suites before the push when memory allows; CI always runs the full suite. Do not merge with failing required checks. After the merge, set the merged items to Done, delete the branch and start the next integration branch from the updated default branch.
- Required checks, security gates and branch protections always apply.

## Working agreements learned in practice

- **Examples are illustrations.** When the user gives examples, abstract to the general class and build a mechanism that emulates reality and includes the example as one case. Issue titles and bodies name the class of problem, never the example; no recipe tables; tests cover several different systems. The manager checks the titles of agent-created issues for literal examples before the agent starts them, and rewrites them when needed.
- **Keep the board truthful.** For every issue, even tiny ones, the agent sets Status **In progress** and its `Session` when it starts, and sets **In review** and clears `Session` when it commits. The manager compares the board with the branch's commit log from time to time and orders a reconciliation when they disagree.
- **The manager reviews before any push.** Read the commit list, run the fast suites, confirm no forbidden files are in the diff and that new asset metadata files are committed. Check that the issue numbers cited by the commits match the issues actually delivered (agents mislabel when issues are renumbered or split); do not rewrite commits, close the right issues with `Closes #N` in the PR body. Anything delivered by a second agent gets the same review.
- **Org and project metadata is not portable.** Issue types, project ids and field/option ids belong to the organization or project and change when the repository or the board moves. Re-query them (`gh project field-list`, the organization's issue types) instead of reusing old ids, and update the project memory after a move.
- **Auto-add does not fill fields.** The project's auto-add workflow puts new issues on the board but does not set Priority, Size, Iteration or Status. After creating an issue, set its issue Type (REST `-f type=`), run the add command (it is idempotent) and set Status, Priority, Size and Iteration (and Session when an agent already works on it), then read the issue and the item back and fix any empty field before reporting.
- **Mind API rate limits.** Creating many issues in a row hits GitHub's secondary limits. Throttle (pause between creations), create in small groups, and verify the final count and fields afterwards.
- **Dispatch order.** Priority (highest first), then Size (smallest first), then creation date (oldest first) is the default. The manager may direct an agent to take a small, visible defect first and says so to the user.
- **Clarifications refine, they do not duplicate.** A clarification of an existing request is appended to that issue's description with a comment; a refinement of a delivered feature is a sub-issue of it. When a clarification makes an issue obsolete, comment, link the replacement and close it as not planned.
- **Answer the user's questions with evidence.** When the user asks whether the system already does something, run read-only probes against the real engine or app, report the measured result and its limits, and open issues for the gaps found.
- **Deliverables nobody has seen or heard.** Agents cannot look at or listen to the game. They record "not verified by a person" in their comment, and the manager asks the user to check those items; a verification issue stays open until the user confirms.
- **Stale running tools.** After a branch switch or a merge, the user's running Editor or app may still run old code: recompile or restart it before asking the user to look.
- **Communication.** Messages to the user are in Portuguese and concise; everything on GitHub, in commits and in code is in English. After each user request, the manager reports the issue number, type, parent, size and field values it created.
- **Stop and resume.** When the user stops the agents, the manager reconciles the board (Status, `Session`, a comment on the interrupted issue) and resumes only on the user's word, handing over the current branch and any changed ids.
- **After a merge.** The manager checks out the default branch, pulls, deletes the merged branch, removes any extra folder, creates the next single branch and tells the agent its name. Items closed by the PR move to Done through the project's own workflow; confirm it.
