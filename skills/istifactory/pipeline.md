# IstiFactory: CI/CD pipeline (Phase 2, manager)

## PHASE 2: CI/CD Pipeline

After locally validating each change and verifying applicable standards above, run the CI/CD pipeline only when a merge trigger in `manager.md` is reached; only the manager runs it, never an agent. Mandatory checks and security gates still run whenever required. The steps below describe a permitted batch, not automatic per-issue publication.

The pipeline has two distinct responsibilities:

1. **Pull-request CI** — validate source changes before merge.
2. **Release CD** — version, tag, compile/package, checksum, and publish downloadable GitHub Release assets after approved changes reach the release branch.

Do not publish a production release from an unmerged feature branch.

### Step 1 — Gather Repository State and Resolve Questions

Before any CI/CD action, gather information without exposing credentials:

```bash
git branch --show-current
git remote
git status --short
ls .github/workflows/ 2>/dev/null
gh repo view --json nameWithOwner,defaultBranchRef,description,isPrivate 2>/dev/null
gh release list --limit 10 2>/dev/null
git tag --sort=-version:refname | head
```

Inspect the stack and existing build/test/version configuration, including applicable files such as:

```text
package.json
pytest.ini
pyproject.toml
requirements.txt
Makefile
Cargo.toml
go.mod
*.csproj
*.sln
pom.xml
build.gradle*
electron-builder.*
```

Determine:

- repository owner/name
- default branch
- current branch
- test command
- build/package command
- supported release OS/architecture targets
- current version/tag
- existing CI/CD workflows
- whether the repository is public or private
- whether auto-update is applicable
- whether signing credentials already exist
- whether a release/versioning mechanism already exists

Inform the user of:

1. what was detected;
2. the proposed plan;
3. genuinely unresolved questions and blockers.

Questions and steering may arise throughout the work. Obtain the necessary authorization before GitHub-changing actions; do not block independently authorized local work while awaiting an unrelated answer.

Do not ask questions whose answers are already evident from the repository.

### Step 2 — Enforce Phase 1 Standards Before the Merge Triggers CI

Audit the modified program against Standards 1–9.

Fix missing requirements before proceeding, including:

- English-only engineering/GitHub content
- English variable/function/type names and comments
- i18n extraction and the four required locales
- README localization instructions
- automatic update behavior when applicable
- versioned JSON settings and migrations
- deterministic build command
- artifact naming and checksum generation

Run formatting/linting/type checks when the project already uses them.

### Step 3 — Run Tests Locally

For each change, run the smallest relevant tests and checks and address failures. Before a push, run the full applicable test suite before proceeding; report failures and do not bypass required gates.

Examples:

- Python: `pytest` or `python -m unittest discover`
- Node: `npm test`
- Rust: `cargo test`
- Go: `go test ./...`
- .NET: `dotnet test`
- Java: project's configured Gradle/Maven test command

Also run required new validation tests:

- localization key parity and syntax
- settings migration tests
- version parsing/comparison tests
- update metadata parsing tests
- build/package smoke test where practical

### Step 4 — Create/Update Pull-Request CI Workflow

When needed and authorized, create or update `.github/workflows/ci.yml` as part of the merge.

The CI workflow must run on pull requests and on pushes to the default branch as appropriate.

At minimum it must:

1. check out the repository;
2. set up the toolchain;
3. restore/install dependencies;
4. run lint/format/type validation when configured;
5. validate localization resources;
6. run the test suite;
7. run a release-mode build/package smoke test;
8. upload CI build artifacts when useful for diagnostics.

Example shape:

```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    name: Test and validate
    runs-on: ubuntu-latest
    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      # Add stack-specific setup here.

      - name: Install dependencies
        run: <stack-specific command>

      - name: Validate localization resources
        run: <project localization validation command>

      - name: Run tests
        run: <project test command>

      - name: Build release package
        run: <project build command>
```

Tailor the actual workflow to the stack. Do not paste irrelevant Python/Node/Rust steps into unrelated projects.

### Step 5 — Create/Update Release Workflow

When needed and authorized, create or update a dedicated release workflow, normally:

```text
.github/workflows/release.yml
```

Use the project's established release tooling when one already exists.

Otherwise, the preferred default is:

- **Conventional Commits**
- **Semantic Versioning**
- an automated GitHub-native release/version mechanism such as `release-please`
- a build matrix for the project's supported targets
- GitHub Release assets produced from the resulting version tag/release

The release flow must result in:

1. a SemVer Git tag such as `v2.4.1`;
2. a GitHub Release for that tag;
3. release notes generated from commits/PRs since the prior release;
4. compiled/packaged downloadable artifacts;
5. SHA-256 checksums for those artifacts.

#### Preferred lifecycle

```text
feature/fix commits
      ↓
pull request
      ↓
CI passes
      ↓
merge to main
      ↓
release/version automation determines next SemVer
      ↓
version/tag vX.Y.Z
      ↓
build matrix compiles/packages release artifacts
      ↓
SHA-256 checksums generated
      ↓
assets attached to GitHub Release
```

Do not create a new release for a commit that does not warrant a release under the repository's versioning policy.

#### Build matrix

Compile/package all officially supported targets that GitHub-hosted runners can build reliably.

Typical runner mapping:

```text
Windows → windows-latest
Linux   → ubuntu-latest
macOS   → macos-latest
```

Include architecture-specific builds where the project supports them.

Artifact names must include the release version, OS, and architecture.

#### Release notes

Generate release notes from changes since the previous release.

Prefer GitHub-generated release notes or release-please-generated notes. Do not manually fabricate release notes from memory.

Release notes are in English.

### Step 6 — Ensure Runtime Version Matches Release Version

Before publication, ensure the compiled application's runtime version is derived from or synchronized with the release version.

The application must be able to display/report its current version accurately so Standard 6 can compare it with GitHub Releases.

Avoid maintaining duplicate version constants when build metadata can inject or derive the version from the tag.

### Step 7 — Feature Branch + English Commit

Agents commit on the single local integration branch, one commit per issue; the branch is pushed only when a merge trigger fires. Create an English Conventional Commit only for the selected task-owned changes. Inspect the worktree and stage specific paths or hunks, never the entire worktree by default; preserve all unrelated pre-existing changes.

Before committing, inspect the staged diff for accidentally introduced non-English:

- identifiers
- comments/docstrings
- GitHub-facing documentation
- workflow labels
- commit/PR text

Localized resource values are exempt.

### Step 8 — Push

Push the selected branch only when authorized and after local validation. Verify that every commit to be published is in scope and contains no unrelated pre-existing changes.

### Step 9 — Monitor Pull-Request CI

When checks have been triggered and monitoring is available during the session:
```bash
gh run list --branch $(git branch --show-current) --limit 5
gh run watch <run-id>
```

If CI fails:

```bash
gh run view <run-id> --log-failed
```

Then:

1. diagnose the actual failure;
2. fix it;
3. rerun local tests;
4. commit the fix in English only when authorized and in scope;
5. push only when authorized;
6. monitor again while the session and platform permit.

Do not merge while required CI checks are failing.

### Step 10 — Create and Merge Pull Request

When authorized, create the PR in English using the actual target branch:

```bash
gh pr create \
  --title "<English PR title>" \
  --body "## Changes
- ...
