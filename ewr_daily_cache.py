from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Daily append-only Yahoo SPX cache runner for EWR.",
    )
    parser.add_argument(
        "--artifact-root",
        default=str((PROJECT_ROOT / ".runtime" / "artifacts").resolve()),
        help="Artifact root used by the EWR cache, audit, and study pipeline.",
    )
    parser.add_argument(
        "--cache-id",
        default="yahoo-live-spx-daily",
        help="Append-only Yahoo cache identifier.",
    )
    parser.add_argument(
        "--study-id-prefix",
        default="yahoo-live-spx-daily-study",
        help="Prefix used when the scheduler triggers a real-data Yahoo study.",
    )
    parser.add_argument(
        "--symbol",
        default="^SPX",
        help="Yahoo Finance underlying symbol.",
    )
    parser.add_argument(
        "--expiration-limit",
        type=int,
        default=None,
        help="Optional cap on the number of expirations to cache.",
    )
    parser.add_argument(
        "--min-menu-instruments",
        type=int,
        default=15000,
        help="Minimum post-normalization menu count required for matched-pair pool eligibility.",
    )
    parser.add_argument(
        "--min-valid-snapshots",
        type=int,
        default=5,
        help="Minimum valid dated snapshots required before attempting a real-data Yahoo study.",
    )
    parser.add_argument(
        "--force-window",
        action="store_true",
        help="Bypass the 16:30 ET time gate for manual seeding or debugging.",
    )
    return parser


def main() -> None:
    from ewr.services.yahoo_daily_cache import YahooDailyCacheOrchestrator

    args = _build_parser().parse_args()
    orchestrator = YahooDailyCacheOrchestrator(
        artifact_root=args.artifact_root,
        cache_id=args.cache_id,
        study_id_prefix=args.study_id_prefix,
        symbol=args.symbol,
        expiration_limit=args.expiration_limit,
        min_menu_instruments=args.min_menu_instruments,
        min_valid_snapshots_for_study=args.min_valid_snapshots,
    )
    result = orchestrator.run_once(force_window=args.force_window)
    payload = {
        "run_artifact": result.run_artifact,
        "pool_artifact": result.pool_artifact,
        "study_attempt_artifact": result.study_attempt_artifact,
        "notification_artifact": result.notification_artifact,
        "event_artifact_path": result.event_artifact_path,
        "log_path": result.log_path,
    }
    print(json.dumps(payload, indent=2, sort_keys=True, default=lambda value: value.__dict__))


if __name__ == "__main__":
    main()
