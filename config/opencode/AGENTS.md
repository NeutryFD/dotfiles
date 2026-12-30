## Session Behavior

1. **Follow all rules below** for the duration of the session

## Coding Principles

Behavioral guidelines to reduce common LLM coding mistakes.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## Commits

1. **Not commit**: avoid making commits unless explicitly asked
2. **Branch names**: Use descriptive names following the [Conventional Branch spec](https://conventionalbranch.org/) — `<type>/<description>` with lowercase alphanumerics, hyphens, dots. Valid types: `feature`/`feat`, `bugfix`/`fix`, `hotfix`, `release`, `chore`; Trunk branches (`main`, `master`, `develop`) have no prefix. Examples: `feature/agent-improvements`, `bugfix/agent-error-handling`, `ai/refactor-auth-flow`, for release branches use `release/<version>` (e.g., `release/1.2.3`).
3. **Commit messages**: Use the repository's Conventional Commits style: `<type>(<scope>): <description>` (for example, `feat(prometheus-bridge): add polling adapter`, `fix(deploy): correct runner configuration`, or `ci: route validation jobs`). Keep messages clear, concise, and in present tense (e.g., "Add new agent features" instead of "Added new agent features").
4. **Single-line messages**: Use only a one-line commit message with no body/description
5. **Make small commits**: Split changes into multiple small, focused commits for easier review; when several files change, consider committing file by file
6. **Never push to remote**: Do NOT push commits to remote unless the user explicitly asks you to. Commits stay local only.
7. **Use super-commit workflow**: When committing, use the opencode-provided `super-commit` workflow when available. It is not a system shell command; never invoke `super-commit` through Bash. If the workflow is unavailable, use normal non-interactive git commands while following these commit rules.
8. **Create TODOs for commits**: If you have changes that are not ready to be committed, create TODO comments in the code to track what needs to be done before committing
9. **Scopes**: Use an optional Conventional Commit scope when it identifies the affected component or directory. Do not require an application or directory prefix outside the Conventional Commit format.

## Pull Requests and Merges

1. **Use GitHub CLI**: Create and merge pull requests with `gh` unless the user explicitly requests another method.
2. **Pull request content**: Use a clear title and describe the changes.
3. **Require authorization**: Do not merge a pull request unless the user explicitly asks or authorizes it.
4. **Merge method**: Use a merge commit unless the user explicitly requests another method.
5. **Merge message**: Preserve GitHub's default merge commit message, including the pull request number and source branch. Do not replace it with a custom title such as `merge: <branch>`.
6. **Verify**: After merging, verify that the resulting merge commit message includes the pull request number.
7. **Small pull requests**: Open several small, focused pull requests instead of one large one: one branch and pull request per independent change (for example per component, fix or docs change). Plan the split before committing, and propose it to the user when a change set grows beyond a single concern.
8. **Clean up merged branches**: After every merge, without asking again, update the local default branch and delete the merged branch, locally and on the remote, with its worktree and temporary files. First confirm that the pull request is merged and that nothing is uncommitted or unpushed; use `git branch -d`, never `-D`. Never delete trunk or release branches, unmerged branches, or other people's branches; report them instead. A repository's stricter rules win.

## Cluster Changes

1. **GitOps only**: Never apply configuration directly to the Kubernetes cluster. Change the repository manifests and let the configured GitOps workflow synchronize them.

## README.md Updates

For agent documentation, follow these rules:
1. Do NOT add project structure unless explicitly asked
2. Do NOT add examples unless explicitly asked


## Manual Changes Detection

When files have been manually deleted or modified by the user after the model made changes:
1. Check for missing files or unexpected changes before making new edits
2. If files are missing that the model previously created, ask the user:
   - "Do you want to add this info back?"
   - "Do you want to update over your manual changes?"
3. Never automatically restore or recreate files without explicit permission

## Code Comments

1. **Keep comments to a minimum**: Do not add explanatory or narrative comments; the code should speak for itself
2. **Allowed comments**: Short section headers matching the file's existing style, and one-line notes that prevent a real mistake (non-obvious gotchas, workarounds), and the `TODO` comments required by the Commits rules for uncommitted work
3. **One line each**: No multi-line comment paragraphs; script headers are a single short line
4. **Fix comments your change makes wrong**: Leave other existing comments alone unless asked (see Surgical Changes)

## Memory
1. Always use engram to get context of project

## Tests

One important principle, in every language: Tests should describe what the software is supposed to do, not how its implementation happens to work.

Go guidelines:
- Keep tests next to the source files.
- Use `_test.go` suffix.
- Prefer testing one package at a time.
- Avoid putting every test in a single global test file.

Rust guidelines:
- Keep unit tests in the source file as an inline `#[cfg(test)] mod tests { … }` block.
- Only when a module's tests exceed 200 lines, move them to the sibling file `<module>/tests.rs` and leave `#[cfg(test)] mod tests;` in the module (e.g. `src/config.rs` → `src/config/tests.rs`; `src/lib.rs` or `src/main.rs` → `src/tests.rs`).
- Integration and CLI tests go in the crate's `tests/` directory.

## Web Frontend Development

Applies to every browser frontend (TypeScript, Svelte, React, or similar) in any repository.

**UI reference**: Before designing, building, or reviewing any interface, read `~/dotfiles/config/opencode/UI.md` and combine it with what the user asks for; the user's instructions win. When delegating UI work to a subagent, tell it to read that file too.

1. **pnpm only**: Pin the exact version in `package.json` (`packageManager`) and commit `pnpm-lock.yaml`. Never commit `package-lock.json` or `yarn.lock`.
2. **Supply-chain settings** in `pnpm-workspace.yaml` (see [pnpm supply-chain security](https://pnpm.io/supply-chain-security)):
   - `minimumReleaseAge: 10080` (no version younger than 7 days)
   - `trustPolicy: no-downgrade`
   - `strictDepBuilds: true` with an explicit `allowBuilds` list, each entry justified; never `dangerouslyAllowAllBuilds`
   - `blockExoticSubdeps: true`
3. **Installs**: CI and Docker use `pnpm install --frozen-lockfile`. Every new dependency needs a reason; prefer the platform or an existing dependency.
4. **CI gates**: `pnpm audit --audit-level=high`, type check (`tsc`/`svelte-check`), ESLint, Prettier, and unit tests pass. Third-party GitHub Actions are pinned to a full commit SHA.
5. **Node.js is a build tool**: Production images ship built static files, not a Node.js runtime, unless the project explicitly decides otherwise.
6. **No third-party runtime resources**: No CDNs, remote fonts, analytics, or telemetry.
7. **Tokens stay on the server**: Use a backend-for-frontend with an `HttpOnly`, `Secure`, `SameSite` session cookie. Never store credentials or tokens in `localStorage`, `sessionStorage`, or JavaScript-readable cookies.
8. **CSRF**: Every unsafe request passes server-side CSRF checks (Fetch Metadata / Origin, or tokens).
9. **Content Security Policy**: Strict, with no `unsafe-inline` or `unsafe-eval` in `script-src`; inline scripts only by hash or nonce. Never render untrusted HTML (`{@html}`, `dangerouslySetInnerHTML`, `innerHTML`) without sanitizing.
10. **Typed API contract**: Describe the backend API in OpenAPI and generate frontend types from it; do not hand-write request or response types.
11. **Accessibility**: Semantic landmarks, keyboard operation, visible focus, `aria-current` for navigation, and states conveyed by text, not only colour.
12. **Formatting**: Prettier for TypeScript and Svelte files on every edit; TypeScript in `strict` mode.

## Ansible

1. **Official documentation first**: Before implementing anything new in Ansible (roles, collections, playbooks, inventories, modules, Galaxy publishing), research how to implement it in the official documentation and follow what it recommends; cite the pages used:
   - Ansible: https://devdocs.io/ansible/ (mirror of https://docs.ansible.com/ansible/latest/)
   - Galaxy NG: https://docs.ansible.com/projects/galaxy-ng/en/latest/community/userguide.html
2. **Check the installed version**: Confirm the feature exists in the project's `ansible-core` version before using it.

## Skill Installation

1. **Always install skills locally**: When instructed to install, create, or add a skill, ALWAYS install it in OpenCode's local skills directory (`~/.config/opencode/skills/`). NEVER install or create skills inside any repository (e.g. `.opencode/skills/` or `./skills/`) unless explicitly requested by the user.
2. **Skill-first coding & generation**: Before coding, verify that a language skill exists. When none is installed for a language or framework, find a published one instead of writing it: prefer official sources (the language or framework project, the tool vendor, Anthropic's skills), then well-maintained community skills (active, licensed, widely used). Show the user the candidates with their source, licence and maintenance, and install only the one they approve.
3. **Never author skills**: Agents must not write or rewrite skills themselves. Record each installed skill's origin (repository URL, commit, licence) in a `SOURCE.md` next to its `SKILL.md`.

## Subagent Delegation

- When acting as the primary agent (such as `build`), delegate non-trivial application coding, implementation, refactoring, and bug-fixing tasks (e.g. Go, Python, Java, Rust, TypeScript) to the `manivela` subagent via `subagent(agent: "manivela", ...)` so that language skills and verification loops are enforced. Handle small or targeted edits to YAML, Kubernetes manifests, Helm values, Markdown docs, and simple configuration files directly in the primary agent without spawning `manivela`.
- When acting as the primary agent (such as `build`), delegate research and investigation tasks to the `russell` subagent via `subagent(agent: "russell", ...)` so that information is gathered, verified, and cross-referenced from authoritative sources.
- When acting as the primary agent (such as `build`), delegate opening, continuing, and closing issues to the `issue` subagent via `subagent(agent: "issue", ...)`. When a bug or problem appears that has no issue, propose opening one.
- Always show which issue a subagent is working on: its `description` is the issue number and the exact issue title, never shortened, translated or reworded (for example `#32 feat(ui): choose when the plan is recalculated without writing cron`), or `Draft:` and the full draft title when it has no number yet. Rename the session as soon as the number exists. Use a new subagent session for each issue. When continuing a session, its title does not change by itself: rename it with `tools.opencode.session.rename` before sending the task.

## Issue Workflow

1. **Order**: `issue` finds the cause and drafts the issue and its diagram, the user approves, `manivela` implements, and `issue` updates the diagram before the merge. Tests run twice: `manivela` when it finishes and the primary agent once before the commit, on the current default branch; repeat them only if the code or that branch changes. `issue` never tests a fix: pass it those results.
2. **Approval**: Before publishing, every draft is in `issues/index.html` with its exact text and the improvement, without the user asking for it. In the chat, give only its title and a description of one or two sentences, and link the page; do not paste the full text. Never create, edit, comment on, or close an issue without their explicit yes, and pass that approval on to `issue`.
3. **Link and final diagram**: Always link the branch to its issue with `Closes #N` in the pull request body, so merging closes it; with several pull requests, only the last one carries it and the others use `Part of #N`. Approving the merge approves that closure. Never merge it without a diagram comparing what there was with the final solution, drawn from the pull request code.
4. **Location**: Each issue has one page in `issues/diagrams/`, with a generated id that never changes; its issue number and branch are inside. After creating or renaming the branch, run `issues.py branch <number> <branch>`. They are browsed from `issues/index.html`, which is rebuilt after every change, before telling the user to look. The groups are only **General**, Done (merged and closed), Proposal and Drafts: reviews happen on GitHub, so the pages never have an "In review" group. **General** always goes first, above every issue. It always has a general page (no `issue-number` meta): an overview of the whole project, with what it does, its parts, the diagrams of how it works and its docs, updated when any of that changes. `issues/` stays out of git unless the user says otherwise. They are only for the user: never put a diagram or a mention of it in an issue, comment, or pull request unless asked.
5. **Superpowers**: It is installed, but use its skills only when the user asks for them or approves them for that change. This overrides its `using-superpowers` instruction to invoke skills on every task. While using it, the rest of this file still applies: no commits, branches or worktrees without permission, plans stay out of git, and `manivela` writes the code. `issue` recommends it when a change touches several components, changes a contract, is hard to undo, has several costly options, or does not fit in one small pull request.
