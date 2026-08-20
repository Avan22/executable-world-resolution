from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock, Thread
from typing import Any
from uuid import uuid4

from ewr.registry.hash_utils import stable_sha256
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sanitize_study_id(raw: str) -> str:
    allowed = []
    for char in raw.strip().lower():
        if char.isalnum() or char in {"-", "_"}:
            allowed.append(char)
        elif char in {" ", ".", "/"}:
            allowed.append("-")
    cleaned = "".join(allowed).strip("-_")
    return cleaned or f"ewr-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


@dataclass(frozen=True)
class WebJobRecord:
    job_id: str
    study_id: str
    mode: str
    status: str
    created_at: str
    updated_at: str
    message: str
    manifest_path: str | None = None
    flagship_artifact_id: str | None = None
    study_export_artifact_id: str | None = None
    menu_expansion_artifact_ids: tuple[str, ...] = field(default_factory=tuple)
    error: str | None = None


class EWRWebRuntime:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root)
        self.store = JSONArtifactStore(self.artifact_root)
        self.lock = Lock()
        self.jobs: dict[str, WebJobRecord] = {}
        self.ingestion = DeterministicPublicSPXIngestionService(self.artifact_root)
        self.runner = DeterministicHistoricalSPXStudyRunner(self.artifact_root)

    def submit_public_study(
        self,
        *,
        mode: str,
        study_id: str,
        selector: str,
        horizon: int,
        primary_budget: float,
        code_commit: str,
        option_source_paths: tuple[str, ...],
        future_sidecar_paths: tuple[str, ...],
        chart_history_path: str | None,
        blocking: bool,
    ) -> WebJobRecord:
        study_id = _sanitize_study_id(study_id)
        job = WebJobRecord(
            job_id=uuid4().hex,
            study_id=study_id,
            mode=mode,
            status="QUEUED",
            created_at=_utc_now(),
            updated_at=_utc_now(),
            message="Queued for ingestion and study execution.",
        )
        self._set_job(job)

        if blocking:
            self._run_job(
                job_id=job.job_id,
                mode=mode,
                selector=selector,
                horizon=horizon,
                primary_budget=primary_budget,
                code_commit=code_commit,
                option_source_paths=option_source_paths,
                future_sidecar_paths=future_sidecar_paths,
                chart_history_path=chart_history_path,
            )
        else:
            thread = Thread(
                target=self._run_job,
                kwargs={
                    "job_id": job.job_id,
                    "mode": mode,
                    "selector": selector,
                    "horizon": horizon,
                    "primary_budget": primary_budget,
                    "code_commit": code_commit,
                    "option_source_paths": option_source_paths,
                    "future_sidecar_paths": future_sidecar_paths,
                    "chart_history_path": chart_history_path,
                },
                daemon=True,
            )
            thread.start()
        return self.get_job(job.job_id)

    def get_job(self, job_id: str) -> WebJobRecord:
        with self.lock:
            record = self.jobs.get(job_id)
        if record is not None:
            return record
        payload = self.store.read_json(Path("web_runtime") / "jobs" / f"{job_id}.json")
        record = WebJobRecord(**payload)
        with self.lock:
            self.jobs[job_id] = record
        return record

    def list_studies(self) -> list[dict[str, Any]]:
        public_root = self.store.resolve("public_ingestion")
        if not public_root.exists():
            return []
        summaries: list[dict[str, Any]] = []
        for package_path in sorted(public_root.glob("*/package_artifact.json"), key=lambda item: item.stat().st_mtime, reverse=True):
            study_id = package_path.parent.name
            package = self.store.read_json(package_path.relative_to(self.artifact_root))
            validation_path = Path("public_ingestion") / study_id / "validation_artifact.json"
            validation = self.store.read_json(validation_path) if self.store.resolve(validation_path).exists() else None
            flagship_path = Path("studies") / study_id / "study_artifacts" / "flagship_study.json"
            flagship = self.store.read_json(flagship_path) if self.store.resolve(flagship_path).exists() else None
            export_path = Path("studies") / study_id / "study_artifacts" / "study_export.json"
            export = self.store.read_json(export_path) if self.store.resolve(export_path).exists() else None
            summaries.append(
                {
                    "study_id": study_id,
                    "snapshot_count": int(package["outputs"]["snapshot_count"]),
                    "source_count": int(package["outputs"]["source_count"]),
                    "validation_pass": None if validation is None else bool(validation["pass_flag"]),
                    "pass_flag": None if flagship is None else bool(flagship["pass_flag"]),
                    "matched_pair_count": None if flagship is None else int(flagship["summary_metrics"]["matched_pair_count"]),
                    "max_ewr_divergence": None if flagship is None else float(flagship["summary_metrics"]["max_ewr_divergence"]),
                    "hard_fail_count": None if flagship is None else int(flagship["summary_metrics"]["hard_fail_count"]),
                    "updated_at": datetime.fromtimestamp(package_path.stat().st_mtime, timezone.utc)
                    .replace(microsecond=0)
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "has_export": export is not None,
                }
            )
        return summaries

    def get_study_detail(self, study_id: str) -> dict[str, Any]:
        clean_id = _sanitize_study_id(study_id)
        base_public = Path("public_ingestion") / clean_id
        base_study = Path("studies") / clean_id
        package = self._read_optional_json(base_public / "package_artifact.json")
        validation = self._read_optional_json(base_public / "validation_artifact.json")
        source_artifacts = self._read_optional_json(base_public / "source_artifacts.json", default=[])
        manifest = self._read_optional_json(base_public / "study_manifest.json")
        flagship = self._read_optional_json(base_study / "study_artifacts" / "flagship_study.json")
        export = self._read_optional_json(base_study / "study_artifacts" / "study_export.json")
        figure_manifest = self._read_optional_json(Path("figure_outputs") / clean_id / "figure_manifest.json")
        report_manifest = self._read_optional_json(Path("report_outputs") / clean_id / "report_manifest.json")

        memos: dict[str, str] = {}
        summary_markdown = None
        failure_appendix_markdown = None
        if export is not None:
            summary_markdown = Path(export["summary_markdown_path"]).read_text(encoding="utf-8")
            failure_appendix_markdown = Path(export["failure_appendix_markdown_path"]).read_text(encoding="utf-8")
            for snapshot_id, memo_path in export.get("snapshot_memo_paths", {}).items():
                memos[str(snapshot_id)] = Path(memo_path).read_text(encoding="utf-8")

        menu_expansions = []
        snapshots = []
        snapshot_root = self.store.resolve(base_public / "snapshots")
        if snapshot_root.exists():
            for snapshot_dir in sorted(snapshot_root.iterdir()):
                if not snapshot_dir.is_dir():
                    continue
                snapshot_id = snapshot_dir.name
                snapshots.append(
                    {
                        "snapshot_id": snapshot_id,
                        "snapshot_input": self._read_optional_json(base_public / "snapshots" / snapshot_id / "snapshot_input.json"),
                        "run_identity": self._read_optional_json(base_study / "snapshots" / snapshot_id / "run_identity.json"),
                    }
                )
                expansion = self._read_optional_json(base_study / "snapshots" / snapshot_id / "menu_expansion.json")
                if expansion is not None:
                    menu_expansions.append(expansion)

        jobs = self._jobs_for_study(clean_id)
        return {
            "study_id": clean_id,
            "package": package,
            "validation": validation,
            "manifest": manifest,
            "source_artifacts": source_artifacts,
            "flagship": flagship,
            "export": export,
            "figure_manifest": figure_manifest,
            "report_manifest": report_manifest,
            "memos": memos,
            "summary_markdown": summary_markdown,
            "failure_appendix_markdown": failure_appendix_markdown,
            "menu_expansions": menu_expansions,
            "snapshots": snapshots,
            "jobs": jobs,
        }

    def _run_job(
        self,
        *,
        job_id: str,
        mode: str,
        selector: str,
        horizon: int,
        primary_budget: float,
        code_commit: str,
        option_source_paths: tuple[str, ...],
        future_sidecar_paths: tuple[str, ...],
        chart_history_path: str | None,
    ) -> None:
        job = self.get_job(job_id)
        self._set_job(
            WebJobRecord(
                **{
                    **asdict(job),
                    "status": "RUNNING",
                    "updated_at": _utc_now(),
                    "message": "Packaging public sources, validating lineage, and executing the flagship study.",
                }
            )
        )
        try:
            history = (
                DeterministicPublicSPXIngestionService.load_chart_history(chart_history_path)
                if chart_history_path
                else ()
            )
            if mode == "eod":
                _, package = self.ingestion.build_eod_study_package(
                    study_id=job.study_id,
                    source_paths=option_source_paths,
                    selector=selector,
                    horizon_trading_days=horizon,
                    primary_budget=primary_budget,
                    code_commit=code_commit,
                    future_sidecar_paths=future_sidecar_paths,
                    historical_chart_points=history,
                )
            elif mode == "intervals":
                _, package = self.ingestion.build_interval_study_package(
                    study_id=job.study_id,
                    source_paths=option_source_paths,
                    selector=selector,
                    horizon_trading_days=horizon,
                    primary_budget=primary_budget,
                    code_commit=code_commit,
                    future_sidecar_paths=future_sidecar_paths,
                    historical_chart_points=history,
                )
            else:
                raise ValueError(f"unsupported mode '{mode}'")

            validation = self.ingestion.validate_study_package(package.manifest_path)
            if not validation.pass_flag:
                raise ValueError("; ".join(validation.failure_messages))

            flagship, export, menu_expansions = self.runner.materialize_from_input_manifest(package.manifest_path)
            self._set_job(
                WebJobRecord(
                    job_id=job_id,
                    study_id=job.study_id,
                    mode=mode,
                    status="SUCCEEDED",
                    created_at=job.created_at,
                    updated_at=_utc_now(),
                    message="Study completed. Artifacts, memos, and failure appendix are ready.",
                    manifest_path=package.manifest_path,
                    flagship_artifact_id=flagship.artifact_id,
                    study_export_artifact_id=export.artifact_id,
                    menu_expansion_artifact_ids=tuple(artifact.artifact_id for artifact in menu_expansions),
                    error=None,
                )
            )
        except Exception as exc:  # pragma: no cover - exercised by API behavior tests
            self._set_job(
                WebJobRecord(
                    job_id=job_id,
                    study_id=job.study_id,
                    mode=mode,
                    status="FAILED",
                    created_at=job.created_at,
                    updated_at=_utc_now(),
                    message="Study execution failed. Inspect the error and validation artifacts.",
                    manifest_path=None,
                    flagship_artifact_id=None,
                    study_export_artifact_id=None,
                    menu_expansion_artifact_ids=(),
                    error=str(exc),
                )
            )

    def _set_job(self, job: WebJobRecord) -> None:
        with self.lock:
            self.jobs[job.job_id] = job
        self.store.write_json(Path("web_runtime") / "jobs" / f"{job.job_id}.json", job)

    def _read_optional_json(self, relative_path: Path, default: Any = None) -> Any:
        path = self.store.resolve(relative_path)
        if not path.exists():
            return default
        return self.store.read_json(relative_path)

    def _jobs_for_study(self, study_id: str) -> list[dict[str, Any]]:
        jobs: list[dict[str, Any]] = []
        jobs_root = self.store.resolve(Path("web_runtime") / "jobs")
        if jobs_root.exists():
            for job_path in jobs_root.glob("*.json"):
                payload = self.store.read_json(job_path.relative_to(self.artifact_root))
                if payload.get("study_id") == study_id:
                    jobs.append(payload)
        for job in self.jobs.values():
            if job.study_id != study_id:
                continue
            payload = asdict(job)
            if not any(existing.get("job_id") == payload["job_id"] for existing in jobs):
                jobs.append(payload)
        jobs.sort(key=lambda item: item["updated_at"], reverse=True)
        return jobs


def build_upload_paths(
    artifact_root: str | Path,
    study_id: str,
    *,
    bucket: str,
    filenames: tuple[str, ...],
) -> tuple[str, ...]:
    store = JSONArtifactStore(artifact_root)
    base = Path("web_runtime") / "uploads" / _sanitize_study_id(study_id) / bucket
    paths: list[str] = []
    seen: set[str] = set()
    for index, filename in enumerate(filenames):
        safe_name = Path(filename).name or f"upload-{index}"
        if safe_name in seen:
            stem = Path(safe_name).stem
            suffix = Path(safe_name).suffix
            safe_name = f"{stem}-{stable_sha256({'filename': filename, 'index': index})[:8]}{suffix}"
        seen.add(safe_name)
        path = store.resolve(base / safe_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        paths.append(str(path))
    return tuple(paths)
