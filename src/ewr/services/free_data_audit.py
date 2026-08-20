from __future__ import annotations

import csv
import json
import re
import zipfile
from collections import Counter
from dataclasses import asdict
from datetime import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from ewr.config import load_yaml
from ewr.contracts.study import HistoricalSnapshotInput
from ewr.registry.hash_utils import stable_sha256
from ewr.registry.store import JSONArtifactStore
from ewr.services.free_source_ingestion import DeterministicFreeSPXBridgeService
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.menu_compiler import DeterministicMenuCompiler
from ewr.services.surface_world import DeterministicSurfaceWorldEngine


class FreeDataAuditService:
    def __init__(
        self,
        artifact_root: str | Path,
        *,
        chart_config_path: str | Path = "configs/chart.yaml",
        constraint_config_path: str | Path = "configs/constraints.yaml",
    ) -> None:
        self.artifact_root = Path(artifact_root).resolve()
        self.store = JSONArtifactStore(self.artifact_root)
        self.chart_config = load_yaml(chart_config_path)
        self.constraint_config = load_yaml(constraint_config_path)
        self.bridge = DeterministicFreeSPXBridgeService(self.artifact_root)
        self.runner = DeterministicHistoricalSPXStudyRunner(self.artifact_root)

    def audit_lean_sources(
        self,
        *,
        audit_id: str,
        quote_archive_paths: Sequence[str | Path],
        universe_paths: Sequence[str | Path],
        index_daily_path: str | Path | None = None,
        selector: str = "15:59",
        historical_chart_points: tuple = (),
    ) -> dict[str, Any]:
        selector_time = self.bridge._parse_selector_time(selector)
        universe_map = self.bridge._load_lean_universe(universe_paths)
        index_close_map = self.bridge._load_lean_index_daily(index_daily_path) if index_daily_path else {}

        archive_details: list[dict[str, Any]] = []
        grouped: dict[str, list[HistoricalSnapshotInput]] = {}
        for source_path in quote_archive_paths:
            resolved = Path(source_path).expanduser().resolve()
            detail = self._audit_lean_archive(
                source_path=resolved,
                selector_time=selector_time,
                universe_map=universe_map,
                index_close_map=index_close_map,
                historical_chart_points=historical_chart_points,
            )
            archive_details.append(detail)
            if detail.get("snapshot") is not None:
                grouped.setdefault(str(detail["snapshot_id"]), []).append(detail["snapshot"])

        snapshot_summaries = [
            self._summarize_snapshot(
                snapshot_id=snapshot_id,
                snapshots=snapshots,
            )
            for snapshot_id, snapshots in sorted(grouped.items())
        ]
        payload = {
            "artifact_id": stable_sha256(
                {
                    "audit_id": audit_id,
                    "type": "lean_filter_audit",
                    "archives": [detail["source_path"] for detail in archive_details],
                    "snapshot_ids": [summary["snapshot_id"] for summary in snapshot_summaries],
                }
            ),
            "audit_id": audit_id,
            "audit_type": "lean_filter_audit",
            "selector": selector,
            "thresholds": self._thresholds_payload(),
            "archive_details": [
                {key: value for key, value in detail.items() if key != "snapshot"}
                for detail in archive_details
            ],
            "snapshot_summaries": snapshot_summaries,
        }
        out_dir = Path("audits") / audit_id
        json_path = self.store.write_json(out_dir / "lean_filter_audit.json", payload)
        markdown_path = self.store.write_text(out_dir / "lean_filter_audit.md", self._lean_markdown(payload))
        payload["json_path"] = str(json_path)
        payload["markdown_path"] = str(markdown_path)
        self.store.write_json(out_dir / "lean_filter_audit.json", payload)
        return payload

    def audit_yahoo_cache(
        self,
        *,
        audit_id: str,
        cache_id: str,
        snapshot_ids: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        cache_root = self.store.resolve(Path("free_ingestion") / cache_id / "yahoo_cache")
        if not cache_root.exists():
            raise FileNotFoundError(cache_root)
        requested_ids = None if snapshot_ids is None else {str(item) for item in snapshot_ids}
        snapshot_summaries = []
        for snapshot_dir in sorted(path for path in cache_root.iterdir() if path.is_dir()):
            if requested_ids is not None and snapshot_dir.name not in requested_ids:
                continue
            snapshot_payload = self.store.read_json(snapshot_dir.relative_to(self.store.root) / "snapshot_input.json")
            snapshot = self.runner._load_snapshot_input(snapshot_payload)
            summary = self._summarize_snapshot(snapshot.snapshot_id, [snapshot])
            summary["cache_snapshot_path"] = str(snapshot_dir.resolve())
            snapshot_summaries.append(summary)
        if not snapshot_summaries:
            requested = () if snapshot_ids is None else tuple(sorted(str(item) for item in snapshot_ids))
            raise ValueError(f"no yahoo cache snapshots matched audit selection for cache '{cache_id}': {requested}")

        payload = {
            "artifact_id": stable_sha256(
                {
                    "audit_id": audit_id,
                    "type": "yahoo_cache_audit",
                    "cache_id": cache_id,
                    "snapshot_ids": [summary["snapshot_id"] for summary in snapshot_summaries],
                }
            ),
            "audit_id": audit_id,
            "audit_type": "yahoo_cache_audit",
            "cache_id": cache_id,
            "requested_snapshot_ids": None if snapshot_ids is None else tuple(sorted(str(item) for item in snapshot_ids)),
            "thresholds": self._thresholds_payload(),
            "snapshot_summaries": snapshot_summaries,
            "study_candidate_ready": bool(
                len(snapshot_summaries) >= 5 and all(summary["menu_instrument_count"] >= 10 for summary in snapshot_summaries)
            ),
        }
        out_dir = Path("audits") / audit_id
        json_path = self.store.write_json(out_dir / "yahoo_cache_audit.json", payload)
        markdown_path = self.store.write_text(out_dir / "yahoo_cache_audit.md", self._yahoo_markdown(payload))
        payload["json_path"] = str(json_path)
        payload["markdown_path"] = str(markdown_path)
        self.store.write_json(out_dir / "yahoo_cache_audit.json", payload)
        return payload

    def write_generic_csv_template(self, *, template_id: str, output_root: str | Path | None = None) -> dict[str, str]:
        root = (
            Path(output_root).resolve()
            if output_root is not None
            else self.store.resolve(Path("free_templates") / template_id)
        )
        root.mkdir(parents=True, exist_ok=True)
        csv_path = root / "generic_spx_chain_template.csv"
        md_path = root / "generic_spx_chain_template.md"
        headers = [
            "quote_date",
            "quote_datetime",
            "underlying_symbol",
            "root",
            "contract_symbol",
            "expiration",
            "strike",
            "option_type",
            "bid",
            "ask",
            "last",
            "volume",
            "open_interest",
            "underlying_bid",
            "underlying_ask",
            "active_underlying_price",
        ]
        rows = [
            {
                "quote_date": "2025-04-03",
                "quote_datetime": "2025-04-03T20:00:00Z",
                "underlying_symbol": "^SPX",
                "root": "SPXW",
                "contract_symbol": "SPXW250404C05300000",
                "expiration": "2025-04-04",
                "strike": "5300",
                "option_type": "C",
                "bid": "41.20",
                "ask": "42.10",
                "last": "41.60",
                "volume": "825",
                "open_interest": "1540",
                "underlying_bid": "5298.10",
                "underlying_ask": "5298.90",
                "active_underlying_price": "5298.50",
            },
            {
                "quote_date": "2025-04-04",
                "quote_datetime": "2025-04-04T20:00:00Z",
                "underlying_symbol": "^SPX",
                "root": "SPXW",
                "contract_symbol": "SPXW250411P05050000",
                "expiration": "2025-04-11",
                "strike": "5050",
                "option_type": "P",
                "bid": "33.40",
                "ask": "34.20",
                "last": "33.90",
                "volume": "1210",
                "open_interest": "2315",
                "underlying_bid": "5073.40",
                "underlying_ask": "5074.10",
                "active_underlying_price": "5073.75",
            },
            {
                "quote_date": "2025-04-07",
                "quote_datetime": "2025-04-07T20:00:00Z",
                "underlying_symbol": "^SPX",
                "root": "SPX",
                "contract_symbol": "SPX250418C05250000",
                "expiration": "2025-04-18",
                "strike": "5250",
                "option_type": "C",
                "bid": "58.90",
                "ask": "60.10",
                "last": "59.55",
                "volume": "642",
                "open_interest": "4622",
                "underlying_bid": "5231.30",
                "underlying_ask": "5232.10",
                "active_underlying_price": "5231.70",
            },
        ]
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

        markdown = "\n".join(
            [
                "# Generic SPX CSV Template",
                "",
                "## Required fields",
                "- `quote_date` or a filename date",
                "- `underlying_symbol` with `^SPX` or `SPX`",
                "- Either `root` or `contract_symbol` / `option_symbol`",
                "- `expiration`, `strike`, `option_type`",
                "- `bid`, `ask`",
                "",
                "## Strongly preferred fields",
                "- `quote_datetime` for exact close/intraday alignment",
                "- `volume`, `open_interest`",
                "- `underlying_bid` and `underlying_ask`, or `active_underlying_price`",
                "",
                "## Forward-anchor rule",
                "- A run is admissible only if each snapshot has futures, underlying bid/ask, active underlying price, or matched call-put pairs for parity anchoring.",
                "",
                "## Expected operator",
                "- `ewr run-free-spx-generic-csv --artifact-root <root> --study-id <id> --source <csv1> <csv2> ... --source-label market_chameleon`",
                "",
                "## Notes",
                "- The parser accepts alternate column names such as `contractsymbol`, `contract_symbol`, `symbol`, `option_symbol`, `oi`, `trade_volume`, `last_price`, `mark`, and `spot`.",
                "- The template rows are examples only and must be replaced with real exports.",
                "",
            ]
        )
        md_path.write_text(markdown, encoding="utf-8")
        return {
            "template_root": str(root),
            "csv_path": str(csv_path),
            "markdown_path": str(md_path),
        }

    def _audit_lean_archive(
        self,
        *,
        source_path: Path,
        selector_time: time,
        universe_map: Mapping[str, Mapping[str, Any]],
        index_close_map: Mapping[str, float],
        historical_chart_points: tuple,
    ) -> dict[str, Any]:
        member_count = 0
        regex_match_count = 0
        selector_row_count = 0
        invalid_selected_quotes = 0
        pattern = re.compile(
            r"(?P<date>\d{8})_(?P<root>spx|spxw)_minute_quote_european_(?P<right>call|put)_(?P<strike>\d+)_(?P<expiry>\d{8})\.csv$",
            re.IGNORECASE,
        )
        with zipfile.ZipFile(source_path, "r") as archive:
            for member in archive.namelist():
                if not member.lower().endswith(".csv"):
                    continue
                member_count += 1
                if pattern.search(Path(member).name) is None:
                    continue
                regex_match_count += 1
                selected = self.bridge._select_lean_member_row(
                    archive=archive,
                    member=member,
                    selector_ms=((selector_time.hour * 3600) + (selector_time.minute * 60)) * 1000,
                )
                if selected is None:
                    continue
                selector_row_count += 1
                _, bid_close, ask_close = selected
                if ask_close <= 0 or bid_close < 0 or ask_close < bid_close:
                    invalid_selected_quotes += 1
        snapshot = self.bridge._parse_lean_quote_archive(
            source_path=source_path,
            selector_time=selector_time,
            universe_map=universe_map,
            index_close_map=index_close_map,
            historical_chart_points=historical_chart_points,
        )
        return {
            "source_path": str(source_path),
            "snapshot_id": snapshot.snapshot_id,
            "member_count": member_count,
            "regex_match_count": regex_match_count,
            "selector_row_count": selector_row_count,
            "invalid_selected_quotes": invalid_selected_quotes,
            "emitted_raw_quotes": len(snapshot.option_raw_quotes),
            "snapshot": snapshot,
        }

    def _summarize_snapshot(
        self,
        snapshot_id: str,
        snapshots: Sequence[HistoricalSnapshotInput],
    ) -> dict[str, Any]:
        merged_ts = max(snapshot.snapshot_ts for snapshot in snapshots)
        merged_quotes = []
        source_ids = []
        for snapshot in snapshots:
            source_ids.extend(snapshot.source_artifact_ids)
            merged_quotes.extend(
                {
                    **asdict(quote),
                    "snapshot_ts": merged_ts,
                }
                for quote in snapshot.option_raw_quotes
            )
        merged = HistoricalSnapshotInput(
            snapshot_id=snapshot_id,
            snapshot_ts=merged_ts,
            market="SPX",
            option_raw_quotes=tuple(
                self.runner._option_raw_quote_from_dict(payload)
                for payload in sorted(merged_quotes, key=lambda item: (str(item["expiry"]), float(item["strike"]), str(item["option_type"])))
            ),
            historical_chart_points=snapshots[0].historical_chart_points,
            source_artifact_ids=tuple(sorted(set(source_ids))),
        )
        normalized = self.runner._normalize_raw_snapshot(merged)
        menu = DeterministicMenuCompiler("SPX", self.chart_config["chart_version"]).compile_menu(normalized, ())
        surface_engine = DeterministicSurfaceWorldEngine(
            chart_config=self.chart_config,
            historical_chart_points=merged.historical_chart_points,
        )
        fit = surface_engine.fit_surface(normalized)
        local_world_nodes = tuple(
            node
            for node in surface_engine.build_world_nodes(fit)
            if node.layer == "local" and (node.metadata.get("axis") == "center" or node.metadata.get("radius") == "0.2500")
        )
        flag_counts = Counter()
        for quote in normalized:
            for flag in quote.quality_flags:
                flag_counts[flag] += 1
        dropped_counts = Counter(menu.dropped_instruments.values())
        root_counts = Counter((quote.contract_root or quote.underlying) for quote in normalized)
        expiry_counts = Counter(quote.expiry_bucket for quote in normalized if quote.long_eligible)
        return {
            "snapshot_id": snapshot_id,
            "snapshot_ts": merged.snapshot_ts,
            "archive_count": len(snapshots),
            "raw_quote_count": len(merged.option_raw_quotes),
            "long_eligible_count": sum(1 for quote in normalized if quote.long_eligible),
            "short_eligible_count": sum(1 for quote in normalized if quote.short_eligible),
            "ineligible_count": sum(1 for quote in normalized if not quote.long_eligible and not quote.short_eligible),
            "menu_instrument_count": len(menu.instruments),
            "fit_status": fit.fit_status,
            "under_resolved": self.runner._is_under_resolved_snapshot(fit, local_world_nodes),
            "quality_flag_counts": dict(sorted(flag_counts.items())),
            "dropped_reason_counts": dict(sorted(dropped_counts.items())),
            "root_counts": dict(sorted(root_counts.items())),
            "long_expiry_bucket_counts": dict(sorted(expiry_counts.items())),
            "source_artifact_count": len(merged.source_artifact_ids),
        }

    def _thresholds_payload(self) -> dict[str, Any]:
        eligibility = self.constraint_config["eligibility"]
        staleness = self.constraint_config["staleness"]
        return {
            "min_open_interest_for_shorts": int(eligibility["min_open_interest_for_shorts"]),
            "min_daily_volume_for_shorts": int(eligibility["min_daily_volume_for_shorts"]),
            "max_mid_width_pct_atm": float(eligibility["max_mid_width_pct_atm"]),
            "max_mid_width_pct_wings": float(eligibility["max_mid_width_pct_wings"]),
            "allow_long_only_wings": bool(eligibility["allow_long_only_wings"]),
            "max_snapshot_deviation_seconds": int(staleness["max_snapshot_deviation_seconds"]),
            "hard_dte_window": None,
        }

    @staticmethod
    def _lean_markdown(payload: Mapping[str, Any]) -> str:
        lines = [
            "# LEAN Filter Audit",
            "",
            "## Thresholds",
        ]
        lines.extend(f"- `{key}` = `{value}`" for key, value in payload["thresholds"].items())
        lines.extend(["", "## Snapshot summaries"])
        for summary in payload["snapshot_summaries"]:
            lines.extend(
                [
                    f"### {summary['snapshot_id']}",
                    f"- raw quotes: `{summary['raw_quote_count']}`",
                    f"- long eligible: `{summary['long_eligible_count']}`",
                    f"- short eligible: `{summary['short_eligible_count']}`",
                    f"- final menu: `{summary['menu_instrument_count']}`",
                    f"- fit status: `{summary['fit_status']}` | under_resolved=`{summary['under_resolved']}`",
                    f"- quality flags: `{json.dumps(summary['quality_flag_counts'], sort_keys=True)}`",
                    "",
                ]
            )
        lines.extend(["## Archive details"])
        for detail in payload["archive_details"]:
            lines.append(
                f"- `{detail['source_path']}` -> snapshot `{detail['snapshot_id']}` members `{detail['member_count']}` regex `{detail['regex_match_count']}` selector rows `{detail['selector_row_count']}` invalid selected `{detail['invalid_selected_quotes']}` emitted `{detail['emitted_raw_quotes']}`"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _yahoo_markdown(payload: Mapping[str, Any]) -> str:
        lines = [
            "# Yahoo Cache Audit",
            "",
            f"- cache id: `{payload['cache_id']}`",
            f"- study candidate ready: `{payload['study_candidate_ready']}`",
            "",
            "## Thresholds",
        ]
        lines.extend(f"- `{key}` = `{value}`" for key, value in payload["thresholds"].items())
        lines.extend(["", "## Snapshot summaries"])
        for summary in payload["snapshot_summaries"]:
            lines.extend(
                [
                    f"### {summary['snapshot_id']}",
                    f"- raw quotes: `{summary['raw_quote_count']}`",
                    f"- long eligible: `{summary['long_eligible_count']}`",
                    f"- short eligible: `{summary['short_eligible_count']}`",
                    f"- menu instruments: `{summary['menu_instrument_count']}`",
                    f"- quality flags: `{json.dumps(summary['quality_flag_counts'], sort_keys=True)}`",
                    "",
                ]
            )
        return "\n".join(lines) + "\n"
