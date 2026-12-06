#!/usr/bin/env python3
"""Read-only checks for a frozen RepoMeld plan and its execution evidence."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import stat
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True

from repomeld_scan import enumerate_files, path_problem


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def repo_path(root: Path, name: str) -> Path:
    parts = PurePosixPath(name).parts
    if (not parts or PurePosixPath(name).is_absolute() or '..' in parts or '\\' in name
            or ':' in name or PurePosixPath(name).as_posix() != name
            or any(part.lower() in ('.git', '.hg', '.svn') for part in parts)):
        raise ValueError(f'Invalid repository-relative path: {name}')
    path = root.joinpath(*parts)
    if (path_problem(path, root) not in (None, 'missing')
            or root not in path.resolve().parents
            or any(path_problem(parent, root) not in (None, 'missing')
                   for parent in path.parents if root in parent.parents)):
        raise ValueError(f'Unsafe repository path: {name}')
    return path


def git_bytes(root: Path, *args: str) -> bytes:
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args], stderr=subprocess.PIPE)


def snapshot(root: Path) -> dict:
    if not root.is_dir():
        raise ValueError(f'Not a directory: {root}')
    source, files, exclusions = enumerate_files(root, [], set())
    hashes = {}
    modes = {}
    for name in files:
        path = root / name
        problem = path_problem(path, root)
        if problem == 'missing':
            hashes[name] = None
        elif problem or not path.is_file():
            hashes[name] = {'excluded': problem or 'non_regular_file'}
        else:
            with path.open('rb') as stream:
                hasher = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    hasher.update(chunk)
            hashes[name] = hasher.hexdigest()
            modes[name] = bool(path.stat().st_mode & stat.S_IXUSR)
    result = {'enumeration': source, 'files': hashes, 'exclusions': exclusions, 'executable': modes}
    if source == 'git':
        try:
            result['head'] = git_bytes(root, 'rev-parse', 'HEAD').decode().strip()
        except subprocess.CalledProcessError:
            result['head'] = None
        result['index'] = digest(git_bytes(root, 'ls-files', '-z', '--stage'))
        result['status'] = git_bytes(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all').decode('utf-8', errors='surrogateescape')
    return result


def coverage_errors(expected: list[str], workers: list[dict]) -> list[str]:
    errors = []
    accounted = []
    for worker in workers:
        if worker['mode'] != 'AUDIT' or worker['changed_paths']:
            errors.append(f'Audit result contains writes or wrong mode: {worker["scope"]}')
            continue
        coverage = worker['coverage']
        audited = coverage['audited_paths']
        skipped = [item['path'] for item in coverage['skipped']]
        if any(not item['reason'].strip() for item in coverage['skipped']):
            errors.append(f'Missing skip reason: {worker["scope"]}')
        if coverage['files_audited'] != len(audited) or coverage['files_in_scope'] != len(audited) + len(skipped):
            errors.append(f'Coverage count mismatch: {worker["scope"]}')
        accounted.extend(audited + skipped)
    if len(expected) != len(set(expected)) or len(accounted) != len(set(accounted)):
        errors.append('Duplicate paths in expected coverage or worker results')
    missing = set(expected) - set(accounted)
    extra = set(accounted) - set(expected)
    if missing or extra:
        errors.append(f'Coverage mismatch: missing={sorted(missing)}, extra={sorted(extra)}')
    return errors


def plan_errors(root: Path, plan: dict, current: dict) -> list[str]:
    errors = []
    baseline = plan['baseline']
    scope = set(plan['scope']['paths'])
    if plan['scope']['mode'] not in ('full_repository', 'uncommitted', 'recent_commits', 'paths'):
        errors.append('Unknown audit scope mode')
    for name in scope:
        try:
            repo_path(root, name)
        except ValueError as exc:
            errors.append(str(exc))
    protected = set(plan['protected_paths'])
    audited_paths = set(plan['scope']['audit_paths'])
    if not audited_paths <= scope:
        errors.append('Audit inventory extends outside scope')
    owners = {}
    shard_ids = set()
    for shard in plan['shards']:
        if shard['id'] in shard_ids:
            errors.append(f'Duplicate shard: {shard["id"]}')
        shard_ids.add(shard['id'])
        for name in shard['owned_paths']:
            if name in owners or name not in scope or name in protected:
                errors.append(f'Ownership conflict or forbidden path: {name}')
            owners[name] = shard['id']
    errors.extend(coverage_errors(plan['scope']['audit_paths'], plan['audit_results']))
    if plan['authorization'] not in ('audit_only', 'l0_l2', 'l0_l3'):
        return errors + ['Unknown write authorization']
    if baseline.get('head') != current.get('head') or baseline.get('index') != current.get('index'):
        errors.append('Repository HEAD or index changed since baseline')
    if any(baseline.get(field) != current.get(field) for field in ('files', 'status', 'executable', 'exclusions')):
        errors.append('Repository files changed since baseline. Refresh the affected evidence and freeze a new plan.')
    if plan['authorization'] == 'audit_only':
        if plan['expected_files']:
            errors.append('Audit-only cannot expect writes')
        return errors
    ids = {item['id'] for item in plan['escalations']}
    if len(ids) != len(plan['escalations']):
        errors.append('Duplicate escalation IDs')
    touched = {}
    audited = {path for worker in plan['audit_results'] if worker['status'] != 'failed'
               for path in worker['coverage']['audited_paths']}
    frozen = set()
    protected_units = {}
    for task in plan['deferred_tasks']:
        paths = task['frozen_paths']
        units = task['protected_units']
        if task['path'] not in paths and all(unit['path'] != task['path'] for unit in units):
            errors.append(f'Deferred task source lacks protection: {task["id"]}')
        frozen.update(paths)
        for unit in units:
            protected_units.setdefault(unit['path'], []).append((unit['start'], unit['end']))
    dirty = {}
    for action in plan['actions']:
        name = action['path']
        identifier = action['id']
        if identifier in ids:
            errors.append(f'Duplicate action ID: {identifier}')
        ids.add(identifier)
        if name in protected or name not in audited or owners.get(name) != action['owner'] or name in frozen:
            errors.append(f'Unauthorized path or write owner: {identifier}: {name}')
        if action['risk'] not in (('L0', 'L1', 'L2', 'L3') if plan['authorization'] == 'l0_l3' else ('L0', 'L1', 'L2')):
            errors.append(f'Unauthorized risk: {identifier}')
        if action['target'] == 'file' and action['action'] in ('delete', 'relocate') and not action['reference_evidence']:
            errors.append(f'Missing reference evidence: {identifier}')
        if not action['verification']:
            errors.append(f'Missing verification: {identifier}')
        try:
            path = repo_path(root, name)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        expected = baseline['files'].get(name)
        if not isinstance(expected, str) or expected != current['files'].get(name) or expected != action['before_sha256']:
            errors.append(f'Stale or missing source: {identifier}: {name}')
            continue
        if action['action'] == 'relocate':
            destination = action['destination']
            try:
                repo_path(root, destination)
            except ValueError as exc:
                errors.append(str(exc))
            if (destination in protected or destination in frozen or destination in protected_units
                    or destination not in scope or owners.get(destination) != action['owner']):
                errors.append(f'Unauthorized relocation destination: {destination}')
            if (current['enumeration'] == 'git' and destination not in current['files']
                    and is_ignored(root, destination)):
                errors.append(f'Relocation destination is Git-ignored: {destination}')
            if destination in current['files'] or destination in touched or (root / destination).exists():
                errors.append(f'Relocation destination already occupied: {destination}')
            touched[destination] = [(-1, -1)]
        if action['target'] == 'unit':
            if action['risk'] in ('L0', 'L1') and action['action'] in ('add', 'rewrite'):
                if not action.get('template') or not action.get('fact_evidence'):
                    errors.append(f'Missing comment template or factual evidence: {identifier}')
            if action['action'] not in ('add', 'rewrite', 'delete', 'update_references'):
                errors.append(f'Unsupported unit action: {identifier}')
                continue
            if path.suffix.lower() == '.java' and action['risk'] in ('L0', 'L1') and action['action'] in ('add', 'rewrite'):
                kind = action.get('comment_kind')
                original_kind = java_comment_kind(action['original_text'])
                proposed_kind = java_comment_kind(action['proposed_change'])
                if proposed_kind is None or kind != proposed_kind or (original_kind and original_kind != kind):
                    errors.append(f'Java action changes or misstates comment kind: {identifier}')
            if action.get('comment_kind'):
                markup = decorative_markup(action['proposed_change'])
                if action.get('markup_reason') and action['comment_kind'] in ('javadoc', 'documentation'):
                    markup -= decorative_markup(action['original_text'])
                if markup:
                    errors.append(f'Decorative HTML in comment: {identifier}')
            try:
                with path.open(encoding='utf-8', newline='') as stream:
                    contents = stream.read()
                start, end = action['start'], action['end']
                if name not in dirty:
                    dirty[name] = user_ranges(root, baseline, name, contents)
                ranges = protected_units.get(name, []) + dirty[name]
                if any(overlaps(start, end, left, right) for left, right in ranges):
                    errors.append(f'Action overlaps protected text: {identifier}')
                if (not 0 <= start <= end <= len(contents) or contents[start:end] != action['original_text']
                        or (action['action'] == 'add' and (start != end or not action['proposed_change']))
                        or (action['action'] == 'delete' and action['proposed_change'])):
                    errors.append(f'Original text or location mismatch: {identifier}')
                for previous_start, previous_end in touched.get(name, []):
                    if previous_start < 0 or overlaps(start, end, previous_start, previous_end):
                        errors.append(f'Overlapping actions: {identifier}')
                touched.setdefault(name, []).append((start, end))
            except (OSError, UnicodeError) as exc:
                errors.append(f'Unable to validate unit {identifier}: {exc}')
        else:
            if action['target'] != 'file' or action['action'] not in ('delete', 'relocate') or action['risk'] not in ('L2', 'L3'):
                errors.append(f'Invalid whole-file action or risk: {identifier}')
            if name in protected_units:
                errors.append(f'Whole-file action removes deferred task context: {identifier}')
            if baseline['enumeration'] == 'git' and is_dirty(root, name) and name not in plan.get('approved_dirty_artifacts', []):
                errors.append(f'Whole-file action needs explicit artifact authorization: {identifier}')
            if name in touched:
                errors.append(f'Overlapping whole-file action: {identifier}')
            touched[name] = [(-1, -1)]
    if not errors:
        try:
            computed = expected_files(root, plan)
            if computed != plan['expected_files']:
                errors.append('Expected output hashes do not match the frozen actions')
        except (OSError, ValueError, UnicodeError) as exc:
            errors.append(str(exc))
    return errors


def java_comment_kind(text: str):
    text = text.lstrip()
    if text.startswith('///'):
        return 'markdown_javadoc'
    if text.startswith('/**') and not text.startswith('/**/'):
        return 'javadoc'
    if text.startswith(('//', '/*')):
        return 'ordinary'
    return None


def decorative_markup(text: str) -> Counter:
    # Strip explicit code spans before checking standalone formatting tags.
    text = re.sub(r'\{@(?:code|literal)\s+[^}]*\}|`[^`]*`', '', text)
    return Counter(re.findall(r'</?(?:p|br|b|strong|em|i|span)(?=[\s/>])[^>]*>', text, re.I))


def overlaps(start: int, end: int, left: int, right: int) -> bool:
    if start == end or left == right:
        return start <= right and left <= end
    return start < right and left < end


def is_dirty(root: Path, name: str) -> bool:
    return bool(git_bytes(root, '--literal-pathspecs', 'status', '--porcelain=v1', '--', name))


def is_ignored(root: Path, name: str) -> bool:
    result = subprocess.run(['git', '-C', str(root), 'check-ignore', '--stdin', '-z'],
                            input=(name + '\0').encode('utf-8'), capture_output=True)
    if result.returncode not in (0, 1):
        result.check_returncode()
    return result.returncode == 0


def user_ranges(root: Path, baseline: dict, name: str, contents: str) -> list[tuple[int, int]]:
    if baseline['enumeration'] != 'git' or not is_dirty(root, name):
        return []
    relative = git_bytes(root, 'rev-parse', '--show-prefix').decode('utf-8').rstrip('\r\n') + name
    ranges = []
    current_lines = contents.splitlines(keepends=True)
    offsets = [0]
    for line in current_lines:
        offsets.append(offsets[-1] + len(line))
    # Compare against both HEAD and the index so staged and unstaged edits are considered.
    if not baseline.get('head'):
        return [(0, len(contents))]
    for version in (f'HEAD:{relative}', f':{relative}'):
        try:
            original = git_bytes(root, 'show', version).decode('utf-8').replace('\r\n', '\n')
        except (UnicodeError, subprocess.CalledProcessError):
            return [(0, len(contents))]
        matcher = difflib.SequenceMatcher(None, original.splitlines(keepends=True),
                                          contents.replace('\r\n', '\n').splitlines(keepends=True), autojunk=False)
        ranges.extend((offsets[first], offsets[last]) for tag, _, _, first, last in matcher.get_opcodes() if tag != 'equal')
    return ranges


def expected_files(root: Path, plan: dict) -> dict:
    """Compute exact post-apply hashes for all files touched by the plan."""
    by_path = {}
    for action in plan['actions']:
        by_path.setdefault(action['path'], []).append(action)
    result = {}
    for name, actions in by_path.items():
        path = repo_path(root, name)
        raw = path.read_bytes()
        if actions[0]['target'] == 'file':
            action = actions[0]
            if action['action'] == 'relocate':
                result[action['destination']] = digest(raw)
            result[name] = None
            if action['action'] not in ('delete', 'relocate'):
                raise ValueError(f'Unsupported whole-file action: {action["id"]}')
            continue
        contents = raw.decode('utf-8')
        for action in sorted(actions, key=lambda item: item['start'], reverse=True):
            start, end = action['start'], action['end']
            if not (0 <= start <= end <= len(contents)) or contents[start:end] != action['original_text']:
                raise ValueError(f'Original text mismatch: {action["id"]}')
            contents = contents[:start] + action['proposed_change'] + contents[end:]
        result[name] = digest(contents.encode('utf-8'))
    return result


def verify_snapshot(before: dict, after: dict, expected: dict) -> dict:
    changed = sorted(name for name in before['files'].keys() | after['files'].keys()
                     if before['files'].get(name, 'absent') != after['files'].get(name, 'absent'))
    before_modes, after_modes = before.get('executable', {}), after.get('executable', {})
    mode_changes = sorted(name for name in before_modes.keys() & after_modes.keys()
                          if before_modes[name] != after_modes[name])
    unexpected = sorted(set(changed) - set(expected))
    mismatched = sorted(name for name, value in expected.items() if after['files'].get(name) != value)
    index_unchanged = before.get('index') == after.get('index')
    head_unchanged = before.get('head') == after.get('head')
    exclusions_match = before.get('exclusions', []) == after.get('exclusions', [])
    return {'changed_paths': changed, 'unexpected_paths': unexpected, 'mismatched_paths': mismatched,
            'index_unchanged': index_unchanged, 'head_unchanged': head_unchanged, 'mode_changes': mode_changes,
            'exclusions_unchanged': exclusions_match,
            'pass': not unexpected and not mismatched and not mode_changes and index_unchanged and head_unchanged and exclusions_match}


def resume_errors(previous: dict, plan: dict, approved: list[str]) -> list[str]:
    if Path(previous['repository_root']).resolve() != Path(plan['repository_root']).resolve():
        return ['Saved plan and delta refer to different repositories']
    known = {item['id']: item for item in previous['actions'] + previous['escalations']}
    selected = {item['id'] for item in plan['actions']}
    if not approved or not selected <= set(approved) <= known.keys():
        return ['Delta must contain only approved IDs from the saved plan']
    errors = []
    for action in plan['actions']:
        original = known[action['id']]
        fields = ('path', 'risk', 'action', 'target', 'destination', 'original_text', 'proposed_change')
        if any(original[field] != action.get(field) for field in fields if field in original):
            errors.append(f'Approved change differs from the saved plan: {action["id"]}')
    return errors


def read_json(filename: str) -> dict:
    return json.loads(Path(filename).read_text(encoding='utf-8-sig'))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    snap = sub.add_parser('snapshot')
    snap.add_argument('root', nargs='?', default='.')
    check = sub.add_parser('check-plan')
    check.add_argument('plan')
    check.add_argument('--resume-from', help='Saved plan for an approved delta')
    check.add_argument('--approve', action='append', default=[], help='Approved action or escalation ID')
    outputs = sub.add_parser('expected-files')
    outputs.add_argument('plan')
    verify = sub.add_parser('verify')
    verify.add_argument('plan')
    args = parser.parse_args()
    try:
        if args.command == 'snapshot':
            result = snapshot(Path(args.root).resolve())
        else:
            plan = read_json(args.plan)
            root = Path(plan['repository_root']).resolve()
            if args.command == 'expected-files':
                result = {} if plan['authorization'] == 'audit_only' else expected_files(root, plan)
            elif args.command == 'check-plan':
                errors = plan_errors(root, plan, snapshot(root))
                if args.resume_from:
                    errors.extend(resume_errors(read_json(args.resume_from), plan, args.approve))
                elif args.approve:
                    errors.append('--approve requires --resume-from')
                result = {'pass': not errors, 'errors': errors}
            else:
                expected = {} if plan['authorization'] == 'audit_only' else plan['expected_files']
                if plan['authorization'] != 'audit_only':
                    targets = {name for action in plan['actions']
                               for name in (action['path'], action.get('destination')) if name}
                    if targets != expected.keys():
                        raise ValueError('Expected outputs do not match planned paths')
                result = verify_snapshot(plan['baseline'], snapshot(root), expected)
                for name, value in expected.items():
                    if value is None and repo_path(root, name).exists():
                        result['mismatched_paths'].append(name)
                        result['pass'] = False
                result['mismatched_paths'] = sorted(set(result['mismatched_paths']))
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        result = {'pass': False, 'errors': [str(exc)]}
    sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result.get('pass') is False else 0


if __name__ == '__main__':
    raise SystemExit(main())
