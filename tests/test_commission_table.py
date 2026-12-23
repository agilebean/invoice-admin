"""Tests for invoice_admin.googleads.commission_table."""
from __future__ import annotations

import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from invoice_admin.googleads.commission_table import (
    CommissionTableError,
    render_markdown,
    update_hanji,
    upsert_month,
)


def _write_csv(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")


def test_upsert_month_adds_month_to_existing_year(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    _write_csv(csv_path, "Month,Commission Fee\n2024-01,150.50\n")
    rows = upsert_month(csv_path, date(2024, 2, 1), Decimal("200.25"))
    assert rows == {
        "2024-01": Decimal("150.50"),
        "2024-02": Decimal("200.25"),
    }
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-01,150.50\n"
        "2024-02,200.25\n"
    )
    assert [p.name for p in tmp_path.iterdir()] == ["commission_summary.csv"]


def test_upsert_month_tolerates_missing_final_newline(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    _write_csv(csv_path, "Month,Commission Fee\n2024-01,150.50")
    rows = upsert_month(csv_path, date(2024, 3, 1), Decimal("75"))
    assert rows == {
        "2024-01": Decimal("150.50"),
        "2024-03": Decimal("75"),
    }
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-01,150.50\n"
        "2024-03,75.00\n"
    )


def test_upsert_month_starts_new_year_sorted(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    _write_csv(csv_path, "Month,Commission Fee\n2024-01,150.50\n")
    rows = upsert_month(csv_path, date(2025, 1, 1), Decimal("90"))
    assert list(rows) == ["2024-01", "2025-01"]
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-01,150.50\n"
        "2025-01,90.00\n"
    )


def test_upsert_month_same_month_twice_keeps_one_row_latest(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    upsert_month(csv_path, date(2024, 4, 1), Decimal("100"))
    rows = upsert_month(csv_path, date(2024, 4, 1), Decimal("1234.5"))
    assert rows == {"2024-04": Decimal("1234.5")}
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-04,1234.50\n"
    )


def test_upsert_month_missing_file_is_empty_table(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    rows = upsert_month(csv_path, date(2024, 5, 1), Decimal("42.1"))
    assert rows == {"2024-05": Decimal("42.1")}
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-05,42.10\n"
    )


def test_render_markdown_order_and_subtotals() -> None:
    rows = {
        "2025-01": Decimal("50"),
        "2024-02": Decimal("234.5"),
        "2024-01": Decimal("100"),
    }
    expected = (
        "## Commission per month\n"
        "\n"
        "| Month | Commission € |\n"
        "|---|---:|\n"
        "| 2024-01 | 100.00 |\n"
        "| 2024-02 | 234.50 |\n"
        "| **2024 total** | **334.50** |\n"
        "| 2025-01 | 50.00 |\n"
        "| **2025 total** | **50.00** |\n"
    )
    assert render_markdown(rows) == expected


def _fake_run(returncode: int = 0, stdout: str = "", stderr: str = ""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def test_update_hanji_replaces_section_body_without_heading(tmp_path: Path) -> None:
    helper = tmp_path / "hanji_note.py"
    helper.write_text("# placeholder\n", encoding="utf-8")
    rows = {"2024-01": Decimal("100")}
    with patch(
        "invoice_admin.googleads.commission_table.subprocess.run",
        return_value=_fake_run(),
    ) as mock_run:
        update_hanji(rows, "GluggleJug Commissions", helper)
    cmd = mock_run.call_args.args[0]
    assert cmd[:5] == [
        "python3",
        str(helper),
        "replace-section",
        "GluggleJug Commissions",
        "Commission per month",
    ]
    assert cmd[5] == "--text"
    body = cmd[6]
    assert body == (
        "| Month | Commission € |\n"
        "|---|---:|\n"
        "| 2024-01 | 100.00 |\n"
        "| **2024 total** | **100.00** |\n"
    )
    assert mock_run.call_args.kwargs.get("check") is not True


def test_update_hanji_raises_with_stderr_on_nonzero_exit(tmp_path: Path) -> None:
    helper = tmp_path / "hanji_note.py"
    helper.write_text("# placeholder\n", encoding="utf-8")
    with patch(
        "invoice_admin.googleads.commission_table.subprocess.run",
        return_value=_fake_run(returncode=3, stderr="no heading 'Commission per month'"),
    ):
        with pytest.raises(CommissionTableError, match="no heading"):
            update_hanji({"2024-01": Decimal("100")}, "GluggleJug Commissions", helper)


def test_update_hanji_missing_helper_raises(tmp_path: Path) -> None:
    missing = tmp_path / "nope.py"
    with pytest.raises(CommissionTableError):
        update_hanji({"2024-01": Decimal("100")}, "GluggleJug Commissions", missing)


def test_upsert_month_replaces_via_temp_in_same_folder(tmp_path: Path) -> None:
    csv_path = tmp_path / "commission_summary.csv"
    _write_csv(csv_path, "Month,Commission Fee\n")
    real_replace = __import__("os").replace

    def boom(src, dst):
        raise OSError("disk full")

    with patch("invoice_admin.googleads.commission_table.os.replace", side_effect=boom):
        with pytest.raises(OSError):
            upsert_month(csv_path, date(2024, 6, 1), Decimal("10"))
    assert not any(p.name != "commission_summary.csv" for p in tmp_path.iterdir())
    # The existing file is untouched by a failed replace.
    assert csv_path.read_text(encoding="utf-8") == "Month,Commission Fee\n"
    upsert_month(csv_path, date(2024, 6, 1), Decimal("10"))
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2024-06,10.00\n"
    )
    assert real_replace is not None
