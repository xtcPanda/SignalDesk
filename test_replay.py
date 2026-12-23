from contextlib import closing
import json
import sqlite3
import unittest
from pathlib import Path
from evaluate import fixture, grade
from loop import decide, run

class ReplayTests(unittest.TestCase):
    def test_same_capture_required(self):
        for name in ['same', 'different', 'empty', 'intact']:
            result = decide(dict(message='Missing links',status=200,replay=fixture(name)),
                            lambda _: self.fail('Replay should bypass the model'))
            self.assertEqual(result['route'], 'parser_review' if name=='same' else 'review')

    def test_missing_data(self):
        for broken in [None, {}, 'oops', [None]]:
            replay=fixture('same')
            replay['after']['organic_results']=broken
            self.assertEqual(decide(dict(message='Missing',status=200,replay=replay))['route'],'review')

    def test_changed_capture_is_not_a_duplicate(self):
        events=[json.dumps(dict(id='one',message='Missing',status=200,replay=fixture(n)))
                for n in ['same','same','different']]
        with closing(sqlite3.connect(':memory:')) as db:
            self.assertEqual([r['route'] for r in run(events,db)],['parser_review','duplicate','review'])

    def test_recorded_examples(self):
        predictions=json.loads(Path('predictions.json').read_text())
        self.assertEqual(grade(lambda key,_:predictions[key])['scores']['matched'],18)

    def test_independent_scores(self):
        saved=json.loads(Path('check-results.json').read_text())
        current=json.loads(Path('regression.json').read_text())
        self.assertEqual(current['scores']['wrong_suggestions'],0)
        self.assertEqual(grade(lambda key,_:saved['predictions'][key],source='check.jsonl')['scores'],current['scores'])
        self.assertEqual(grade(None,True,'check.jsonl')['scores'],current['rules_only'])
