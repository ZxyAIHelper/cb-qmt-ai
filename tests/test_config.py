from cb_qmt_ai import __version__
from pathlib import Path

from cb_qmt_ai.config import Settings


def test_package_exposes_version() -> None:
    assert __version__ == "0.1.0"


def test_settings_create_project_directories(tmp_path: Path) -> None:
    settings = Settings(base_dir=tmp_path)

    settings.ensure_directories()

    assert (tmp_path / "data" / "raw").exists()
    assert (tmp_path / "data" / "processed").exists()
    assert (tmp_path / "data" / "signals").exists()
    assert (tmp_path / "data" / "reports").exists()
