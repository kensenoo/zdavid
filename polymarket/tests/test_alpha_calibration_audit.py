from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.alpha import AlphaCandidate, ProbabilityEstimate
from polymarket_explorer.audit import AuditLog
from polymarket_explorer.calibration import CalibrationSample, assess


class AlphaCalibrationAuditTests(unittest.TestCase):
    def test_calibrated_estimate_becomes_research_eligible(self) -> None:
        estimate = ProbabilityEstimate("m1", "Yes", 0.6, "documented model v1", 0.8, calibrated=True)
        candidate = AlphaCandidate.from_estimate(estimate, 0.5)
        self.assertAlmostEqual(candidate.edge, 0.1)
        self.assertTrue(candidate.is_research_eligible)

    def test_calibration_reports_metrics_and_sample_gate(self) -> None:
        report = assess([CalibrationSample(0.8, True), CalibrationSample(0.2, False)], minimum_samples=3)
        self.assertAlmostEqual(report.brier_score, 0.04)
        self.assertFalse(report.meets_minimum_sample)

    def test_audit_log_is_append_only_in_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = AuditLog(Path(directory) / "audit.sqlite")
            log.record("research.started", {"strategy": "reference-a"})
            log.record("research.completed", {"candidates": 2})
            self.assertEqual([event.event_type for event in log.events()], ["research.started", "research.completed"])
