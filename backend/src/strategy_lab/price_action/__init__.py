"""Pure, versioned price-action research over the canonical candle sequence."""

from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.models import DETECTOR_VERSION, DetectionResult, DetectorConfig

__all__ = ["DETECTOR_VERSION", "DetectionResult", "DetectorConfig", "detect_trendline_breakouts"]
