# Worked Example

The user authorizes L0–L2 cleanup in src/Store.java. The audit reads the file and proposes shortening an ordinary line comment. The code and preserved rationale provide the evidence. The example paths and snapshot identifiers are illustrative.

## Worker Result

```json worker-result.schema.json
{
  "worker_role": "RepoMeld worker",
  "mode": "AUDIT",
  "scope": "store",
  "status": "complete",
  "findings": [
    {
      "id": "src/Store.java:rollback-comment",
      "scope": "store",
      "path": "src/Store.java",
      "line_start": 2,
      "line_end": 2,
      "category": "stage_marker",
      "action": "rewrite",
      "risk": "L1",
      "confidence": 0.95,
      "rationale": "The rollback path reads the saved value.",
      "template": "Existing Store.java line comments",
      "fact_evidence": [
        "Store.java: rollback reads the previous value"
      ],
      "proposed_change": "// Save the previous value for rollback.\n"
    }
  ],
  "changed_paths": [],
  "risks": [],
  "validation": [],
  "coverage": {
    "files_in_scope": 1,
    "files_audited": 1,
    "audited_paths": [
      "src/Store.java"
    ],
    "skipped": []
  }
}
```

## Integration Result

```json integration-result.schema.json
{
  "scope": "store",
  "status": "complete",
  "accepted_findings": [
    "src/Store.java:rollback-comment"
  ],
  "escalations": [],
  "ownership_conflicts": [],
  "summary": "One comment rewrite with rollback rationale retained."
}
```

## Cleanup Plan

```json cleanup-plan.schema.json
{
  "repository_root": "/repo",
  "baseline": {
    "enumeration": "git",
    "head": "abc123",
    "index": "snapshot-index-digest",
    "status": "",
    "files": {
      "src/Store.java": "e0ac1f70674d5b3f842029643a311f49d9e54a4bbe8488f239c62286f8b4c28f"
    }
  },
  "scope": {
    "mode": "paths",
    "paths": [
      "src/Store.java"
    ],
    "audit_paths": [
      "src/Store.java"
    ],
    "user_confirmed": true
  },
  "authorization": "l0_l2",
  "protected_paths": [],
  "shards": [
    {
      "id": "store",
      "owned_paths": [
        "src/Store.java"
      ]
    }
  ],
  "task_completion_basis": "plan_artifact",
  "incomplete_task_disposition": "retain",
  "deferred_tasks": [],
  "audit_results": [
    {
      "worker_role": "RepoMeld worker",
      "mode": "AUDIT",
      "scope": "store",
      "status": "complete",
      "findings": [
        {
          "id": "src/Store.java:rollback-comment",
          "scope": "store",
          "path": "src/Store.java",
          "line_start": 2,
          "line_end": 2,
          "category": "stage_marker",
          "action": "rewrite",
          "risk": "L1",
          "confidence": 0.95,
          "rationale": "The rollback path reads the saved value.",
          "template": "Existing Store.java line comments",
          "fact_evidence": [
            "Store.java: rollback reads the previous value"
          ],
          "proposed_change": "// Save the previous value for rollback.\n"
        }
      ],
      "changed_paths": [],
      "risks": [],
      "validation": [],
      "coverage": {
        "files_in_scope": 1,
        "files_audited": 1,
        "audited_paths": [
          "src/Store.java"
        ],
        "skipped": []
      }
    }
  ],
  "actions": [
    {
      "id": "src/Store.java:rollback-comment",
      "path": "src/Store.java",
      "category": "stage_marker",
      "action": "rewrite",
      "risk": "L1",
      "target": "unit",
      "comment_kind": "ordinary",
      "owner": "store",
      "start": 15,
      "end": 65,
      "original_text": "// Phase 2: Save the previous value for rollback.\n",
      "proposed_change": "// Save the previous value for rollback.\n",
      "before_sha256": "e0ac1f70674d5b3f842029643a311f49d9e54a4bbe8488f239c62286f8b4c28f",
      "reason": "Remove the obsolete stage label while retaining the rationale.",
      "template": "Existing Store.java line comments",
      "fact_evidence": [
        "Store.java: rollback reads the previous value"
      ],
      "verification": [
        "Review the exact comment diff"
      ]
    }
  ],
  "expected_files": {
    "src/Store.java": "bc4c31856e457862b3dd53a59f8f1c4330e377c21704262f3006bb8f96f9d159"
  },
  "escalations": []
}
```

## Verification Result

```json verification-result.schema.json
{
  "status": "verified",
  "behavior_change": "none_observed",
  "api_change": "none_observed",
  "schema_change": "none_observed",
  "config_change": "none_observed",
  "dependency_change": "none_observed",
  "protected_paths": "untouched",
  "task_preservation": "preserved",
  "checks": [
    {
      "command": "repomeld_guard.py verify plan.json",
      "status": "pass",
      "evidence": "Expected output hash matched. HEAD and index matched the startup snapshot."
    },
    {
      "command": "Review source diff",
      "status": "pass",
      "evidence": "Only the process label disappeared. The ordinary comment and rollback rationale remain."
    }
  ],
  "gaps": []
}
```

The report records one audited file, one applied comment rewrite, zero skipped files, and both verification results. In audit-only mode the same unit can be proposed, expected_files is empty, and the report is delivered without editing.
