from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ewr.services.web_runtime import EWRWebRuntime, build_upload_paths


BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "web" / "templates"
STATIC_DIR = BASE_DIR / "web" / "static"


def create_app(artifact_root: str | Path | None = None) -> FastAPI:
    resolved_artifact_root = Path(artifact_root or (Path.cwd() / ".ewr_web_runtime")).resolve()
    runtime = EWRWebRuntime(resolved_artifact_root)

    app = FastAPI(
        title="Executable World Resolution",
        summary="Apple-like operating surface for deterministic public SPX EWR studies.",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.runtime = runtime
    app.state.templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        return app.state.templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "artifact_root": str(resolved_artifact_root),
                "brand": "Executable World Resolution",
            },
        )

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/studies")
    async def list_studies() -> list[dict]:
        return runtime.list_studies()

    @app.get("/api/studies/{study_id}")
    async def study_detail(study_id: str) -> dict:
        detail = runtime.get_study_detail(study_id)
        if detail["package"] is None and detail["flagship"] is None:
            raise HTTPException(status_code=404, detail=f"study '{study_id}' not found")
        return detail

    @app.get("/api/jobs/{job_id}")
    async def job_detail(job_id: str) -> dict:
        try:
            return runtime.get_job(job_id).__dict__
        except FileNotFoundError as exc:  # pragma: no cover - defensive path
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/studies")
    async def create_study(
        mode: str = Form(...),
        study_id: str = Form(...),
        selector: str = Form(...),
        horizon: int = Form(5),
        primary_budget: float = Form(0.25),
        code_commit: str = Form("web-ui"),
        blocking: bool = Form(False),
        option_files: list[UploadFile] = File(...),
        future_files: list[UploadFile] | None = File(None),
        chart_history_file: UploadFile | None = File(None),
    ) -> JSONResponse:
        if mode not in {"eod", "intervals"}:
            raise HTTPException(status_code=400, detail="mode must be 'eod' or 'intervals'")
        if not option_files:
            raise HTTPException(status_code=400, detail="at least one option source file is required")
        if horizon <= 0:
            raise HTTPException(status_code=400, detail="horizon must be positive")
        if primary_budget <= 0:
            raise HTTPException(status_code=400, detail="primary_budget must be positive")

        option_paths = build_upload_paths(
            runtime.artifact_root,
            study_id,
            bucket="options",
            filenames=tuple(upload.filename or "options-upload.csv" for upload in option_files),
        )
        await _persist_uploads(option_files, option_paths)

        future_paths: tuple[str, ...] = ()
        if future_files:
            future_paths = build_upload_paths(
                runtime.artifact_root,
                study_id,
                bucket="futures",
                filenames=tuple(upload.filename or "future-upload.csv" for upload in future_files),
            )
            await _persist_uploads(future_files, future_paths)

        chart_history_path: str | None = None
        if chart_history_file is not None:
            history_paths = build_upload_paths(
                runtime.artifact_root,
                study_id,
                bucket="chart-history",
                filenames=(chart_history_file.filename or "chart-history.csv",),
            )
            await _persist_uploads([chart_history_file], history_paths)
            chart_history_path = history_paths[0]

        job = runtime.submit_public_study(
            mode=mode,
            study_id=study_id,
            selector=selector,
            horizon=horizon,
            primary_budget=primary_budget,
            code_commit=code_commit,
            option_source_paths=option_paths,
            future_sidecar_paths=future_paths,
            chart_history_path=chart_history_path,
            blocking=blocking,
        )
        return JSONResponse(job.__dict__)

    return app


async def _persist_uploads(uploads: list[UploadFile], paths: tuple[str, ...]) -> None:
    for upload, raw_path in zip(uploads, paths, strict=True):
        path = Path(raw_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        contents = await upload.read()
        path.write_bytes(contents)
