from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from ewr.contracts.artifacts import (
    YahooDailyCachePoolArtifact,
    YahooDailyCacheRunArtifact,
    YahooDailyNotificationArtifact,
    YahooDailyStudyAttemptArtifact,
)
from ewr.registry.hash_utils import stable_sha256
from ewr.registry.store import JSONArtifactStore
from ewr.services.free_data_audit import FreeDataAuditService
from ewr.services.free_source_ingestion import DeterministicFreeSPXBridgeService
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner


NEW_YORK = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
TARGET_TIME = time(16, 30)


@dataclass(frozen=True)
class YahooDailyCacheExecution:
    run_artifact: YahooDailyCacheRunArtifact
    pool_artifact: YahooDailyCachePoolArtifact | None
    study_attempt_artifact: YahooDailyStudyAttemptArtifact | None
    notification_artifact: YahooDailyNotificationArtifact | None
    event_artifact_path: str
    log_path: str


def _observed_fixed_holiday(value: date) -> date:
    if value.weekday() == 5:
        return value - timedelta(days=1)
    if value.weekday() == 6:
        return value + timedelta(days=1)
    return value


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    current = date(year, month, 1)
    shift = (weekday - current.weekday()) % 7
    current += timedelta(days=shift + (occurrence - 1) * 7)
    return current


def _last_weekday(year: int, month: int, weekday: int) -> date:
    if month == 12:
        current = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        current = date(year, month + 1, 1) - timedelta(days=1)
    while current.weekday() != weekday:
        current -= timedelta(days=1)
    return current


def _easter_sunday(year: int) -> date:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    weekday_offset = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * weekday_offset) // 451
    month = (h + weekday_offset - 7 * m + 114) // 31
    day = ((h + weekday_offset - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def us_equity_holidays(year: int) -> set[date]:
    holidays = {
        _observed_fixed_holiday(date(year, 1, 1)),
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        _easter_sunday(year) - timedelta(days=2),
        _last_weekday(year, 5, 0),
        _observed_fixed_holiday(date(year, 6, 19)),
        _observed_fixed_holiday(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
        _observed_fixed_holiday(date(year, 12, 25)),
    }
    next_new_year_observed = _observed_fixed_holiday(date(year + 1, 1, 1))
    if next_new_year_observed.year == year:
        holidays.add(next_new_year_observed)
    return holidays


def is_us_equity_trading_day(value: date) -> bool:
    return value.weekday() < 5 and value not in us_equity_holidays(value.year)


class YahooDailyCacheOrchestrator:
    def __init__(
        self,
        artifact_root: str | Path,
        *,
        cache_id: str = "yahoo-live-spx-daily",
        study_id_prefix: str = "yahoo-live-spx-daily-study",
        symbol: str = "^SPX",
        expiration_limit: int | None = None,
        min_menu_instruments: int = 15000,
        min_valid_snapshots_for_study: int = 5,
        bridge_service: DeterministicFreeSPXBridgeService | None = None,
        audit_service: FreeDataAuditService | None = None,
        runner: DeterministicHistoricalSPXStudyRunner | None = None,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.artifact_root = Path(artifact_root).expanduser().resolve()
        self.store = JSONArtifactStore(self.artifact_root)
        self.cache_id = cache_id
        self.study_id_prefix = study_id_prefix
        self.symbol = symbol
        self.expiration_limit = expiration_limit
        self.min_menu_instruments = int(min_menu_instruments)
        self.min_valid_snapshots_for_study = int(min_valid_snapshots_for_study)
        self.bridge = bridge_service or DeterministicFreeSPXBridgeService(self.artifact_root)
        self.audit = audit_service or FreeDataAuditService(self.artifact_root)
        self.runner = runner or DeterministicHistoricalSPXStudyRunner(self.artifact_root)
        self.now_provider = now_provider or (lambda: datetime.now(UTC))

    @property
    def _daily_root(self) -> Path:
        return Path("free_ingestion") / self.cache_id / "daily_cache"

    @property
    def _cache_root(self) -> Path:
        return Path("free_ingestion") / self.cache_id / "yahoo_cache"

    @property
    def _log_path(self) -> Path:
        return self.artifact_root.parent / "cache_log.jsonl"

    def run_once(self, *, force_window: bool = False) -> YahooDailyCacheExecution:
        now = self.now_provider()
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        now_utc = now.astimezone(UTC)
        now_ny = now_utc.astimezone(NEW_YORK)
        event_ts = now_utc.isoformat().replace("+00:00", "Z")
        expected_snapshot_id = now_ny.date().isoformat()

        try:
            if not is_us_equity_trading_day(now_ny.date()):
                return self._finalize(
                    self._make_run_artifact(
                        event_ts=event_ts,
                        snapshot_id=expected_snapshot_id,
                        snapshot_ts=None,
                        status="skipped_non_trading_day",
                        message="US equity market is closed for the current New York date.",
                        cache_artifact_id=None,
                        audit_artifact_id=None,
                        raw_quote_count=0,
                        menu_instrument_count=0,
                        fit_status=None,
                        under_resolved=None,
                        root_counts={},
                        valid_for_pool=False,
                    ),
                    pool_artifact=self._rebuild_pool(event_ts),
                    study_attempt=None,
                    notification=None,
                )

            if not force_window and now_ny.time() < TARGET_TIME:
                return self._finalize(
                    self._make_run_artifact(
                        event_ts=event_ts,
                        snapshot_id=expected_snapshot_id,
                        snapshot_ts=None,
                        status="skipped_before_target_window",
                        message="Current New York time is before the 16:30 ET capture target.",
                        cache_artifact_id=None,
                        audit_artifact_id=None,
                        raw_quote_count=0,
                        menu_instrument_count=0,
                        fit_status=None,
                        under_resolved=None,
                        root_counts={},
                        valid_for_pool=False,
                    ),
                    pool_artifact=self._rebuild_pool(event_ts),
                    study_attempt=self._maybe_run_study(self._rebuild_pool(event_ts), event_ts),
                    notification=None,
                )

            snapshot_dir = self.store.resolve(self._cache_root / expected_snapshot_id)
            if snapshot_dir.exists():
                run_artifact = self._evaluate_existing_snapshot(snapshot_id=expected_snapshot_id, event_ts=event_ts)
            else:
                cache_artifact = self.bridge.cache_yahoo_current_snapshot(
                    cache_id=self.cache_id,
                    symbol=self.symbol,
                    expiration_limit=self.expiration_limit,
                )
                run_artifact = self._evaluate_snapshot_capture(
                    cache_artifact_payload=asdict(cache_artifact),
                    event_ts=event_ts,
                    expected_snapshot_id=expected_snapshot_id,
                )
        except Exception as exc:
            return self._finalize(
                self._make_run_artifact(
                    event_ts=event_ts,
                    snapshot_id=expected_snapshot_id,
                    snapshot_ts=None,
                    status="cache_run_failed",
                    message=f"{type(exc).__name__}: {exc}",
                    cache_artifact_id=None,
                    audit_artifact_id=None,
                    raw_quote_count=0,
                    menu_instrument_count=0,
                    fit_status=None,
                    under_resolved=None,
                    root_counts={},
                    valid_for_pool=False,
                ),
                pool_artifact=self._rebuild_pool(event_ts),
                study_attempt=None,
                notification=None,
            )

        pool_artifact = self._rebuild_pool(event_ts)
        study_attempt = self._maybe_run_study(pool_artifact, event_ts)
        notification = self._maybe_emit_notification(pool_artifact, study_attempt, event_ts)
        return self._finalize(run_artifact, pool_artifact=pool_artifact, study_attempt=study_attempt, notification=notification)

    def _evaluate_existing_snapshot(self, *, snapshot_id: str, event_ts: str) -> YahooDailyCacheRunArtifact:
        status_path = self.store.resolve(self._daily_root / "snapshot_status" / f"{snapshot_id}.json")
        if status_path.exists():
            payload = self.store.read_json(status_path.relative_to(self.store.root))
            return self._make_run_artifact(
                event_ts=event_ts,
                snapshot_id=snapshot_id,
                snapshot_ts=payload.get("snapshot_ts"),
                status="skipped_existing_snapshot",
                message="Snapshot already exists in the append-only Yahoo cache.",
                cache_artifact_id=payload.get("cache_artifact_id"),
                audit_artifact_id=payload.get("audit_artifact_id"),
                raw_quote_count=int(payload.get("raw_quote_count", 0)),
                menu_instrument_count=int(payload.get("menu_instrument_count", 0)),
                fit_status=payload.get("fit_status"),
                under_resolved=payload.get("under_resolved"),
                root_counts={str(key): int(value) for key, value in dict(payload.get("root_counts", {})).items()},
                valid_for_pool=bool(payload.get("valid_for_matched_pair_pool", False)),
            )

        cache_payload = self.store.read_json(self._cache_root / snapshot_id / "cache_artifact.json")
        return self._evaluate_snapshot_capture(
            cache_artifact_payload=cache_payload,
            event_ts=event_ts,
            expected_snapshot_id=snapshot_id,
            existing_snapshot=True,
        )

    def _evaluate_snapshot_capture(
        self,
        *,
        cache_artifact_payload: dict[str, Any],
        event_ts: str,
        expected_snapshot_id: str,
        existing_snapshot: bool = False,
    ) -> YahooDailyCacheRunArtifact:
        snapshot_id = str(cache_artifact_payload["snapshot_id"])
        audit_payload = self.audit.audit_yahoo_cache(
            audit_id=f"{self.cache_id}-{snapshot_id}",
            cache_id=self.cache_id,
            snapshot_ids=(snapshot_id,),
        )
        summary = audit_payload["snapshot_summaries"][0]
        valid_for_pool = (
            summary["menu_instrument_count"] >= self.min_menu_instruments
            and summary["fit_status"] != "UNDER_RESOLVED"
            and not bool(summary["under_resolved"])
            and snapshot_id == expected_snapshot_id
        )
        status = "captured_valid_snapshot" if valid_for_pool else "captured_invalid_snapshot"
        if existing_snapshot:
            status = "existing_snapshot_validated" if valid_for_pool else "existing_snapshot_invalidated"
        message = "Yahoo daily cache snapshot passed quality gates."
        if snapshot_id != expected_snapshot_id:
            message = f"Yahoo returned snapshot_id {snapshot_id} instead of expected New York date {expected_snapshot_id}."
        elif summary["fit_status"] == "UNDER_RESOLVED" or bool(summary["under_resolved"]):
            message = "Snapshot failed quality gates because fit status is UNDER_RESOLVED."
        elif summary["menu_instrument_count"] < self.min_menu_instruments:
            message = (
                f"Snapshot failed quality gates because menu instrument count {summary['menu_instrument_count']} "
                f"is below the minimum {self.min_menu_instruments}."
            )

        status_payload = {
            "artifact_id": stable_sha256(
                {
                    "cache_id": self.cache_id,
                    "snapshot_id": snapshot_id,
                    "cache_artifact_id": cache_artifact_payload["artifact_id"],
                    "audit_artifact_id": audit_payload["artifact_id"],
                    "valid_for_pool": valid_for_pool,
                }
            ),
            "cache_id": self.cache_id,
            "snapshot_id": snapshot_id,
            "snapshot_ts": cache_artifact_payload["snapshot_ts"],
            "cache_artifact_id": cache_artifact_payload["artifact_id"],
            "audit_artifact_id": audit_payload["artifact_id"],
            "raw_quote_count": int(summary["raw_quote_count"]),
            "menu_instrument_count": int(summary["menu_instrument_count"]),
            "fit_status": summary["fit_status"],
            "under_resolved": bool(summary["under_resolved"]),
            "root_counts": {str(key): int(value) for key, value in dict(summary["root_counts"]).items()},
            "valid_for_matched_pair_pool": valid_for_pool,
            "message": message,
            "audit_json_path": audit_payload["json_path"],
            "cache_artifact_path": str(
                self.store.resolve(self._cache_root / snapshot_id / "cache_artifact.json")
            ),
        }
        self.store.write_json(self._daily_root / "snapshot_status" / f"{snapshot_id}.json", status_payload)

        if not valid_for_pool:
            failure_payload = {
                "artifact_id": stable_sha256(
                    {
                        "cache_id": self.cache_id,
                        "snapshot_id": snapshot_id,
                        "reason": message,
                    }
                ),
                "cache_id": self.cache_id,
                "snapshot_id": snapshot_id,
                "event_ts": event_ts,
                "message": message,
                "source_artifact_ids": (cache_artifact_payload["artifact_id"], audit_payload["artifact_id"]),
                "outputs": {
                    "menu_instrument_count": float(summary["menu_instrument_count"]),
                    "raw_quote_count": float(summary["raw_quote_count"]),
                },
            }
            self.store.write_json(self._daily_root / "failure_artifacts" / f"{snapshot_id}.json", failure_payload)

        return self._make_run_artifact(
            event_ts=event_ts,
            snapshot_id=snapshot_id,
            snapshot_ts=str(cache_artifact_payload["snapshot_ts"]),
            status=status,
            message=message,
            cache_artifact_id=str(cache_artifact_payload["artifact_id"]),
            audit_artifact_id=str(audit_payload["artifact_id"]),
            raw_quote_count=int(summary["raw_quote_count"]),
            menu_instrument_count=int(summary["menu_instrument_count"]),
            fit_status=str(summary["fit_status"]),
            under_resolved=bool(summary["under_resolved"]),
            root_counts={str(key): int(value) for key, value in dict(summary["root_counts"]).items()},
            valid_for_pool=valid_for_pool,
        )

    def _rebuild_pool(self, event_ts: str) -> YahooDailyCachePoolArtifact:
        status_dir = self.store.resolve(self._daily_root / "snapshot_status")
        valid_snapshot_ids: list[str] = []
        invalid_snapshot_ids: list[str] = []
        if status_dir.exists():
            for path in sorted(status_dir.glob("*.json")):
                payload = self.store.read_json(path.relative_to(self.store.root))
                snapshot_id = str(payload["snapshot_id"])
                if bool(payload.get("valid_for_matched_pair_pool", False)):
                    valid_snapshot_ids.append(snapshot_id)
                else:
                    invalid_snapshot_ids.append(snapshot_id)
        artifact = YahooDailyCachePoolArtifact(
            artifact_id=stable_sha256(
                {
                    "cache_id": self.cache_id,
                    "valid_snapshot_ids": valid_snapshot_ids,
                    "invalid_snapshot_ids": invalid_snapshot_ids,
                }
            ),
            cache_id=self.cache_id,
            as_of_event_ts=event_ts,
            valid_snapshot_ids=tuple(valid_snapshot_ids),
            invalid_snapshot_ids=tuple(invalid_snapshot_ids),
            outputs={
                "valid_snapshot_count": float(len(valid_snapshot_ids)),
                "invalid_snapshot_count": float(len(invalid_snapshot_ids)),
            },
        )
        self.store.write_json(self._daily_root / "valid_snapshot_pool.json", artifact)
        return artifact

    def _maybe_run_study(
        self,
        pool_artifact: YahooDailyCachePoolArtifact,
        event_ts: str,
    ) -> YahooDailyStudyAttemptArtifact | None:
        valid_snapshot_ids = tuple(pool_artifact.valid_snapshot_ids)
        if len(valid_snapshot_ids) < self.min_valid_snapshots_for_study:
            return None
        pool_hash = stable_sha256({"cache_id": self.cache_id, "snapshot_ids": valid_snapshot_ids})
        attempt_path = self._daily_root / "study_attempts" / f"{pool_hash}.json"
        resolved_attempt_path = self.store.resolve(attempt_path)
        if resolved_attempt_path.exists():
            payload = self.store.read_json(attempt_path)
            return YahooDailyStudyAttemptArtifact(**payload)

        study_id = f"{self.study_id_prefix}-{valid_snapshot_ids[-1].replace('-', '')}-{pool_hash[:12]}"
        _, package = self.bridge.build_yahoo_cached_study_package(
            study_id=study_id,
            cache_id=self.cache_id,
            snapshot_ids=valid_snapshot_ids,
            code_commit="free-yahoo-cached-daily",
        )
        validation = self.bridge.validate_study_package(package.manifest_path)
        flagship, export, _ = self.runner.materialize_from_input_manifest(package.manifest_path)
        hard_fail_count = int(flagship.summary_metrics.get("hard_fail_count", 0.0))
        matched_pair_count = len(flagship.matched_pairs)
        artifact = YahooDailyStudyAttemptArtifact(
            artifact_id=stable_sha256(
                {
                    "cache_id": self.cache_id,
                    "pool_hash": pool_hash,
                    "study_id": study_id,
                    "snapshot_ids": valid_snapshot_ids,
                }
            ),
            cache_id=self.cache_id,
            study_id=study_id,
            event_ts=event_ts,
            snapshot_ids=valid_snapshot_ids,
            pool_hash=pool_hash,
            manifest_path=package.manifest_path,
            flagship_artifact_id=flagship.artifact_id,
            study_export_artifact_id=export.artifact_id,
            pass_flag=bool(flagship.pass_flag),
            matched_pair_count=matched_pair_count,
            hard_fail_count=hard_fail_count,
            outputs={
                "valid_snapshot_count": float(len(valid_snapshot_ids)),
                "validation_pass_flag": float(1 if validation.pass_flag else 0),
                "max_ewr_divergence": float(flagship.summary_metrics.get("max_ewr_divergence", 0.0)),
                "max_excess_divergence": float(flagship.summary_metrics.get("max_excess_divergence", 0.0)),
            },
        )
        self.store.write_json(attempt_path, artifact)
        self._append_log(
            {
                "event_ts": event_ts,
                "cache_id": self.cache_id,
                "status": "study_attempt_completed",
                "study_id": study_id,
                "snapshot_ids": valid_snapshot_ids,
                "matched_pair_count": matched_pair_count,
                "hard_fail_count": hard_fail_count,
                "pass_flag": flagship.pass_flag,
                "artifact_id": artifact.artifact_id,
            }
        )
        return artifact

    def _maybe_emit_notification(
        self,
        pool_artifact: YahooDailyCachePoolArtifact,
        study_attempt: YahooDailyStudyAttemptArtifact | None,
        event_ts: str,
    ) -> YahooDailyNotificationArtifact | None:
        if study_attempt is None:
            return None
        threshold_reached = study_attempt.matched_pair_count >= 3 and study_attempt.hard_fail_count == 0
        if not threshold_reached:
            return None
        notification_path = self._daily_root / "notifications" / f"{study_attempt.pool_hash}.json"
        resolved = self.store.resolve(notification_path)
        if resolved.exists():
            payload = self.store.read_json(notification_path)
            return YahooDailyNotificationArtifact(**payload)
        message = (
            "Real-data Yahoo flagship threshold reached: matched_pairs >= 3 and hard_fails = 0. "
            f"matched_pairs={study_attempt.matched_pair_count}, hard_fails={study_attempt.hard_fail_count}."
        )
        artifact = YahooDailyNotificationArtifact(
            artifact_id=stable_sha256(
                {
                    "cache_id": self.cache_id,
                    "pool_hash": study_attempt.pool_hash,
                    "matched_pair_count": study_attempt.matched_pair_count,
                    "hard_fail_count": study_attempt.hard_fail_count,
                }
            ),
            cache_id=self.cache_id,
            event_ts=event_ts,
            pool_hash=study_attempt.pool_hash,
            snapshot_ids=pool_artifact.valid_snapshot_ids,
            message=message,
            threshold_reached=True,
            outputs={
                "matched_pair_count": float(study_attempt.matched_pair_count),
                "hard_fail_count": float(study_attempt.hard_fail_count),
            },
        )
        self.store.write_json(notification_path, artifact)
        self._append_log(
            {
                "event_ts": event_ts,
                "cache_id": self.cache_id,
                "status": "real_flagship_threshold_reached",
                "message": message,
                "snapshot_ids": pool_artifact.valid_snapshot_ids,
                "artifact_id": artifact.artifact_id,
            }
        )
        return artifact

    def _finalize(
        self,
        run_artifact: YahooDailyCacheRunArtifact,
        *,
        pool_artifact: YahooDailyCachePoolArtifact | None,
        study_attempt: YahooDailyStudyAttemptArtifact | None,
        notification: YahooDailyNotificationArtifact | None,
    ) -> YahooDailyCacheExecution:
        event_filename = f"{self._safe_stamp(run_artifact.event_ts)}_{run_artifact.status}.json"
        event_path = self.store.write_json(self._daily_root / "events" / event_filename, run_artifact)
        self._append_log(
            {
                "event_ts": run_artifact.event_ts,
                "cache_id": run_artifact.cache_id,
                "snapshot_id": run_artifact.snapshot_id,
                "snapshot_ts": run_artifact.snapshot_ts,
                "status": run_artifact.status,
                "message": run_artifact.message,
                "menu_instrument_count": run_artifact.menu_instrument_count,
                "raw_quote_count": run_artifact.raw_quote_count,
                "fit_status": run_artifact.fit_status,
                "under_resolved": run_artifact.under_resolved,
                "root_counts": dict(run_artifact.root_counts),
                "valid_for_matched_pair_pool": run_artifact.valid_for_matched_pair_pool,
                "artifact_id": run_artifact.artifact_id,
            }
        )
        return YahooDailyCacheExecution(
            run_artifact=run_artifact,
            pool_artifact=pool_artifact,
            study_attempt_artifact=study_attempt,
            notification_artifact=notification,
            event_artifact_path=str(event_path),
            log_path=str(self._log_path),
        )

    def _make_run_artifact(
        self,
        *,
        event_ts: str,
        snapshot_id: str | None,
        snapshot_ts: str | None,
        status: str,
        message: str,
        cache_artifact_id: str | None,
        audit_artifact_id: str | None,
        raw_quote_count: int,
        menu_instrument_count: int,
        fit_status: str | None,
        under_resolved: bool | None,
        root_counts: dict[str, int],
        valid_for_pool: bool,
    ) -> YahooDailyCacheRunArtifact:
        return YahooDailyCacheRunArtifact(
            artifact_id=stable_sha256(
                {
                    "cache_id": self.cache_id,
                    "event_ts": event_ts,
                    "snapshot_id": snapshot_id,
                    "status": status,
                    "cache_artifact_id": cache_artifact_id,
                    "audit_artifact_id": audit_artifact_id,
                    "menu_instrument_count": menu_instrument_count,
                }
            ),
            cache_id=self.cache_id,
            event_ts=event_ts,
            snapshot_id=snapshot_id,
            snapshot_ts=snapshot_ts,
            status=status,
            message=message,
            cache_artifact_id=cache_artifact_id,
            audit_artifact_id=audit_artifact_id,
            raw_quote_count=raw_quote_count,
            menu_instrument_count=menu_instrument_count,
            fit_status=fit_status,
            under_resolved=under_resolved,
            root_counts=root_counts,
            valid_for_matched_pair_pool=valid_for_pool,
            outputs={
                "raw_quote_count": float(raw_quote_count),
                "menu_instrument_count": float(menu_instrument_count),
                "root_count_total": float(sum(root_counts.values())),
            },
        )

    def _append_log(self, payload: dict[str, Any]) -> None:
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, sort_keys=True) + "\n")

    @staticmethod
    def _safe_stamp(value: str) -> str:
        return value.replace(":", "-").replace("+", "_")
