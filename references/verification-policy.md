# Verification Policy

Verification is both mechanical and semantic.

## Mechanical checks

Use repository-native commands in check mode or with isolated output. Compare relevant failures against startup evidence and retain evidence for each result. Audit-only checks the snapshot and skips generating commands. Examples include:

- formatter/check mode;
- lint;
- typecheck;
- unit tests;
- integration tests;
- build/package;
- documentation/link checks.

## Semantic checks

Review the diff for:

- changed executable lines;
- changed literals/constants;
- changed conditions/control flow;
- changed exports/public signatures;
- changed configuration values;
- changed schema/migrations;
- changed dependency manifests/locks;
- removed files still referenced anywhere;
- loss of non-obvious rationale;
- deferred incomplete tasks and their context carriers left untouched.

## Baseline protection

Compare startup worktree and index against the final state and exact planned outputs. Do not use a HEAD-only diff for attribution.

Never report pre-existing user changes as RepoMeld changes.

## Confidence language

Only state "no behavior change observed" when both diff review and relevant validation support it.

If validation could not run, state the gap explicitly.

## Degraded verification

When no independent context exists (PRIMARY_ONLY mode):

- re-read the final diff from disk, not from memory;
- challenge each change adversarially;
- always record "verification performed by the author in the same context" in gaps;
- use only confidence language that this supports.