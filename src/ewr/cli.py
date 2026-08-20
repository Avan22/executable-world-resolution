from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

import uvicorn

from ewr.figures.book import FigureBookBuilder
from ewr.reports.free_data_advancement_report import FreeDataAdvancementReportBuilder
from ewr.registry.manifest import RunIdentity
from ewr.reports.free_source_structural_report import FreeSourceStructuralReportBuilder
from ewr.reports.master_dossier import MasterDossierBuilder
from ewr.reports.mvp_report import MVPReportBuilder
from ewr.reports.paper_skeleton import PaperSkeletonBuilder
from ewr.reports.production_report import ProductionReportBuilder
from ewr.services.demo_study import SyntheticPublicStudyBuilder
from ewr.services.free_data_audit import FreeDataAuditService
from ewr.services.free_source_ingestion import DeterministicFreeSPXBridgeService
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService
from ewr.services.stress_study import StressRegimeSyntheticStudyBuilder
from ewr.webapp import create_app


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="EWR deterministic production CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    identity = subparsers.add_parser("run-identity", help="Build a deterministic run identity fingerprint.")
    identity.add_argument("--timestamp", required=True)
    identity.add_argument("--market", required=True)
    identity.add_argument("--horizon", required=True, type=int)
    identity.add_argument("--quote-hash", required=True)
    identity.add_argument("--menu-hash", required=True)
    identity.add_argument("--chart-version", required=True)
    identity.add_argument("--payoff-engine-version", required=True)
    identity.add_argument("--constraint-hash", required=True)
    identity.add_argument("--solver-config-version", required=True)
    identity.add_argument("--code-commit", required=True)

    ingest_eod = subparsers.add_parser(
        "ingest-public-spx-eod",
        help="Package official public SPX EOD Summary files into deterministic study inputs.",
    )
    ingest_eod.add_argument("--artifact-root", required=True)
    ingest_eod.add_argument("--study-id", required=True)
    ingest_eod.add_argument("--source", required=True, nargs="+")
    ingest_eod.add_argument("--selector", choices=("1545", "eod"), default="1545")
    ingest_eod.add_argument("--horizon", type=int, default=5)
    ingest_eod.add_argument("--primary-budget", type=float, default=0.25)
    ingest_eod.add_argument("--code-commit", default="public-ingestion")
    ingest_eod.add_argument("--future-sidecar", nargs="*", default=[])
    ingest_eod.add_argument("--chart-history", default=None)

    ingest_intervals = subparsers.add_parser(
        "ingest-public-spx-intervals",
        help="Package official public SPX interval quote files into deterministic study inputs.",
    )
    ingest_intervals.add_argument("--artifact-root", required=True)
    ingest_intervals.add_argument("--study-id", required=True)
    ingest_intervals.add_argument("--source", required=True, nargs="+")
    ingest_intervals.add_argument("--selector", default="16:00")
    ingest_intervals.add_argument("--horizon", type=int, default=5)
    ingest_intervals.add_argument("--primary-budget", type=float, default=0.25)
    ingest_intervals.add_argument("--code-commit", default="public-ingestion")
    ingest_intervals.add_argument("--future-sidecar", nargs="*", default=[])
    ingest_intervals.add_argument("--chart-history", default=None)

    ingest_free_lean = subparsers.add_parser(
        "ingest-free-spx-lean",
        help="Package local LEAN/QuantConnect-style SPX minute archives into deterministic study inputs.",
    )
    ingest_free_lean.add_argument("--artifact-root", required=True)
    ingest_free_lean.add_argument("--study-id", required=True)
    ingest_free_lean.add_argument("--quote-archive", required=True, nargs="+")
    ingest_free_lean.add_argument("--universe", required=True, nargs="+")
    ingest_free_lean.add_argument("--index-daily", default=None)
    ingest_free_lean.add_argument("--selector", default="15:59")
    ingest_free_lean.add_argument("--horizon", type=int, default=5)
    ingest_free_lean.add_argument("--primary-budget", type=float, default=0.25)
    ingest_free_lean.add_argument("--code-commit", default="free-lean-ingestion")
    ingest_free_lean.add_argument("--chart-history", default=None)

    ingest_free_csv = subparsers.add_parser(
        "ingest-free-spx-generic-csv",
        help="Package manual SPX chain CSV exports from non-Cboe sources into deterministic study inputs.",
    )
    ingest_free_csv.add_argument("--artifact-root", required=True)
    ingest_free_csv.add_argument("--study-id", required=True)
    ingest_free_csv.add_argument("--source", required=True, nargs="+")
    ingest_free_csv.add_argument("--source-label", default="generic_csv")
    ingest_free_csv.add_argument("--selector", default="16:00")
    ingest_free_csv.add_argument("--horizon", type=int, default=5)
    ingest_free_csv.add_argument("--primary-budget", type=float, default=0.25)
    ingest_free_csv.add_argument("--code-commit", default="free-generic-ingestion")
    ingest_free_csv.add_argument("--chart-history", default=None)

    cache_yahoo = subparsers.add_parser(
        "cache-yahoo-spx",
        help="Fetch the current Yahoo Finance SPX chain and persist it as a deterministic replayable cache artifact.",
    )
    cache_yahoo.add_argument("--artifact-root", required=True)
    cache_yahoo.add_argument("--cache-id", required=True)
    cache_yahoo.add_argument("--symbol", default="^SPX")
    cache_yahoo.add_argument("--expiration-limit", type=int, default=None)
    cache_yahoo.add_argument("--chart-history", default=None)

    ingest_yahoo = subparsers.add_parser(
        "ingest-yahoo-cached-spx",
        help="Build a deterministic study package from two or more persisted Yahoo cache snapshots.",
    )
    ingest_yahoo.add_argument("--artifact-root", required=True)
    ingest_yahoo.add_argument("--study-id", required=True)
    ingest_yahoo.add_argument("--cache-id", required=True)
    ingest_yahoo.add_argument("--horizon", type=int, default=5)
    ingest_yahoo.add_argument("--primary-budget", type=float, default=0.25)
    ingest_yahoo.add_argument("--code-commit", default="free-yahoo-cached")
    ingest_yahoo.add_argument("--snapshot-id", nargs="*", default=None)

    run_public = subparsers.add_parser(
        "run-public-study",
        help="Run the historical EWR study from a persisted public-input manifest.",
    )
    run_public.add_argument("--artifact-root", required=True)
    run_public.add_argument("--manifest-path", required=True)

    demo_study = subparsers.add_parser(
        "build-demo-study",
        help="Create a deterministic synthetic public SPX study package and run the full study.",
    )
    demo_study.add_argument("--artifact-root", required=True)
    demo_study.add_argument("--study-id", default="ewr-demo-public")

    figure_book = subparsers.add_parser(
        "build-figure-book",
        help="Render the deterministic EWR figure suite and compiled figure-book PDF from a persisted study.",
    )
    figure_book.add_argument("--artifact-root", required=True)
    figure_book.add_argument("--study-id", required=True)
    figure_book.add_argument("--output-root", default=None)

    demo_figure_book = subparsers.add_parser(
        "build-demo-figure-book",
        help="Create the deterministic demo study and immediately render the full figure book.",
    )
    demo_figure_book.add_argument("--artifact-root", required=True)
    demo_figure_book.add_argument("--study-id", default="ewr-demo-public")
    demo_figure_book.add_argument("--output-root", default=None)

    report = subparsers.add_parser(
        "build-production-report",
        help="Render the deterministic EWR production report PDF and markdown companion from a persisted study.",
    )
    report.add_argument("--artifact-root", required=True)
    report.add_argument("--study-id", required=True)
    report.add_argument("--output-root", default=None)

    demo_report = subparsers.add_parser(
        "build-demo-production-report",
        help="Create the deterministic demo study, figure book, and production report in one command.",
    )
    demo_report.add_argument("--artifact-root", required=True)
    demo_report.add_argument("--study-id", default="ewr-demo-public")
    demo_report.add_argument("--output-root", default=None)

    validate_public = subparsers.add_parser(
        "validate-public-package",
        help="Validate a persisted public-input study package before or after running the study.",
    )
    validate_public.add_argument("--artifact-root", required=True)
    validate_public.add_argument("--manifest-path", required=True)

    run_eod = subparsers.add_parser(
        "run-public-spx-eod",
        help="Discover, package, validate, and run an SPX EOD public study in one command.",
    )
    run_eod.add_argument("--artifact-root", required=True)
    run_eod.add_argument("--study-id", required=True)
    run_eod.add_argument("--source", required=True, nargs="+")
    run_eod.add_argument("--selector", choices=("1545", "eod"), default="1545")
    run_eod.add_argument("--horizon", type=int, default=5)
    run_eod.add_argument("--primary-budget", type=float, default=0.25)
    run_eod.add_argument("--code-commit", default="public-ingestion")
    run_eod.add_argument("--future-sidecar", nargs="*", default=[])
    run_eod.add_argument("--chart-history", default=None)

    run_intervals = subparsers.add_parser(
        "run-public-spx-intervals",
        help="Discover, package, validate, and run an SPX interval public study in one command.",
    )
    run_intervals.add_argument("--artifact-root", required=True)
    run_intervals.add_argument("--study-id", required=True)
    run_intervals.add_argument("--source", required=True, nargs="+")
    run_intervals.add_argument("--selector", default="16:00")
    run_intervals.add_argument("--horizon", type=int, default=5)
    run_intervals.add_argument("--primary-budget", type=float, default=0.25)
    run_intervals.add_argument("--code-commit", default="public-ingestion")
    run_intervals.add_argument("--future-sidecar", nargs="*", default=[])
    run_intervals.add_argument("--chart-history", default=None)

    run_free_lean = subparsers.add_parser(
        "run-free-spx-lean",
        help="Discover, package, validate, and run a free-data study from LEAN SPX minute archives.",
    )
    run_free_lean.add_argument("--artifact-root", required=True)
    run_free_lean.add_argument("--study-id", required=True)
    run_free_lean.add_argument("--quote-archive", required=True, nargs="+")
    run_free_lean.add_argument("--universe", required=True, nargs="+")
    run_free_lean.add_argument("--index-daily", default=None)
    run_free_lean.add_argument("--selector", default="15:59")
    run_free_lean.add_argument("--horizon", type=int, default=5)
    run_free_lean.add_argument("--primary-budget", type=float, default=0.25)
    run_free_lean.add_argument("--code-commit", default="free-lean-ingestion")
    run_free_lean.add_argument("--chart-history", default=None)

    run_free_csv = subparsers.add_parser(
        "run-free-spx-generic-csv",
        help="Discover, package, validate, and run a free-data study from manual SPX chain CSV exports.",
    )
    run_free_csv.add_argument("--artifact-root", required=True)
    run_free_csv.add_argument("--study-id", required=True)
    run_free_csv.add_argument("--source", required=True, nargs="+")
    run_free_csv.add_argument("--source-label", default="generic_csv")
    run_free_csv.add_argument("--selector", default="16:00")
    run_free_csv.add_argument("--horizon", type=int, default=5)
    run_free_csv.add_argument("--primary-budget", type=float, default=0.25)
    run_free_csv.add_argument("--code-commit", default="free-generic-ingestion")
    run_free_csv.add_argument("--chart-history", default=None)

    run_yahoo = subparsers.add_parser(
        "run-yahoo-cached-spx",
        help="Build and run a study from cached Yahoo SPX snapshots.",
    )
    run_yahoo.add_argument("--artifact-root", required=True)
    run_yahoo.add_argument("--study-id", required=True)
    run_yahoo.add_argument("--cache-id", required=True)
    run_yahoo.add_argument("--horizon", type=int, default=5)
    run_yahoo.add_argument("--primary-budget", type=float, default=0.25)
    run_yahoo.add_argument("--code-commit", default="free-yahoo-cached")
    run_yahoo.add_argument("--snapshot-id", nargs="*", default=None)

    free_report = subparsers.add_parser(
        "build-free-source-report",
        help="Render the structural free-source report for a persisted study and optional Yahoo cache set.",
    )
    free_report.add_argument("--artifact-root", required=True)
    free_report.add_argument("--study-id", required=True)
    free_report.add_argument("--cache-id", default=None)
    free_report.add_argument("--output-root", default=None)

    master_dossier = subparsers.add_parser(
        "build-master-dossier",
        help="Render the complete EWR master dossier PDF across all persisted studies or a chosen subset.",
    )
    master_dossier.add_argument("--artifact-root", required=True)
    master_dossier.add_argument("--study-id", nargs="*", default=None)
    master_dossier.add_argument("--flagship-study-id", default=None)
    master_dossier.add_argument("--output-root", default=None)

    mvp_report = subparsers.add_parser(
        "build-mvp-report",
        help="Render the MVP report summarizing what was used, what happened, and why.",
    )
    mvp_report.add_argument("--artifact-root", required=True)
    mvp_report.add_argument("--study-id", nargs="*", default=None)
    mvp_report.add_argument("--output-root", default=None)

    audit_free = subparsers.add_parser(
        "audit-free-source-paths",
        help="Audit free-source filter attrition for LEAN archives and Yahoo cache snapshots.",
    )
    audit_free.add_argument("--artifact-root", required=True)
    audit_free.add_argument("--audit-id", required=True)
    audit_free.add_argument("--quote-archive", nargs="*", default=[])
    audit_free.add_argument("--universe", nargs="*", default=[])
    audit_free.add_argument("--index-daily", default=None)
    audit_free.add_argument("--selector", default="15:59")
    audit_free.add_argument("--cache-id", default=None)
    audit_free.add_argument("--chart-history", default=None)

    stress_study = subparsers.add_parser(
        "build-stress-study",
        help="Build the longer synthetic stress-regime study spanning March 2020 and April 2025 windows.",
    )
    stress_study.add_argument("--artifact-root", required=True)
    stress_study.add_argument("--study-id", default="ewr-synthetic-stress-2020-2025")

    paper_skeleton = subparsers.add_parser(
        "build-paper-skeleton",
        help="Write the SSRN paper skeleton with section headers, claims, and figure assignments.",
    )
    paper_skeleton.add_argument("--artifact-root", required=True)
    paper_skeleton.add_argument("--study-id", required=True)
    paper_skeleton.add_argument("--real-study-id", nargs="*", default=[])
    paper_skeleton.add_argument("--output-root", default=None)

    free_data_report = subparsers.add_parser(
        "build-free-data-advancement-report",
        help="Compile the free-data audit, stress-study result, and paper skeleton into a report PDF.",
    )
    free_data_report.add_argument("--artifact-root", required=True)
    free_data_report.add_argument("--study-id", required=True)
    free_data_report.add_argument("--lean-audit-path", required=True)
    free_data_report.add_argument("--yahoo-audit-path", required=True)
    free_data_report.add_argument("--template-markdown-path", required=True)
    free_data_report.add_argument("--paper-skeleton-path", required=True)
    free_data_report.add_argument("--real-study-id", nargs="*", default=[])
    free_data_report.add_argument("--output-root", default=None)

    serve_web = subparsers.add_parser(
        "serve-web",
        help="Launch the local EWR website for uploading files, running studies, and reading outputs.",
    )
    serve_web.add_argument("--artifact-root", required=True)
    serve_web.add_argument("--host", default="127.0.0.1")
    serve_web.add_argument("--port", type=int, default=8000)
    serve_web.add_argument("--reload", action="store_true")

    return parser


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _run_identity(args: argparse.Namespace) -> None:
    identity = RunIdentity(
        timestamp=args.timestamp,
        market=args.market,
        horizon_trading_days=args.horizon,
        quote_snapshot_hash=args.quote_hash,
        menu_manifest_hash=args.menu_hash,
        chart_version=args.chart_version,
        payoff_engine_version=args.payoff_engine_version,
        constraint_hash=args.constraint_hash,
        solver_config_version=args.solver_config_version,
        code_commit=args.code_commit,
    )
    _print_json(asdict(identity))
    print(identity.fingerprint())


def _chart_history_from_args(args: argparse.Namespace) -> tuple:
    if not getattr(args, "chart_history", None):
        return ()
    return DeterministicPublicSPXIngestionService.load_chart_history(args.chart_history)


def _discover_inputs(inputs: list[str]) -> tuple[str, ...]:
    return DeterministicPublicSPXIngestionService.discover_source_paths(tuple(inputs))


def _ingest_public_eod(args: argparse.Namespace) -> None:
    service = DeterministicPublicSPXIngestionService(args.artifact_root)
    _, package = service.build_eod_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        future_sidecar_paths=_discover_inputs(args.future_sidecar) if args.future_sidecar else (),
        historical_chart_points=_chart_history_from_args(args),
    )
    _print_json(asdict(package))


def _ingest_public_intervals(args: argparse.Namespace) -> None:
    service = DeterministicPublicSPXIngestionService(args.artifact_root)
    _, package = service.build_interval_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        future_sidecar_paths=_discover_inputs(args.future_sidecar) if args.future_sidecar else (),
        historical_chart_points=_chart_history_from_args(args),
    )
    _print_json(asdict(package))


def _run_public_study(args: argparse.Namespace) -> None:
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(args.manifest_path)
    _print_json(
        {
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _validate_public_package(args: argparse.Namespace) -> None:
    artifact = DeterministicPublicSPXIngestionService(args.artifact_root).validate_study_package(args.manifest_path)
    _print_json(asdict(artifact))


def _build_demo_study(args: argparse.Namespace) -> None:
    result = SyntheticPublicStudyBuilder(args.artifact_root).build(study_id=args.study_id)
    _print_json(asdict(result))


def _build_figure_book(args: argparse.Namespace) -> None:
    result = FigureBookBuilder(args.artifact_root).build(study_id=args.study_id, output_root=args.output_root)
    _print_json(asdict(result))


def _build_demo_figure_book(args: argparse.Namespace) -> None:
    SyntheticPublicStudyBuilder(args.artifact_root).build(study_id=args.study_id)
    result = FigureBookBuilder(args.artifact_root).build(study_id=args.study_id, output_root=args.output_root)
    _print_json(asdict(result))


def _build_production_report(args: argparse.Namespace) -> None:
    result = ProductionReportBuilder(args.artifact_root).build(study_id=args.study_id, output_root=args.output_root)
    _print_json(asdict(result))


def _build_demo_production_report(args: argparse.Namespace) -> None:
    SyntheticPublicStudyBuilder(args.artifact_root).build(study_id=args.study_id)
    result = ProductionReportBuilder(args.artifact_root).build(study_id=args.study_id, output_root=args.output_root)
    _print_json(asdict(result))


def _run_public_eod(args: argparse.Namespace) -> None:
    service = DeterministicPublicSPXIngestionService(args.artifact_root)
    _, package = service.build_eod_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        future_sidecar_paths=_discover_inputs(args.future_sidecar) if args.future_sidecar else (),
        historical_chart_points=_chart_history_from_args(args),
    )
    validation = service.validate_study_package(package.manifest_path)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)
    _print_json(
        {
            "package_artifact_id": package.artifact_id,
            "validation_artifact_id": validation.artifact_id,
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "manifest_path": package.manifest_path,
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _run_public_intervals(args: argparse.Namespace) -> None:
    service = DeterministicPublicSPXIngestionService(args.artifact_root)
    _, package = service.build_interval_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        future_sidecar_paths=_discover_inputs(args.future_sidecar) if args.future_sidecar else (),
        historical_chart_points=_chart_history_from_args(args),
    )
    validation = service.validate_study_package(package.manifest_path)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)
    _print_json(
        {
            "package_artifact_id": package.artifact_id,
            "validation_artifact_id": validation.artifact_id,
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "manifest_path": package.manifest_path,
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _ingest_free_lean(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_lean_study_package(
        study_id=args.study_id,
        quote_archive_paths=_discover_inputs(args.quote_archive),
        universe_paths=_discover_inputs(args.universe),
        index_daily_path=args.index_daily,
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        historical_chart_points=_chart_history_from_args(args),
    )
    _print_json(asdict(package))


def _ingest_free_csv(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_generic_csv_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        source_label=args.source_label,
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        historical_chart_points=_chart_history_from_args(args),
    )
    _print_json(asdict(package))


def _cache_yahoo_spx(args: argparse.Namespace) -> None:
    artifact = DeterministicFreeSPXBridgeService(args.artifact_root).cache_yahoo_current_snapshot(
        cache_id=args.cache_id,
        symbol=args.symbol,
        expiration_limit=args.expiration_limit,
        historical_chart_points=_chart_history_from_args(args),
    )
    _print_json(asdict(artifact))


def _ingest_yahoo_cached(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_yahoo_cached_study_package(
        study_id=args.study_id,
        cache_id=args.cache_id,
        snapshot_ids=None if args.snapshot_id in (None, []) else tuple(args.snapshot_id),
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
    )
    _print_json(asdict(package))


def _run_free_lean(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_lean_study_package(
        study_id=args.study_id,
        quote_archive_paths=_discover_inputs(args.quote_archive),
        universe_paths=_discover_inputs(args.universe),
        index_daily_path=args.index_daily,
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        historical_chart_points=_chart_history_from_args(args),
    )
    validation = service.validate_study_package(package.manifest_path)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)
    _print_json(
        {
            "package_artifact_id": package.artifact_id,
            "validation_artifact_id": validation.artifact_id,
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "manifest_path": package.manifest_path,
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _run_free_csv(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_generic_csv_study_package(
        study_id=args.study_id,
        source_paths=_discover_inputs(args.source),
        source_label=args.source_label,
        selector=args.selector,
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
        historical_chart_points=_chart_history_from_args(args),
    )
    validation = service.validate_study_package(package.manifest_path)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)
    _print_json(
        {
            "package_artifact_id": package.artifact_id,
            "validation_artifact_id": validation.artifact_id,
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "manifest_path": package.manifest_path,
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _run_yahoo_cached(args: argparse.Namespace) -> None:
    service = DeterministicFreeSPXBridgeService(args.artifact_root)
    _, package = service.build_yahoo_cached_study_package(
        study_id=args.study_id,
        cache_id=args.cache_id,
        snapshot_ids=None if args.snapshot_id in (None, []) else tuple(args.snapshot_id),
        horizon_trading_days=args.horizon,
        primary_budget=args.primary_budget,
        code_commit=args.code_commit,
    )
    validation = service.validate_study_package(package.manifest_path)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=args.artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)
    _print_json(
        {
            "package_artifact_id": package.artifact_id,
            "validation_artifact_id": validation.artifact_id,
            "flagship_artifact_id": flagship.artifact_id,
            "study_export_artifact_id": export.artifact_id,
            "menu_expansion_artifact_ids": [artifact.artifact_id for artifact in menu_expansions],
            "pass_flag": flagship.pass_flag,
            "matched_pair_count": len(flagship.matched_pairs),
            "manifest_path": package.manifest_path,
            "summary_markdown_path": export.summary_markdown_path,
            "failure_appendix_markdown_path": export.failure_appendix_markdown_path,
        }
    )


def _build_free_source_report(args: argparse.Namespace) -> None:
    result = FreeSourceStructuralReportBuilder(args.artifact_root).build(
        study_id=args.study_id,
        cache_id=args.cache_id,
        output_root=args.output_root,
    )
    _print_json(asdict(result))


def _build_master_dossier(args: argparse.Namespace) -> None:
    result = MasterDossierBuilder(args.artifact_root).build(
        study_ids=None if args.study_id in (None, []) else tuple(args.study_id),
        flagship_study_id=args.flagship_study_id,
        output_root=args.output_root,
    )
    _print_json(asdict(result))


def _build_mvp_report(args: argparse.Namespace) -> None:
    result = MVPReportBuilder(args.artifact_root).build(
        study_ids=None if args.study_id in (None, []) else tuple(args.study_id),
        output_root=args.output_root,
    )
    _print_json(asdict(result))


def _audit_free_source_paths(args: argparse.Namespace) -> None:
    service = FreeDataAuditService(args.artifact_root)
    payload = {}
    if args.quote_archive:
        payload["lean"] = service.audit_lean_sources(
            audit_id=args.audit_id,
            quote_archive_paths=_discover_inputs(args.quote_archive),
            universe_paths=_discover_inputs(args.universe),
            index_daily_path=args.index_daily,
            selector=args.selector,
            historical_chart_points=_chart_history_from_args(args),
        )
    if args.cache_id:
        payload["yahoo"] = service.audit_yahoo_cache(
            audit_id=args.audit_id,
            cache_id=args.cache_id,
        )
    template = service.write_generic_csv_template(template_id=args.audit_id)
    payload["generic_csv_template"] = template
    _print_json(payload)


def _build_stress_study(args: argparse.Namespace) -> None:
    result = StressRegimeSyntheticStudyBuilder(args.artifact_root).build(study_id=args.study_id)
    _print_json(asdict(result))


def _build_paper_skeleton(args: argparse.Namespace) -> None:
    result = PaperSkeletonBuilder(args.artifact_root).build(
        study_id=args.study_id,
        real_study_ids=tuple(args.real_study_id),
        output_root=args.output_root,
    )
    _print_json(asdict(result))


def _build_free_data_advancement_report(args: argparse.Namespace) -> None:
    result = FreeDataAdvancementReportBuilder(args.artifact_root).build(
        study_id=args.study_id,
        lean_audit_path=args.lean_audit_path,
        yahoo_audit_path=args.yahoo_audit_path,
        template_markdown_path=args.template_markdown_path,
        paper_skeleton_path=args.paper_skeleton_path,
        real_study_ids=tuple(args.real_study_id),
        output_root=args.output_root,
    )
    _print_json(asdict(result))


def _serve_web(args: argparse.Namespace) -> None:
    app = create_app(artifact_root=args.artifact_root)
    uvicorn.run(app, host=args.host, port=args.port, reload=args.reload)


def main() -> None:
    parser = _build_parser()
    argv = sys.argv[1:]
    if argv and argv[0].startswith("--"):
        argv = ["run-identity", *argv]
    args = parser.parse_args(argv)

    if args.command == "run-identity":
        _run_identity(args)
        return
    if args.command == "ingest-public-spx-eod":
        _ingest_public_eod(args)
        return
    if args.command == "ingest-public-spx-intervals":
        _ingest_public_intervals(args)
        return
    if args.command == "ingest-free-spx-lean":
        _ingest_free_lean(args)
        return
    if args.command == "ingest-free-spx-generic-csv":
        _ingest_free_csv(args)
        return
    if args.command == "cache-yahoo-spx":
        _cache_yahoo_spx(args)
        return
    if args.command == "ingest-yahoo-cached-spx":
        _ingest_yahoo_cached(args)
        return
    if args.command == "run-public-study":
        _run_public_study(args)
        return
    if args.command == "build-demo-study":
        _build_demo_study(args)
        return
    if args.command == "build-figure-book":
        _build_figure_book(args)
        return
    if args.command == "build-demo-figure-book":
        _build_demo_figure_book(args)
        return
    if args.command == "build-production-report":
        _build_production_report(args)
        return
    if args.command == "build-free-source-report":
        _build_free_source_report(args)
        return
    if args.command == "build-master-dossier":
        _build_master_dossier(args)
        return
    if args.command == "build-mvp-report":
        _build_mvp_report(args)
        return
    if args.command == "audit-free-source-paths":
        _audit_free_source_paths(args)
        return
    if args.command == "build-stress-study":
        _build_stress_study(args)
        return
    if args.command == "build-paper-skeleton":
        _build_paper_skeleton(args)
        return
    if args.command == "build-free-data-advancement-report":
        _build_free_data_advancement_report(args)
        return
    if args.command == "build-demo-production-report":
        _build_demo_production_report(args)
        return
    if args.command == "validate-public-package":
        _validate_public_package(args)
        return
    if args.command == "run-public-spx-eod":
        _run_public_eod(args)
        return
    if args.command == "run-public-spx-intervals":
        _run_public_intervals(args)
        return
    if args.command == "run-free-spx-lean":
        _run_free_lean(args)
        return
    if args.command == "run-free-spx-generic-csv":
        _run_free_csv(args)
        return
    if args.command == "run-yahoo-cached-spx":
        _run_yahoo_cached(args)
        return
    if args.command == "serve-web":
        _serve_web(args)
        return
    raise ValueError(f"unsupported command '{args.command}'")


if __name__ == "__main__":
    main()
