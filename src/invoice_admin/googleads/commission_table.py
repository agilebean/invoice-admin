"""Commission summary table: CSV store, Markdown render, Hanji note section update."""
from __future__ import annotations

import os
import subprocess
import tempfile
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

CSV_HEADER = "Month,Commission Fee"
SECTION_HEADING = "Commission per month"
MONTHS = [f"{m:02d}" for m in range(12, 0, -1)]


class CommissionTableError(RuntimeError):
    """The commission table could not be updated."""


def read_rows(csv_path: Path) -> dict[str, Decimal]:
    """Read the commission summary CSV; a missing file is an empty table."""
    if not csv_path.exists():
        return {}
    rows: dict[str, Decimal] = {}
    for line in csv_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line == CSV_HEADER:
            continue
        month, _, amount = line.partition(",")
        rows[month.strip()] = Decimal(amount.strip())
    return rows


def _write_rows(csv_path: Path, rows: dict[str, Decimal]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [CSV_HEADER]
    for month in sorted(rows):
        lines.append(f"{month},{rows[month]:.2f}")
    body = "\n".join(lines) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=csv_path.parent, prefix=".commission_summary.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
        os.replace(tmp_path, csv_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def upsert_month(csv_path: Path, month: date, amount: Decimal) -> dict[str, Decimal]:
    """Set the month's commission in the CSV and return all rows, earliest first."""
    rows = read_rows(csv_path)
    rows[f"{month.year:04d}-{month.month:02d}"] = amount
    _write_rows(csv_path, rows)
    return {k: rows[k] for k in sorted(rows)}


def _whole_euros(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def year_summary(rows: dict[str, Decimal]) -> dict[str, tuple[int, int]]:
    """Each year's (Total, Ave) in whole euros; Ave over the months with a commission."""
    by_year: dict[str, list[Decimal]] = {}
    for key in sorted(rows):
        by_year.setdefault(key[:4], []).append(rows[key])
    summary: dict[str, tuple[int, int]] = {}
    for year, amounts in by_year.items():
        total = sum(amounts, Decimal("0"))
        summary[year] = (_whole_euros(total), _whole_euros(total / len(amounts)))
    return summary


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def render_markdown(rows: dict[str, Decimal]) -> str:
    """Render the year-column table: years left to right, months 12 down to 01."""
    years = sorted({key[:4] for key in rows})
    summary = year_summary(rows)
    lines = [
        f"## {SECTION_HEADING}",
        "",
        _row(["Year", *years]),
        "|" + "|".join(["---"] + ["---:"] * len(years)) + "|",
        _row(["**Total**", *(f"**€{summary[y][0]}**" for y in years)]),
        _row(["**Ave**", *(f"**€{summary[y][1]}**" for y in years)]),
    ]
    for month in MONTHS:
        cells = []
        for year in years:
            amount = rows.get(f"{year}-{month}")
            cells.append("" if amount is None else f"{amount:.2f}")
        lines.append(_row([month, *cells]))
    return "\n".join(lines) + "\n"


def update_hanji(rows: dict[str, Decimal], title: str, helper: Path) -> None:
    """Replace the note's "Commission per month" section body through the Hanji helper."""
    helper_path = Path(helper).expanduser()
    if not helper_path.is_file():
        raise CommissionTableError(f"Hanji helper not found: {helper_path}")
    markdown = render_markdown(rows)
    # The helper's replace-section owns the heading and takes only the body below it.
    body = markdown.split("\n", 2)[2]
    cmd = [
        "python3",
        str(helper_path),
        "replace-section",
        title,
        SECTION_HEADING,
        "--text",
        body,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise CommissionTableError(detail or f"hanji_note.py exited {proc.returncode}")
