# RepoMeld

[简体中文](./README.md) | [English](./README.en.md)

RepoMeld cleans AI/SDD development residue such as stage markers, process narration, temporary plans, and reports. It preserves durable engineering rationale, unfinished tasks, user edits, and observable behavior. Comments are written to be readable in the editor.

## Usage

Install the repository as the repomeld skill. Example locations are .agents/skills/repomeld/ for Codex, .claude/skills/repomeld/ for Claude Code, and .opencode/skills/repomeld/ for OpenCode. Use the host's SKILL.md discovery rules. RepoMeld delegates by module when authorized and useful, with direct execution available.

| Intent | Request |
| --- | --- |
| Candidate census | Use RepoMeld to enumerate repository files, candidate traces, and exclusions. |
| Audit only | Audit apps/api and show a cleanup plan. |
| Authorize cleanup | Clean stage markers and temporary files in apps/api. Apply L0–L2. |
| Improve comments | Improve comments in src. Keep their original kind and tool syntax, and remove decorative markup. |
| Review tasks | Verify TODOs against implementation and tests. Relocate the remaining approved items into maintenance docs. |
| Export and resume | Export the frozen plan to my chosen path. Apply only the action IDs I approve in the next run. |

## Scope, permission and verification

Scope can be the full repository, uncommitted changes, recent commits, or explicit paths. Audit-only works with each scope. Resolve missing scope and authorization together at the start. In unattended runs, honor explicit choices, use uncommitted scope when scope is missing, and use audit-only when write authorization is absent.

| Level | Handling |
| --- | --- |
| L0 / L1 | Process residue and comment edits within authorized scope. |
| L2 | Non-runtime file removal or relocation after content and reference review and preservation of relevant knowledge. |
| L3 | Runtime dead-code cleanup requires explicit approval and can resume by action ID. |
| L4 / L5 | Behavior and contract changes are outside RepoMeld. |

Audit eligible files and reconcile exact paths before freezing the plan. Assign a single writer per file. Verify outputs against the startup snapshot, including the Git index and existing user changes. Unfinished and uncertain tasks are retained with their context by default. Evidence for completion and authorization to process tasks are independent choices. [Workflow](./SKILL.md) · [Plan execution](./references/plan-execution.md) · [Worked example](./references/worked-example.md)

## Helper commands

Repository scanning and plan checks use the Python 3.8+ standard library. Census matches are leads for review. The report includes fully scanned, partially scanned and skipped paths, along with truncation for each candidate list. Git enumeration follows ignore rules. Filesystem enumeration excludes links and conventional build directories.

~~~sh
python scripts/repomeld_scan.py /path/to/repo --path apps/api
python scripts/repomeld_guard.py snapshot /path/to/repo
python scripts/repomeld_guard.py expected-files /path/to/plan.json
python scripts/repomeld_guard.py check-plan /path/to/plan.json
python scripts/repomeld_guard.py verify /path/to/plan.json
python scripts/validate_skill.py
uv run --no-project --with jsonschema python scripts/validate_skill.py --full
uv run --no-project --with jsonschema python -m unittest discover -s tests -v
~~~

Run full validation and regression tests before releasing. Full validation uses jsonschema to check schemas and worked examples. The same script can run in a Python environment with jsonschema installed. [MIT license](./LICENSE)
