import unittest

from scripts.validation_metrics import classification_metrics


class ValidationMetricsTests(unittest.TestCase):
    def test_confusion_counts_and_rates(self):
        result = classification_metrics([(0, 0.2), (0, -0.1), (1, -0.3), (1, 0.1)])
        self.assertEqual(result['counts'], {'tp': 1, 'fp': 1, 'tn': 1, 'fn': 1})
        self.assertEqual(result['precision'], 0.5)
        self.assertEqual(result['recall'], 0.5)
        self.assertEqual(result['false_positive_rate'], 0.5)

    def test_undefined_rates_are_null(self):
        result = classification_metrics([(0, 0.2)])
        self.assertIsNone(result['precision'])
        self.assertIsNone(result['recall'])
        self.assertEqual(result['false_positive_rate'], 0)

    def test_rejects_invalid_scores_and_labels(self):
        for row in [(2, 0.1), (1, float('nan')), (0, float('inf'))]:
            with self.assertRaises(ValueError):
                classification_metrics([row])

    def test_zero_score_is_not_flagged(self):
        self.assertEqual(classification_metrics([(1, 0.0)])['counts']['fn'], 1)
