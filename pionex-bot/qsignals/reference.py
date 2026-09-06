"""Reference scoring for Q-Signals snapshot data.

This module intentionally does not place orders and does not replace the local
flip-only signal state machine.  It reads bundled Q-Signals strategy snapshots
and returns a small decision object that signal_manager can use as a guardrail.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"

BOT_TICKER_ALIASES = {
    "btc": ["BTC"],
    "eth": ["ETH"],
    "sol": ["SOL"],
    "doge": ["DOGE"],
    "xaut": ["XAU", "XAUT", "PAXG"],
    "paxg": ["PAXG", "XAU", "XAUT"],
    "slvx": ["SLV", "SILVER"],
    "usox": ["CL", "USO", "OIL"],
    "qqqx": ["NQ", "NAS", "QQQ"],
}

LOCAL_DIR_LABEL = {1: "LONG", -1: "SHORT", 0: "HOLD"}


@dataclass
class StrategySnapshot:
    key: str
    strategy_id: str
    name: str
    symbol: str
    timeframe: str
    win_rate: float
    total_return: float
    profit_factor: float
    latest_signal: str
    latest_pnl_pct: float | None = None


@dataclass
class ReferenceDecision:
    status: str
    bias: str
    confidence: int
    long_weight: float = 0.0
    short_weight: float = 0.0
    matched: int = 0
    reason: str = ""
    top: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "bias": self.bias,
            "confidence": self.confidence,
            "long_weight": round(self.long_weight, 2),
            "short_weight": round(self.short_weight, 2),
            "matched": self.matched,
            "reason": self.reason,
            "top": self.top,
        }


def _load_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default
    return default


def _strategy_meta() -> dict[str, dict[str, str]]:
    data = _load_json(DATA_DIR / "strategies.json", {"strategies": []})
    out = {}
    for item in data.get("strategies") or []:
        sid = item.get("id")
        if sid:
            out[sid] = {
                "name": item.get("name", sid),
                "category": item.get("category", ""),
            }
    return out


def _parse_latest_signal(value: dict[str, Any]) -> tuple[str, float | None]:
    latest = value.get("latestSignal")
    if not isinstance(latest, dict):
        return "NONE", None
    sig = str(latest.get("type") or "NONE").upper()
    pnl = latest.get("pnlPercent")
    try:
        pnl = float(pnl) if pnl is not None else None
    except (TypeError, ValueError):
        pnl = None
    return sig, pnl


def load_strategy_snapshots(bot_name: str, limit: int = 6) -> list[StrategySnapshot]:
    """Return top Q-Signals strategy snapshots matching one local bot."""
    aliases = BOT_TICKER_ALIASES.get(bot_name.lower(), [bot_name.upper()])
    perf = _load_json(DATA_DIR / "strategies_performance.json", {})
    meta = _strategy_meta()
    rows: list[StrategySnapshot] = []

    for key, value in perf.items():
        if not isinstance(value, dict):
            continue
        parts = key.split("_")
        if len(parts) < 3:
            continue
        timeframe = parts[-1]
        symbol = parts[-2]
        strategy_id = "_".join(parts[:-2])
        if not any(alias in symbol.upper() for alias in aliases):
            continue

        latest_signal, latest_pnl_pct = _parse_latest_signal(value)
        rows.append(
            StrategySnapshot(
                key=key,
                strategy_id=strategy_id,
                name=meta.get(strategy_id, {}).get("name", strategy_id),
                symbol=symbol,
                timeframe=timeframe,
                win_rate=float(value.get("winRate") or 0),
                total_return=float(value.get("totalReturn") or 0),
                profit_factor=float(value.get("profitFactor") or 0),
                latest_signal=latest_signal,
                latest_pnl_pct=latest_pnl_pct,
            )
        )

    rows.sort(key=lambda row: (row.win_rate, row.total_return), reverse=True)
    return rows[:limit]


def score_reference(bot_name: str, local_direction: int, *, min_confidence: int = 55) -> ReferenceDecision:
    """Score whether Q-Signals reference data confirms the local direction.

    The result is advisory:
    - confirm: reference bias aligns with local LONG/SHORT.
    - conflict: reference bias is clearly opposite local LONG/SHORT.
    - neutral: insufficient, mixed, or local direction is HOLD.
    """
    local_label = LOCAL_DIR_LABEL.get(local_direction, "HOLD")
    rows = load_strategy_snapshots(bot_name)
    if not rows:
        return ReferenceDecision(
            status="neutral",
            bias="none",
            confidence=0,
            reason=f"no q-signals strategy snapshots matched {bot_name}",
        )

    long_weight = 0.0
    short_weight = 0.0
    for row in rows:
        sig = row.latest_signal.upper()
        if sig in ("LONG", "BUY"):
            long_weight += row.win_rate
        elif sig in ("SHORT", "SELL"):
            short_weight += row.win_rate

    total = long_weight + short_weight
    if total <= 0:
        bias = "mixed"
        confidence = 0
    else:
        ratio = long_weight / total
        if ratio >= 0.65:
            bias = "LONG"
        elif ratio <= 0.35:
            bias = "SHORT"
        else:
            bias = "mixed"
        confidence = min(90, int(total / max(1, len(rows))))

    if local_label == "HOLD" or bias == "mixed" or confidence < min_confidence:
        status = "neutral"
    elif bias == local_label:
        status = "confirm"
    else:
        status = "conflict"

    top = [
        {
            "key": row.key,
            "name": row.name,
            "symbol": row.symbol,
            "timeframe": row.timeframe,
            "win_rate": row.win_rate,
            "total_return": row.total_return,
            "latest_signal": row.latest_signal,
            "latest_pnl_pct": row.latest_pnl_pct,
        }
        for row in rows[:4]
    ]
    return ReferenceDecision(
        status=status,
        bias=bias,
        confidence=confidence,
        long_weight=long_weight,
        short_weight=short_weight,
        matched=len(rows),
        reason=f"local={local_label} reference={bias} confidence={confidence}",
        top=top,
    )

