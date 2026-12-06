# Task Completion Policy

A task-like finding describes a real unit of work. TODO/FIXME/WIP, plans and one-off scripts provide leads. Stage labels and process narration without a work item follow ordinary residue rules.

## Two independent choices

- task_completion_basis uses plan_artifact by default. Read the task declaration and supporting plans or status. Immediately adjacent unambiguous evidence can supplement them. Use code_scan to inspect implementations, tests and call sites when the user explicitly requests it.
- incomplete_task_disposition uses retain by default. With authorized process, normalize or relocate tasks and remove abandoned artifacts when there is adequate evidence and permission.

Derive both choices from the invocation. They can be combined and apply in unattended runs. Processing a record does not authorize implementing the work or declaring it complete.

## Status and preservation

Record task_status (complete, incomplete, unknown), completion_basis (plan_artifact, code_scan, undetermined), and supporting evidence and context. Treat unknown as incomplete. Resolve conflicting evidence before removing a completed record.

Record each deferred task and its context carriers in deferred_tasks. Preserve the marker, intent, remaining work, constraints and continuation point. Protect exact units in the task path and unique context carriers, or freeze an entire file if units cannot be isolated. The retain policy keeps protected text byte-identical. Unrelated text may be cleaned independently. With explicit process authorization, preserve the complete task at its verified destination before removing its original context. Record context_preserved_at. Keep unresolved ownership or completion in the report. Resume an approved change using a refreshed delta plan.
