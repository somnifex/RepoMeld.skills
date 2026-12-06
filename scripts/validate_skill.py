#!/usr/bin/env python3
"""Validate the RepoMeld skill bundle: required files, frontmatter, subskill
numbering, schema sanity, and cross-file reference integrity."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "SKILL.md",
    "README.md",
    "README.en.md",
    "scripts/repomeld_scan.py",
    "scripts/repomeld_guard.py",
    "references/plan-execution.md",
    "references/comment-library/INDEX.md",
    "agents/openai.yaml",
    "assets/icon.svg",
    "references/orchestration-protocol.md",
    "references/scope-policy.md",
    "references/cleanup-policy.md",
    "references/knowledge-preservation.md",
    "references/partitioning-policy.md",
    "references/risk-policy.md",
    "references/task-completion-policy.md",
    "references/verification-policy.md",
    "references/worked-example.md",
    "prompts/explorer.md",
    "prompts/worker.md",
    "prompts/integrator.md",
    "prompts/verifier.md",
    "schemas/finding.schema.json",
    "schemas/worker-result.schema.json",
    "schemas/integration-result.schema.json",
    "schemas/cleanup-plan.schema.json",
    "schemas/verification-result.schema.json",
]

SUBSKILL_NUMBERS = ["01", "02", "03", "04", "05", "06", "07"]

# Files whose relative references (schemas/*.json, references/*.md) must resolve.
DOC_FILES = [
    ROOT / "SKILL.md",
    ROOT / "README.md",
    ROOT / "README.en.md",
    *(ROOT / "prompts").glob("*.md"),
    *(ROOT / "references").rglob("*.md"),
]

SCHEMA_REF = re.compile(r"schemas/([\w.-]+\.json)")
REFERENCE_REF = re.compile(r"references/([\w./-]+\.md)")


def markdown_links(text):
    fenced = None
    for line in text.splitlines():
        fence = re.match(r"^\s*(?P<mark>`{3,}|~{3,})", line)
        if fence:
            mark = fence['mark']
            if fenced is None:
                fenced = mark
            elif mark[0] == fenced[0] and len(mark) >= len(fenced):
                fenced = None
            continue
        if fenced is None:
            line = re.sub(r"`[^`]*`", '', line)
            yield from re.findall(r"\[[^\]]+\]\((<?[^ )]+>?)\)", line)


def check_contracts(schemas, errors):
    try:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
    except ImportError:
        errors.append('Full validation requires jsonschema.')
        return
    try:
        for name, schema in schemas.items():
            try:
                Draft202012Validator.check_schema(schema)
            except Exception as exc:
                errors.append(f'{name}: {exc.message}')
        if errors:
            return
        registry = Registry().with_resources((schema['$id'], Resource.from_contents(schema))
                                             for schema in schemas.values())
        example = (ROOT / 'references/worked-example.md').read_text(encoding='utf-8')
        blocks = re.findall(r'^`{3}json ([\w.-]+)\s*\n(.*?)^`{3}\s*$', example, re.M | re.S)
        if {name for name, _ in blocks} != set(schemas) - {'finding.schema.json'}:
            errors.append('Worked example must include each top-level result contract')
        for name, payload in blocks:
            validator = Draft202012Validator(schemas[name], registry=registry)
            for error in validator.iter_errors(json.loads(payload)):
                errors.append(f'Example {name} at {error.json_path}: {error.message}')
    except (KeyError, ValueError) as exc:
        errors.append(f'Invalid worked example: {exc}')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='Validate JSON Schema and worked examples using jsonschema')
    args = parser.parse_args()
    errors: list[str] = []

    missing = [p for p in REQUIRED if not (ROOT / p).is_file()]
    errors.extend(f"missing required file: {p}" for p in missing)

    sub_dir = ROOT / "references" / "subskills"
    found = sorted(p.name[:2] for p in sub_dir.glob("*.md"))
    if found != SUBSKILL_NUMBERS:
        errors.append(f"subskill numbering mismatch: found {found}, expected {SUBSKILL_NUMBERS}")

    skill_path = ROOT / "SKILL.md"
    skill = skill_path.read_text(encoding="utf-8") if skill_path.is_file() else ""
    frontmatter = re.match(r"^---\n(.*?)\n---(?:\n|$)", skill, re.S)
    if not frontmatter:
        errors.append("SKILL.md is missing YAML frontmatter")
    elif not re.search(r"^name: repomeld$", frontmatter[1], re.M) or not re.search(r"^description: \S", frontmatter[1], re.M):
        errors.append("SKILL.md frontmatter is missing name/description")

    schema_dir = ROOT / "schemas"
    schemas: dict[str, dict] = {}
    for schema in schema_dir.glob("*.json"):
        try:
            data = json.loads(schema.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("schema must be a JSON object")
            schemas[schema.name] = data
        except Exception as exc:
            errors.append(f"invalid JSON schema {schema.name}: {exc}")
            continue
        if "$id" not in data:
            errors.append(f"{schema.name}: missing $id (relative $ref needs an id base)")

    for name, schema in schemas.items():
        text = json.dumps(schema)
        for ref in re.findall(r'"\$ref":\s*"([\w.-]+\.schema\.json)"', text):
            if not (schema_dir / ref).is_file():
                errors.append(f"{name}: $ref target {ref} not found in schemas/")

    for doc in DOC_FILES:
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        rel = doc.relative_to(ROOT).as_posix()
        for target in markdown_links(text):
            if target.startswith(('#', '//')):
                continue
            parts = urlsplit(target.strip('<>'))
            if not parts.scheme and parts.path and not (doc.parent / unquote(parts.path)).exists():
                errors.append(f'{rel}: broken local link {target}')
        for ref in SCHEMA_REF.findall(text):
            if not (schema_dir / ref).is_file():
                errors.append(f"{rel}: references missing schema schemas/{ref}")
        for ref in REFERENCE_REF.findall(text):
            if not (ROOT / "references" / ref).is_file():
                errors.append(f"{rel}: references missing file references/{ref}")

    if not errors and args.full:
        check_contracts(schemas, errors)

    if errors:
        print("RepoMeld skill bundle validation: FAILED")
        for e in errors:
            print(" -", e)
        return 1

    print("RepoMeld skill bundle validation: OK" + (" (full)" if args.full else " (bundle only)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
