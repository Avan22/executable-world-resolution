from __future__ import annotations

import json
from pathlib import Path

from ewr.reports.mvp_report import MVPReportBuilder
from ewr.services.demo_study import SyntheticPublicStudyBuilder


def test_mvp_report_builds_from_demo_study(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    study_id = "ewr-demo-mvp"

    SyntheticPublicStudyBuilder(artifact_root).build(study_id=study_id)
    result = MVPReportBuilder(artifact_root).build()

    assert Path(result.pdf_path).exists()
    assert Path(result.markdown_path).exists()
    assert Path(result.manifest_path).exists()

    manifest = json.loads(Path(result.manifest_path).read_text(encoding="utf-8"))
    assert study_id in manifest["study_ids"]

    markdown = Path(result.markdown_path).read_text(encoding="utf-8")
    assert "Executable World Resolution MVP Report" in markdown
    assert "What Was Used" in markdown
    assert "Why It Happened" in markdown
