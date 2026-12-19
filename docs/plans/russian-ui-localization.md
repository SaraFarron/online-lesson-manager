# Russian UI localization — Plan

## Goal
Every user-facing surface (Telegram bot screens and notifications, server-rendered
HTML pages, and backend messages shown to clients) displays Russian text, routed
through a keyed message catalog so later languages can be added without touching
call sites. Machine contracts (error `code` values, API field names, ISO timestamps,
callback/state IDs) stay unchanged.

## Scope (README.md sections covered)
- `## Интерфейс бота` — bot screens are Russian; the README already specifies Russian
  input formats (`ДД ММ`, `ЧЧ ММ`), which stay as they are.
- `## Уведомления` — notification titles, body labels, and fallback text.
- `## Фронтенд` — `templates/` pages and the HTMX fragment.
- Backend `detail=` messages returned to clients (decision: translate).

Current state (measured): no i18n layer exists; no Cyrillic literal appears in
`telegram/` or `backend/` `*.py`. Roughly 1,750 string literals sit in
`telegram/dialogs/`, 390 in `telegram/api/`, 85 in `telegram/shared/`, 55 in
`telegram/notifications/`, and 80 `detail=` messages in 13 backend files.

## Tasks

### 1. Message catalog mechanism
Create the catalog module(s), a lookup helper with a fallback policy, a key naming
convention (for example `bot.home.title`), and a test that every key used in code
exists in the `ru` catalog. Must be decided first; the backend/bot sharing question
in open questions blocks it.

### 2. Russian date, time, weekday, and month formatting
Replace English month/weekday labels and any `strftime` output shown to users with
catalog-backed Russian names. Machine-facing formats (`%Y%m%dT%H%M%S`, ISO
timestamps in API responses) are untouched.

### 3. Localize bot shared helpers
`telegram/shared/` (`feedback.py`, `pagination.py`, `inputs.py`,
`command_cleanup.py`, `access.py`, `student_labels.py`, `time_slots.py`) and
`telegram/api/errors.py` / `telegram/api/messages.py` error and status text. Error
`code` strings are not translated.

### 4. Localize notification rendering
`telegram/notifications/messages.py` (`_TITLES`, the "Open /start…" fallback, and
`Part N of M`) and `telegram/notifications/worker.py` user-visible text.

### 5. Localize onboarding, home, and settings dialogs
`telegram/dialogs/onboarding.py`, `home.py`, `settings.py`, `broadcast.py`. Keep
button `id`s and state names in English.

### 6. Localize schedule, vacations, and student profiles dialogs
`telegram/dialogs/schedule/`, `vacations.py`, `student_profiles.py`.

### 7. Localize lesson and break dialogs
`telegram/dialogs/lessons/` (about 710 literals) and `telegram/dialogs/breaks.py`.
Keep the "Enter time manually" / 5-minute toggle behavior unchanged.

### 8. Localize homework dialogs
`telegram/dialogs/homework/` (about 900 literals). Includes file-size and upload
messages; keep the homework text-pagination behavior unchanged.

### 9. Localize backend client-facing messages
Translate the `detail=` prose in `backend/*/router.py`, `service.py`,
`dependencies.py`, `exceptions.py`, and `homework/services/`. Keep `detail` values
that the bot or tests use as machine codes (for example `broadcast_preview_stale`,
`broadcast_operation_key_reused`) unchanged; translate only prose.

### 10. Localize HTML scaffold pages and HTMX fragment
`templates/base.html`, `index.html`, `login.html`, `register.html` (set
`lang="ru"`), and the `Refresh` label and server-time fragment in
`backend/pages/router.py`.

### 11. Update tests and documentation
Update English-text assertions in `tests/test_bot_*.py` and the backend tests that
assert prose `detail` messages; add focused tests only for catalog fallback and
completeness. Document the language and catalog convention in `AGENTS.md` and
`README.md`.

## Out of scope for this release
- Language selection per user or per Telegram `language_code`. Russian is the only
  locale; the catalog exists so another can be added later.
- Changes to scheduling rules, input formats (`ДД ММ`, `ЧЧ:ММ`), API field names,
  timestamp formats, error codes, or callback IDs.
- Translating README/AGENTS/docs content or developer-facing logs.
- Database schema changes or Alembic migrations (none expected, see open questions).

## Open questions
- **Shared catalog location.** `AGENTS.md` forbids the bot from importing backend
  packages, so backend and bot cannot share a catalog module directly. Options:
  (a) a neutral top-level package imported by both, or (b) one catalog per package
  with a parity test. Needs a decision before task 1.
- **Pluralization.** Russian needs plural forms (1 / 2–4 / 5+). Confirm whether any
  current strings require counted nouns (`Part N of M` has no plural today); if so,
  the catalog needs plural-aware entries.
- **Persisted notification text.** Confirm whether `backend/notifications/` stores
  rendered English content in the outbox or renders at claim time. If stored, the
  already-queued English intents keep English text, and a migration or claim-time
  rendering change would be needed. Claim-time rendering is suggested by the
  AGENTS.md "claim-time source-rich content" note, but unverified.
- **Backend `detail` consumers.** Confirm that no client parses backend prose
  (only `code`/status). Tests currently assert prose in
  `tests/test_homework_submissions.py` (for example `"Submission attachments exceed the 50 MiB limit"`),
  so those tests will change.
- **AGENTS.md "Known Issues / Tech Debt" section.** The skill asks to check it, but
  no such section exists in `AGENTS.md` (only `Feature Status` and
  `Compatibility Matrix`). Nothing from it was used for this plan.
