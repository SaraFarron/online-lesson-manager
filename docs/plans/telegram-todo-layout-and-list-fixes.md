# Telegram bot layout and list fixes from todo.txt — Plan

## Goal

Make four Telegram screens simpler and easier to read on a phone: the teacher's
working-days picker lays out vertically, weekly lessons in the manage-events
list show their weekday instead of a date, lesson creation stops offering
"Enter time manually" when there are no free times, and the vacations screen
shows the vacation list directly instead of behind a "Vacation list" button.

## Scope (README.md sections covered)

- Teacher settings: working days (README "Настройки преподавателя").
- Lessons: weekly lesson display and lesson creation (README "Уроки / перерывы / отпуска").
- Vacations: vacation list screen (README "Отпуска").
- No README behaviour changes. Scheduling rules, API contracts, and
  authorization are unchanged. Backend code and migrations are not touched.

## Current state (verified in code)

- **Working days** are a `Multiselect` in a `Window` with no `Column` wrapper, so
  the seven day buttons render in one row
  ([telegram/dialogs/settings.py:1038-1047](../../telegram/dialogs/settings.py)).
  The `Column` pattern is used by other pickers, e.g. the vacation subject
  picker ([telegram/dialogs/vacations.py:1046](../../telegram/dialogs/vacations.py)).
- **Manage-events list labels** build `"{Weekly|One time} · [subject ·] {when}"`
  for every item, where `when` is the full date and time of
  `next_occurrence_start or start`
  ([telegram/dialogs/lessons/management.py:294-307](../../telegram/dialogs/lessons/management.py)).
  Weekly items therefore show a date instead of a weekday.
- **Lesson creation time screen** always renders the "Enter time manually" button
  ([telegram/dialogs/lessons/creation.py:1250-1252](../../telegram/dialogs/lessons/creation.py)),
  even when `slot_options` is empty. The prompt already says
  `No free times on {date}. Choose another date.`
  ([creation.py:277-283](../../telegram/dialogs/lessons/creation.py)). Only the
  "Retry" button is conditional (`when="slots_failed"`).
- **Vacations main screen** is a menu window with "Vacation list", "Add vacation",
  and "Back to home" buttons ([vacations.py:1034-1043](../../telegram/dialogs/vacations.py)).
  "Vacation list" calls `open_vacation_list`, which loads page 0 through
  `_load_page` ([vacations.py:121-156](../../telegram/dialogs/vacations.py),
  [vacations.py:159-161](../../telegram/dialogs/vacations.py)). The list window
  is `VacationScreens.events` with its own `list_data` getter and pagination
  ([vacations.py:1078-1111](../../telegram/dialogs/vacations.py)).
- **Helpers already exist:** `DAY_NAMES`, `format_human_time`, and
  `format_human_date(..., weekday=True)` in
  [telegram/shared/inputs.py](../../telegram/shared/inputs.py).

## Tasks

### 1. Stack the working-days buttons vertically in teacher settings

Wrap the `Multiselect` in the working-days window
([settings.py:1040](../../telegram/dialogs/settings.py)) in a `Column`, so each
weekday gets its own row. Keep the header, "Apply working days", and "Back"
buttons unchanged. Do not change the onboarding day picker in this task (see
open questions).

Reuse: existing `Multiselect`, `days_data`, and `save_working_days`.
Source: "teacher settings, workday screen - all weekdays are in row, phone user cannot see them, make in column".

Tests: none required by the change itself. Verify by rendering the window in the
existing bot test transport, or by checking the keyboard rows in a bot test
that opens the days screen.

### 2. Show the weekday instead of the date for weekly items in manage events

In `_list_label` ([management.py:294-307](../../telegram/dialogs/lessons/management.py)),
when `item.is_recurrent` is true, replace the date with the weekday and time of
the next occurrence, for example `Weekly · Mon 10:00` (teacher rows keep the
subject: `Weekly · Math · Mon 10:00`). One-time items keep the current format.
Build the label from `DAY_NAMES[start.weekday()]` and `format_human_time`, in the
viewer's timezone, via a small helper next to `_format_list_datetime`. Do not
change the detail screen, which still shows the full first-lesson interval.

Reuse: `DAY_NAMES` and `format_human_time` from `telegram/shared/inputs.py`;
`_format_list_datetime` for the one-time branch; the existing
`visibility_status` suffix.
Source: "in manage events screen, weekly lessons should display weekday, not the date".

Tests: one focused case in the existing bot tests: a weekly lesson row shows a
weekday and no month name, and a one-time lesson row still shows its date.

### 3. Hide "Enter time manually" when lesson creation has no free times

In the lesson start-time window
([creation.py:1248-1252](../../telegram/dialogs/lessons/creation.py)), show the
"Enter time manually" button only when slots exist or the slot read failed.
Use a getter flag (for example `can_enter_manually`, true when `slot_options` is
non-empty or `slots_failed` is true) and a `when=` condition. When the day has no
free times, the screen shows the existing `No free times on {date}. Choose another date.`
prompt plus "Change date" and "Cancel". Keep "Retry" and "Enter time manually"
for backend failures (`slots_failed`).

Reuse: `slot_picker_data`, `slot_options`, `slots_failed`, and the existing
`start_date_data` prompt logic at [creation.py:277-289](../../telegram/dialogs/lessons/creation.py).
Source: "in case there are no free time while creating a lesson - do not show enter time manually option".

Tests: one focused case: when the backend returns zero slots for a valid date,
the start-time window has no "Enter time manually" button; when the slot read
fails, the button is still present.

### 4. Show the vacation list on the vacations main screen

Merge the list into the vacations main window so the first screen shows the
vacation list (with "◀ Previous" / "Next ▶", "Add vacation", and "Back to home").
Remove the "Vacation list" button
([vacations.py:1038](../../telegram/dialogs/vacations.py)). Load page 0 when the
dialog opens (the entry point is `start_vacation_management`, wired in
[telegram/runtime.py:178](../../telegram/runtime.py)), so no extra tap is needed.
Keep the "Reload vacations" button for unknown outcomes. Update the return
targets that currently go to `VacationScreens.menu`, so that returning from a
detail, a form, or a cancelled delete lands on the merged screen and reloads the
list when needed (`back_to_menu`, [vacations.py:876](../../telegram/dialogs/vacations.py),
and the `states` map in `return_to`, [vacations.py:530-545](../../telegram/dialogs/vacations.py)).
Remove the separate `VacationScreens.events` window only if nothing else still
needs it.

Reuse: `_load_page`, `list_data`, `select_vacation`, `previous_vacations`,
`next_vacations`, `begin_create`, `reload_vacations`, `return_home`.
Source: "after entering manage vacations screen, list of existing vacations should display also, instead of list vacations button, making ui simpler".

Tests: one focused case: entering the vacations dialog shows existing vacations
in the first message, with no "Vacation list" button; "Add vacation" still opens
the create flow.

## Validation (per task)

- Tasks 1–4: `uv run ruff check telegram tests`, `uv run ruff format --check telegram tests`,
  `uv run mypy telegram`, and `uv run pytest -q tests` (the bot tests use the
  recording Bot API transport and the real backend, so no backend change is needed).
- Documentation-only changes in this plan need no validation.
- Manual check, if possible: open each screen in a narrow Telegram client to
  confirm the column layout and list text. Not required for merge.

## Out of scope for this release

- Onboarding working-days picker (`telegram/dialogs/onboarding.py`) — see open questions.
- Weekly break lists (`telegram/dialogs/breaks.py`) — see open questions.
- Any backend, schema, or API change. No Alembic migration is needed.
- Changing scheduling rules, the README spec, or the AGENTS.md Feature Status table.
- Rewording vacation or lesson buttons beyond what the four tasks require.

## Open questions

1. **Onboarding working days.** The onboarding step at
   [onboarding.py:152](../../telegram/dialogs/onboarding.py) uses the same
   `DAY_NAMES` picker. Should it also become a column? The todo names only
   "teacher settings, workday screen". Proposed default: leave it unchanged.
2. **Weekly break list.** Should weekly breaks in the manage/breaks list also
   show weekday instead of date (task 2 covers lessons only)? Proposed default:
   no, because the todo names the manage-events screen.
3. **Lesson reschedule flow.** The reschedule time screen in
   [lessons/management.py:1574](../../telegram/dialogs/lessons/management.py) has
   the same unconditional "Enter time manually" button. Should task 3 also cover
   it? Proposed default: no, because the todo says "while creating a lesson".
4. **Weekly label for non-7-day intervals.** The list currently labels every
   recurring item "Weekly" even though `interval` is a number of days
   (`detail.interval`, [management.py:371](../../telegram/dialogs/lessons/management.py)).
   If an interval is not 7 days, a weekday-only label would be misleading. Is
   `Weekly` always a 7-day series, or should task 2 show the interval too?
