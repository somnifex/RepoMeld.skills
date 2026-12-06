# Scope Policy

Resolve audit scope, write authorization and startup snapshot independently in INIT. Capture VCS status and inventory first. Honor choices already expressed and ask only about missing decisions that affect the work. Run unattended after the gate and defer uncertain actions for review.

## Scope and authorization

Scope modes are full_repository, uncommitted, recent_commits (last N commits, since date or branch range), and explicit paths. Resolve once to literal repository-relative paths using forward slashes. Uncommitted includes staged, unstaged and non-ignored untracked files. Record deleted or absent paths. Inspect dependencies outside scope read-only. Freeze eligible audit paths separately from writable paths, which may include an approved relocation destination.

Authorization is audit_only, l0_l2, or l0_l3. Audit-only works with every scope, goes directly from audit and plan to reporting, and skips generating checks. L3 requires explicit authorization. L4/L5 are outside RepoMeld. When interaction is unavailable, honor explicit choices and use uncommitted scope when scope is missing. Complete read-only work if write authorization is absent. Record derived scope and authorization.

## Existing edits

Record startup HEAD, index, working file hashes and relevant untracked files. Explicitly protected paths are frozen. A dirty in-scope file may be edited only in an approved unit that can be verified to avoid user changes. Compare staged and unstaged differences and keep the staged index intact. For attribution, compare startup working files with final files. If the worktree changes after the snapshot, refresh affected evidence before freezing a new plan.

Scope expansion needs new authorization. If a move requires an out-of-scope destination or reference update, escalate it for later approval.
