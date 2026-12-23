## Agent skills

### Issue tracker

GitHub Issues via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Saving a commission invoice

When Chaehan asks to save a commission invoice (the "save invoice" command), run `invoice save`. The command saves the PDF into the commissions folder, adds the month to `commission_summary.csv`, updates the Hanji note "GluggleJug Commissions", and prints the note title, the month row and that year's total. The command cannot reach Evernote, so in the same turn update the Evernote note "GluggleJug Commissions" through the Evernote MCP: call `get_note`, then `edit_note` with mode replace on the table under the heading "Commission per month" only. Add the month row above that year's total row and set the new total; a new year gets its own month row and total row at the end of the table. Nothing below that table is touched. Read the note back and check the month and the total against the printed block. Report the save done only when the CSV, the Hanji note and the Evernote note show the same month and total.

## Brave for Google Ads

Google Ads pages, billing documents and every URL whose result depends on Chaehan's login are checked in his own Brave, attached through Selenium with Brave started on `--remote-debugging-port` (the brave-attach skill; the download code is `src/invoice_admin/googleads/browser_download.py`). A harness's built-in browser, such as Claude's browser pane, keeps another cookie jar and misreports the login, so it never decides whether a link works (constraint C3 in `docs/CONSTRAINTS_AND_WORKAROUNDS.md`). When this runtime cannot reach Brave, the workaround is built (`live_brave`, the docs, `launchd`) and its limits go into that file; the maintainer is asked only after the attach has been worked through there.
