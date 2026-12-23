## Agent skills

### Issue tracker

GitHub Issues via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Saving a commission invoice

When Chaehan asks to save a commission invoice (the "save invoice" command), run `invoice save`. The command saves the PDF into the commissions folder, adds the month to `commission_summary.csv`, updates the Hanji note "GluggleJug Commissions", and prints the Evernote note title, the month's cell as `Cell (row 11, column 2026): 1234.50`, and that year's `Total 2026: €1735` and `Ave 2026: €867`. The Evernote note's table has one column per year (2023, 2024, ... left to right), a header row starting `| Year |`, then a `**Total**` row and an `**Ave**` row, then the twelve month rows 12 at the top down to 01. The command cannot reach Evernote, so in the same turn update that existing table through the Evernote MCP: call `get_note`, find the table whose first row is `| Year | 2023 | 2024 | ...`, and call `edit_note` with mode replace on that table only. Write the amount into the empty cell at the month's row and the year's column, and set that year's Total and Ave cells to the printed values. When the year has no column yet, add one column at the right of the same table with its month cell, Total and Ave. Never add a second table, never change the row order (12 at the top, 01 at the bottom), and touch nothing else in the note. Read the note back and compare the cell, the Total and the Ave with the printed block. Report the save done only when the CSV, the Hanji note and the Evernote note show the same month, Total and Ave.

## Brave for Google Ads

Google Ads pages, billing documents and every URL whose result depends on Chaehan's login are checked in his own Brave, attached through Selenium with Brave started on `--remote-debugging-port` (the brave-attach skill; the download code is `src/invoice_admin/googleads/browser_download.py`). A harness's built-in browser, such as Claude's browser pane, keeps another cookie jar and misreports the login, so it never decides whether a link works (constraint C3 in `docs/CONSTRAINTS_AND_WORKAROUNDS.md`). When this runtime cannot reach Brave, the workaround is built (`live_brave`, the docs, `launchd`) and its limits go into that file; the maintainer is asked only after the attach has been worked through there.
