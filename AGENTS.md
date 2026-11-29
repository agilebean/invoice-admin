## Agent skills

### Issue tracker

GitHub Issues via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Brave for Google Ads

Google Ads pages, billing documents and every URL whose result depends on Chaehan's login are checked in his own Brave, attached through Selenium with Brave started on `--remote-debugging-port` (the brave-attach skill; the download code is `src/invoice_admin/googleads/browser_download.py`). A harness's built-in browser, such as Claude's browser pane, keeps another cookie jar and misreports the login, so it never decides whether a link works (constraint C3 in `docs/CONSTRAINTS_AND_WORKAROUNDS.md`). When this runtime cannot reach Brave, the workaround is built (`live_brave`, the docs, `launchd`) and its limits go into that file; the maintainer is asked only after the attach has been worked through there.
