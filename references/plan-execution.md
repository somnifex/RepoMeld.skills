# Plan Execution and Evidence

RepoMeld uses host tools for semantic review and editing. The Python helpers check mechanical invariants. When Python is unavailable, use equivalent host checks and report gaps.

## Freeze

Capture startup state with python scripts/repomeld_guard.py snapshot <repo>. Keep stdout and any original dirty file copies in temporary storage outside the target. The snapshot includes tracked and non-ignored untracked contents by hash, plus HEAD and index in Git. Report excluded or unavailable data. Git ignores local ignored files, and filesystem-only snapshots use the census exclusion list. The scan helper gives candidate evidence only.

Set scope.paths and scope.audit_paths to literal repository-relative paths. Include eligible files in audit_paths and explain exclusions. Each audit result accounts once for each assigned path as audited or skipped, with reasons for skips. Assign one write owner per target. Give findings and actions stable IDs based on path, target and evidence, then retain the IDs across approval and retries.

Unit edits use start/end as zero-based Unicode character offsets into original UTF-8 text, including CRLF if present. Record original_text and the whole proposed_change. Set comment_kind for comment edits. A documentation markup exception needs markup_reason explaining the existing contract. Insertions have equal offsets, removals have an empty replacement. Record before_sha256 for every source. Whole-file deletes and byte-preserving relocations require reference evidence. Check build and packaging globs, documentation indices and other references relevant to the artifact. Record an explicit destination for a relocation. Work on clean parts of a dirty file only. The guard checks staged and unstaged differences. Explicit approval for a dirty whole-file artifact goes in approved_dirty_artifacts.

Compute expected_files with python scripts/repomeld_guard.py expected-files <plan.json>. Its values are exact SHA-256 hashes, with null for deletion. Record the map and run python scripts/repomeld_guard.py check-plan <plan.json> before writing. Audit-only can list proposed actions for review and uses an empty expected_files map. For a delta plan, refresh the baseline and affected evidence, including references to approved deletions and moves. Run check-plan with --resume-from <saved-plan.json> and one --approve <id> for each approved item.

## Apply and compare

Recheck each file and unit against the approved original before writing. For several changes in one file, edit from the end or perform one replacement that preserves other bytes. Verify a relocated destination and reference updates before deleting the original. Resolve cross-shard dependencies serially. Reconcile a failed worker's changes before reassigning ownership. Record applied, skipped or failed actions by ID. For a partial run, preserve the original plan and verify the applied subset separately.

Run python scripts/repomeld_guard.py verify <plan.json> after edits and native checks. It checks actual outcomes against the original snapshot and planned outputs, and verifies the index and HEAD. Keep native checks read-only or isolate generated output. Run needed baseline checks before editing, and compare failures with those baseline results. Review the source diff and tool-consumed text as well as hashes. Audit-only checks the snapshot and reports directly.

Export the frozen plan and action outcomes when requested. Keep source excerpts local unless the user requests an external destination. To resume, refresh affected evidence and freeze a delta containing approved IDs only. Report stale entries and authorization conflicts.
