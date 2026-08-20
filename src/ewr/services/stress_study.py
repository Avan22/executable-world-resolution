from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import log, sqrt
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from ewr.contracts.world import ChartPoint
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService
from ewr.services.surface_world import _black_forward_price, _ssvi_total_variance


NEW_YORK = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class StressStudyBuildResult:
    study_id: str
    manifest_path: str
    artifact_root: str
    snapshot_count: int


@dataclass(frozen=True)
class _StressSnapshotSpec:
    quote_date: str
    regime: str
    forward: float
    theta_scale: float
    rho_shift: float
    wing_width_scale: float
    wing_short_scale: float


class StressRegimeSyntheticStudyBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()
        self.store = JSONArtifactStore(self.artifact_root)

    def build(self, study_id: str = "ewr-synthetic-stress-2020-2025") -> StressStudyBuildResult:
        input_root = self.store.resolve(Path("demo_inputs") / study_id)
        input_root.mkdir(parents=True, exist_ok=True)
        specs = self._snapshot_specs()
        for spec in specs:
            self._write_csv(input_root / f"spx_{spec.quote_date}.csv", self._eod_rows(spec))
        future_sidecar_path = input_root / "es_sidecar.csv"
        self._write_csv(future_sidecar_path, self._future_sidecar_rows(specs))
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
            code_commit="stress-study-builder",
            future_sidecar_paths=(str(future_sidecar_path),),
            historical_chart_points=self._history(),
        )
        DeterministicHistoricalSPXStudyRunner(self.artifact_root).materialize_from_input_manifest(package.manifest_path)
        return StressStudyBuildResult(
            study_id=study_id,
            manifest_path=package.manifest_path,
            artifact_root=str(self.artifact_root),
            snapshot_count=len(specs),
        )

    @classmethod
    def _snapshot_specs(cls) -> tuple[_StressSnapshotSpec, ...]:
        covid_dates = cls._business_days(date(2020, 3, 2), date(2020, 3, 20))
        tariff_dates = cls._business_days(date(2025, 4, 2), date(2025, 4, 22))
        covid_shock = [0.08, 0.10, 0.12, 0.15, 0.18, 0.32, 0.38, 0.45, 0.62, 0.58, 0.86, 0.81, 0.74, 0.66, 0.55]
        tariff_shock = [0.10, 0.12, 0.16, 0.22, 0.28, 0.34, 0.40, 0.38, 0.35, 0.32, 0.29, 0.26, 0.23, 0.20, 0.17]

        specs: list[_StressSnapshotSpec] = []
        for idx, quote_date in enumerate(covid_dates):
            shock = covid_shock[idx]
            specs.append(
                _StressSnapshotSpec(
                    quote_date=quote_date.isoformat(),
                    regime="covid_2020",
                    forward=3050.0 - 140.0 * shock + 4.0 * idx,
                    theta_scale=1.00 + 1.30 * shock,
                    rho_shift=-0.14 * shock,
                    wing_width_scale=1.00 + 5.50 * shock,
                    wing_short_scale=max(0.08, 1.00 - 0.90 * shock),
                )
            )
        for idx, quote_date in enumerate(tariff_dates):
            shock = tariff_shock[idx]
            specs.append(
                _StressSnapshotSpec(
                    quote_date=quote_date.isoformat(),
                    regime="tariff_2025",
                    forward=5450.0 - 120.0 * shock + 5.0 * idx,
                    theta_scale=1.00 + 0.95 * shock,
                    rho_shift=-0.11 * shock,
                    wing_width_scale=1.00 + 3.60 * shock,
                    wing_short_scale=max(0.14, 1.00 - 0.78 * shock),
                )
            )
        return tuple(specs)

    @staticmethod
    def _business_days(start: date, end: date) -> tuple[date, ...]:
        days = []
        current = start
        while current <= end:
            if current.weekday() < 5:
                days.append(current)
            current += timedelta(days=1)
        return tuple(days)

    @staticmethod
    def _history() -> tuple[ChartPoint, ...]:
        points = []
        for idx in range(360):
            z = (idx - 180) / 180.0
            points.append(
                ChartPoint(
                    x=0.030 * z,
                    a=0.045 + 0.020 * z,
                    s=0.030 + 0.020 * z,
                    tau=0.015 + 0.008 * z,
                )
            )
        return tuple(points)

    def _write_chart_history(self, path: Path) -> None:
        rows = [{"x": point.x, "a": point.a, "s": point.s, "tau": point.tau} for point in self._history()]
        self._write_csv(path, rows)

    @classmethod
    def _future_sidecar_rows(cls, specs: tuple[_StressSnapshotSpec, ...]) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for spec in specs:
            mid = spec.forward + 1.25
            local_ts = datetime.fromisoformat(spec.quote_date).replace(
                hour=15,
                minute=45,
                second=0,
                microsecond=0,
                tzinfo=NEW_YORK,
            )
            rows.append(
                {
                    "snapshot_ts": local_ts.astimezone(ZoneInfo("UTC")).isoformat().replace("+00:00", "Z"),
                    "symbol": "ES",
                    "expiry": "2025-06" if spec.regime == "tariff_2025" else "2020-06",
                    "bid": f"{mid - 0.25:.6f}",
                    "ask": f"{mid + 0.25:.6f}",
                    "mid": f"{mid:.6f}",
                    "volume": "150000",
                    "instrument_id": f"ES:{'2025-06' if spec.regime == 'tariff_2025' else '2020-06'}",
                }
            )
        return rows

    @classmethod
    def _eod_rows(cls, spec: _StressSnapshotSpec) -> list[dict[str, str]]:
        expiries = (
            ("2020-03-27", 0.034, -0.26, 1.06),
            ("2020-04-17", 0.042, -0.30, 1.12),
            ("2020-05-15", 0.052, -0.24, 1.08),
            ("2020-06-19", 0.060, -0.20, 1.02),
        ) if spec.regime == "covid_2020" else (
            ("2025-04-30", 0.030, -0.22, 1.08),
            ("2025-05-16", 0.038, -0.26, 1.12),
            ("2025-06-20", 0.047, -0.21, 1.08),
            ("2025-07-18", 0.056, -0.18, 1.03),
        )
        strikes = [0.90 * spec.forward, 0.95 * spec.forward, 1.00 * spec.forward, 1.05 * spec.forward, 1.10 * spec.forward]
        quote_day = datetime.fromisoformat(spec.quote_date).date()

        rows: list[dict[str, str]] = []
        for expiry, theta, rho, phi in expiries:
            expiry_day = datetime.fromisoformat(expiry).date()
            days = max((expiry_day - quote_day).days, 7)
            maturity = days / 365.0
            for strike in strikes:
                rounded_strike = round(strike / 5.0) * 5.0
                log_m = log(rounded_strike / spec.forward)
                total_variance = float(
                    _ssvi_total_variance(
                        theta * spec.theta_scale,
                        rho + spec.rho_shift,
                        phi,
                        np.asarray([log_m]),
                    )[0]
                )
                vol = sqrt(max(total_variance, 1.0e-10) / maturity)
                is_wing = abs(rounded_strike - spec.forward) > 1.0
                for option_type in ("C", "P"):
                    price = _black_forward_price(spec.forward, rounded_strike, vol, maturity, option_type == "C")
                    width = max(0.025 * price, 0.10) * (spec.wing_width_scale if is_wing else 1.0)
                    bid = max(price - width / 2.0, 0.05)
                    ask = price + width / 2.0
                    oi = 12000 if not is_wing else max(int(4500 * spec.wing_short_scale), 20)
                    volume = 4000 if not is_wing else max(int(900 * spec.wing_short_scale), 20)
                    rows.append(
                        {
                            "Underlying Symbol": "^SPX",
                            "Quote Date": spec.quote_date,
                            "Root": "SPXW",
                            "Expiration": expiry,
                            "Strike": f"{rounded_strike:.2f}",
                            "Option Type": option_type,
                            "Close": f"{price:.6f}",
                            "Trade Volume": str(volume),
                            "Bid 1545": f"{bid:.6f}",
                            "Ask 1545": f"{ask:.6f}",
                            "Bid EOD": f"{bid:.6f}",
                            "Ask EOD": f"{ask:.6f}",
                            "Open Interest": str(oi),
                            "Underlying Bid 1545": f"{spec.forward - 0.50:.6f}",
                            "Underlying Ask 1545": f"{spec.forward + 0.50:.6f}",
                            "Active Underlying Price 1545": f"{spec.forward:.6f}",
                            "Underlying Bid EOD": f"{spec.forward - 0.50:.6f}",
                            "Underlying Ask EOD": f"{spec.forward + 0.50:.6f}",
                        }
                    )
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
