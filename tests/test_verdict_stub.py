import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path


class VerdictStub(unittest.TestCase):
    """A verdict is the one record that cannot be rebuilt later, so bookkeeping order must never
    refuse it: a verdict on a piece that was never logged writes the generation it attaches to,
    says so on stderr, and `log --id` fills the stub in afterwards."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = self.root / 'store'
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ('TASTELIKEME_HOME', 'TASTELIKEME_CANON')}
        self.env['HOME'] = str(self.root / 'home')
        Path(self.env['HOME']).mkdir()
        self.env['TASTELIKEME_EMBED'] = 'hash'
        self.run_cli('init', '--cadence', 'off')

    def run_cli(self, *args, ok=True):
        cmd = [sys.executable, '-m', 'tastelikeme.cli', '--home', str(self.store),
               '--json', '--non-interactive', *args]
        p = subprocess.run(cmd, text=True, capture_output=True, env=self.env)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertNotIn('Traceback', p.stderr)
            return json.loads(p.stdout) if p.stdout.strip().startswith(('{', '[')) else p.stdout, p.stderr
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertNotIn('Traceback', p.stderr)
        return p

    def records(self, name):
        path = self.store / name
        if not path.exists():
            return []
        return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

    def generations(self):
        return {r['id']: r for r in self.records('generations.jsonl') if r.get('op') == 'generation'}

    def test_verdict_on_an_unlogged_piece_is_recorded_with_a_stub(self):
        res, err = self.run_cli('verdict', '--piece', 'ghost-1', '--up', '--strength', '3')
        self.assertEqual(res['piece'], 'ghost-1')
        self.assertEqual(res['verdict'], 'up')
        self.assertTrue(res.get('generation_stub'))
        self.assertIn('stub generation', err)

        gen = self.generations()['ghost-1']
        self.assertTrue(gen.get('stub'))
        self.assertIsInstance(gen.get('request'), str)  # never None: prompts and listings slice it
        verdicts = [r for r in self.records('verdicts.jsonl') if r.get('op') == 'verdict']
        self.assertEqual([(v['piece'], v['verdict'], v['strength']) for v in verdicts],
                         [('ghost-1', 'up', 3)])

    def test_log_fills_the_stub_in(self):
        self.run_cli('verdict', '--piece', 'ghost-2', '--down', '--feedback', 'too busy')
        image = self.root / 'piece.png'
        image.write_bytes(b'\x89PNG\r\n\x1a\n')
        res, _ = self.run_cli('log', '--id', 'ghost-2', '--request', 'neo-brutalist grid label',
                              '--purpose', 'label', '--file', str(image))
        self.assertEqual(res['piece'], 'ghost-2')
        gen = self.generations()['ghost-2']
        self.assertEqual(gen['request'], 'neo-brutalist grid label')
        self.assertFalse(gen.get('stub'))
        self.assertEqual(gen['file'], str(image))
        # the verdict still points at the same piece, and is still there
        self.assertEqual([v['piece'] for v in self.records('verdicts.jsonl') if v.get('op') == 'verdict'],
                         ['ghost-2'])

    def test_feedback_alone_on_an_unlogged_piece_still_fails_and_writes_no_stub(self):
        p = self.run_cli('verdict', '--piece', 'ghost-3', '--feedback', 'warmer palette', ok=False)
        self.assertNotIn('ghost-3', self.generations())
        self.assertEqual([r for r in self.records('verdicts.jsonl') if r.get('op') == 'verdict'], [])
        self.assertIn('error:', p.stderr)

    def test_log_still_refuses_an_id_that_is_already_a_real_piece(self):
        self.run_cli('log', '--id', 'real-1', '--request', 'a poster', '--text', 'body')
        p = self.run_cli('log', '--id', 'real-1', '--request', 'a different poster', '--text', 'body', ok=False)
        self.assertIn('already exists', p.stderr)

    def test_a_logged_piece_gets_no_stub_and_no_warning(self):
        self.run_cli('log', '--id', 'real-2', '--request', 'a poster', '--text', 'body')
        res, err = self.run_cli('verdict', '--piece', 'real-2', '--up', '--strength', '2')
        self.assertNotIn('generation_stub', res)
        self.assertNotIn('stub', err)
        self.assertEqual(self.generations()['real-2']['request'], 'a poster')

    def test_a_stub_does_not_break_status(self):
        self.run_cli('verdict', '--piece', 'ghost-4', '--up')
        res, _ = self.run_cli('status')
        self.assertEqual(res['generations'], 1)
        self.assertEqual(res['verdicts'], 1)


if __name__ == '__main__':
    unittest.main()
