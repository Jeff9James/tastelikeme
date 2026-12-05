import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

class TasteLabs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.home = self.root / 's'; self.call('init')
    def call(self, *args, ok=True):
        p = subprocess.run([sys.executable, '-m', 'tastelikeme.cli', '--home', str(self.home), '--json', '--non-interactive', *args], text=True, capture_output=True, env=dict(os.environ, TASTELIKEME_EMBED='hash'))
        if ok: self.assertEqual(p.returncode, 0, p.stderr); return json.loads(p.stdout)
        self.assertNotEqual(p.returncode, 0); return p
    def piece(self, i): return self.call('log', '--request', 'r', '--text', 'x', '--id', i)
    def test_strength_date_and_steps(self):
        self.piece('a'); self.call('step', 'add', '--piece', 'a', '--text', 'brief then mockup')
        r = self.call('verdict', '--piece', 'a', '--up', '--strength', '5', '--quote', 'Huge like')
        self.assertEqual(r['strength'], 5)
        v = [json.loads(l) for l in (self.home / 'verdicts.jsonl').read_text().splitlines()][0]
        self.assertTrue(v['ts']); self.assertEqual(v['quote'], 'Huge like')
        self.assertEqual(self.call('step', 'list', '--piece', 'a')['steps'][0]['text'], 'brief then mockup')
    def test_calibrate(self):
        sc = json.dumps({"composition": 3, "palette_material": 3, "type": 2, "object": 1, "story": 1})
        lo = json.dumps({"composition": 1, "palette_material": 1, "type": 1, "object": 0, "story": 0})
        for i in 'abc': self.piece(i)
        self.call('verdict', '--piece', 'a', '--up'); self.call('verdict', '--piece', 'b', '--down', '--feedback', 'x'); self.call('verdict', '--piece', 'c', '--up')
        self.call('critic', 'calibrate', ok=False)  # no scores yet
        self.call('critic', 'record', '--piece', 'a', '--scores', sc); self.call('critic', 'record', '--piece', 'b', '--scores', lo, '--gap', 'g'); self.call('critic', 'record', '--piece', 'c', '--scores', lo, '--gap', 'g2')
        self.call('critic', 'calibrate', ok=False)  # c liked but failed
        self.call('critic', 'record', '--piece', 'c', '--scores', sc)
        self.assertEqual(self.call('critic', 'calibrate')['status'], 'calibrated')
    def test_slop(self):
        f = self.root / 'p.html'; f.write_text('<div>' + '<div class="card"><svg href="#i"></svg>hi</div>' * 8 + '</div>')
        r = self.call('slop', '--file', str(f)); self.assertTrue(r['flags']); self.assertEqual(r['max_depth'], 3)
