# Code & PR Acceptance Standards (`gloss-tools`)

Hard engineering gates checked on every change before merge or release.
Rules promoted from `LESSONS.md` (`Seen 3×`) land here when they cannot be
enforced purely by architecture, types, lints, or automated tests.

## Change & Scope Rules

1. **One commit, one goal.** Unrelated refactors, cleanups, or side bug fixes belong in separate commits/PRs.
2. **Hold on the whole path.** Verify user input -> callers -> persisted state -> side effects -> visible output.
3. **Fix every sibling.** Grep for the same pattern across sibling handlers, platforms, and error paths and fix them together.
4. **Failed read/parse/hash means `unknown`.** Never treat unreadable or corrupt input as empty/zero; fail closed on guards and back up corrupt user files before overwriting.
5. **Never override user-set values.** Test defaults and migrations with explicit user configuration present.
6. **Respect human product decisions.** Never silently reverse items locked in [product-decisions.md](product-decisions.md).

## Mandatory Acceptance Criteria (Every PR / Commit)

State which checks ran and what they printed. **List every skipped check under `Not run`—never omit it.**

1. **Red / Break check:** Revert the fix (or deliberately break the invariant) and run the new test. It must fail with a real behavioral `FAIL` (compile error or skip does not count). Record what it failed with, then restore and confirm green.
2. **Real-environment verification:** For changes touching real integrations, UIs, CLIs, or OS-specific paths, verify on the real surface inside a sandboxed temp `HOME`. Never claim live readiness from mocks alone.
3. **Full relevant suite (isolated):** Run the full package/repo suite in a clean sandbox (no touching real `~/.config` or user configs, clean up all spawned child processes). Never treat "fails the same on `main`" as a pass.
4. **Explicit `Not run`:** Name every check not executed (e.g., Windows test, live vendor call, E2E browser run) and why.
5. **Worktree & commit audit:** Work in an isolated git worktree (`git worktree add --detach`). Before pushing, confirm `git show --stat HEAD` lists only your files and the commit body carries the verification record.
6. **Head-locked merge:** Merge onto current `main`, verify the merged result, post the verified SHA, and merge strictly with:
   ```sh
   gh pr merge <number> --match-head-commit <reviewed_sha>
   ```
7. **Release gate:** Tag only after CI is green on that exact commit (cancelled runs do not count), and verify published release assets/registry entries exist before announcing.

These checks use the [agent-devflow templates](agent-devflow.LICENSE). Run `node ../agent-devflow/bin/devflow.mjs check .` with a sibling checkout.
