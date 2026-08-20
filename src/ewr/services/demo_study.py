from __future__ import annotations

import csv
from dataclasses import dataclass
from math import log, sqrt
from pathlib import Path

import numpy as np

from ewr.contracts.world import ChartPoint
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService
from ewr.services.surface_world import _black_forward_price, _ssvi_total_variance


@dataclass(frozen=True)
class DemoStudyBuildResult:
    study_id: str
    manifest_path: str
    artifact_root: str


@dataclass(frozen=True)
class _SnapshotSpec:
    quote_date: str
    theta_scale: float
    rho_shift: float
    wing_width_scale: float
    wing_short_scale: float
    include_underlying_fields: bool = True


class SyntheticPublicStudyBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()
        self.store = JSONArtifactStore(self.artifact_root)

    def build(self, study_id: str = "ewr-demo-public") -> DemoStudyBuildResult:
        input_root = self.store.resolve(Path("demo_inputs") / study_id)
        input_root.mkdir(parents=True, exist_ok=True)

        for spec in self._snapshot_specs():
            self._write_csv(input_root / f"spx_{spec.quote_date}.csv", self._eod_rows(spec))
        future_sidecar_path = input_root / "es_sidecar.csv"
        self._write_csv(future_sidecar_path, self._future_sidecar_rows())
        chart_history_path = input_root / "chart_history.csv"
        self._write_chart_history(chart_history_path)

        service = DeterministicPublicSPXIngestionService(self.artifact_root)
        sources = tuple(str(path) for path in sorted(input_root.glob("spx_*.csv")))
        _, package = service.build_eod_study_package(
            study_id=study_id,
            source_paths=sources,
            selector="1545",
            horizon_trading_days=5,
            primary_budget=0.25,
            code_commit="demo-study-builder",
            future_sidecar_paths=(str(future_sidecar_path),),
            historical_chart_points=self._history(),
        )
        DeterministicHistoricalSPXStudyRunner(self.artifact_root).materialize_from_input_manifest(package.manifest_path)
        return DemoStudyBuildResult(
            study_id=study_id,
            manifest_path=package.manifest_path,
            artifact_root=str(self.artifact_root),
        )

    @staticmethod
    def _snapshot_specs() -> tuple[_SnapshotSpec, ...]:
        return (
            _SnapshotSpec("2026-04-01", 0.97, 0.01, 1.00, 1.00),
            _SnapshotSpec("2026-04-08", 1.02, -0.01, 1.10, 0.90),
            _SnapshotSpec("2026-04-15", 1.08, -0.03, 1.45, 0.65),
            _SnapshotSpec("2026-04-22", 1.00, 0.00, 1.00, 1.00),
            _SnapshotSpec("2026-04-29", 1.25, -0.12, 4.50, 0.08),
            _SnapshotSpec("2026-05-06", 1.18, -0.09, 3.10, 0.18),
            _SnapshotSpec("2026-05-13", 1.05, -0.03, 1.55, 0.70),
        )

    @staticmethod
    def _history() -> tuple[ChartPoint, ...]:
        points = []
        for idx in range(180):
            z = (idx - 90) / 90.0
            points.append(
                ChartPoint(
                    x=0.020 * z,
                    a=0.040 + 0.010 * z,
                    s=0.028 + 0.014 * z,
                    tau=0.012 + 0.005 * z,
                )
            )
        return tuple(points)

    def _write_chart_history(self, path: Path) -> None:
        rows = [{"x": point.x, "a": point.a, "s": point.s, "tau": point.tau} for point in self._history()]
        self._write_csv(path, rows)

    @classmethod
    def _future_sidecar_rows(cls) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        spot_offsets = {
            "2026-04-01": -8.0,
            "2026-04-08": -4.0,
            "2026-04-15": -1.5,
            "2026-04-22": 0.0,
            "2026-04-29": 2.5,
            "2026-05-06": 6.0,
            "2026-05-13": 3.0,
        }
        for spec in cls._snapshot_specs():
            mid = 5000.125 + spot_offsets.get(spec.quote_date, 0.0)
            rows.append(
                {
                    "snapshot_ts": f"{spec.quote_date}T19:45:00+00:00",
                    "symbol": "ES",
                    "expiry": "2026-06",
                    "bid": f"{mid - 0.125:.6f}",
                    "ask": f"{mid + 0.125:.6f}",
                    "mid": f"{mid:.6f}",
                    "volume": "100000",
                    "instrument_id": "ES:2026-06",
                }
            )
        return rows

    @staticmethod
    def _eod_rows(spec: _SnapshotSpec) -> list[dict[str, str]]:
        forward = 5000.0
        expiries = {
            "2026-05-06": (14, 0.030 * spec.theta_scale, -0.20 + spec.rho_shift, 1.05),
            "2026-05-22": (30, 0.040 * spec.theta_scale, -0.28 + spec.rho_shift, 1.15),
            "2026-06-21": (60, 0.055 * spec.theta_scale, -0.22 + spec.rho_shift, 1.10),
        }
        strikes = [4750.0, 5000.0, 5250.0]

        rows: list[dict[str, str]] = []
        for expiry, (days, theta, rho, phi) in expiries.items():
            maturity = days / 365.0
            for strike in strikes:
                log_m = log(strike / forward)
                total_variance = float(_ssvi_total_variance(theta, rho, phi, np.asarray([log_m]))[0])
                vol = sqrt(total_variance / maturity)
                is_wing = strike != 5000.0
                for option_type in ("C", "P"):
                    price = _black_forward_price(forward, strike, vol, maturity, option_type == "C")
                    base_width = max(0.02 * price, 0.02)
                    width = base_width * (spec.wing_width_scale if is_wing else 1.0)
                    bid = max(price - width / 2.0, 0.01)
                    ask = price + width / 2.0
                    oi = 6000 if not is_wing else max(int(2000 * spec.wing_short_scale), 10)
                    volume = 1200 if not is_wing else max(int(200 * spec.wing_short_scale), 10)
                    row = {
                        "Underlying Symbol": "^SPX",
                        "Quote Date": spec.quote_date,
                        "Root": "SPXW",
                        "Expiration": expiry,
                        "Strike": f"{strike:.2f}",
                        "Option Type": option_type,
                        "Close": f"{price:.6f}",
                        "Trade Volume": str(volume),
                        "Bid 1545": f"{bid:.6f}",
                        "Ask 1545": f"{ask:.6f}",
                        "Bid EOD": f"{bid:.6f}",
                        "Ask EOD": f"{ask:.6f}",
                        "Open Interest": str(oi),
                    }
                    if spec.include_underlying_fields:
                        row["Underlying Bid 1545"] = "4999.75"
                        row["Underlying Ask 1545"] = "5000.25"
                        row["Active Underlying Price 1545"] = "5000.00"
                        row["Underlying Bid EOD"] = "4999.75"
                        row["Underlying Ask EOD"] = "5000.25"
                    rows.append(row)
        return rows

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, str | float]]) -> None:
        headers: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for key in row:
                if key not in seen:
                    headers.append(key)
                    seen.add(key)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
