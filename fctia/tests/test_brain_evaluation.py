import unittest
from fctia.brain.evaluation import evaluate,aggregate

class EvaluationTest(unittest.TestCase):
    def test_ranked(self):
        r=evaluate(["x","a","b"],{"a":3,"b":1,"x":0},3)
        self.assertAlmostEqual(r["precision"],2/3)
        self.assertEqual(r["recall"],1)
        self.assertEqual(r["mrr"],.5)
        self.assertLess(r["ndcg"],1)
    def test_perfect(self):
        r=aggregate([{"ranked":["a","b"],"relevance":{"a":3,"b":1}}],2)
        for key in ("precision","recall","mrr","ndcg"):
            self.assertEqual(r[key],1)
    def test_empty_retrieval(self):
        self.assertEqual(evaluate([],{"a":1},5)["ndcg"],0)
    def test_invalid(self):
        for ranked,judgments in [(["a","a"],{"a":1}),([],{"a":0}),([],{"a":4})]:
            with self.assertRaises(ValueError):
                evaluate(ranked,judgments)
