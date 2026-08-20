from __future__ import annotations

import csv
import math
import re
import zipfile
from dataclasses import dataclass, replace
from datetime import datetime, time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from zoneinfo import ZoneInfo

import yfinance as yf

from ewr.contracts.artifacts import PublicSourceArtifact, PublicStudyPackageArtifact
from ewr.contracts.market_data import OptionRawQuote
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.contracts.world import ChartPoint
from ewr.registry.hash_utils import stable_sha256
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService


NEW_YORK = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
_LEAN_QUOTE_MEMBER = re.compile(
    r"(?P<date>\d{8})_(?P<root>spx|spxw)_minute_quote_european_(?P<right>call|put)_(?P<strike>\d+)_(?P<expiry>\d{8})\.csv$",
    re.IGNORECASE,
)
_OCC_OPTION = re.compile(
    r"^(?P<root>[A-Z^]{1,6})(?P<expiry>\d{6})(?P<type>[CP])(?P<strike>\d{8})$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class YahooSnapshotCacheArtifact:
    artifact_id: str
    cache_id: str
    snapshot_id: str
    snapshot_ts: str
    raw_payload_path: str
    canonical_csv_path: str
    snapshot_input_path: str
    source_artifact_id: str
    outputs: Mapping[str, float | str]


class DeterministicFreeSPXBridgeService(DeterministicPublicSPXIngestionService):
    def __init__(
        self,
        artifact_root: str | Path,
        *,
        yahoo_ticker_factory: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__(artifact_root)
        self.yahoo_ticker_factory = yahoo_ticker_factory or yf.Ticker

    def build_lean_study_package(
        self,
        *,
        study_id: str,
        quote_archive_paths: Sequence[str | Path],
        universe_paths: Sequence[str | Path],
        index_daily_path: str | Path | None = None,
        selector: str = "15:59",
        horizon_trading_days: int = 5,
        primary_budget: float = 0.25,
        code_commit: str = "free-lean-ingestion",
        historical_chart_points: tuple[ChartPoint, ...] = (),
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        if not quote_archive_paths:
            raise ValueError("at least one LEAN quote archive is required")
        universe_map = self._load_lean_universe(universe_paths)
        index_close_map = self._load_lean_index_daily(index_daily_path) if index_daily_path else {}
        selector_time = self._parse_selector_time(selector)

        snapshots_by_id: dict[str, HistoricalSnapshotInput] = {}
        source_ids_by_snapshot: dict[str, list[str]] = {}
        source_artifacts: list[PublicSourceArtifact] = []

        for source_path in quote_archive_paths:
            resolved = Path(source_path).expanduser().resolve()
            snapshot = self._parse_lean_quote_archive(
                source_path=resolved,
                selector_time=selector_time,
                universe_map=universe_map,
                index_close_map=index_close_map,
                historical_chart_points=historical_chart_points,
            )
            source_artifact = self._build_source_artifact(
                study_id=study_id,
                source_type="lean_indexoption_minute",
                source_path=str(resolved),
                selector=selector,
                snapshot_ids=(snapshot.snapshot_id,),
                raw_row_count=len(snapshot.option_raw_quotes),
                selected_row_count=len(snapshot.option_raw_quotes),
            )
            source_artifacts.append(source_artifact)
            source_ids_by_snapshot.setdefault(snapshot.snapshot_id, []).append(source_artifact.artifact_id)
            incumbent = snapshots_by_id.get(snapshot.snapshot_id)
            if incumbent is None:
                snapshots_by_id[snapshot.snapshot_id] = HistoricalSnapshotInput(
                    snapshot_id=snapshot.snapshot_id,
                    snapshot_ts=snapshot.snapshot_ts,
                    market="SPX",
                    option_raw_quotes=snapshot.option_raw_quotes,
                    future_quotes=(),
                    historical_chart_points=historical_chart_points,
                    source_artifact_ids=(source_artifact.artifact_id,),
                )
                continue
            merged_ts = max(incumbent.snapshot_ts, snapshot.snapshot_ts)
            merged_quotes = tuple(
                sorted(
                    tuple(replace(quote, snapshot_ts=merged_ts) for quote in incumbent.option_raw_quotes)
                    + tuple(replace(quote, snapshot_ts=merged_ts) for quote in snapshot.option_raw_quotes),
                    key=self._raw_quote_sort_key,
                )
            )
            snapshots_by_id[snapshot.snapshot_id] = HistoricalSnapshotInput(
                snapshot_id=snapshot.snapshot_id,
                snapshot_ts=merged_ts,
                market="SPX",
                option_raw_quotes=merged_quotes,
                future_quotes=(),
                historical_chart_points=historical_chart_points,
                source_artifact_ids=tuple(sorted(set(incumbent.source_artifact_ids + (source_artifact.artifact_id,)))),
            )

        snapshots = [
            HistoricalSnapshotInput(
                snapshot_id=snapshot.snapshot_id,
                snapshot_ts=snapshot.snapshot_ts,
                market=snapshot.market,
                option_raw_quotes=snapshot.option_raw_quotes,
                future_quotes=snapshot.future_quotes,
                historical_chart_points=snapshot.historical_chart_points,
                source_artifact_ids=tuple(sorted(source_ids_by_snapshot.get(snapshot.snapshot_id, []))),
            )
            for snapshot in snapshots_by_id.values()
        ]

        return self._build_study_from_snapshots(
            study_id=study_id,
            snapshots=tuple(sorted(snapshots, key=lambda item: item.snapshot_id)),
            source_artifacts=tuple(source_artifacts),
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            code_commit=code_commit,
        )

    def build_generic_csv_study_package(
        self,
        *,
        study_id: str,
        source_paths: Sequence[str | Path],
        source_label: str = "generic_csv",
        selector: str = "16:00",
        horizon_trading_days: int = 5,
        primary_budget: float = 0.25,
        code_commit: str = "free-generic-ingestion",
        historical_chart_points: tuple[ChartPoint, ...] = (),
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        snapshots: list[HistoricalSnapshotInput] = []
        source_artifacts: list[PublicSourceArtifact] = []
        selector_time = self._parse_selector_time(selector)
        seen_snapshot_ids: set[str] = set()

        for source_path in source_paths:
            resolved = Path(source_path).expanduser().resolve()
            snapshot = self._parse_generic_chain_csv(
                source_path=resolved,
                selector_time=selector_time,
                source_label=source_label,
                historical_chart_points=historical_chart_points,
            )
            if snapshot.snapshot_id in seen_snapshot_ids:
                raise ValueError(f"duplicate generic snapshot_id '{snapshot.snapshot_id}'")
            seen_snapshot_ids.add(snapshot.snapshot_id)
            source_artifact = self._build_source_artifact(
                study_id=study_id,
                source_type=f"free_chain_csv_{self._canonicalize_header(source_label)}",
                source_path=str(resolved),
                selector=selector,
                snapshot_ids=(snapshot.snapshot_id,),
                raw_row_count=len(snapshot.option_raw_quotes),
                selected_row_count=len(snapshot.option_raw_quotes),
            )
            snapshots.append(
                HistoricalSnapshotInput(
                    snapshot_id=snapshot.snapshot_id,
                    snapshot_ts=snapshot.snapshot_ts,
                    market="SPX",
                    option_raw_quotes=snapshot.option_raw_quotes,
                    future_quotes=(),
                    historical_chart_points=historical_chart_points,
                    source_artifact_ids=(source_artifact.artifact_id,),
                )
            )
            source_artifacts.append(source_artifact)

        return self._build_study_from_snapshots(
            study_id=study_id,
            snapshots=tuple(sorted(snapshots, key=lambda item: item.snapshot_id)),
            source_artifacts=tuple(source_artifacts),
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            code_commit=code_commit,
        )

    def cache_yahoo_current_snapshot(
        self,
        *,
        cache_id: str,
        symbol: str = "^SPX",
        expiration_limit: int | None = None,
        historical_chart_points: tuple[ChartPoint, ...] = (),
    ) -> YahooSnapshotCacheArtifact:
        ticker = self.yahoo_ticker_factory(symbol)
        expirations = tuple(str(value) for value in getattr(ticker, "options", ()) if value)
        if expiration_limit is not None:
            expirations = expirations[:expiration_limit]
        if not expirations:
            raise ValueError(f"no yahoo option expirations found for {symbol}")

        quote_payload = self._normalize_yahoo_quote_payload(ticker)
        price_hint = self._yahoo_price_hint(quote_payload)
        snapshot_ts = self._yahoo_snapshot_ts(quote_payload)
        snapshot_id = datetime.fromisoformat(snapshot_ts.replace("Z", "+00:00")).astimezone(NEW_YORK).date().isoformat()

        option_quotes: list[OptionRawQuote] = []
        raw_payloads: list[dict[str, Any]] = []
        csv_rows: list[dict[str, str]] = []

        for expiry in expirations:
            chain = ticker.option_chain(expiry)
            calls = self._frame_records(getattr(chain, "calls", None))
            puts = self._frame_records(getattr(chain, "puts", None))
            raw_payloads.append({"expiry": expiry, "calls": calls, "puts": puts})
            for option_type, records in (("C", calls), ("P", puts)):
                for record in records:
                    bid = self._coerce_float(record.get("bid"))
                    ask = self._coerce_float(record.get("ask"))
                    strike = self._coerce_float(record.get("strike"))
                    if bid is None or ask is None or strike is None or ask <= 0 or bid < 0 or ask < bid:
                        continue
                    contract = self._infer_occ_contract({"contractsymbol": record.get("contractSymbol") or ""})
                    volume = self._coerce_int(record.get("volume"))
                    open_interest = self._coerce_int(record.get("openInterest"))
                    last_price = self._coerce_float(record.get("lastPrice"))
                    option_quotes.append(
                        OptionRawQuote(
                            snapshot_ts=snapshot_ts,
                            source="yahoo_finance_live",
                            underlying="SPX",
                            option_type=option_type,
                            expiry=expiry,
                            strike=float(strike),
                            bid=float(bid),
                            ask=float(ask),
                            last=last_price,
                            volume=volume,
                            open_interest=open_interest,
                            quote_ts=snapshot_ts,
                            exchange="YAHOO_FINANCE",
                            contract_root=(None if contract is None else str(contract["root"])),
                            contract_symbol=None if record.get("contractSymbol") is None else str(record.get("contractSymbol")),
                            active_underlying_price=price_hint,
                        )
                    )
                    csv_rows.append(
                        {
                            "snapshot_ts": snapshot_ts,
                            "quote_ts": snapshot_ts,
                            "last_trade_date": "" if record.get("lastTradeDate") is None else str(record.get("lastTradeDate")),
                            "underlying_symbol": "^SPX",
                            "root": "" if contract is None else str(contract["root"]),
                            "contract_symbol": "" if record.get("contractSymbol") is None else str(record.get("contractSymbol")),
                            "expiration": expiry,
                            "strike": f"{float(strike):.6f}",
                            "option_type": option_type,
                            "bid": f"{float(bid):.6f}",
                            "ask": f"{float(ask):.6f}",
                            "last": "" if last_price is None else f"{float(last_price):.6f}",
                            "volume": "" if volume is None else str(volume),
                            "open_interest": "" if open_interest is None else str(open_interest),
                            "active_underlying_price": "" if price_hint is None else f"{float(price_hint):.6f}",
                        }
                    )

        if not option_quotes:
            raise ValueError(f"yahoo snapshot for {symbol} produced no valid bid/ask option rows")

        base = Path("free_ingestion") / cache_id / "yahoo_cache" / snapshot_id
        raw_payload_path = self.store.write_json(
            base / "raw_payload.json",
            {
                "symbol": symbol,
                "snapshot_id": snapshot_id,
                "snapshot_ts": snapshot_ts,
                "quote": quote_payload,
                "expirations": expirations,
                "chains": raw_payloads,
            },
        )
        canonical_csv_path = self._write_csv_rows(
            base / "canonical_chain.csv",
            tuple(csv_rows),
        )
        source_artifact = self._build_source_artifact(
            study_id=cache_id,
            source_type="yahoo_finance_live_chain",
            source_path=str(raw_payload_path),
            selector="live",
            snapshot_ids=(snapshot_id,),
            raw_row_count=len(csv_rows),
            selected_row_count=len(option_quotes),
        )
        snapshot_input = HistoricalSnapshotInput(
            snapshot_id=snapshot_id,
            snapshot_ts=snapshot_ts,
            market="SPX",
            option_raw_quotes=tuple(sorted(option_quotes, key=self._raw_quote_sort_key)),
            future_quotes=(),
            historical_chart_points=historical_chart_points,
            source_artifact_ids=(source_artifact.artifact_id,),
        )
        snapshot_input_path = self.store.write_json(base / "snapshot_input.json", snapshot_input)
        self.store.write_json(base / "source_artifact.json", source_artifact)
        artifact = YahooSnapshotCacheArtifact(
            artifact_id=stable_sha256(
                {
                    "cache_id": cache_id,
                    "snapshot_id": snapshot_id,
                    "source_artifact_id": source_artifact.artifact_id,
                    "quote_count": len(option_quotes),
                }
            ),
            cache_id=cache_id,
            snapshot_id=snapshot_id,
            snapshot_ts=snapshot_ts,
            raw_payload_path=str(raw_payload_path),
            canonical_csv_path=str(canonical_csv_path),
            snapshot_input_path=str(snapshot_input_path),
            source_artifact_id=source_artifact.artifact_id,
            outputs={
                "expiration_count": float(len(expirations)),
                "option_quote_count": float(len(option_quotes)),
                "price_hint": 0.0 if price_hint is None else float(price_hint),
            },
        )
        self.store.write_json(base / "cache_artifact.json", artifact)
        return artifact

    def build_yahoo_cached_study_package(
        self,
        *,
        study_id: str,
        cache_id: str,
        snapshot_ids: Sequence[str] | None = None,
        horizon_trading_days: int = 5,
        primary_budget: float = 0.25,
        code_commit: str = "free-yahoo-cached",
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        cache_root = self.store.resolve(Path("free_ingestion") / cache_id / "yahoo_cache")
        if not cache_root.exists():
            raise FileNotFoundError(cache_root)
        requested_ids = None if snapshot_ids is None else tuple(sorted({str(item) for item in snapshot_ids}))
        requested_set = None if requested_ids is None else set(requested_ids)
        snapshots: list[HistoricalSnapshotInput] = []
        source_artifacts: list[PublicSourceArtifact] = []
        for snapshot_dir in sorted(path for path in cache_root.iterdir() if path.is_dir()):
            if requested_set is not None and snapshot_dir.name not in requested_set:
                continue
            relative_dir = snapshot_dir.relative_to(self.store.root)
            snapshot_payload = self.store.read_json(relative_dir / "snapshot_input.json")
            source_payload = self.store.read_json(relative_dir / "source_artifact.json")
            snapshots.append(DeterministicHistoricalSPXStudyRunner._load_snapshot_input(snapshot_payload))
            source_artifacts.append(PublicSourceArtifact(**source_payload))
        if requested_ids is not None:
            discovered = {snapshot.snapshot_id for snapshot in snapshots}
            missing = tuple(snapshot_id for snapshot_id in requested_ids if snapshot_id not in discovered)
            if missing:
                raise FileNotFoundError(
                    f"yahoo cache '{cache_id}' is missing requested snapshot ids: {', '.join(missing)}"
                )
        return self._build_study_from_snapshots(
            study_id=study_id,
            snapshots=tuple(sorted(snapshots, key=lambda item: item.snapshot_id)),
            source_artifacts=tuple(source_artifacts),
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            code_commit=code_commit,
        )

    def _build_study_from_snapshots(
        self,
        *,
        study_id: str,
        snapshots: tuple[HistoricalSnapshotInput, ...],
        source_artifacts: tuple[PublicSourceArtifact, ...],
        horizon_trading_days: int,
        primary_budget: float,
        code_commit: str,
    ) -> tuple[HistoricalStudyManifest, PublicStudyPackageArtifact]:
        if len(snapshots) < 2:
            raise ValueError("study package requires at least two distinct dated snapshots")
        snapshot_ids = tuple(snapshot.snapshot_id for snapshot in snapshots)
        if len(set(snapshot_ids)) != len(snapshot_ids):
            raise ValueError("duplicate snapshot ids are not allowed in a study package")
        manifest = HistoricalStudyManifest(
            study_id=study_id,
            market="SPX",
            horizon_trading_days=horizon_trading_days,
            primary_budget=primary_budget,
            snapshot_ids=snapshot_ids,
            code_commit=code_commit,
        )
        package = self._persist_package(manifest=manifest, snapshots=snapshots, source_artifacts=source_artifacts)
        self.validate_study_package(package.manifest_path)
        return manifest, package

    def _parse_lean_quote_archive(
        self,
        *,
        source_path: Path,
        selector_time: time,
        universe_map: Mapping[str, Mapping[str, Any]],
        index_close_map: Mapping[str, float],
        historical_chart_points: tuple[ChartPoint, ...],
    ) -> HistoricalSnapshotInput:
        match = re.search(r"(\d{8})", source_path.name)
        if match is None:
            raise ValueError(f"unable to infer LEAN quote date from {source_path.name}")
        snapshot_date = self._parse_date(match.group(1))
        snapshot_id = snapshot_date.isoformat()
        selector_ms = ((selector_time.hour * 60 * 60) + (selector_time.minute * 60)) * 1000
        universe_payload = universe_map.get(snapshot_id, {})
        chain_map = universe_payload.get("chain", {})
        price_hint = self._coerce_float(universe_payload.get("underlying_close"))
        if price_hint is None:
            price_hint = index_close_map.get(snapshot_id)

        quotes: list[OptionRawQuote] = []
        selected_minute_ms: int | None = None
        with zipfile.ZipFile(source_path, "r") as archive:
            for member in sorted(archive.namelist()):
                if not member.lower().endswith(".csv"):
                    continue
                parsed = _LEAN_QUOTE_MEMBER.search(Path(member).name)
                if parsed is None:
                    continue
                selected = self._select_lean_member_row(archive=archive, member=member, selector_ms=selector_ms)
                if selected is None:
                    continue
                minute_ms, bid_close, ask_close = selected
                if ask_close <= 0 or bid_close < 0 or ask_close < bid_close:
                    continue
                expiry = self._parse_date(parsed.group("expiry")).isoformat()
                strike = float(int(parsed.group("strike")) / 10000.0)
                option_type = "C" if parsed.group("right").lower().startswith("call") else "P"
                chain_key = (expiry, strike, option_type)
                chain_record = chain_map.get(chain_key, {})
                snapshot_dt = datetime.combine(snapshot_date, time(0, 0), tzinfo=NEW_YORK).replace(
                    hour=minute_ms // 3600000,
                    minute=(minute_ms % 3600000) // 60000,
                )
                snapshot_ts = self._to_utc_iso(snapshot_dt)
                selected_minute_ms = minute_ms if selected_minute_ms is None else max(selected_minute_ms, minute_ms)
                quotes.append(
                    OptionRawQuote(
                        snapshot_ts=snapshot_ts,
                        source=f"lean_indexoption_minute:{source_path.name}",
                        underlying="SPX",
                        option_type=option_type,
                        expiry=expiry,
                        strike=strike,
                        bid=bid_close,
                        ask=ask_close,
                        last=(bid_close + ask_close) / 2.0,
                        volume=self._coerce_int(chain_record.get("volume")),
                        open_interest=self._coerce_int(chain_record.get("open_interest")),
                        quote_ts=snapshot_ts,
                        exchange="LEAN_ARCHIVE",
                        contract_root=parsed.group("root").upper(),
                        active_underlying_price=price_hint,
                    )
                )
        if not quotes:
            raise ValueError(f"LEAN quote archive {source_path} produced no valid SPX quotes")
        final_snapshot_dt = datetime.combine(snapshot_date, time(0, 0), tzinfo=NEW_YORK).replace(
            hour=(selected_minute_ms or selector_ms) // 3600000,
            minute=((selected_minute_ms or selector_ms) % 3600000) // 60000,
        )
        return HistoricalSnapshotInput(
            snapshot_id=snapshot_id,
            snapshot_ts=self._to_utc_iso(final_snapshot_dt),
            market="SPX",
            option_raw_quotes=tuple(sorted(quotes, key=self._raw_quote_sort_key)),
            future_quotes=(),
            historical_chart_points=historical_chart_points,
        )

    def _load_lean_universe(self, universe_paths: Sequence[str | Path]) -> dict[str, dict[str, Any]]:
        payload: dict[str, dict[str, Any]] = {}
        for source_path in universe_paths:
            resolved = Path(source_path).expanduser().resolve()
            snapshot_id = self._parse_date(resolved.stem).isoformat()
            existing = payload.setdefault(snapshot_id, {"underlying_close": None, "chain": {}})
            chain_map: dict[tuple[str, float, str], dict[str, Any]] = existing["chain"]
            underlying_close = self._coerce_float(existing.get("underlying_close"))
            with resolved.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    raise ValueError(f"LEAN universe file {resolved} has no header")
                reader.fieldnames = [field.lstrip("#") if field else "" for field in reader.fieldnames]
                for row in reader:
                    expiry = (row.get("expiry") or "").strip()
                    strike = (row.get("strike") or "").strip()
                    right = (row.get("right") or "").strip().upper()
                    if not expiry and not strike and not right:
                        close = self._coerce_float(row.get("close"))
                        if close is not None:
                            underlying_close = close
                        continue
                    if not expiry or not strike or right not in {"C", "P"}:
                        continue
                    chain_map[(self._parse_date(expiry).isoformat(), float(strike), right)] = {
                        "volume": self._coerce_int(row.get("volume")),
                        "open_interest": self._coerce_int(row.get("open_interest")),
                        "implied_volatility": self._coerce_float(row.get("implied_volatility")),
                    }
            if existing.get("underlying_close") is None and underlying_close is not None:
                existing["underlying_close"] = underlying_close
        return payload

    def _load_lean_index_daily(self, index_daily_path: str | Path) -> dict[str, float]:
        resolved = Path(index_daily_path).expanduser().resolve()
        closes: dict[str, float] = {}
        with zipfile.ZipFile(resolved, "r") as archive:
            members = tuple(name for name in archive.namelist() if name.lower().endswith(".csv"))
            if not members:
                raise ValueError(f"index archive {resolved} contains no csv member")
            with archive.open(members[0], "r") as handle:
                for raw_line in handle:
                    text = raw_line.decode("utf-8").strip()
                    if not text:
                        continue
                    fields = [item.strip() for item in text.split(",")]
                    if len(fields) < 5:
                        continue
                    snapshot_id = self._parse_date(fields[0].split()[0]).isoformat()
                    close = self._coerce_float(fields[4])
                    if close is not None:
                        closes[snapshot_id] = close
        return closes

    def _parse_generic_chain_csv(
        self,
        *,
        source_path: Path,
        selector_time: time,
        source_label: str,
        historical_chart_points: tuple[ChartPoint, ...],
    ) -> HistoricalSnapshotInput:
        rows = tuple(self._iter_csv_rows(source_path))
        if not rows:
            raise ValueError(f"generic chain file {source_path} contains no rows")
        snapshot_id = self._infer_snapshot_id(rows, source_path)
        snapshot_ts = self._infer_snapshot_ts(rows, snapshot_id, selector_time)
        quotes: list[OptionRawQuote] = []
        for row in rows:
            if not self._row_is_spx_like(row):
                continue
            contract = self._infer_occ_contract(row)
            option_type = (
                self._lookup(row, "option_type", "type", "right")
                or (None if contract is None else contract["type"])
            )
            expiry = (
                self._lookup(row, "expiration", "expiry", "expiration_date")
                or (None if contract is None else contract["expiry"])
            )
            strike_value = self._lookup(row, "strike", "strike_price")
            strike = self._coerce_float(strike_value)
            if strike is None and contract is not None:
                strike = float(contract["strike"])
            if option_type is None or expiry is None or strike is None:
                continue
            option_type = self._normalize_option_type(option_type)
            bid = self._coerce_float(self._lookup(row, "bid", "best_bid"))
            ask = self._coerce_float(self._lookup(row, "ask", "best_ask"))
            if bid is None or ask is None or ask <= 0 or bid < 0 or ask < bid:
                continue
            quote_ts = self._normalize_generic_timestamp(row, snapshot_ts)
            quotes.append(
                OptionRawQuote(
                    snapshot_ts=snapshot_ts,
                    source=f"{self._canonicalize_header(source_label)}:{source_path.name}",
                    underlying="SPX",
                    option_type=option_type,
                    expiry=self._parse_date(expiry).isoformat(),
                    strike=float(strike),
                    bid=float(bid),
                    ask=float(ask),
                    last=self._coerce_float(self._lookup(row, "last", "last_price", "mark", "mid")),
                    volume=self._coerce_int(self._lookup(row, "volume", "trade_volume")),
                    open_interest=self._coerce_int(self._lookup(row, "open_interest", "oi")),
                    quote_ts=quote_ts,
                    exchange=self._canonicalize_header(source_label).upper(),
                    contract_root=(
                        (self._lookup(row, "root", "contract_root") or (None if contract is None else str(contract["root"])))
                    ),
                    contract_symbol=self._lookup(row, "contractsymbol", "contract_symbol", "symbol", "option_symbol"),
                    underlying_bid=self._coerce_float(self._lookup(row, "underlying_bid", "index_bid")),
                    underlying_ask=self._coerce_float(self._lookup(row, "underlying_ask", "index_ask")),
                    active_underlying_price=self._coerce_float(
                        self._lookup(
                            row,
                            "active_underlying_price",
                            "underlying_price",
                            "index_spot",
                            "spot",
                            "regular_market_price",
                        )
                    ),
                )
            )
        if not quotes:
            raise ValueError(f"generic chain file {source_path} produced no valid SPX quotes")
        return HistoricalSnapshotInput(
            snapshot_id=snapshot_id,
            snapshot_ts=snapshot_ts,
            market="SPX",
            option_raw_quotes=tuple(sorted(quotes, key=self._raw_quote_sort_key)),
            future_quotes=(),
            historical_chart_points=historical_chart_points,
        )

    @staticmethod
    def _select_lean_member_row(*, archive: zipfile.ZipFile, member: str, selector_ms: int) -> tuple[int, float, float] | None:
        selected: tuple[int, float, float] | None = None
        with archive.open(member, "r") as handle:
            for raw_line in handle:
                text = raw_line.decode("utf-8").strip()
                if not text:
                    continue
                fields = [item.strip() for item in text.split(",")]
                if len(fields) < 10:
                    continue
                try:
                    minute_ms = int(fields[0])
                    bid_close = float(fields[4]) / 10000.0
                    ask_close = float(fields[9]) / 10000.0
                except ValueError:
                    continue
                if minute_ms > selector_ms:
                    break
                selected = (minute_ms, bid_close, ask_close)
        return selected

    @classmethod
    def _infer_snapshot_id(cls, rows: Sequence[Mapping[str, str]], source_path: Path) -> str:
        value = cls._lookup(rows[0], "quote_date", "date", "as_of_date", "snapshot_date")
        if value:
            return cls._parse_date(value).isoformat()
        match = re.search(r"(20\d{2}[01]\d[0-3]\d)", source_path.name)
        if match:
            return cls._parse_date(match.group(1)).isoformat()
        raise ValueError(f"unable to infer snapshot date for {source_path}")

    @classmethod
    def _infer_snapshot_ts(cls, rows: Sequence[Mapping[str, str]], snapshot_id: str, selector_time: time) -> str:
        quote_dt = cls._lookup(rows[0], "quote_datetime", "snapshot_ts", "timestamp", "as_of")
        if quote_dt:
            return cls._parse_datetime(quote_dt).astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        local_dt = datetime.combine(cls._parse_date(snapshot_id), selector_time, tzinfo=NEW_YORK)
        return cls._to_utc_iso(local_dt)

    @classmethod
    def _infer_occ_contract(cls, row: Mapping[str, str]) -> dict[str, str | float] | None:
        contract_symbol = cls._lookup(row, "contractsymbol", "contract_symbol", "symbol", "option_symbol")
        if contract_symbol is None:
            return None
        match = _OCC_OPTION.match(contract_symbol.strip().upper())
        if match is None:
            return None
        expiry_digits = match.group("expiry")
        expiry = datetime.strptime(expiry_digits, "%y%m%d").date().isoformat()
        strike = float(int(match.group("strike")) / 1000.0)
        return {"root": match.group("root").upper(), "expiry": expiry, "type": match.group("type").upper(), "strike": strike}

    @classmethod
    def _row_is_spx_like(cls, row: Mapping[str, str]) -> bool:
        if cls._row_is_spx(row):
            return True
        for candidate in ("symbol", "contractsymbol", "contract_symbol", "option_symbol"):
            value = cls._lookup(row, candidate)
            if not value:
                continue
            normalized = value.upper().replace(" ", "")
            if normalized.startswith("SPX") or normalized.startswith("SPXW") or normalized.startswith("^SPX"):
                return True
        return False

    @classmethod
    def _normalize_generic_timestamp(cls, row: Mapping[str, str], fallback: str) -> str:
        value = cls._lookup(row, "quote_datetime", "snapshot_ts", "timestamp", "lasttradedate", "last_trade_date")
        if not value:
            return fallback
        try:
            return cls._parse_datetime(value).astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except Exception:
            return fallback

    @staticmethod
    def _raw_quote_sort_key(quote: OptionRawQuote) -> tuple[str, float, str]:
        return (quote.expiry, float(quote.strike), quote.option_type)

    def _write_csv_rows(self, relative_path: Path, rows: tuple[Mapping[str, str], ...]) -> Path:
        path = self.store.resolve(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        headers: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for key in row:
                if key not in seen:
                    headers.append(str(key))
                    seen.add(str(key))
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        return path

    @classmethod
    def _frame_records(cls, frame: Any) -> list[dict[str, Any]]:
        if frame is None:
            return []
        records = frame.to_dict(orient="records")
        normalized: list[dict[str, Any]] = []
        for record in records:
            clean: dict[str, Any] = {}
            for key, value in record.items():
                if value is None:
                    clean[str(key)] = None
                elif hasattr(value, "isoformat"):
                    clean[str(key)] = value.isoformat()
                elif isinstance(value, float) and math.isnan(value):
                    clean[str(key)] = None
                else:
                    clean[str(key)] = value
            normalized.append(clean)
        return normalized

    @classmethod
    def _normalize_yahoo_quote_payload(cls, ticker: Any) -> Mapping[str, Any]:
        quote = {}
        if hasattr(ticker, "fast_info"):
            try:
                for key, value in dict(getattr(ticker, "fast_info")).items():
                    quote[str(key)] = None if (isinstance(value, float) and math.isnan(value)) else value
            except Exception:
                quote = {}
        if not quote:
            try:
                info = dict(getattr(ticker, "info"))
            except Exception:
                info = {}
            for key in ("regularMarketPrice", "bid", "ask", "regularMarketTime", "symbol"):
                if key in info:
                    quote[key] = info[key]
        return quote

    @classmethod
    def _yahoo_price_hint(cls, quote_payload: Mapping[str, Any]) -> float | None:
        for key in ("lastPrice", "regularMarketPrice", "previousClose"):
            value = cls._coerce_float(quote_payload.get(key))
            if value is not None and value > 0:
                return value
        return None

    @classmethod
    def _yahoo_snapshot_ts(cls, quote_payload: Mapping[str, Any]) -> str:
        timestamp = quote_payload.get("regularMarketTime")
        if timestamp is not None:
            try:
                parsed = datetime.fromtimestamp(float(timestamp), tz=UTC)
                return cls._to_utc_iso(parsed)
            except Exception:
                pass
        now = datetime.now(tz=NEW_YORK).astimezone(UTC)
        return cls._to_utc_iso(now)

    @classmethod
    def _normalize_yahoo_timestamp(cls, value: Any) -> str | None:
        if value is None:
            return None
        if hasattr(value, "to_pydatetime"):
            value = value.to_pydatetime()
        if isinstance(value, datetime):
            dt = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
            return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        text = str(value).strip()
        if not text:
            return None
        try:
            return cls._parse_datetime(text).astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except Exception:
            return None

    @staticmethod
    def _coerce_float(value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return None
        if isinstance(value, float):
            return None if math.isnan(value) else float(value)
        try:
            text = str(value).strip().replace(",", "")
            if text == "":
                return None
            parsed = float(text)
            return None if math.isnan(parsed) else parsed
        except Exception:
            return None

    @classmethod
    def _coerce_int(cls, value: Any) -> int | None:
        parsed = cls._coerce_float(value)
        if parsed is None:
            return None
        return int(parsed)
