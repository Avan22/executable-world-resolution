from __future__ import annotations

import json
from pathlib import Path

from ewr.reports.master_dossier import MasterDossierBuilder
from ewr.services.demo_study import SyntheticPublicStudyBuilder


def test_master_dossier_builds_from_persisted_demo_study(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    study_id = "ewr-demo-dossier"

    SyntheticPublicStudyBuilder(artifact_root).build(study_id=study_id)
    result = MasterDossierBuilder(artifact_root).build()

    assert Path(result.pdf_path).exists()
    assert Path(result.markdown_path).exists()
    assert Path(result.manifest_path).exists()
    assert result.flagship_study_id == study_id

    manifest = json.loads(Path(result.manifest_path).read_text(encoding="utf-8"))
    assert manifest["flagship_study_id"] == study_id
    assert study_id in manifest["study_ids"]

    markdown = Path(result.markdown_path).read_text(encoding="utf-8")
    assert "Executable World Resolution Master Dossier" in markdown
    assert "Flagship Evidence" in markdown
