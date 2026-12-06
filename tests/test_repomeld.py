import copy
import json
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


BUNDLE = Path(__file__).resolve().parents[1]
SCRIPTS = BUNDLE / 'scripts'


def run_json(script, *args, status=0, env=None):
    result = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                            capture_output=True, env=env)
    if result.returncode != status:
        raise AssertionError((result.returncode, result.stdout.decode('utf-8'), result.stderr))
    return json.loads(result.stdout)


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


class RepoFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.repo = self.base / 'repo'
        self.repo.mkdir()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode('utf-8'))
        return path

    def scan(self, *args, **kwargs):
        return run_json('repomeld_scan.py', self.repo, *args, **kwargs)


class CensusTests(RepoFixture):
    @unittest.skipUnless(shutil.which('git'), 'Git required')
    def test_git_scope_and_text_discovery(self):
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', '--local', 'core.autocrlf', 'false')
        self.write('.gitignore', 'ignored/\n')
        self.write('ignored/sample.py', '# TODO hidden\n')
        self.write('build/src.java', '// Phase 2\n')
        self.write('build/new.java', '// TODO resume\n')
        git(self.repo, 'add', '-f', 'build/src.java')
        self.write('src/api.proto', '// TODO inspect\n')
        self.write('src/index.html', '<!-- Phase 3 -->\n')
        self.write('src/query.graphql', '# TODO keep\n')
        self.write('src/helper.mjs', '// TODO investigate\n')
        self.write('src/client.dart', '// Phase 2\n')
        self.write('src/large.py', 'x' * 120)
        self.write('src/blob.bin', 'binary')
        data = self.scan('--max-file-bytes', 100)
        self.assertIn('build/src.java', data['content_scanned'])
        self.assertIn('build/new.java', data['content_scanned'])
        self.assertNotIn('ignored/sample.py', data['files'])
        for name in ('api.proto', 'index.html', 'query.graphql', 'helper.mjs', 'client.dart'):
            self.assertIn('src/' + name, data['content_scanned'])
        self.assertIn({'path': 'src/large.py', 'reason': 'too_large'}, data['skipped'])
        self.assertIn({'path': 'src/blob.bin', 'reason': 'unsupported_text_type'}, data['skipped'])
        self.assertEqual(data, self.scan('--max-file-bytes', 100))
        scoped = self.scan('--path', 'src')
        self.assertTrue(all(name.startswith('src/') for name in scoped['files']))
        excluded = self.scan('--skip', 'src')
        self.assertNotIn('src', excluded['top_level_modules'])

    def test_precise_limits_and_utf8_output(self):
        self.write('src/a.py', '# Task 1 ⟨text⟩\n' * 5000)
        env = {**os.environ, 'PYTHONIOENCODING': 'gbk'}
        exact = self.scan(env=env)
        self.assertEqual(len(exact['trace_candidates']), 5000)
        self.assertEqual(len(exact['task_candidates']), 5000)
        self.assertFalse(exact['trace_candidates_truncated'])
        self.assertFalse(exact['task_candidates_truncated'])
        self.assertIn('⟨text⟩', exact['trace_candidates'][0]['sample'])
        self.write('src/a.py', '# Task 1 TODO\n' * 5500)
        self.write('src/b.py', '# Task 2 TODO\n')
        result = self.scan()
        for key in ('task', 'trace'):
            self.assertEqual(len(result[key + '_candidates']), 5000)
            self.assertTrue(result[key + '_candidates_truncated'])
        self.assertIn('src/a.py', result['content_partially_scanned'])
        self.assertIn({'path': 'src/b.py', 'reason': 'candidate_limits_reached'}, result['skipped'])
        self.write('src/a.py', '# S3 bucket and Phase 9\n')
        self.assertIn('src/a.py', [item['path'] for item in self.scan()['trace_candidates']])

    def test_external_directory_link_is_excluded(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (outside / 'sample.py').write_text('# TODO outside', encoding='utf-8')
        link = self.repo / 'linked'
        if os.name == 'nt':
            try:
                subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(outside)],
                               capture_output=True, check=True)
            except subprocess.CalledProcessError as exc:
                self.skipTest(f'Junction unavailable: {exc}')
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(outside, target_is_directory=True)
        result = self.scan()
        self.assertEqual(result['task_candidates'], [])
        self.assertIn({'path': 'linked', 'reason': 'outside_root'}, result['skipped'])


@unittest.skipUnless(shutil.which('git'), 'Git required')
class PlanTests(RepoFixture):
    original = 'class Store {\n    int value = 1;\n    // Phase 2: Use the saved value for rollback.\n}\n'
    old = '    // Phase 2: Use the saved value for rollback.\n'
    new = '    // Use the saved value for rollback.\n'

    def setUp(self):
        super().setUp()
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', '--local', 'core.autocrlf', 'false')
        self.file = self.write('Store.java', self.original)
        self.write('rotation.md', 'Pending rotation. Resume in Store.\n')
        git(self.repo, 'add', '.')
        git(self.repo, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com', 'commit', '-qm', 'Initialize')
        self.filename = self.base / 'plan.json'
        self.source = self.original.replace('value = 1', 'value = 2')
        self.file.write_bytes(self.source.encode())
        git(self.repo, 'add', 'Store.java')
        self.source = self.source.replace('}\n', '    boolean userOption = true;\n}\n')
        self.file.write_bytes(self.source.encode())
        self.draft = self.write('draft.md', 'User notes.\n')

    def command(self, command, *args, **kwargs):
        return run_json('repomeld_guard.py', command, *args, **kwargs)

    def save(self, plan):
        self.filename.write_text(json.dumps(plan), encoding='utf-8')
        return self.filename

    def make_plan(self, authorization='l0_l2', actions=True):
        baseline = self.command('snapshot', self.repo)
        file = 'Store.java'
        paths = [file, 'rotation.md']
        audit = dict(worker_role='worker', mode='AUDIT', scope='store', status='complete', findings=[],
                     changed_paths=[], risks=[], validation=[], coverage=dict(audited_paths=paths.copy(),
                     skipped=[], files_audited=2, files_in_scope=2))
        plan = dict(repository_root=str(self.repo), baseline=baseline, authorization=authorization,
                    scope=dict(mode='paths', paths=paths.copy(), audit_paths=paths.copy(), user_confirmed=True),
                    expected_files={}, protected_paths=[], shards=[dict(id='store', owned_paths=[file])],
                    task_completion_basis='code_scan', incomplete_task_disposition='retain',
                    audit_results=[audit], escalations=[], actions=[], deferred_tasks=[])
        if actions:
            start = self.source.index(self.old)
            plan['actions'] = [dict(id='store-rollback', path=file, action='rewrite', target='unit',
                                    risk='L1', owner='store', category='stage_marker', reason='Drop process label',
                                    verification=['Compare exact outputs'], comment_kind='ordinary',
                                    template='Existing Java line comments', fact_evidence=['Rollback reads the saved value'],
                                    before_sha256=baseline['files'][file], start=start, end=start+len(self.old),
                                    original_text=self.old, proposed_change=self.new)]
        plan['expected_files'] = self.command('expected-files', self.save(plan))
        return plan

    def test_audit_apply_and_idempotence_preserve_dirty_workspace(self):
        original_index = git(self.repo, 'ls-files', '-z', '--stage')
        review = self.make_plan('audit_only')
        self.assertTrue(self.command('check-plan', self.save(review))['pass'])
        self.assertEqual(self.command('verify', self.filename)['changed_paths'], [])
        self.assertEqual(self.file.read_bytes(), self.source.encode())
        plan = self.make_plan()
        self.assertTrue(self.command('check-plan', self.save(plan))['pass'])
        cleaned = self.source.replace(self.old, self.new)
        self.file.write_bytes(cleaned.encode())
        verified = self.command('verify', self.filename)
        self.assertEqual(verified['changed_paths'], ['Store.java'])
        self.assertTrue(verified['index_unchanged'])
        self.assertEqual(git(self.repo, 'ls-files', '-z', '--stage'), original_index)
        self.assertEqual(self.draft.read_bytes(), b'User notes.\n')
        self.assertEqual(self.file.read_bytes(), cleaned.encode())
        self.assertNotIn('Phase 2', cleaned)
        repeat = self.make_plan(actions=False)
        self.assertEqual(self.scan()['trace_candidates'], [])
        self.assertTrue(self.command('check-plan', self.save(repeat))['pass'])
        self.assertEqual(self.command('verify', self.filename)['changed_paths'], [])

    def test_incomplete_duplicate_and_skipped_coverage(self):
        plan = self.make_plan()
        partial = copy.deepcopy(plan)
        cov = partial['audit_results'][0]['coverage']
        cov.update(audited_paths=['Store.java'], files_in_scope=1, files_audited=1)
        result = self.command('check-plan', self.save(partial), status=1)
        self.assertTrue(any('missing=' in error for error in result['errors']))
        duplicate = copy.deepcopy(plan)
        duplicate['audit_results'] *= 2
        self.assertTrue(any('Duplicate' in error for error in self.command('check-plan', self.save(duplicate), status=1)['errors']))
        cov.update(audited_paths=['rotation.md'], skipped=[dict(path='Store.java', reason='unreadable')], files_in_scope=2)
        self.assertTrue(any('Unauthorized path' in error for error in self.command('check-plan', self.save(partial), status=1)['errors']))

    def test_rejects_changed_evidence_user_text_and_deferred_carrier(self):
        plan = self.make_plan()
        action = plan['actions'][0]
        overlap = copy.deepcopy(plan)
        user_line = '    int value = 2;\n'
        start = self.source.index(user_line)
        overlap['actions'][0].update(start=start, end=start+len(user_line), original_text=user_line,
                                     proposed_change='    int value = 3;\n')
        result = self.command('check-plan', self.save(overlap), status=1)
        self.assertTrue(any('protected text' in error for error in result['errors']))
        protected = copy.deepcopy(plan)
        protected['deferred_tasks'] = [dict(id='rotation', path='rotation.md', task_status='unknown',
                                           completion_basis='undetermined', context_refs=['Store.java', 'rotation.md'],
                                           reason_not_processed='Still pending', frozen_paths=['rotation.md'],
                                           protected_units=[dict(path='Store.java', start=action['start'], end=action['end'])])]
        result = self.command('check-plan', self.save(protected), status=1)
        self.assertTrue(any('protected text' in error for error in result['errors']))
        self.draft.write_bytes(b'Changed reference evidence\n')
        result = self.command('check-plan', self.save(plan), status=1)
        self.assertTrue(any('changed since baseline' in error for error in result['errors']))
        self.assertIn('draft.md', self.command('verify', self.filename, status=1)['unexpected_paths'])

    def test_comment_markup_and_exact_output(self):
        plan = self.make_plan()
        with_html = copy.deepcopy(plan)
        with_html['actions'][0]['proposed_change'] = '    // <p>Use the saved value.<br>\n'
        result = self.command('check-plan', self.save(with_html), status=1)
        self.assertTrue(any('Decorative HTML' in error for error in result['errors']))
        javadoc = copy.deepcopy(plan)
        javadoc['actions'][0].update(comment_kind='javadoc', proposed_change='    /** Stores a {@link Store}. */\n')
        wrong_kind = self.command('check-plan', self.save(javadoc), status=1)
        self.assertTrue(any('comment kind' in error for error in wrong_kind['errors']))
        hint = '    /** Phase 2: Stores a {@link Store}. */\n'
        self.source = self.source.replace(self.old, hint)
        self.old = hint
        self.file.write_bytes(self.source.encode())
        git(self.repo, 'add', 'Store.java')
        git(self.repo, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com', 'commit', '-qm', 'Use Javadoc')
        javadoc = self.make_plan()
        javadoc['actions'][0].update(comment_kind='javadoc', proposed_change='    /** Stores a {@link Store}. */\n')
        javadoc['expected_files'] = self.command('expected-files', self.save(javadoc))
        self.assertTrue(self.command('check-plan', self.save(javadoc))['pass'])
        self.file.write_bytes(self.source.replace(self.old, self.new + '    // extra\n').encode())
        self.assertEqual(self.command('verify', self.save(javadoc), status=1)['mismatched_paths'], ['Store.java'])


    def test_resume_export_enforces_approved_ids(self):
        plan = self.make_plan()
        saved = self.base / 'saved-plan.json'
        saved.write_bytes(self.save(plan).read_bytes())
        options = ('--resume-from', saved, '--approve', 'store-rollback')
        self.assertTrue(self.command('check-plan', self.filename, *options)['pass'])
        plan['actions'][0]['id'] = 'unapproved'
        result = self.command('check-plan', self.save(plan), *options, status=1)
        self.assertTrue(any('approved IDs' in error for error in result['errors']))
        plan['actions'][0]['id'] = 'store-rollback'
        plan['actions'][0]['proposed_change'] = '    // New meaning.\n'
        plan['expected_files'] = self.command('expected-files', self.save(plan))
        result = self.command('check-plan', self.save(plan), *options, status=1)
        self.assertTrue(any('differs from the saved plan' in error for error in result['errors']))

    def test_relocation_verifies_copy_before_source_removal(self):
        git(self.repo, 'add', 'rotation.md')
        plan = self.make_plan(actions=False)
        source = 'rotation.md'
        destination = 'docs/rotation.md'
        plan['scope']['paths'].append(destination)
        plan['shards'][0]['owned_paths'] += [source, destination]
        plan['actions'] = [dict(id='move-rotation', path=source, action='relocate', target='file',
                               risk='L2', owner='store', reason='Archive the authorized task record',
                               category='temporary_artifact', destination=destination, verification=['Check new file'],
                               before_sha256=plan['baseline']['files'][source],
                               reference_evidence=['Checked build patterns, documentation index and references'])]
        plan['incomplete_task_disposition'] = 'process'
        plan['expected_files'] = self.command('expected-files', self.save(plan))
        self.assertTrue(self.command('check-plan', self.save(plan))['pass'])
        target = self.write(destination, (self.repo / source).read_text(encoding='utf-8'))
        self.assertEqual(self.command('verify', self.filename, status=1)['mismatched_paths'], [source])
        self.assertEqual(target.read_bytes(), (self.repo / source).read_bytes())
        (self.repo / source).unlink()
        self.assertTrue(self.command('verify', self.filename)['pass'])


    def test_python_metadata_and_js_suppression(self):
        python_path = 'module.py'
        python_before = 'def value():\n    return 1\n'
        python_after = 'def value():\n    """Return one."""\n    return 1\n'
        self.write(python_path, python_before)
        js_path = 'module.js'
        directive = '// eslint-disable-next-line no-console\n'
        js_before = directive + 'console.log("Ready");\n'
        self.write(js_path, js_before)
        git(self.repo, 'add', python_path, js_path)
        git(self.repo, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com', 'commit', '-qm', 'Add fixtures')
        previous, proposed = {}, {}
        exec(python_before, previous)
        exec(python_after, proposed)
        self.assertEqual(previous['value'](), proposed['value']())
        self.assertIsNone(previous['value'].__doc__)
        self.assertEqual(proposed['value'].__doc__, 'Return one.')
        plan = self.make_plan(actions=False)
        for path in (python_path, js_path):
            plan['scope']['paths'].append(path)
            plan['scope']['audit_paths'].append(path)
            plan['shards'][0]['owned_paths'].append(path)
        coverage = plan['audit_results'][0]['coverage']
        coverage['audited_paths'] += [python_path, js_path]
        coverage['files_audited'] += 2
        coverage['files_in_scope'] += 2

        def add(path, risk, start, replacement):
            return dict(id=path, path=path, action='add', target='unit', risk=risk,
                        owner='store', category='missing_documentation', reason='Document the constraint',
                        verification=['Review affected consumers'], template='Local comment convention',
                        fact_evidence=['Fixture source'], before_sha256=plan['baseline']['files'][path],
                        start=start, end=start, original_text='', proposed_change=replacement)

        plan['actions'] = [add(python_path, 'L5', len('def value():\n'), '    """Return one."""\n')]
        plan['expected_files'] = self.command('expected-files', self.save(plan))
        self.assertTrue(any('Unauthorized risk' in error for error in
                            self.command('check-plan', self.save(plan), status=1)['errors']))
        reason = '// Startup readiness is reported to the operator.\n'
        plan['actions'] = [add(js_path, 'L1', 0, reason)]
        plan['actions'][0]['comment_kind'] = 'ordinary'
        plan['expected_files'] = self.command('expected-files', self.save(plan))
        self.assertTrue(self.command('check-plan', self.save(plan))['pass'])
        self.write(js_path, reason + js_before)
        self.assertTrue(self.command('verify', self.filename)['pass'])
        self.assertEqual((self.repo / js_path).read_bytes().splitlines()[1:], js_before.encode().splitlines())


class BundleTests(unittest.TestCase):
    @unittest.skipUnless(find_spec('jsonschema'), 'Full contract tests require jsonschema')
    def test_invalid_schema_and_invalid_worked_example(self):
        with tempfile.TemporaryDirectory() as temp:
            bundle = Path(temp) / 'bundle'
            shutil.copytree(BUNDLE, bundle, ignore=shutil.ignore_patterns('.git', '__pycache__', '.venv'))
            script = bundle / 'scripts/validate_skill.py'
            schema = bundle / 'schemas/finding.schema.json'
            original = schema.read_text(encoding='utf-8')
            invalid = json.loads(original)
            invalid['type'] = 'invalid-type'
            schema.write_text(json.dumps(invalid), encoding='utf-8')
            result = subprocess.run([sys.executable, str(script), '--full'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('finding.schema.json', result.stdout)
            schema.write_text(original, encoding='utf-8')
            example = bundle / 'references/worked-example.md'
            data = example.read_text(encoding='utf-8').replace('"changed_paths": []', '"changed_paths": ["unapproved.java"]', 1)
            example.write_text(data, encoding='utf-8')
            result = subprocess.run([sys.executable, str(script), '--full'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Example worker-result.schema.json at $.changed_paths', result.stdout)

    def test_missing_files_and_broken_local_link(self):
        with tempfile.TemporaryDirectory() as temp:
            bundle = Path(temp) / 'bundle'
            shutil.copytree(BUNDLE, bundle, ignore=shutil.ignore_patterns('.git', '__pycache__', '.venv'))
            script = bundle / 'scripts/validate_skill.py'
            (bundle / 'scripts/repomeld_scan.py').unlink()
            with (bundle / 'references/cleanup-policy.md').open('a', encoding='utf-8') as file:
                file.write('\n[Broken](gone.md)\n')
            result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('missing required file: scripts/repomeld_scan.py', result.stdout)
            self.assertIn('broken local link gone.md', result.stdout)
            (bundle / 'SKILL.md').unlink()
            result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
