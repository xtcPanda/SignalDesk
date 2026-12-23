from contextlib import closing
import unittest
from loop import decide, run, sqlite3, subprocess

class Checks(unittest.TestCase):
    ticket=dict(message='Hi\nInvalid key',status=401)
    def test_evidence_from_input(self):
        r=decide(self.ticket,lambda lines:dict(route='access',line=2,evidence='invented'))
        self.assertEqual(r['evidence'],'Invalid key')
    def test_invalid_outputs(self):
        for output in [None,[],{},dict(route='unknown'),
                       dict(route='billing',line=2)]:
            self.assertEqual(decide(self.ticket,lambda _:output)['route'],'review')
    def test_timeout(self):
        def timeout(_):
            raise subprocess.TimeoutExpired('classify',25)
        self.assertEqual(decide(self.ticket,timeout)['route'],'review')
    def test_replay(self):
        with closing(sqlite3.connect(':memory:')) as db:
            rows=list(run(['bad','{"id":"a"}','{"id":"a"}','{"id":"a","status":400}'],db))
            self.assertEqual([r['route'] for r in rows],['review','review','duplicate','review'])
