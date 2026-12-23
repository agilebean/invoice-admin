"""Tests for invoice_admin.cli."""
from __future__ import annotations

from pathlib import Path

import pytest

from invoice_admin.cli import main


def _write_min_repo(root: Path, *, table: bool = False) -> None:
    (root / "pyproject.toml").write_text("[project]\nname = 't'\n", encoding="utf-8")
    table_cfg = ""
    if table:
        table_cfg = (
            '  summary_csv: "commission_summary.csv"\n'
            '  table_note: "GluggleJug Commissions"\n'
            '  hanji_helper: "~/Software/Prototypes/agentkit/skills/hanji/scripts/hanji_note.py"\n'
        )
    inv = root / "Invoices"
    state = root / "state"
    cfg = f"""dry_run: true
max_auto_amount_eur: 2000
classifier_min_confidence: 0.7
models:
  fast: claude-haiku-4-5
  smart: claude-opus-4-7
  local: ollama/llama3.1:70b
notify:
  ntfy_topic: null
paths:
  invoices_root: {inv}
  tracker_path: {state / "tracker.sqlite"}
  log_path: {state / "log.jsonl"}
  llm_calls_path: {state / "llm.sqlite"}
"""
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "default.yaml").write_text(cfg, encoding="utf-8")
    (root / "config" / "handlers").mkdir(parents=True, exist_ok=True)
    (root / "config" / "handlers" / "outgoing_gluggle.yaml").write_text(
        f"""client:
  key: glugglejug
  aliases: ["gluggle"]
  name: Gluggle Jug
  email: jack@example.com
  file_prefix: Glugglejug
email:
  sender: me@example.com
  test_recipient: me-test@example.com
commission:
  provider: googleads
  rate: 0.03
  sender_email: jack@example.com
  query: from:jack@example.com commission
{table_cfg}billing:
  query: from:payments-noreply@google.com billing
  brave_debug_port: 9222
paths:
  invoice_dir: "{root / "GluggleJug GoogleAds"}"
  commission_dir: "{root / "GluggleJug Commissions"}"
""",
        encoding="utf-8",
    )


def test_cli_status_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    code = main(["status"])
    assert code == 0


def test_cli_send_unknown_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    code = main(["send", "--client", "nope", "--dry-run"])
    assert code == 2


def test_cli_send_default_client_when_single(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bare ``invoice send --dry-run`` resolves the only configured client."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send:
        code = main(["send", "--dry-run"])
    assert code == 0
    kwargs = mock_send.call_args.kwargs
    assert kwargs["dry_run"] is True


def test_cli_send_client_alias_gluggle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--client gluggle`` resolves to the canonical ``glugglejug``."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send:
        code = main(["send", "--client", "gluggle", "--dry-run"])
    assert code == 0
    mock_send.assert_called_once()


def test_cli_send_dry_run_needs_no_smtp_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--dry-run`` must not require an SMTP app password."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD", raising=False)
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send:
        code = main(["send", "--dry-run"])
    assert code == 0
    assert mock_send.call_args.kwargs["dry_run"] is True
    assert mock_send.call_args.kwargs["reuse_downloaded"] is False


def test_cli_send_requires_smtp_password_for_production(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Production send without an SMTP app password refuses with code 2."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD", raising=False)
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch("builtins.input") as mock_input:
        code = main(["send", "--yes"])
    assert code == 2
    mock_input.assert_not_called()


def test_cli_send_yes_skips_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--yes`` sends production without asking for confirmation."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    monkeypatch.delenv("AGENTKIT_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    monkeypatch.setenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD", "pw")
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send,
        patch("builtins.input") as mock_input,
    ):
        code = main(["send", "--yes"])
    assert code == 0
    mock_input.assert_not_called()
    assert mock_send.call_args.kwargs["dry_run"] is False
    assert mock_send.call_args.kwargs["reuse_downloaded"] is True


def test_cli_send_prompt_no_runs_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answering no downloads and saves (dry run) instead of aborting; SMTP is not needed."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD", raising=False)
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send,
        patch("builtins.input", return_value="n"),
    ):
        code = main(["send"])
    assert code == 0
    assert mock_send.call_args.kwargs["dry_run"] is True
    assert mock_send.call_args.kwargs["reuse_downloaded"] is False


def test_cli_send_prompt_eof_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EOF at the prompt aborts (code 2) instead of triggering a dry run."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch("builtins.input", side_effect=EOFError):
        code = main(["send"])
    assert code == 2


def test_cli_send_prompt_unknown_answer_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Anything other than y/n (and EOF) still aborts."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch("builtins.input", return_value="maybe"):
        code = main(["send"])
    assert code == 2


def test_cli_send_prompt_confirms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Production send runs when the user confirms."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    monkeypatch.delenv("AGENTKIT_GMAIL_SMTP_APP_PASSWORD_FILE", raising=False)
    monkeypatch.setenv("GOOGLEADS_GMAIL_SMTP_APP_PASSWORD", "pw")
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch.object(OutgoingInvoiceHandler, "send_monthly_invoice") as mock_send,
        patch("builtins.input", return_value="y"),
    ):
        code = main(["send"])
    assert code == 0
    assert mock_send.call_args.kwargs["dry_run"] is False
    assert mock_send.call_args.kwargs["reuse_downloaded"] is True


def test_cli_save_default_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bare ``invoice save --dry-run`` resolves the only provider flow."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch.object(OutgoingInvoiceHandler, "save_commission") as mock_save:
        code = main(["save", "--dry-run"])
    assert code == 0
    assert mock_save.call_args.kwargs["dry_run"] is True


def test_cli_save_unknown_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    code = main(["save", "--provider", "metaads", "--dry-run"])
    assert code == 2
    err = capsys.readouterr().err
    assert "googleads" in err


def test_cli_save_destination_line_points_at_commissions_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The confirmation must print the commissions folder, never the invoice folder."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch(
            "invoice_admin.handlers.outgoing_invoice.OutgoingInvoiceHandler.save_commission",
            return_value=MagicMock(),
        ),
        patch("builtins.input", return_value="y"),
    ):
        code = main(["save"])
    assert code == 0
    err = capsys.readouterr().err
    assert "GluggleJug Commissions" in err
    assert "GluggleJug GoogleAds" not in err


def test_cli_save_abort_on_no(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch("builtins.input", return_value="n"):
        code = main(["save"])
    assert code == 2


def test_cli_save_dry_run_skips_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch.object(OutgoingInvoiceHandler, "save_commission") as mock_save,
        patch("builtins.input") as mock_input,
    ):
        code = main(["save", "--dry-run"])
    assert code == 0
    mock_input.assert_not_called()
    assert mock_save.call_args.kwargs["dry_run"] is True


def test_cli_save_month_targets_subject_and_verifies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--month YYYY-MM`` narrows the Gmail query and pins the expected month."""
    from datetime import date
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with patch.object(OutgoingInvoiceHandler, "save_commission") as mock_save:
        code = main(["save", "--month", "2026-07", "--dry-run"])
    assert code == 0
    kwargs = mock_save.call_args.kwargs
    assert kwargs["expected_month"] == date(2026, 7, 1)
    assert 'subject:"July"' in kwargs["commission_query"]


def test_cli_save_invalid_month(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    assert main(["save", "--month", "2026-13", "--dry-run"]) == 2
    assert main(["save", "--month", "july", "--dry-run"]) == 2


def _save_report():
    from datetime import date
    from decimal import Decimal
    from types import SimpleNamespace

    return SimpleNamespace(
        pdf_path="/tmp/2026-11 Commission November €1234.50.pdf",
        commission_date=date(2026, 11, 1),
        amount_eur=Decimal("1234.50"),
        renamed_filename="2026-11 Commission November €1234.50.pdf",
    )


def test_cli_save_updates_commission_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A non-dry-run save upserts the CSV, updates Hanji and prints the agent block."""
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path, table=True)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    csv_path = tmp_path / "GluggleJug Commissions" / "commission_summary.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("Month,Commission Fee\n2026-10,500.00\n", encoding="utf-8")
    with (
        patch(
            "invoice_admin.handlers.outgoing_invoice.OutgoingInvoiceHandler.save_commission",
            return_value=_save_report(),
        ),
        patch(
            "invoice_admin.googleads.commission_table.update_hanji"
        ) as mock_hanji,
        patch("builtins.input", return_value="y"),
    ):
        code = main(["save"])
    assert code == 0
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2026-10,500.00\n"
        "2026-11,1234.50\n"
    )
    mock_hanji.assert_called_once()
    rows, title, _helper = mock_hanji.call_args.args
    assert title == "GluggleJug Commissions"
    assert str(rows["2026-11"]) == "1234.50"
    out = capsys.readouterr().out
    assert "Evernote note: GluggleJug Commissions" in out
    assert "Cell (row 11, column 2026): 1234.50" in out
    # 2026 sums to 1734.50: ROUND_HALF_UP → €1735, Ave 867.25 → €867.
    assert "Total 2026: €1735" in out
    assert "Ave 2026: €867" in out


def test_cli_save_dry_run_leaves_csv_and_never_calls_hanji(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend
    from invoice_admin.handlers.outgoing_invoice import OutgoingInvoiceHandler

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path, table=True)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    csv_path = tmp_path / "GluggleJug Commissions" / "commission_summary.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("Month,Commission Fee\n2026-10,500.00\n", encoding="utf-8")
    with (
        patch.object(OutgoingInvoiceHandler, "save_commission", return_value=_save_report()),
        patch(
            "invoice_admin.googleads.commission_table.update_hanji"
        ) as mock_hanji,
    ):
        code = main(["save", "--dry-run"])
    assert code == 0
    mock_hanji.assert_not_called()
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2026-10,500.00\n"
    )


def test_cli_save_hanji_failure_returns_1_with_pdf_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.commission_table import CommissionTableError
    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path, table=True)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    csv_path = tmp_path / "GluggleJug Commissions" / "commission_summary.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("Month,Commission Fee\n2026-10,500.00\n", encoding="utf-8")
    with (
        patch(
            "invoice_admin.handlers.outgoing_invoice.OutgoingInvoiceHandler.save_commission",
            return_value=_save_report(),
        ),
        patch(
            "invoice_admin.googleads.commission_table.update_hanji",
            side_effect=CommissionTableError("hanji exploded"),
        ),
        patch("builtins.input", return_value="y"),
    ):
        code = main(["save"])
    assert code == 1
    err = capsys.readouterr().err
    assert "Commission PDF saved successfully." in err
    assert "Commission PDF saved, but the table was not updated: hanji exploded" in err
    assert csv_path.read_text(encoding="utf-8") == (
        "Month,Commission Fee\n"
        "2026-10,500.00\n"
        "2026-11,1234.50\n"
    )


def test_cli_save_skips_table_when_table_note_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import MagicMock, patch

    from invoice_admin.googleads.gmail_api_backend import GmailApiReadBackend

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    monkeypatch.setattr(
        GmailApiReadBackend, "from_env", classmethod(lambda cls: MagicMock())
    )
    with (
        patch(
            "invoice_admin.handlers.outgoing_invoice.OutgoingInvoiceHandler.save_commission",
            return_value=_save_report(),
        ),
        patch(
            "invoice_admin.googleads.commission_table.update_hanji"
        ) as mock_hanji,
        patch("builtins.input", return_value="y"),
    ):
        code = main(["save"])
    assert code == 0
    mock_hanji.assert_not_called()
    assert not (tmp_path / "GluggleJug Commissions" / "commission_summary.csv").exists()


def test_cli_googleads_passthrough_removed() -> None:
    """The ``invoice googleads`` namespace no longer exists."""
    with pytest.raises(SystemExit):
        main(["googleads"])


def test_cli_ingest_email_no_gmail_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``invoice ingest --email`` without Gmail OAuth token returns 2 (auth error)."""
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("GOOGLE_OAUTH_TOKEN", raising=False)
    # Isolate HOME so the shared ~/.google/oauth_token.json default is not found.
    monkeypatch.setenv("HOME", str(tmp_path))
    _write_min_repo(tmp_path)
    from invoice_admin.core.spark_link import spark_deep_link

    url = spark_deep_link("<x@y.com>")
    code = main(["ingest", "--email", url])
    assert code == 2


def test_cli_review_requires_approve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    code = main(["review", "1"])
    assert code == 2


def test_cli_review_approve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from invoice_admin.core.tracker import Tracker

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    db = tmp_path / "state" / "tracker.sqlite"
    with Tracker(db) as t:
        rid = t.insert(
            "file",
            "ref-review",
            status="needs_review",
            invoice_type="needs_review",
            notes='{"original_type":"foyer_claim","original_confidence":0.55}',
        )
    code = main(["review", str(rid), "--approve"])
    assert code == 0
    with Tracker(db) as t:
        row = t.get(rid)
    assert row is not None
    assert row.status == "received"
    assert row.invoice_type == "foyer_claim"
    assert abs((row.classifier_conf or 0) - 0.55) < 1e-6


def test_cli_retry_requires_approve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    assert main(["retry", "1"]) == 2


def test_cli_retry_approve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from invoice_admin.core.tracker import Tracker

    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    db = tmp_path / "state" / "tracker.sqlite"
    with Tracker(db) as t:
        rid = t.insert("file", "ref-fail", status="failed", error='{"type":"X"}')
    code = main(["retry", str(rid), "--approve"])
    assert code == 0
    with Tracker(db) as t:
        row = t.get(rid)
    assert row is not None
    assert row.status == "received"
    assert row.error is None


def test_cli_watch_imap_missing_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    assert main(["watch", "--source", "imap"]) == 2


def test_cli_ingest_requires_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_ADMIN_REPO_ROOT", str(tmp_path))
    _write_min_repo(tmp_path)
    assert main(["ingest"]) == 2
