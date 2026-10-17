import pytest

from src.services.confidence_service import ConfidenceLevel, ConfidenceService


class TestClassify:
    @pytest.mark.parametrize(
        "confidence, expected",
        [
            (0.0, ConfidenceLevel.LOW),
            (0.59, ConfidenceLevel.LOW),
            (0.6, ConfidenceLevel.MEDIUM),
            (0.7, ConfidenceLevel.MEDIUM),
            (0.79, ConfidenceLevel.MEDIUM),
            (0.8, ConfidenceLevel.HIGH),
            (1.0, ConfidenceLevel.HIGH),
        ],
    )
    def test_levels(self, confidence_service, confidence, expected):
        assert confidence_service.classify(confidence) == expected

    @pytest.mark.parametrize("low, high", [(0.8, 0.6), (-0.1, 0.5), (0.5, 1.1)])
    def test_invalid_thresholds(self, low, high):
        with pytest.raises(ValueError):
            ConfidenceService(low_threshold=low, high_threshold=high)


class TestResolve:
    def test_returns_real_value(self, confidence_service):
        assert confidence_service.resolve(0.42) == 0.42
        assert confidence_service.resolve(None) is None

    def test_forced_value_wins(self):
        service = ConfidenceService(low_threshold=0.6, high_threshold=0.8, forced_confidence=0.35)
        assert service.resolve(0.99) == 0.35
        assert service.resolve(None) == 0.35


class TestBuildNote:
    def test_contains_score_and_level(self):
        note = ConfidenceService.build_note(0.4213, ConfidenceLevel.LOW)
        assert "0.42 (low)" in note
        assert "repeat" in note
