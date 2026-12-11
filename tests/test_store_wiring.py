import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path


class StoreWiring(unittest.TestCase):
    """The store is the canon. A second, task-local store must never be started by accident."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ('TASTELIKEME_HOME', 'TASTELIKEME_CANON')}
        self.env['HOME'] = str(self.home)
        self.env['TASTELIKEME_EMBED'] = 'hash'

    def canon(self):
        store = self.home / 'tastelikeme-canon' / 'store'
        store.mkdir(parents=True)
        (store / 'canon.jsonl').write_text(json.dumps({"op": "add", "id": "abc", "kind": "image", "ref": "x.jpg"}) + "\n")
        return store

    def run_cli(self, *args, ok=True, home=None):
        cmd = [sys.executable, '-m', 'tastelikeme.cli']
        if home is not None:
            cmd += ['--home', str(home)]
        cmd += ['--json', '--non-interactive', *args]
        p = subprocess.run(cmd, text=True, capture_output=True, env=self.env)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertNotIn('Traceback', p.stderr)
            return json.loads(p.stdout) if p.stdout.strip().startswith(('{', '[')) else p.stdout
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertNotIn('Traceback', p.stderr)
        return p

    # ---- init is refused when the canon is on this machine ----
    def test_init_refuses_a_second_store_when_canon_exists(self):
        canon = self.canon()
        local = self.root / 'scratch'
        p = self.run_cli('init', home=local, ok=False)
        self.assertIn('canon store already exists', p.stderr)
        self.assertIn(str(canon), p.stderr)
        self.assertFalse((local / 'config.json').exists())

    def test_init_allow_new_store_is_the_explicit_way_out(self):
        self.canon()
        local = self.root / 'scratch'
        out = self.run_cli('init', '--allow-new-store', home=local)
        self.assertTrue(out['ok'])
        self.assertTrue((local / 'config.json').exists())

    def test_init_without_a_canon_still_works(self):
        out = self.run_cli('init', home=self.root / 'fresh')
        self.assertTrue(out['ok'])

    # ---- resolution ----
    def test_status_resolves_to_the_canon_without_flags(self):
        canon = self.canon()
        out = self.run_cli('status')
        self.assertEqual(Path(out['root']), canon)
        self.assertEqual(out['store_source'], 'canon')
        self.assertTrue(out['is_canon'])
        self.assertNotIn('warning', out)

    def test_explicit_home_beats_the_canon(self):
        self.canon()
        local = self.root / 'other'
        self.run_cli('init', '--allow-new-store', home=local)
        out = self.run_cli('status', home=local)
        self.assertEqual(out['store_source'], '--home')
        self.assertFalse(out['is_canon'])
        self.assertIn('will not reach it', out['warning'])

    def test_env_home_beats_the_canon(self):
        self.canon()
        local = self.root / 'envstore'
        self.run_cli('init', '--allow-new-store', home=local)
        self.env['TASTELIKEME_HOME'] = str(local)
        out = self.run_cli('status')
        self.assertEqual(Path(out['root']), local)
        self.assertEqual(out['store_source'], '$TASTELIKEME_HOME')

    def test_canon_env_override(self):
        other = self.root / 'elsewhere' / 'store'
        other.mkdir(parents=True)
        (other / 'canon.jsonl').write_text('')
        self.env['TASTELIKEME_CANON'] = str(self.root / 'elsewhere')
        out = self.run_cli('status')
        self.assertEqual(Path(out['root']), other)

    # ---- a missing store points at the canon instead of inviting a new one ----
    def test_missing_store_error_names_the_canon(self):
        canon = self.canon()
        p = self.run_cli('status', home=self.root / 'nope', ok=False)
        self.assertIn(str(canon), p.stderr)
        self.assertNotIn('Run: tastelikeme init', p.stderr)

    # ---- verdicts written through the resolved store land in the canon ----
    def test_verdict_lands_in_the_canon(self):
        canon = self.canon()
        self.run_cli('log', '--request', 'remake this theo', '--text', 'a poster', '--id', 'piece-1')
        self.run_cli('verdict', '--piece', 'piece-1', '--up', '--strength', '3')
        rows = [json.loads(l) for l in (canon / 'verdicts.jsonl').read_text().splitlines() if l.strip()]
        self.assertEqual([r['piece'] for r in rows], ['piece-1'])
        self.assertEqual(rows[0]['verdict'], 'up')
        self.assertEqual(rows[0]['strength'], 3)


if __name__ == '__main__':
    unittest.main()
