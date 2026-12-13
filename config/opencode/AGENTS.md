## Session Behavior

1. **Read AGENTS.md at session start**: Always read this file at the beginning of every session
2. **Follow all rules below** for the duration of the session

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

1. **Not commit**: avoid do commits unless explicitly asked
2. **Use present tense**: Write commit messages in the present tense (e.g., "Add new agent features" instead of "Added new agent features")
3. **Branch names**: Use descriptive names following the [Conventional Branch spec](https://conventionalbranch.org/) — `<type>/<description>` with lowercase alphanumerics, hyphens, dots. Valid types: `feature`/`feat`, `bugfix`/`fix`, `hotfix`, `release`, `chore`; Trunk branches (`main`, `master`, `develop`) have no prefix. Examples: `feature/agent-improvements`, `bugfix/agent-error-handling`, `ai/refactor-auth-flow`, for release branches use `release/<version>` (e.g., `release/1.2.3`).
4. **Commit messages**: Use the repository's Conventional Commits style: `<type>(<scope>): <description>` (for example, `feat(prometheus-bridge): add polling adapter`, `fix(deploy): correct runner configuration`, or `ci: route validation jobs`). Keep messages clear, concise, and in present tense.
5. **Single-line messages**: Use only a one-line commit message with no body/description
6. **Make small commits**: Split changes into multiple small commits when possible for easier review
7. **commit by file**: If you have multiple files to change, consider committing changes file by file to keep commits focused and easier to understand
8. **Never push to remote**: Do NOT push commits to remote unless the user explicitly asks you to. Commits stay local only.
9. **Use super-commit workflow**: When committing, use the opencode-provided `super-commit` workflow when available. It is not a system shell command; never invoke `super-commit` through Bash. If the workflow is unavailable, use normal non-interactive git commands while following these commit rules.
10. **Create TODOs for commits**: If you have changes that are not ready to be committed, create TODO comments in the code to track what needs to be done before committing
11. **Scopes**: Use an optional Conventional Commit scope when it identifies the affected component or directory. Do not require an application or directory prefix outside the Conventional Commit format.

## Pull Requests and Merges

1. **Use GitHub CLI**: Create and merge pull requests with `gh` unless the user explicitly requests another method.
2. **Pull request content**: Use a clear title and describe the changes.
3. **Require authorization**: Do not merge a pull request unless the user explicitly asks or authorizes it. Existing rules requiring explicit authorization for commits and pushes still apply.
4. **Merge method**: Use a merge commit unless the user explicitly requests another method.
5. **Merge message**: Preserve GitHub's default merge commit message, including the pull request number and source branch. Do not replace it with a custom title such as `merge: <branch>`.
6. **Verify**: After merging, verify that the resulting merge commit message includes the pull request number.

## Cluster Changes

1. **GitOps only**: Never apply configuration directly to the Kubernetes cluster. Change the repository manifests and let the configured GitOps workflow synchronize them.

## README.md Updates

For agent documentation, follow these rules:
1. Do NOT add project structure unless explicitly asked
2. Do NOT add examples unless explicitly aske


## Manual Changes Detection

When files have been manually deleted or modified by the user after the model made changes:
1. Check for missing files or unexpected changes before making new edits
2. If files are missing that the model previously created, ask the user:
   - "Do you want to add this info back?"
   - "Do you want to update over your manual changes?"
3. Never automatically restore or recreate files without explicit permission

## Code Comments

1. **Keep comments to a minimum**: Do not add explanatory or narrative comments; the code should speak for itself
2. **Allowed comments**: Short section headers matching the file's existing style, and one-line notes that prevent a real mistake (non-obvious gotchas, workarounds)
3. **One line each**: No multi-line comment paragraphs; script headers are a single short line
4. **Do not touch existing comments** unless asked or they become wrong after your change

## Memory
1. Always use engram to get context of project

## Go Tests

One important principle: Tests should describe what the software is supposed to do, not how its implementation happens to work.

Guidelines:
- Keep tests next to the source files.
- Use `_test.go` suffix.
- Prefer testing one package at a time.
- Avoid putting every test in a single global test file.

## Web Frontend Development

Applies to every browser frontend (TypeScript, Svelte, React, or similar) in any repository.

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

## Skill Installation

1. **Always install skills locally**: When instructed to install, create, or add a skill, ALWAYS install it globally/locally in OpenCode's local skills directory (`~/.config/opencode/skills/`), NOT inside any project repository.
2. **Never install in the repository**: NEVER install or create skills inside any repository (e.g. `.opencode/skills/` or `./skills/`) unless explicitly requested by the user.
3. **Skill-first coding & generation**: Before coding, verify that a language skill exists. When no skill is detected for a language or framework, craft the best skill for it and ask the user if they want to install it locally before proceeding.

## Subagent Delegation

- When acting as the primary agent (such as `build`), delegate non-trivial application coding, implementation, refactoring, and bug-fixing tasks (e.g. Go, Python, Java, Rust, TypeScript) to the `manivela` subagent via `subagent(agent: "manivela", ...)` so that language skills and verification loops are enforced. Handle small or targeted edits to YAML, Kubernetes manifests, Helm values, Markdown docs, and simple configuration files directly in the primary agent without spawning `manivela`.
- When acting as the primary agent (such as `build`), delegate research and investigation tasks to the `russell` subagent via `subagent(agent: "russell", ...)` so that information is gathered, verified, and cross-referenced from authoritative sources.
