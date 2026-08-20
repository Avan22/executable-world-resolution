from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterator, Mapping, Sequence
from zoneinfo import ZoneInfo

from ewr.contracts.artifacts import (
    PublicPackageValidationArtifact,
    PublicSourceArtifact,
    PublicStudyPackageArtifact,
)
from ewr.contracts.market_data import FutureQuote, OptionRawQuote
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.contracts.world import ChartPoint
from ewr.registry.hash_utils import stable_sha256
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner


NEW_YORK = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
SPX_ROOTS = {"SPX", "SPXW"}
SPX_UNDERLYINGS = {"SPX", "^SPX"}


@dataclass(frozen=True)
class _CollectedPublicRows:
    snapshot_quotes: Mapping[str, tuple[OptionRawQuote, ...]]
    snapshot_ts_by_id: Mapping[str, str]
    raw_row_count: int
    selected_row_count: int


class DeterministicPublicSPXIngestionService:
    def __init__(self, artifact_root: str | Path) -> None:
        self.store = JSONArtifactStore(artifact_root)

    @classmethod
    def discover_source_paths(cls, inputs: Sequence[str | Path]) -> tuple[str, ...]:
        discovered: set[str] = set()
        supported = {".csv", ".txt", ".zip"}
        for raw_path in inputs:
            path = Path(raw_path).expanduser().resolve()
            if not path.exists():
                raise FileNotFoundError(path)
            if path.is_dir():
                for child in sorted(path.rglob("*")):
                    if child.is_file() and child.suffix.lower() in supported:
                        discovered.add(str(child.resolve()))
                continue
            if path.suffix.lower() not in supported:
                raise ValueError(f"unsupported public source extension '{path.suffix}' for {path}")
            discovered.add(str(path))
        if not discovered:
            raise ValueError("no supported public source files were discovered")
        return tuple(sorted(discovered))

    @classmethod
    def load_chart_history(cls, path: str | Path) -> tuple[ChartPoint, ...]:
        resolved = Path(path).expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError(resolved)
        if resolved.suffix.lower() == ".json":
            payload = json.loads(resolved.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                raise ValueError("chart history JSON must be a list of objects with x,a,s,tau")
            points = tuple(
                ChartPoint(
                    x=float(item["x"]),
                    a=float(item["a"]),
                    s=float(item["s"]),
                    tau=float(item["tau"]),
                )
                for item in payload
            )
        else:
            rows = tuple(cls._iter_csv_rows(resolved))
            points = tuple(
                ChartPoint(
                    x=float(cls._required(row, "x")),
                    a=float(cls._required(row, "a")),
                    s=float(cls._required(row, "s")),
                    tau=float(cls._required(row, "tau")),
                )
                for row in rows
            )
        if len(points) < 20:
            raise ValueError("chart history must contain at least 20 observations for stable quantile normalization")
        return points

    def build_eod_study_package(
        self,
        *,
        study_id: str,
        source_paths: Sequence[str | Path],
        selector: str = "1545",
        horizon_trading_days: int = 5,
        primary_budget: float = 0.25,
        code_commit: str = "public-ingestion",
        future_sidecar_paths: Sequence[str | Path] = (),
        historical_chart_points: tuple[ChartPoint, ...] = (),
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        return self._build_package(
            study_id=study_id,
            source_paths=source_paths,
            source_type="datashop_option_eod_summary",
            selector=selector,
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            code_commit=code_commit,
            future_sidecar_paths=future_sidecar_paths,
            historical_chart_points=historical_chart_points,
            parser=self._parse_eod_source,
        )

    def build_interval_study_package(
        self,
        *,
        study_id: str,
        source_paths: Sequence[str | Path],
        selector: str = "16:00",
        horizon_trading_days: int = 5,
        primary_budget: float = 0.25,
        code_commit: str = "public-ingestion",
        future_sidecar_paths: Sequence[str | Path] = (),
        historical_chart_points: tuple[ChartPoint, ...] = (),
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        return self._build_package(
            study_id=study_id,
            source_paths=source_paths,
            source_type="datashop_option_intervals",
            selector=selector,
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            code_commit=code_commit,
            future_sidecar_paths=future_sidecar_paths,
            historical_chart_points=historical_chart_points,
            parser=self._parse_interval_source,
        )

    def validate_study_package(self, manifest_path: str | Path) -> PublicPackageValidationArtifact:
        manifest_file = Path(manifest_path).expanduser().resolve()
        if not manifest_file.exists():
            raise FileNotFoundError(manifest_file)
        payload = self.store.read_json(Path("public_ingestion") / manifest_file.parent.name / "package_artifact.json")
        package = PublicStudyPackageArtifact(
            artifact_id=str(payload["artifact_id"]),
            study_id=str(payload["study_id"]),
            market=str(payload["market"]),
            manifest_path=str(payload["manifest_path"]),
            snapshot_ids=tuple(str(value) for value in payload["snapshot_ids"]),
            source_artifact_ids=tuple(str(value) for value in payload["source_artifact_ids"]),
            outputs=dict(payload["outputs"]),
        )
        manifest = DeterministicHistoricalSPXStudyRunner._load_study_manifest(self.store.read_json(manifest_file.relative_to(self.store.root)))
        source_payloads = self.store.read_json(Path("public_ingestion") / package.study_id / "source_artifacts.json")
        source_artifact_ids = {str(item["artifact_id"]) for item in source_payloads}

        failures: list[str] = []
        if manifest.study_id != package.study_id:
            failures.append("study_id_mismatch_between_manifest_and_package")
        if manifest.market != "SPX":
            failures.append("public_package_market_must_be_spx")
        if tuple(manifest.snapshot_ids) != tuple(package.snapshot_ids):
            failures.append("manifest_snapshot_ids_do_not_match_package_snapshot_ids")
        if len(manifest.snapshot_ids) < 2:
            failures.append("package_requires_at_least_two_snapshot_ids")

        for snapshot_id in manifest.snapshot_ids:
            snapshot_path = Path("public_ingestion") / package.study_id / "snapshots" / snapshot_id / "snapshot_input.json"
            if not self.store.resolve(snapshot_path).exists():
                failures.append(f"missing_snapshot_input:{snapshot_id}")
                continue
            snapshot_payload = self.store.read_json(snapshot_path)
            snapshot_input = DeterministicHistoricalSPXStudyRunner._load_snapshot_input(snapshot_payload)
            if snapshot_input.market != "SPX":
                failures.append(f"snapshot_market_not_spx:{snapshot_id}")
            if snapshot_input.snapshot_id != snapshot_id:
                failures.append(f"snapshot_id_mismatch:{snapshot_id}")
            if not snapshot_input.option_raw_quotes:
                failures.append(f"missing_option_quotes:{snapshot_id}")
            if not set(snapshot_input.source_artifact_ids).issubset(source_artifact_ids):
                failures.append(f"unknown_source_artifact_reference:{snapshot_id}")
            if not DeterministicHistoricalSPXStudyRunner._has_forward_anchor(snapshot_input):
                failures.append(f"missing_forward_anchor:{snapshot_id}")
            try:
                DeterministicHistoricalSPXStudyRunner._validate_snapshot_input(snapshot_input, manifest)
            except ValueError as exc:
                failures.append(f"snapshot_validation:{snapshot_id}:{exc}")

        validation = PublicPackageValidationArtifact(
            artifact_id=stable_sha256(
                {
                    "study_id": package.study_id,
                    "manifest_path": str(manifest_file),
                    "snapshot_ids": manifest.snapshot_ids,
                    "source_artifact_ids": sorted(source_artifact_ids),
                    "failures": failures,
                }
            ),
            study_id=package.study_id,
            manifest_path=str(manifest_file),
            snapshot_ids=tuple(manifest.snapshot_ids),
            source_artifact_ids=tuple(sorted(source_artifact_ids)),
            pass_flag=not failures,
            failure_messages=tuple(failures),
            outputs={
                "snapshot_count": float(len(manifest.snapshot_ids)),
                "source_count": float(len(source_artifact_ids)),
                "failure_count": float(len(failures)),
            },
        )
        self.store.write_json(
            Path("public_ingestion") / package.study_id / "validation_artifact.json",
            validation,
        )
        return validation

    def _build_package(
        self,
        *,
        study_id: str,
        source_paths: Sequence[str | Path],
        source_type: str,
        selector: str,
        horizon_trading_days: int,
        primary_budget: float,
        code_commit: str,
        future_sidecar_paths: Sequence[str | Path],
        historical_chart_points: tuple[ChartPoint, ...],
        parser,
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        if not source_paths:
            raise ValueError("at least one public source path is required")

        snapshot_rows: dict[str, tuple[OptionRawQuote, ...]] = {}
        snapshot_ts_by_id: dict[str, str] = {}
        source_artifacts: list[PublicSourceArtifact] = []
        snapshot_source_ids: dict[str, list[str]] = {}

        for source_path in source_paths:
            collected = parser(source_path=source_path, selector=selector)
            resolved_source_path = str(Path(source_path).expanduser().resolve())
            for snapshot_id in collected.snapshot_quotes:
                if snapshot_id in snapshot_rows:
                    raise ValueError(
                        f"duplicate snapshot_id '{snapshot_id}' across public option sources; split files into disjoint study packages"
                    )
            source_artifact = self._build_source_artifact(
                study_id=study_id,
                source_type=source_type,
                source_path=resolved_source_path,
                selector=selector,
                snapshot_ids=tuple(sorted(collected.snapshot_quotes)),
                raw_row_count=collected.raw_row_count,
                selected_row_count=collected.selected_row_count,
            )
            source_artifacts.append(source_artifact)
            for snapshot_id, quotes in collected.snapshot_quotes.items():
                snapshot_rows[snapshot_id] = quotes
                snapshot_ts_by_id[snapshot_id] = collected.snapshot_ts_by_id[snapshot_id]
                snapshot_source_ids[snapshot_id] = [source_artifact.artifact_id]

        future_quotes_by_snapshot, future_source_artifacts = self._parse_future_sidecars(
            study_id=study_id,
            source_paths=future_sidecar_paths,
        )
        source_artifacts.extend(future_source_artifacts)
        for snapshot_id, artifacts in future_quotes_by_snapshot.items():
            if snapshot_id in snapshot_source_ids:
                snapshot_source_ids[snapshot_id].extend(artifact.artifact_id for artifact in artifacts["sources"])

        snapshot_ids = tuple(sorted(snapshot_rows))
        if len(snapshot_ids) < 2:
            raise ValueError("public study package requires at least two distinct dated SPX snapshots")

        snapshots: list[HistoricalSnapshotInput] = []
        for snapshot_id in snapshot_ids:
            snapshots.append(
                HistoricalSnapshotInput(
                    snapshot_id=snapshot_id,
                    snapshot_ts=snapshot_ts_by_id[snapshot_id],
                    market="SPX",
                    option_raw_quotes=snapshot_rows[snapshot_id],
                    future_quotes=tuple(future_quotes_by_snapshot.get(snapshot_id, {}).get("quotes", ())),
                    historical_chart_points=historical_chart_points,
                    source_artifact_ids=tuple(sorted(set(snapshot_source_ids.get(snapshot_id, [])))),
                )
            )

        manifest = HistoricalStudyManifest(
            study_id=study_id,
            market="SPX",
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            snapshot_ids=tuple(snapshot.snapshot_id for snapshot in snapshots),
            code_commit=code_commit,
        )
        package = self._persist_package(
            manifest=manifest,
            snapshots=tuple(snapshots),
            source_artifacts=tuple(source_artifacts),
        )
        self.validate_study_package(package.manifest_path)
        return manifest, package

    def _parse_eod_source(self, *, source_path: str | Path, selector: str) -> _CollectedPublicRows:
        normalized_selector = selector.strip().lower()
        if normalized_selector not in {"1545", "eod"}:
            raise ValueError("EOD selector must be '1545' or 'eod'")

        raw_row_count = 0
        selected_row_count = 0
        snapshot_quotes: dict[str, list[OptionRawQuote]] = {}
        snapshot_ts_by_id: dict[str, str] = {}
        source_name = Path(source_path).name

        for row in self._iter_csv_rows(source_path):
            raw_row_count += 1
            if not self._row_is_spx(row):
                continue

            quote_date = self._parse_date(self._required(row, "quote_date"))
            snapshot_dt = datetime.combine(
                quote_date,
                time(15, 45) if normalized_selector == "1545" else time(16, 0),
                tzinfo=NEW_YORK,
            )
            snapshot_ts = self._to_utc_iso(snapshot_dt)

            bid = self._parse_float(
                self._lookup(
                    row,
                    f"bid_{normalized_selector}",
                    "bid",
                )
            )
            ask = self._parse_float(
                self._lookup(
                    row,
                    f"ask_{normalized_selector}",
                    "ask",
                )
            )
            if bid is None or ask is None or ask <= 0 or bid < 0 or ask < bid:
                continue

            snapshot_id = quote_date.isoformat()
            snapshot_ts_by_id[snapshot_id] = snapshot_ts
            selected_row_count += 1
            snapshot_quotes.setdefault(snapshot_id, []).append(
                OptionRawQuote(
                    snapshot_ts=snapshot_ts,
                    source=f"datashop_option_eod_summary:{source_name}",
                    underlying="SPX",
                    option_type=self._normalize_option_type(self._required(row, "option_type", "type")),
                    expiry=self._parse_date(self._required(row, "expiration", "expiry")).isoformat(),
                    strike=self._parse_float(self._required(row, "strike")),
                    bid=float(bid),
                    ask=float(ask),
                    last=self._parse_float(self._lookup(row, "close", "last")),
                    volume=self._parse_int(self._lookup(row, "trade_volume", "total_volume")),
                    open_interest=self._parse_int(self._lookup(row, "open_interest")),
                    quote_ts=snapshot_ts,
                    exchange="CBOE_DATASHOP",
                    contract_root=(self._lookup(row, "root") or "SPX").upper().replace(" ", ""),
                    underlying_bid=self._parse_float(self._lookup(row, f"underlying_bid_{normalized_selector}", "underlying_bid")),
                    underlying_ask=self._parse_float(self._lookup(row, f"underlying_ask_{normalized_selector}", "underlying_ask")),
                    active_underlying_price=self._parse_float(
                        self._lookup(row, f"active_underlying_price_{normalized_selector}", "active_underlying_price")
                    ),
                )
            )

        return _CollectedPublicRows(
            snapshot_quotes={snapshot_id: tuple(quotes) for snapshot_id, quotes in sorted(snapshot_quotes.items())},
            snapshot_ts_by_id=dict(sorted(snapshot_ts_by_id.items())),
            raw_row_count=raw_row_count,
            selected_row_count=selected_row_count,
        )

    def _parse_interval_source(self, *, source_path: str | Path, selector: str) -> _CollectedPublicRows:
        raw_row_count = 0
        selected_row_count = 0
        snapshot_quotes: dict[str, list[OptionRawQuote]] = {}
        snapshot_ts_by_id: dict[str, str] = {}
        source_name = Path(source_path).name

        for row in self._iter_csv_rows(source_path):
            raw_row_count += 1
            if not self._row_is_spx(row):
                continue

            quote_dt = self._parse_datetime(self._required(row, "quote_datetime"))
            if not self._selector_matches(quote_dt, selector):
                continue

            bid = self._parse_float(self._lookup(row, "bid"))
            ask = self._parse_float(self._lookup(row, "ask"))
            if bid is None or ask is None or ask <= 0 or bid < 0 or ask < bid:
                continue

            local_dt = quote_dt.astimezone(NEW_YORK)
            snapshot_id = local_dt.date().isoformat()
            snapshot_ts = self._to_utc_iso(quote_dt)
            snapshot_ts_by_id[snapshot_id] = snapshot_ts
            selected_row_count += 1
            snapshot_quotes.setdefault(snapshot_id, []).append(
                OptionRawQuote(
                    snapshot_ts=snapshot_ts,
                    source=f"datashop_option_intervals:{source_name}",
                    underlying="SPX",
                    option_type=self._normalize_option_type(self._required(row, "option_type", "type")),
                    expiry=self._parse_date(self._required(row, "expiration", "expiry")).isoformat(),
                    strike=self._parse_float(self._required(row, "strike")),
                    bid=float(bid),
                    ask=float(ask),
                    last=self._parse_float(self._lookup(row, "close", "last")),
                    volume=self._parse_int(self._lookup(row, "trade_volume", "total_volume")),
                    open_interest=self._parse_int(self._lookup(row, "open_interest")),
                    quote_ts=snapshot_ts,
                    exchange="CBOE_DATASHOP",
                    contract_root=(self._lookup(row, "root") or "SPX").upper().replace(" ", ""),
                    underlying_bid=self._parse_float(self._lookup(row, "underlying_bid")),
                    underlying_ask=self._parse_float(self._lookup(row, "underlying_ask")),
                    active_underlying_price=self._parse_float(self._lookup(row, "active_underlying_price")),
                )
            )

        return _CollectedPublicRows(
            snapshot_quotes={snapshot_id: tuple(quotes) for snapshot_id, quotes in sorted(snapshot_quotes.items())},
            snapshot_ts_by_id=dict(sorted(snapshot_ts_by_id.items())),
            raw_row_count=raw_row_count,
            selected_row_count=selected_row_count,
        )

    def _parse_future_sidecars(
        self,
        *,
        study_id: str,
        source_paths: Sequence[str | Path],
    ) -> tuple[dict[str, dict[str, object]], tuple[PublicSourceArtifact, ...]]:
        grouped: dict[str, dict[str, object]] = {}
        source_artifacts: list[PublicSourceArtifact] = []

        for source_path in source_paths:
            raw_row_count = 0
            selected_row_count = 0
            snapshot_ids: set[str] = set()
            source_name = Path(source_path).name
            for row in self._iter_csv_rows(source_path):
                raw_row_count += 1
                snapshot_dt = self._parse_datetime(self._required(row, "snapshot_ts", "quote_datetime"))
                local_date = snapshot_dt.astimezone(NEW_YORK).date().isoformat()
                expiry_value = self._required(row, "expiry")
                future = FutureQuote(
                    instrument_id=self._lookup(row, "instrument_id") or f"{self._required(row, 'symbol')}:{expiry_value}",
                    snapshot_ts=self._to_utc_iso(snapshot_dt),
                    symbol=self._required(row, "symbol"),
                    expiry=expiry_value,
                    bid=float(self._required_float(row, "bid")),
                    ask=float(self._required_float(row, "ask")),
                    mid=float(
                        self._parse_float(self._lookup(row, "mid"))
                        or ((self._required_float(row, "bid") + self._required_float(row, "ask")) / 2.0)
                    ),
                    volume=self._parse_int(self._lookup(row, "volume")),
                    source=f"future_sidecar:{source_name}",
                )
                snapshot_ids.add(local_date)
                selected_row_count += 1
                grouped.setdefault(local_date, {"quotes": [], "sources": []})
                grouped[local_date]["quotes"].append(future)
            source_artifact = self._build_source_artifact(
                study_id=study_id,
                source_type="future_sidecar_csv",
                source_path=str(Path(source_path).expanduser().resolve()),
                selector="exact_snapshot_ts",
                snapshot_ids=tuple(sorted(snapshot_ids)),
                raw_row_count=raw_row_count,
                selected_row_count=selected_row_count,
            )
            source_artifacts.append(source_artifact)
            for snapshot_id in snapshot_ids:
                grouped.setdefault(snapshot_id, {"quotes": [], "sources": []})
                grouped[snapshot_id]["sources"].append(source_artifact)

        return grouped, tuple(source_artifacts)

    def _persist_package(
        self,
        *,
        manifest: HistoricalStudyManifest,
        snapshots: tuple[HistoricalSnapshotInput, ...],
        source_artifacts: tuple[PublicSourceArtifact, ...],
    ) -> PublicStudyPackageArtifact:
        base = Path("public_ingestion") / manifest.study_id
        self.store.write_json(base / "study_manifest.json", manifest)
        self.store.write_json(base / "source_artifacts.json", source_artifacts)
        for snapshot in snapshots:
            self.store.write_json(base / "snapshots" / snapshot.snapshot_id / "snapshot_input.json", snapshot)

        package_path = self.store.resolve(base / "study_manifest.json")
        artifact = PublicStudyPackageArtifact(
            artifact_id=stable_sha256(
                {
                    "study_id": manifest.study_id,
                    "snapshot_ids": manifest.snapshot_ids,
                    "source_artifact_ids": [artifact.artifact_id for artifact in source_artifacts],
                    "manifest_path": str(package_path),
                }
            ),
            study_id=manifest.study_id,
            market=manifest.market,
            manifest_path=str(package_path),
            snapshot_ids=manifest.snapshot_ids,
            source_artifact_ids=tuple(artifact.artifact_id for artifact in source_artifacts),
            outputs={
                "source_count": float(len(source_artifacts)),
                "snapshot_count": float(len(snapshots)),
                "option_quote_count": float(sum(len(snapshot.option_raw_quotes) for snapshot in snapshots)),
                "future_quote_count": float(sum(len(snapshot.future_quotes) for snapshot in snapshots)),
            },
        )
        self.store.write_json(base / "package_artifact.json", artifact)
        return artifact

    def _build_source_artifact(
        self,
        *,
        study_id: str,
        source_type: str,
        source_path: str,
        selector: str,
        snapshot_ids: tuple[str, ...],
        raw_row_count: int,
        selected_row_count: int,
    ) -> PublicSourceArtifact:
        source_sha256 = self._file_sha256(source_path)
        payload = {
            "study_id": study_id,
            "source_type": source_type,
            "source_path": source_path,
            "source_sha256": source_sha256,
            "selector": selector,
            "snapshot_ids": snapshot_ids,
            "raw_row_count": raw_row_count,
            "selected_row_count": selected_row_count,
        }
        return PublicSourceArtifact(
            artifact_id=stable_sha256(payload),
            study_id=study_id,
            source_type=source_type,
            source_path=source_path,
            source_sha256=source_sha256,
            selector=selector,
            market="SPX",
            snapshot_ids=snapshot_ids,
            raw_row_count=raw_row_count,
            selected_row_count=selected_row_count,
            outputs={
                "selection_ratio": (float(selected_row_count) / float(raw_row_count)) if raw_row_count else 0.0,
                "snapshot_count": float(len(snapshot_ids)),
            },
        )

    @classmethod
    def _iter_csv_rows(cls, source_path: str | Path) -> Iterator[dict[str, str]]:
        path = Path(source_path).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path, "r") as archive:
                members = sorted(
                    name for name in archive.namelist() if name.lower().endswith(".csv") or name.lower().endswith(".txt")
                )
                if not members:
                    raise ValueError(f"zip archive {path} contains no csv/txt members")
                for member in members:
                    with archive.open(member, "r") as handle:
                        yield from cls._read_csv_stream(io.TextIOWrapper(handle, encoding="utf-8-sig", newline=""))
            return
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            yield from cls._read_csv_stream(handle)

    @classmethod
    def _read_csv_stream(cls, handle: io.TextIOBase) -> Iterator[dict[str, str]]:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("csv source has no header row")
        for row in reader:
            normalized = {cls._canonicalize_header(key): (value.strip() if isinstance(value, str) else value) for key, value in row.items()}
            yield normalized

    @staticmethod
    def _canonicalize_header(header: str | None) -> str:
        if not header:
            return ""
        normalized = header.strip().lower()
        for needle in (" ", "-", "/", ".", "(", ")", ":"):
            normalized = normalized.replace(needle, "_")
        while "__" in normalized:
            normalized = normalized.replace("__", "_")
        return normalized.strip("_")

    @classmethod
    def _row_is_spx(cls, row: Mapping[str, str]) -> bool:
        underlying = (cls._lookup(row, "underlying_symbol", "underlying") or "").upper()
        root = (cls._lookup(row, "root") or "").upper()
        underlying = underlying.replace(" ", "")
        root = root.replace(" ", "")
        return root in SPX_ROOTS and underlying in SPX_UNDERLYINGS

    @classmethod
    def _selector_matches(cls, quote_dt: datetime, selector: str) -> bool:
        local_dt = quote_dt.astimezone(NEW_YORK)
        clean_selector = selector.strip()
        if "T" in clean_selector or " " in clean_selector:
            target = cls._parse_datetime(clean_selector)
            return local_dt == target.astimezone(NEW_YORK)
        target_time = cls._parse_selector_time(clean_selector)
        return local_dt.time().replace(second=0, microsecond=0) == target_time

    @staticmethod
    def _parse_selector_time(value: str) -> time:
        parsed = datetime.strptime(value, "%H:%M")
        return time(parsed.hour, parsed.minute)

    @classmethod
    def _lookup(cls, row: Mapping[str, str], *candidates: str) -> str | None:
        for candidate in candidates:
            value = row.get(cls._canonicalize_header(candidate))
            if value is None:
                continue
            if isinstance(value, str):
                stripped = value.strip()
                if stripped == "":
                    continue
                return stripped
            return str(value)
        return None

    @classmethod
    def _required(cls, row: Mapping[str, str], *candidates: str) -> str:
        value = cls._lookup(row, *candidates)
        if value is None:
            raise ValueError(f"missing required field; tried {candidates}")
        return value

    @classmethod
    def _required_float(cls, row: Mapping[str, str], *candidates: str) -> float:
        value = cls._parse_float(cls._required(row, *candidates))
        if value is None:
            raise ValueError(f"missing float field; tried {candidates}")
        return float(value)

    @staticmethod
    def _parse_float(value: str | None) -> float | None:
        if value is None:
            return None
        stripped = str(value).strip().replace(",", "")
        if stripped == "":
            return None
        return float(stripped)

    @staticmethod
    def _parse_int(value: str | None) -> int | None:
        if value is None:
            return None
        stripped = str(value).strip().replace(",", "")
        if stripped == "":
            return None
        return int(float(stripped))

    @staticmethod
    def _parse_date(value: str) -> date:
        stripped = value.strip()
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y%m%d"):
            try:
                return datetime.strptime(stripped, fmt).date()
            except ValueError:
                continue
        return datetime.fromisoformat(stripped).date()

    @staticmethod
    def _parse_datetime(value: str) -> datetime:
        stripped = value.strip()
        try:
            parsed = datetime.fromisoformat(stripped.replace("Z", "+00:00"))
        except ValueError:
            parsed = None
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%m/%d/%Y %H:%M:%S",
                "%m/%d/%Y %H:%M",
            ):
                try:
                    parsed = datetime.strptime(stripped, fmt)
                    break
                except ValueError:
                    continue
            if parsed is None:
                raise
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=NEW_YORK)
        return parsed.astimezone(UTC)

    @staticmethod
    def _to_utc_iso(dt: datetime) -> str:
        return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    @staticmethod
    def _normalize_option_type(value: str) -> str:
        normalized = value.strip().upper()
        if normalized.startswith("C"):
            return "C"
        if normalized.startswith("P"):
            return "P"
        raise ValueError(f"unsupported option_type '{value}'")

    @staticmethod
    def _file_sha256(path: str | Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()
