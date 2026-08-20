from __future__ import annotations
from pathlib import Path

from fastapi.testclient import TestClient

from ewr.webapp import create_app
from tests.test_public_ingestion import _eod_rows, _write_csv, _write_history_csv


def test_web_app_homepage_and_empty_studies(tmp_path: Path) -> None:
    client = TestClient(create_app(artifact_root=tmp_path / "artifacts"))

    response = client.get("/")
    studies = client.get("/api/studies")

    assert response.status_code == 200
    assert "Executable World Resolution" in response.text
    assert studies.status_code == 200
    assert studies.json() == []


def test_web_app_blocking_public_study_flow(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    option_a = tmp_path / "spx_2026_04_22.csv"
    option_b = tmp_path / "spx_2026_04_29.csv"
    history_path = tmp_path / "chart_history.csv"

    _write_csv(
        option_a,
        _eod_rows(
            quote_date="2026-04-22",
            theta_scale=1.00,
            rho_shift=0.00,
            wing_width_scale=1.0,
            wing_short_scale=1.0,
            include_underlying_fields=True,
        ),
    )
    _write_csv(
        option_b,
        _eod_rows(
            quote_date="2026-04-29",
            theta_scale=1.25,
            rho_shift=-0.12,
            wing_width_scale=4.5,
            wing_short_scale=0.08,
            include_underlying_fields=True,
        ),
    )
    _write_history_csv(history_path)

    client = TestClient(create_app(artifact_root=artifact_root))

    with (
        option_a.open("rb") as handle_a,
        option_b.open("rb") as handle_b,
        history_path.open("rb") as history_handle,
    ):
        response = client.post(
            "/api/studies",
            data={
                "mode": "eod",
                "study_id": "web-eod-pass",
                "selector": "1545",
                "horizon": "5",
                "primary_budget": "0.25",
                "code_commit": "web-test",
                "blocking": "true",
            },
            files=[
                ("option_files", ("spx_2026_04_22.csv", handle_a, "text/csv")),
                ("option_files", ("spx_2026_04_29.csv", handle_b, "text/csv")),
                ("chart_history_file", ("chart_history.csv", history_handle, "text/csv")),
            ],
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "SUCCEEDED"
    assert payload["flagship_artifact_id"] is not None

    studies = client.get("/api/studies")
    detail = client.get("/api/studies/web-eod-pass")
    job = client.get(f"/api/jobs/{payload['job_id']}")

    assert studies.status_code == 200
    assert any(item["study_id"] == "web-eod-pass" for item in studies.json())
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["validation"]["pass_flag"] is True
    assert detail_payload["flagship"]["pass_flag"] is True
    assert detail_payload["summary_markdown"].startswith("# EWR Historical Study Summary")
    assert detail_payload["failure_appendix_markdown"].startswith("# Failure Appendix")
    assert detail_payload["memos"]
    assert job.status_code == 200
    assert job.json()["status"] == "SUCCEEDED"
