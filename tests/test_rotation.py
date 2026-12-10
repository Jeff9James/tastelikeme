import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

from tastelikeme import rotation


class Rotation(unittest.TestCase):
    """A gap that survives two passes on one medium forces a switch to a medium not yet tried."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / 'store'
        self.call('init')

    def call(self, *args, ok=True):
        p = subprocess.run([sys.executable, '-m', 'tastelikeme.cli', '--home', str(self.home), '--json', '--non-interactive', *args],
                           text=True, capture_output=True, env=dict(os.environ, TASTELIKEME_EMBED='hash'))
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertNotIn('Traceback', p.stderr)
        return p

    def text(self, *args):
        p = subprocess.run([sys.executable, '-m', 'tastelikeme.cli', '--home', str(self.home), '--non-interactive', *args],
                           text=True, capture_output=True, env=dict(os.environ, TASTELIKEME_EMBED='hash'))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn('Traceback', p.stderr)
        return p.stdout

    def test_gap_list_text_mode_shows_stalled_regions(self):
        for pid in 'ab':
            self.piece(pid)
        self.call('gap', 'add', '--piece', 'a', '--region', 'the words', '--medium', 'code', '--text', 'no tilt')
        self.call('gap', 'add', '--piece', 'b', '--region', 'the words', '--medium', 'code', '--text', 'no tilt')
        o = self.text('gap', 'list')
        self.assertIn('STALLED', o)
        self.assertIn('untried', o)

    def piece(self, pid):
        return self.call('log', '--id', pid, '--request', 'poster remake', '--text', f'piece {pid}')['piece']

    def test_third_pass_on_the_same_medium_is_refused(self):
        for pid in 'abc':
            self.piece(pid)
        self.call('gap', 'add', '--piece', 'a', '--region', 'headline words', '--medium', 'code', '--text', 'words are not tilted')
        # a second gap in the same region of the same piece is the same pass, not a new one
        self.call('gap', 'add', '--piece', 'a', '--region', 'Headline  Words', '--medium', 'code', '--text', 'words sit flat')
        self.call('gap', 'add', '--piece', 'b', '--region', 'headline words', '--medium', 'code', '--text', 'words still not tilted')
        p = self.call('gap', 'add', '--piece', 'c', '--region', 'headline words', '--medium', 'code', '--text', 'tilt again', ok=False)
        self.assertIn('not working', p.stderr)
        self.assertIn('photocraft', p.stderr)

    def test_switch_is_allowed_and_logged_as_a_step(self):
        for pid in 'abc':
            self.piece(pid)
        self.call('gap', 'add', '--piece', 'a', '--region', 'the words', '--medium', 'code', '--text', 'no tilt')
        self.call('gap', 'add', '--piece', 'b', '--region', 'the words', '--medium', 'code', '--text', 'still no tilt')
        r = self.call('gap', 'add', '--piece', 'c', '--region', 'the words', '--medium', 'photocraft', '--text', 'no tilt')
        self.assertEqual(r['rotation']['switched_from'], 'code')
        self.assertEqual(r['rotation']['medium'], 'photocraft')
        steps = self.call('step', 'list', '--piece', 'c')['steps']
        self.assertEqual(len(steps), 1)
        self.assertIn('medium switch', steps[0]['text'])
        self.assertIn('photocraft', steps[0]['text'])
        # the switch clears the stall, so a further pass on the new medium is allowed
        self.piece('d')
        self.call('gap', 'add', '--piece', 'd', '--region', 'the words', '--medium', 'photocraft', '--text', 'still flat')

    def test_already_tried_medium_is_refused_after_a_stall(self):
        for pid in 'abcd':
            self.piece(pid)
        self.call('gap', 'add', '--piece', 'a', '--region', 'the hands', '--medium', 'code', '--text', 'blocky')
        self.call('gap', 'add', '--piece', 'b', '--region', 'the hands', '--medium', 'photocraft', '--text', 'waxy')
        self.call('gap', 'add', '--piece', 'c', '--region', 'the hands', '--medium', 'photocraft', '--text', 'still waxy')
        p = self.call('gap', 'add', '--piece', 'd', '--region', 'the hands', '--medium', 'code', '--text', 'blocky again', ok=False)
        self.assertIn('already tried', p.stderr)
        self.assertIn('ai-image', p.stderr)

    def test_deliver_refuses_while_a_medium_is_untried(self):
        for pid in 'abc':
            self.piece(pid)
        self.call('gap', 'add', '--piece', 'a', '--region', 'the words', '--medium', 'code', '--text', 'no tilt')
        self.call('gap', 'add', '--piece', 'b', '--region', 'the words', '--medium', 'code', '--text', 'no tilt')
        p = self.call('deliver', '--piece', 'b', '--with-open-gaps', '--reason', 'cannot fix', ok=False)
        self.assertIn('switch', p.stdout)
        self.assertIn('photocraft', p.stdout)
        # a different medium on a new piece clears the block
        self.call('gap', 'add', '--piece', 'c', '--region', 'the words', '--medium', 'ai-image', '--text', 'no tilt')
        self.assertTrue(self.call('deliver', '--piece', 'c', '--with-open-gaps', '--reason', 'tried every medium')['deliverable'])

    def test_region_needs_a_medium(self):
        self.piece('a')
        p = self.call('gap', 'add', '--piece', 'a', '--region', 'the words', '--text', 'no tilt', ok=False)
        self.assertIn('--medium', p.stderr)

    def test_medium_aliases(self):
        self.assertEqual(rotation.medium('Pillow'), 'code')
        self.assertEqual(rotation.medium('code-to-image'), 'code')
        self.assertEqual(rotation.medium('AI image gen'), 'ai-image')
        self.assertEqual(rotation.medium('PhotoCraft'), 'photocraft')
        self.assertEqual(rotation.medium('blender'), 'blender')
        st = rotation.state([('a', 'code'), ('b', 'code')])
        self.assertTrue(st['stalled'])
        self.assertEqual(st['untried'], ['photocraft', 'ai-image'])
        self.assertEqual(st['counts'], {'code': 2})
        self.assertEqual(rotation.state([('a', 'code'), ('b', 'code'), ('c', 'photocraft')])['counts'],
                         {'code': 2, 'photocraft': 1})
        self.assertFalse(rotation.state([('a', 'code'), ('b', 'photocraft')])['stalled'])
