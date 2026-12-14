"""Deterministic synthetic market generation, independent of any detector."""

from strategy_lab.synthetic.generator import (
    GENERATOR_VERSION,
    MAX_BARS,
    TRUTH_DEFINITION_VERSION,
    generate_dataset,
)
from strategy_lab.synthetic.models import Dataset, GenerationConfig, TruthCase

__all__ = [
    "GENERATOR_VERSION",
    "MAX_BARS",
    "TRUTH_DEFINITION_VERSION",
    "Dataset",
    "GenerationConfig",
    "TruthCase",
    "generate_dataset",
]
