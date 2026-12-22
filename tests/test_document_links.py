"""Offline evidence links must remain readable in the repository browser."""

import runpy
from pathlib import Path

check_links = runpy.run_path(str(Path(__file__).parents[1] / "scripts/verify_submission.py"))["_check_links"]


def test_nested_links_and_size_boundary(tmp_path):
    nested = tmp_path / "docs" / "nested"
    nested.mkdir(parents=True)
    (tmp_path / "README.md").write_text("[remote](https://example.org) [section](#section)")
    (nested / "small file.csv").write_bytes(b"x" * 299999)
    (nested / "big.csv").write_bytes(b"x" * 300000)
    (nested / "viewer.html").write_text("dashboard")
    (nested / "notes.md").write_text(
        "[small](small%20file.csv#rows) ![big](big.csv) [view](viewer.html)\n"
        "[raw]: missing.csv\n"
    )
    errors = []
    check_links(tmp_path, errors)
    assert len(errors) == 3
    assert all(any(name in e for e in errors) for name in ("big.csv", "viewer.html", "missing.csv"))


def test_download_requires_allowlisted_path_and_label(tmp_path):
    folder = tmp_path / "outputs"
    folder.mkdir()
    path = "outputs/blind_predictions_all.csv"
    (tmp_path / path).write_bytes(b"x" * 310000)
    (folder / "other.csv").write_bytes(b"x" * 310000)
    (tmp_path / "README.md").write_text(
        f"[Download only]({path}) [Evidence]({path}) ![download only]({path}) "
        "[download only](outputs/other.csv)"
    )
    errors = []
    check_links(tmp_path, errors)
    assert len(errors) == 3
    assert all("Oversized" in e for e in errors)
