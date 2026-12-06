---
name: repomeld
description: Audit and clean AI/SDD development residue in repositories. Preserve engineering rationale, unfinished tasks, user edits and behavior. Improve necessary comments for source readability. Supports scoped cleanup, audit-only, candidate census and reviewable plans.
---

# RepoMeld

## Invariants

- Audit before writing. Freeze a plan with exact actions, evidence and exclusive file ownership before mutation.
- Preserve user edits and observable behavior. L0–L2 fit authorized cleanup, L3 needs explicit permission, and L4/L5 are outside RepoMeld. [Risk policy](references/risk-policy.md)
- Keep unfinished tasks and their context by default. Determine completion and permission to process independently. [Task policy](references/task-completion-policy.md)
- Prefer plain prose in the editor. Keep comment kind and necessary tool syntax, omit decorative HTML, and substantiate new claims. [Cleanup policy](references/cleanup-policy.md)
- Review contents, references and repository conventions before deleting an artifact. Preserve durable knowledge in its canonical location first. [Knowledge preservation](references/knowledge-preservation.md)
- Keep normalized comments stable across runs. Report incomplete coverage, action outcomes and verification gaps explicitly.

## Init and discovery

Read [Scope](references/scope-policy.md), [Discover](references/subskills/01-discover.md) and the startup snapshot instructions in [Plan execution](references/plan-execution.md). Inspect VCS status, repository structure, native validation and host capabilities. Capture a startup snapshot. Resolve scope and write authorization together when needed. Honor explicit choices. If interaction is unavailable and writes are unauthorized, complete read-only work.

Use native parallel or sequential delegation when available, authorized and useful. Otherwise execute directly. [Orchestration](references/orchestration-protocol.md)

For a requested candidate census, run scripts/repomeld_scan.py with the target repository and optional repeated --path or --skip. Report inventory, content-scanned paths, candidate leads, exclusions and truncation. Continue into semantic audit when requested.

## Audit and plan

1. **Discover and partition.** Freeze eligible audit paths. Choose semantic module boundaries, assigning one writer per writable path. [Partition](references/subskills/02-partition.md) · [Partitioning policy](references/partitioning-policy.md) · [Explorer](prompts/explorer.md)
2. **Audit.** Read each eligible file and explain skips. Load the comment library index and guidance for relevant languages. Return exact audited and skipped paths using schemas/worker-result.schema.json. [Audit](references/subskills/03-audit.md) · [Comment library](references/comment-library/INDEX.md) · [Worker](prompts/worker.md)
3. **Integrate and plan.** Deduplicate findings, verify references, assign stable IDs, record approved targets and full replacements in schemas/cleanup-plan.schema.json. [Integrate](references/subskills/04-integrate.md) · [Integrator](prompts/integrator.md) · [Plan execution](references/plan-execution.md) · [Worked example](references/worked-example.md)
4. **Audit barrier.** Reconcile path-level coverage and permissions, check original text and hashes, and freeze the plan before writing. Audit-only verifies the startup snapshot and reports directly, skipping mutation and generating validation commands.

## Apply, verify and report

5. **Apply.** Recheck each unit before writing. Save and verify the new context or destination and its references before deleting a source. Reconcile a stopped worker's file state before retrying. Record results by action ID. [Apply](references/subskills/05-apply.md)
6. **Apply barrier.** Wait for edits and integration. Compare exact outputs and the repository snapshot with the accepted plan. Investigate unexpected changes and report failed or skipped actions.
7. **Verify.** Prefer a fresh verifier. In a single context, reread the diff and record the limitation. Check readability, facts, tool-consumed syntax, deferred task preservation and behavior against baseline evidence. [Verify](references/subskills/06-verify.md) · [Verification policy](references/verification-policy.md) · [Verifier](prompts/verifier.md)
8. **Report.** Include scope, authorization, coverage, changes, task and knowledge locations, action outcomes, verification and unresolved items. Export a frozen JSON plan when requested. [Report](references/subskills/07-report.md)

## Resume

Identify explicitly approved action IDs from the plan or report. Capture a fresh snapshot and refresh affected ownership, source and reference evidence. Freeze a delta plan for those IDs, applying the same two barriers and verification. Report stale and rejected entries. [Plan execution](references/plan-execution.md)
