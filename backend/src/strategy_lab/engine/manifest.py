"""The run manifest: everything a result depends on, in one hashed object.

A result without its inputs is a screenshot. This module records the engine
version, the strategy document, the risk config, the cost model, the exact
candle bytes hashed per pool, the window, and the code commit, so `reproduce`
can re-create the run from the cache and prove the numbers rather than assert
them.

The manifest hash deliberately excludes the wall-clock timestamps and the API
call count. Those are facts about the execution, not inputs to it, and two runs
over the same data must hash the same even when one of them took a retry.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.config import find_repo_root
from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.risk.config import AmbiguousBarPolicy, DrawdownBand, MarketMode, RiskConfig

EXECUTION_MODEL: Final[Literal["prior-bar/v1"]] = "prior-bar/v1"
TERMINAL_POLICY: Final[Literal["mark-last-close/v1"]] = "mark-last-close/v1"


class ManifestError(RuntimeError):
    """A manifest that cannot be built or read back faithfully."""


class Manifest(BaseModel):
    """One run's provenance. Frozen and strict: an unknown field is a bug."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    engine_version: str
    code_commit: str | None
    code_dirty: bool
    strategy_hash: str
    strategy: str = Field(description="Canonical strategy document, exactly as run")
    risk_hash: str
    risk_config: dict[str, Any]
    allocation_hash: str
    allocation: dict[str, Any]
    universe_hash: str
    candle_hashes: dict[str, str] = Field(description="pool_id:tf -> sha256 of the bars used")
    base_timeframe: str
    window_start: int | None
    window_end: int | None
    initial_equity_usd: float
    cost_model: dict[str, Any]
    validation: dict[str, Any]
    bootstrap_seed: int | None = None
    api_calls: int
    result_hash: str
    started_at: int
    finished_at: int

    def identity(self) -> dict[str, Any]:
        """The fields that decide the result. Timings and call counts excluded."""
        payload = self.model_dump()
        for volatile in ("started_at", "finished_at", "api_calls"):
            payload.pop(volatile)
        return payload

    def manifest_hash(self) -> str:
        return _hash(payload=self.identity())

    def stored_json(self) -> str:
        return json.dumps(
            self.model_dump(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )

    @classmethod
    def from_json(cls, text: str) -> Manifest:
        try:
            return cls.model_validate_json(text)
        except ValueError as exc:
            raise ManifestError(f"stored manifest is unreadable: {exc}") from exc


def _hash(*, payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_document(document: dict[str, Any]) -> str:
    """Stable hash of any small JSON document (allocation policy, validation)."""
    return _hash(payload=document)


def cost_model_document(costs: CostModel) -> dict[str, Any]:
    document = asdict(costs)
    # Preserve ordinary cost documents, their hashes and the API's allowed input keys.
    if costs.cpmm_impact_multiplier == 1.0:
        del document["cpmm_impact_multiplier"]
    document["slippage_model"] = costs.slippage_model.value
    return document


def cost_model_from_document(document: dict[str, Any]) -> CostModel:
    data = dict(document)
    raw_model = data.get("slippage_model")
    if not isinstance(raw_model, str):
        raise ManifestError(f"stored cost model is invalid: no slippage model in {raw_model!r}")
    try:
        data["slippage_model"] = SlippageModel(raw_model)
        return CostModel(**data)
    except (TypeError, ValueError) as exc:
        raise ManifestError(f"stored cost model is invalid: {exc}") from exc


def risk_config_document(config: RiskConfig) -> dict[str, Any]:
    document = asdict(config)
    document["ambiguous_bar_policy"] = config.ambiguous_bar_policy.value
    document["market_mode"] = config.market_mode.value
    document["drawdown_ladder"] = [asdict(band) for band in config.drawdown_ladder]
    return document


def risk_config_from_document(document: dict[str, Any]) -> RiskConfig:
    data = dict(document)
    try:
        data["ambiguous_bar_policy"] = AmbiguousBarPolicy(data["ambiguous_bar_policy"])
        data["market_mode"] = MarketMode(data.get("market_mode", MarketMode.SPOT.value))
        data["drawdown_ladder"] = tuple(DrawdownBand(**band) for band in data["drawdown_ladder"])
        return RiskConfig(**data)
    except (KeyError, TypeError, ValueError) as exc:
        raise ManifestError(f"stored risk config is invalid: {exc}") from exc


def git_state(root: Path | None = None) -> tuple[str | None, bool]:
    """The commit a run was made from, or None when the tree is dirty.

    A dirty tree is recorded as dirty rather than hidden behind a commit that
    does not contain the code that ran. No git at all counts as dirty for the
    same reason.
    """
    directory = root or find_repo_root()
    head = _git_output(directory, "rev-parse", "HEAD")
    status = _git_output(directory, "status", "--porcelain")
    if head is None or status is None:
        return None, True
    if status:
        return None, True
    return head, False


def _git_output(directory: Path, *args: str) -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    try:
        # Fixed argv, resolved binary, no shell: the only variable is the
        # directory the run was made from.
        completed = subprocess.run(  # noqa: S603
            [git, *args],
            cwd=directory,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def build_manifest(
    *,
    engine_version: str,
    strategy_hash: str,
    strategy_document: str,
    risk: RiskConfig,
    allocation: dict[str, Any],
    universe_hash: str,
    candle_hashes: dict[str, str],
    base_timeframe: str,
    window_start: int | None,
    window_end: int | None,
    initial_equity_usd: float,
    costs: CostModel,
    validation: dict[str, Any],
    api_calls: int,
    result_hash: str,
    bootstrap_seed: int | None = None,
    started_at: int,
    finished_at: int,
    code_state: tuple[str | None, bool] | None = None,
) -> Manifest:
    """Assemble a manifest from explicit inputs, never from ambient state."""
    commit, dirty = code_state if code_state is not None else git_state()
    risk_hash = _hash(payload=risk_config_document(risk))
    return Manifest(
        engine_version=engine_version,
        code_commit=commit,
        code_dirty=dirty,
        strategy_hash=strategy_hash,
        strategy=strategy_document,
        risk_hash=risk_hash,
        risk_config=risk_config_document(risk),
        allocation_hash=hash_document(allocation),
        allocation=allocation,
        universe_hash=universe_hash,
        candle_hashes=dict(candle_hashes),
        base_timeframe=base_timeframe,
        window_start=window_start,
        window_end=window_end,
        initial_equity_usd=initial_equity_usd,
        cost_model=cost_model_document(costs),
        validation=validation,
        bootstrap_seed=bootstrap_seed,
        api_calls=api_calls,
        result_hash=result_hash,
        started_at=started_at,
        finished_at=finished_at,
    )
