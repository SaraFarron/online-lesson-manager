# Online Lesson Manager — Agent Instructions

Scheduling backend for online tutors (teachers/students), with a Telegram
onboarding bot and a planned HTMX frontend as separate clients. Full product spec
(roles, scheduling rules, notifications) lives in [README.md](./README.md)
(written in Russian) — read it before implementing scheduling/notification
features.

## Commands

- Install: `uv sync` (`pyproject.toml` declares ranges; `uv.lock` pins versions).
- Dev server on SQLite: `fastapi run backend/main.py` (`DATABASE_URL` in `.env`,
  default `dev.db`).
- PostgreSQL dev stack with hot reload: `docker compose up -d --build`. It runs
  `alembic upgrade head` on start. Host-side schedule concurrency check:
  `uv run --env-file .env pytest -q tests/test_schedule_concurrency.py`.
- Bot: `uv run python -m telegram`, or `docker compose --profile bot up --build`.
  `BOT_SERVICE_CREDENTIAL` must equal backend `TELEGRAM_SERVICE_CREDENTIAL`;
  `BOT_NOTIFICATION_SERVICE_CREDENTIAL` must equal backend
  `NOTIFICATIONS_SERVICE_CREDENTIAL`. Run one polling bot per token. Deployment
  details are in [README.md](./README.md).
- Migrations: `alembic upgrade head` (automatic in the Docker entrypoint).
  New files are named `YYYY-MM-DD_slug.py` (`file_template` in `alembic.ini`).
- Homework files live in private backend storage at `HOMEWORK_STORAGE_PATH`
  (default `./homework-storage`; Compose mounts the `homework_data` volume).
  Run `docker compose run --rm app python -m backend.homework.cleanup` daily.
  Back up the volume together with the database.
- Before considering a change done:
  ```shell
  uv run ruff check --fix backend telegram i18n tests
  uv run ruff format backend telegram i18n tests
  uv run mypy backend   # strict; alembic/ excluded
  uv run mypy telegram
  uv run pytest -q tests
  ```
  Bot-only validation: `uv run ruff check telegram tests`,
  `uv run ruff format --check telegram tests`, `uv run mypy telegram`.

## Notification delivery (authoritative)

This section is the single statement of delivery guarantees; other sections link here.

- Requirements: latest migrations; distinct `NOTIFICATIONS_SERVICE_CREDENTIAL`
  and `BOT_NOTIFICATION_SERVICE_CREDENTIAL`; exactly one producer process
  (`python -m backend.notifications`, every 30 s); exactly one polling bot per
  token, whose serial notification sender shares the polling Bot session.
- Monitor `/health`, the protected notification queue-count endpoint (counts
  only), and worker claim/ack outcome logs.
- Claims use 60-second leases and bounded retries. Delivery is **not
  exactly-once**: a Telegram acceptance followed by a lost response/ack or a
  worker crash can produce a duplicate.
- Uncertain publications are reconciled with the same operation key. Never create
  a replacement publication or send from a dialog, and do not add another
  polling or sending process.
- Teacher-owned results show `unknown` when the outcome is uncertain; never
  assert that Telegram did not receive a message.
- Never log chat IDs or message contents.
- Producers and recipient rules: broadcast confirmation snapshots the active
  linked roster and writes one intent per student in the outbox. Claim-time
  linkage and routing are revalidated, and invalid recipients are suppressed.

## Architecture

### Routers

`backend/main.py` mounts, under `settings.API_V1_STR` (`/api/v1`): `auth`,
`telegram`, `lessons`, `recurrent-lessons`, `breaks`, `recurrent-breaks`,
`vacations`, `schedule`, `events`, `homework`, `notifications`, and `broadcasts`.
Unprefixed: `pages` (server-rendered Jinja2), `htmx` fragments, `/health`, and
`/static`. API docs are enabled only in `local` and `staging`.

### Events (the core abstraction)

- `backend/events/` defines `Event`, `RecurrentEvent`, and `RecurrentCancels`,
  plus composable `EventValidator` classes (`validators.py`: time overlap, user
  existence, teacher conflicts).
- `lessons/`, `breaks/`, and `vacations/` reuse the `events` validators and
  schemas and specialize `event_type` (`EventType`: `LESSON`, `BREAK`,
  `VACATION`). Follow this compose-don't-duplicate pattern for any new
  event-like domain.
- Recurring events have an `interval` and `interval_end`. A skipped occurrence
  is a row in `RecurrentCancels`; the series is never mutated to skip it.
- Management reads and schemas live in `backend/events/management/`, revision
  hashes in `backend/events/revisions.py`, and mutation implementations in
  `backend/events/mutations/`.
- `backend/events/service.py` is the explicit public facade for mutation
  callers. Never route implementation imports around it.
- `backend/events/visibility.py` computes vacation-hidden occurrences. The
  internal range service returns teacher-scoped raw occurrences. Callers must
  apply viewer authorization before returning another user's event details.

### Auth and Telegram identity

- Roles: `ADMIN` / `TEACHER` / `STUDENT` (StrEnum on `User.role`). Students link
  to a teacher through `User.teacher_id`.
- JWT via PyJWT; passwords via `pwdlib[argon2,bcrypt]`.
- Telegram identity lives on `User` (`telegram_user_id`, unique 64-bit). The
  private chat ID is routing only. Telegram-only users have no email or password
  and cannot use password login or add password credentials.
- `backend/telegram/` provides trusted session, registration, and invitation
  routes authenticated by `X-Bot-Service-Key` (`TELEGRAM_SERVICE_CREDENTIAL`).
- Registration owns one transaction. `auth.service.add_*` helpers only flush.
- Profile routes require the owner or a superuser. Profile PUT is a partial update.

### Teacher–student links and removal

- Teacher-owned student profiles use a minimal projection and one
  `StudentTeacherRelationship` per link. `User.teacher_id` remains the active
  link authority.
- `StudentAction` is immutable metadata scoped to one relationship. There is no
  historical backfill.
- Removal detaches only. The preview expires after five minutes. Confirmation
  rechecks impact under the schedule guard. Old links stay read-only. Rejoin
  creates a fresh history scope.
- Downgrade limits: `2026-11-03_teacher_student_profiles.py` refuses while
  retained history, known link dates/removals, or usernames exist.
  `2026-11-04_student_removal_operations.py` refuses while retry or cleanup
  records exist. A schema downgrade cannot restore removed events or staged
  files. Back up the database and private homework storage before any
  operational rollback.

### Telegram client (`telegram/`)

- A separate aiogram 3 / aiogram-dialog 2 client. It is not a backend adapter.
- `telegram/api/` holds typed async HTTP contracts and transfers.
  `telegram/shared/` holds flow-independent helpers. `telegram/dialogs/` groups
  UI flows by feature.
- Memory-only drafts and JWT cache, a bounded circuit breaker, and per-user
  update isolation.
- Normal inline and text-input transitions edit the active screen. Completed
  users recover through `/start` after a restart; incomplete drafts restart.
- Never import backend models, settings, or services into the bot, and never
  start polling inside FastAPI.

### Partially implemented packages

Do not assume behavior exists just because a package exists.

- `backend/homework/`: metadata, private attachment staging and transfer, and
  the use cases in `backend/homework/services/`. The backend supports teacher
  assignment creation, authorized assignment and material reads, student
  submission and completion, teacher review, manual completion, and deletion
  with recoverable file cleanup. Telegram supports assignment creation, student
  browsing, downloads and submissions, and teacher review, completion, and
  deletion.
- `backend/schedule/router.py` defines the authenticated `/day` and `/week`
  endpoints, wired in `backend/main.py`.
- `backend/notifications/`: a durable outbox, a protected delivery API,
  schedule and homework intent producers, and teacher broadcast
  preview/publish/results. The top-level Telegram process claims and delivers
  intents through one serial worker, with claim-time source and recipient
  revalidation, source-rich text, owner-editable settings, and a teacher-only
  broadcast dialog.
- Legacy `Notification` ORM model (`backend/notifications/models.py`): its table
  still exists in migration history. Do not remove the class without a
  migration plan, because autogenerate would propose a drop.

### Configuration

- One `BaseSettings` per domain. `backend/config.py` (`Settings`, no prefix)
  holds global settings. `backend/auth/config.py` (`AuthConfig`,
  `env_prefix="AUTH_"`) and the homework, notifications, and telegram configs
  are domain-scoped.
- Add new env vars to the owning domain's config, not the global one.

## Feature Status (vs product spec)

[README.md](./README.md) (Russian) is the full product spec. This table maps
it to what's actually implemented, so planning/coding tasks don't redo
finished work or assume unbuilt features exist. Keep it updated when you ship
a README-described feature.

| README section | Status | Notes |
|---|---|---|
| Teacher/student registration (`/auth/register`, `/auth/login`) | **Done** | Password auth retained; trusted Telegram API and private-chat `/start` teacher/student wizards implemented. Teacher invitations use short `t_[A-Z0-9]{6}` codes in `/start` payloads; existing codes can be replaced with the explicit rotation command. No account merging/password addition for Telegram-only users. |
| Teacher settings (work hours, lesson length, break, max/day) | **Done** | Validated work hours, JSON ISO weekdays, lesson length, break, max/day and max consecutive preferences are persisted with README defaults and editable in Telegram Settings. Workdays/hours, lesson duration, daily/consecutive limits, and snapshotted automatic post-lesson breaks are enforced. |
| Student settings (notifications) | **Partial** | Validated digest minutes-of-local-day, lesson reminder minutes (1–600), homework days; null disables. Safe partial updates and Telegram Settings editing are implemented. Digest, lesson and incomplete-homework intents plus independent assignment/submission push toggles are delivered by the serial worker; claim-time content is source-rich and recipient-scoped. |
| Lessons / breaks / vacations CRUD (one-off + recurring) | **Done** | Shared UTC normalization, recurring occurrence/cancellation lifecycle, teacher-scoped conflict validation, vacation visibility, confirmed manual-break displacement, teacher-local workday/hour checks, lesson duration defaults/authorization, daily/consecutive limits, database-backed per-teacher mutation serialization, and derived automatic post-lesson reservations are implemented. Weekly lessons and manual breaks may have a null `interval_end` for a genuinely open-ended series; their writes validate one recurrence-timezone calendar year, not an infinite conflict horizon. Open-ended break displacement is limited to that validation window and does not schedule later cancellations. Recurring vacations remain finite; finite recurrences retain the ten-year limit. Lesson snapshots default to zero for existing rows; preference changes apply only to future writes. Read-only advisory `GET /api/v1/events/available-start-times` and `/available-break-end-times` return clock-aligned (5 or 15 minute) local times that pass the same rules as a one-off write, via the shared `evaluate_schedule_candidates` used by `validate_schedule_change`; they never reserve a slot, skip the mutation guard and are not authoritative. `GET /api/v1/vacations/upcoming` hides finished vacations. |
| Schedule viewing (day/week, timeline, teacher sees student names) | **Partial** | Authenticated viewer-local day/week endpoints and live Telegram Today/This week screens are implemented, including role-scoped results, previous/next-week navigation, capitalized compact weekday/date labels, `⏳`/`✅`/`▶️` for upcoming/past/ongoing rows, shorter derived-break labels, no title line, a blank line before the timezone footer, an `Updated` line after it only for snapshots more than one hour old, human snapshot time, DST fold labels, explicit cross-midnight dates, and overflow-only pagination without page counters or a Refresh control. Offline schedule viewing is memory-only and schedule-only, restricted to exact cached ranges under one hour and identities checked within 24 hours; restarts clear it. HTMX/arbitrary-date UI remains unimplemented. |
| Notifications (morning digest, before-lesson, broadcast, homework) | **Partial** | Viewer-scoped daily digests, exact-occurrence student lesson reminders, due incomplete-homework reminders, transactional assignment/submission pushes, and one-time teacher broadcasts are implemented. Broadcast previews bind text and active linked roster; confirmation transactionally creates per-recipient intents. The protected claim/ack API revalidates recipients and sources; one serial sender shares the polling Bot session, and Compose runs the producer. Telegram settings and safe claim-time content are implemented. Delivery is not exactly-once; see [Notification delivery](#notification-delivery-authoritative). |
| Homework (assign/submit/mark done) | **Done** | Approved contract, metadata, authenticated private attachment staging/download, teacher assignment creation, active-link-scoped paginated assignment/material reads, versioned student text/file submissions, teacher submission review, idempotent manual completion, and recoverable deletion exist in the backend. Assignment publication and finalized submission versions transactionally create notification intents when enabled and routable; exact linked-lesson incomplete reminders are produced separately. Telegram supports teacher assignment creation with exact upcoming lesson links, student paginated browsing/downloads and explicit versioned submissions, plus teacher filtering/review of current and prior solutions, separate streamed downloads, manual completion, and confirmed deletion with unknown-outcome reconciliation. Dispatcher cross-flow/restart/storage recovery, ownership, file persistence, migrations, and deployment configuration are verified. The notification worker sends source-rich assignment, reminder, and submission content from revalidated records. |
| Student profile view for teacher (history, delete w/ confirm) | **Done** | Minimal active/former profile projections, link date and username metadata, homework summary, immutable latest-ten action history, and confirmed detach are implemented. Former profiles and retained homework are read-only; rejoin starts a new relationship without transferring history or old homework access. Removal retains past events/homework/committed files, truncates future recurrences, removes future one-offs, revokes staged uploads, and suppresses unsent notification intents. |
| Telegram bot | **Partial** | Separate polling client, teacher/student wizards, invitation/code entry, role homes, editable post-onboarding settings (opened with `/settings`, vacations with `/vacations`, both published in the private-chat command menu at startup rather than as home buttons), lesson/event management with automatic-break previews, manual breaks, vacations, retry/recovery and edit-in-place screens. Weekly lesson and manual-break creation default to no end, with optional inclusive end-date editing; accepted lesson/break/vacation-time, broadcast, assignment and solution text messages are cleaned up after successful acceptance; single-page labels are hidden. Break updates start from a populated review and preserve finite/null cutoffs, legacy intervals, and recurrence mode/timezone. Vacations are whole local days (first and last date only, shown with short months), listed one per row without finished ones; creation defaults teachers to personal with an optional student picker, and focused date edits return to review with Back restoration. Existing vacations are not migrated; editing one re-saves it as whole days. Break detail deletes in one tap (no confirmation; lesson and vacation deletes still confirm); open-ended breaks show `No end date`. Date prompts omit timezone hints but still parse in the saved viewer timezone. Live Today/week schedules use capitalized dates, `⏳`/`✅`/`▶️` markers, and concise automatic-break labels; overflow-only page controls and recovery by returning home/reopening or switching period/week remain. Offline schedule entry is restricted to previously authorized identities and exact memory-cached ranges (less than one hour old, with authorization less than 24 hours old); it exposes no settings, homework or mutations, and restarts clear the cache. Lesson creation, lesson edit/move and break create/update choose start times (and break end times) from a paginated four-column grid of available times with a 15/5-minute toggle (default 15, kept for one flow) and an `Enter time manually` typed fallback that keeps the previous validation and break-displacement path; legacy break intervals with seconds or another end date stay typed, and slot lists are never cached offline. Private-chat command messages are deleted silently by an outer middleware; `/start` sends no extra keyboard-removal message. Lesson and break management each show one paginated one-per-row list of upcoming one-off and weekly items ordered by next occurrence (`GET /api/v1/lessons/upcoming`, `/breaks/upcoming`; read-only, no migration), break creation starts from an Add break kind choice, list/break screens use short months, and no screen has a manual Refresh button. Student lists show one name (full name, else username) and profiles hide empty homework/history sections. Teacher student profiles/history and confirmation-bound detach are available with the active list (the former-student list is intentionally not exposed in the UI; backend endpoints remain), stale-preview refresh, and same-operation retry after uncertain results. Typed homework APIs and teacher assignment (published directly from the compose screen)/review/management plus student browse/download/submission dialogs are implemented and cross-flow/restart/storage recovery is verified. The serial notification sender shares the polling Bot session; owner-editable notification settings, escaped source-rich messages, and teacher broadcast composition, confirmation, reconciliation, and delivery-result screens are implemented. |
| HTMX frontend | **Scaffold only** | `templates/` has base/index/login/register pages and one HTMX fragment (`/htmx/server-time`); no real page is wired to the API yet. |

## Telegram UI contract

The implementation plans in [docs/plans/](docs/plans/) record how each screen
was reached. The rules below are the current contract. Earlier README
presentation (month-first dates, UTC-offset labels, Refresh controls) is
superseded. API timestamp formats, scheduling rules, authorization, and
break-displacement/deletion semantics are unchanged. Primary plans:
[telegram-scheduling-and-settings-ui](docs/plans/telegram-scheduling-and-settings-ui.md),
[telegram-interface-streamlining](docs/plans/telegram-interface-streamlining.md),
[telegram-ui-cleanup](docs/plans/telegram-ui-cleanup.md),
[telegram-polish-and-time-slots](docs/plans/telegram-polish-and-time-slots.md),
[telegram-lists-and-breaks-cleanup](docs/plans/telegram-lists-and-breaks-cleanup.md),
[telegram-ui-refinements](docs/plans/telegram-ui-refinements.md),
[telegram-event-editor-consistency](docs/plans/telegram-event-editor-consistency.md),
and [telegram-error-emphasis](docs/plans/telegram-error-emphasis.md).

- **Input**: day-first dates. Prompts omit timezone hints but parse in the
  saved viewer timezone.
- **Schedule screens**: capitalized compact weekday/date labels; `⏳` upcoming,
  `✅` past, `▶️` ongoing; no `[PAST]`/`[ONGOING]` markers and no title line; a
  blank line before the timezone footer; an `Updated` line only for snapshots
  older than one hour; overflow-only pagination without page counters. Derived
  automatic-break rows omit `(read-only)` but remain non-editable.
- **Offline schedule**: memory-only, schedule-only, exact cached ranges under one
  hour, identities checked within 24 hours. Restarts clear it. No settings,
  homework, or mutations. Slot lists are never cached.
- **Navigation**: `/settings` and `/vacations` are commands, published in the
  private-chat command menu at startup, not home buttons. The home screen has no
  "Former students" entry; the former-student list is not exposed in the UI.
  Private-chat command messages are deleted silently by an outer middleware.
  `/start` sends no extra keyboard-removal message.
- **Lists**: lesson and break management each show one paginated, one-per-row
  list of upcoming one-off and weekly items, ordered by next occurrence
  (`GET /api/v1/lessons/upcoming`, `/breaks/upcoming`). Break creation starts
  from an "Add break" kind choice. Short months. No manual Refresh control on any
  screen. Single-page labels are hidden.
- **Start and end times**: lesson create/edit/move and break create/update pick
  times from a paginated four-column grid with a 15/5-minute toggle (default 15,
  kept for one flow). An `Enter time manually` fallback keeps the previous
  validation and break-displacement path. Legacy break intervals with seconds or
  another end date stay typed. Advisory slot endpoints never reserve a slot.
- **Recurrence**: weekly lessons and manual breaks default to no end
  (`interval_end` null); optional inclusive end-date editing. Break updates start
  from a populated review and preserve finite/null cutoffs, legacy intervals, and
  recurrence mode/timezone. Break detail deletes in one tap; lesson and vacation
  deletes still confirm. Open-ended breaks show `No end date`.
- **Vacations**: whole local days (first and last date, short months), one per
  row, finished vacations hidden. Creation defaults teachers to personal with an
  optional student picker. Focused date edits return to review with Back
  restoration. Existing vacations are not migrated; editing one re-saves it as
  whole days. There is no vacation start-time step.
- **Students and profiles**: a student shows one name (full name, else
  username). Empty homework and history sections are hidden. Detach is
  confirmation-bound, with stale-preview refresh and same-operation retry after
  an uncertain result.
- **Homework**: teacher assignments are published directly from the compose
  screen (no separate Review step), with exact upcoming lesson links. Long text is
  paginated inline without truncation.
- **Messages**: accepted lesson, break, vacation-time, broadcast, assignment, and
  solution text messages are deleted after successful acceptance.
- **Errors**: escaped errors and attention notices lead the active screen. Ordinary
  failures add no messages and no callback popups. Retry and reconciliation are
  safe.
- Preserve drafts, buttons, and safe retry/reconciliation when changing these
  dialogs.

## Scheduling Foundation Boundaries

- Event and cancellation columns are naive database timestamps whose stored values
  are UTC. API input without an offset means UTC; responses use offset-bearing
  UTC values. New recurrences snapshot the teacher's timezone; legacy series keep
  UTC-step behavior. Read [README.md](./README.md) before changing schedule
  behavior.
- Authenticated `/api/v1/schedule/day` and `/api/v1/schedule/week` apply viewer
  authorization before shaping or caching results. Never return teacher-wide raw
  event details to a student.
- A null `interval_end` means only an open-ended weekly lesson or manual break.
  Open-ended writes validate one calendar year from series start in the
  recurrence timezone. That is a validation bound, never a stored cutoff or an
  infinite-conflict guarantee. Break displacement is limited to that window and
  does not schedule later cancellations. Finite series keep the ten-year limit;
  recurring vacations stay finite.
- Apply `2026-10-27_open_ended_weekly_lessons.py` and
  `2026-10-29_open_ended_weekly_breaks.py` before backend or bot rollout. Their
  downgrades refuse before mutation while the matching null cutoffs remain.
- Workday/hour and duration enforcement, daily/consecutive limits, and
  database-backed mutation serialization apply to every write. Automatic breaks
  derive from each lesson's snapshotted duration. Existing lessons and series
  default to zero. Preference changes affect future writes only. Reservations are
  read-only, follow parent cancellation and visibility, may extend beyond work
  hours or local midnight, and do not count as lessons.
- Confirmed break creation permanently deletes one-off lessons or cancels exact
  recurring occurrences. Deleting the break does not restore them. Keep this
  break-displacement confirmation and vacation display-only semantics stable.

## Verification status

- Not performed here: PostgreSQL-only tests (skipped without
  `SCHEDULE_TEST_DATABASE_URL`), live Telegram actions, separate-server HTTPS, and
  narrow-screen Telegram checks. Do not infer them from automated test results.
- Status details and evidence: [completion-record-reconciliation](docs/plans/completion-record-reconciliation.md)
  and [telegram-event-editor-consistency](docs/plans/telegram-event-editor-consistency.md).

## Declared dependency floors

`pyproject.toml` declares ranges, not exact pins. Examples in this file assume these
floors or newer:

| Dependency | Declared | Notes |
|---|---|---|
| Python | `>=3.14,<4.0` | `requires-python`; Docker uses `python:3.14-slim` |
| FastAPI | `>=0.141.1,<1.0.0` | `fastapi[standard]` |
| pydantic-settings | `>=2.4.0,<3.0.0` | Separate package since Pydantic v2 |
| SQLAlchemy | `>=2.0.0,<3.0.0` | Async API only (`AsyncSession`, `async_sessionmaker`) |
| Alembic | `>=1.13.0,<2.0.0` | Async env (`alembic/env.py`) |
| httpx | `>=0.27,<1` | `ASGITransport` for in-process tests |
| PyJWT | `>=2.9.0,<3.0.0` | `import jwt`; `python-jose` is not used |
| aiogram / aiogram-dialog | `>=3.31,<4` / `>=2.6,<3` | Telegram client only |
| ruff / mypy / pytest | `>=0.6.0,<1.0.0` / `>=1.8.0,<3.0.0` / `>=8.0.0,<9.0.0` | Dev group |

## Project layout

Organize by domain, one package per bounded context. Domain packages include the
modules they need, such as `router.py`, `schemas.py`, `service.py`,
`dependencies.py`, `config.py`, and `exceptions.py`. Examples: `auth/`, `events/`,
`homework/`, `notifications/`.

- `backend/events/`: `management/`, `mutations/`, `revisions.py`, `service.py`
  (facade).
- `backend/homework/services/`: assignment, read, submission, and attachment use
  cases.
- `telegram/`: `api/`, `shared/`, `dialogs/`.
- `i18n/`, `alembic/`, `templates/`, `static/`, `tests/`, `docs/plans/`.

Adding a top-level package requires three changes: add it to `pyproject.toml`
(`packages`), copy it in the `Dockerfile`, and bind-mount it in
`docker-compose.yml` for the dev stack. Without the `i18n` copy, the image cannot
import the backend.

Cross-domain imports use the explicit module name. Never use `import *`.

```python
from backend.auth import constants as auth_constants
from backend.notifications import service as notification_service
```

## Localization

- The Russian catalog lives in the top-level `i18n/` package: `ru.py`
  (`MESSAGES`, keyed by dotted English keys such as `bot.lessons.*`, `api.*`,
  `notification.*`, `pages.*`), `lookup.py` (`t`, `plural`, `template`), and
  `types.py` (`Message`, `PluralForms`).
- Backend and `telegram/` use `from i18n import t` for user-visible text. The bot
  must not import backend packages (`tests/test_package_boundaries.py`).
- Keep machine values untranslated: callback and button IDs, state names, API
  field names, machine error codes, ISO timestamps, and `%z`.
- Dates render in Russian "Day Month" order through the helpers in
  `telegram/shared/inputs.py`.
- Every new user-visible string needs a key in `i18n/ru.py`.
  `tests/test_i18n_catalog.py` scans literal `t("...")` keys. Keep keys literal
  rather than built dynamically, or the scan loses coverage.
- Quoting Russian UI text is the only reason to write Russian in this file.

## Code rules

- **Routes**: `async def` for non-blocking I/O. Plain `def` for blocking I/O with
  no async client (FastAPI runs it in the threadpool, default 40 threads).
  `async def` plus `run_in_threadpool` for a mix. Never call `time.sleep`,
  `requests`, or a sync DB driver inside `async def`.
- **Background work**: work that must survive a restart uses the durable
  notifications outbox or a scheduled command (`backend.homework.cleanup`). Don't
  use in-process `BackgroundTasks` for work that must not be lost.
- **Dependencies**: use `Annotated[T, Depends(...)]` aliases such as `SessionDep`,
  `CurrentUser`, `SuperUser`, and `OwnedProfileUser` (`backend/auth/dependencies.py`).
  Validate in the dependency and raise there. Dependencies are cached per request.
  Share a dependency only with the same path-variable name.
- **Errors**: catch specific exception classes. Never catch broad `Exception`
  around a route body. Raise a meaningful HTTP status.
- **Schemas**: pick a field as required or optional. Don't pair a constraint with a
  contradicting default (`Field(ge=18, default=None)`).
- **Database**: SQLAlchemy 2.0 async. Models inherit `backend.models.Base`, which
  carries the naming convention. Tables are singular, `lower_snake_case`. Use `_at`
  for datetimes and `_date` for dates. Use the same FK column name everywhere.
  Do joins, aggregation, and JSON shaping in SQL, then hydrate into Pydantic for
  response validation.
- **Migrations**: static and reversible. Don't edit, rename, or reorder existing
  migration files; add a new one. Alembic uses the async template.
- **Events**: callers import mutation code through `backend/events/service.py`
  only.
- **Docs**: routers declare `responses=` for each documented error status (see
  `backend/schedule/router.py`).

## Testing

- Tests use `httpx.AsyncClient` with `ASGITransport(app=app)`. `asyncio_mode = "auto"`
  is set in `pyproject.toml`, so async tests need no `@pytest.mark.asyncio`.
- Each test gets an isolated real SQLite database (`tests/conftest.py`). Don't mock
  the database in integration tests.
- PostgreSQL-only tests read `SCHEDULE_TEST_DATABASE_URL` and skip without it.
- Override dependencies with `app.dependency_overrides`, not by monkeypatching:

  ```python
  from datetime import UTC, datetime

  from backend.main import app
  from backend.schedule.router import get_schedule_clock


  @pytest.fixture
  def fixed_clock():
      app.dependency_overrides[get_schedule_clock] = lambda: datetime(2026, 1, 5, 9, tzinfo=UTC)
      yield
      app.dependency_overrides.pop(get_schedule_clock, None)
  ```

  Other overridable dependencies include `get_db` (set by the `db_session`
  fixture), `get_homework_settings`, `get_notification_settings`,
  `get_notification_clock`, and `get_telegram_settings`.
- Auth tests send real JWTs rather than overriding the auth dependency.
- Bot tests feed simulated aiogram updates through a recording Bot API transport
  against the real backend (`tests/bot_support.py`).
- Smoke check: `uv run pytest -q tests/test_smoke.py`. Full run:
  `uv run pytest -q tests`.

## Planning docs

For release plans, decomposing a README.md feature into small tasks, or drafting a
task description for an AI agent or human, use the
[plan-feature skill](.github/skills/plan-feature/SKILL.md). Store new plan and task
Markdown files in [docs/plans/](docs/plans/), never in the repository root. Update
relative links and repository references whenever a plan moves. Keep planning
templates and workflow instructions in
[.github/skills/plan-feature/](.github/skills/plan-feature/). Completed plans stay
in `docs/plans/` as project documentation.
