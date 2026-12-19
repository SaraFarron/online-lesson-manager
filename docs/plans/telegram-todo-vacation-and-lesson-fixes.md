# Vacation, lesson-list and weekly-lesson fixes from todo.txt — Plan

## Goal
Make the Telegram vacation and lesson screens show only what each viewer needs
(teachers see dates without a redundant "Teacher vacation" prefix, students see
type/date/time without their name), let students book vacations that overlap a
teacher's vacation, pick a weekday instead of a start date for weekly lessons,
and return to the weekly schedule after a lesson is updated.

## Scope (README.md sections covered)
- «Изменение расписания» ([README.md](../../README.md), ~line 512): one-off
  writes check the teacher's and the student's vacations; creating a vacation
  does not remove or move already planned events. «Просмотр расписания»
  (~line 441): the weekly view is Monday-based.
- Source items: [todo.txt](../../todo.txt). Each item maps to one task below.
- No new spec behaviour is introduced. The student-vacation overlap change
  (task 1) departs from the current implementation, not from the README, which
  does not state a vacation-vs-vacation rule.

## Current state (verified in code)
- **Vacation list label** adds the subject to every row:
  `_vacation_label` builds `"{subject_label} · {first} – {last}"`
  ([telegram/dialogs/vacations.py:107](../../telegram/dialogs/vacations.py)).
  A teacher's own vacation carries the backend label `"Teacher vacation"`
  (`_PERSONAL_SUBJECT_LABELS` in
  [backend/events/management/reads.py:37](../../backend/events/management/reads.py)).
- **Student vacation overlap is rejected.** `_vacation_applies` returns true when
  the vacation owner is the teacher or the actor
  ([backend/events/conflicts.py:514](../../backend/events/conflicts.py)), and
  `validate_schedule_change` raises `"Event overlaps an applicable vacation"` for
  any applicable overlap on a `EventWrite`
  ([backend/events/conflicts.py:228-243](../../backend/events/conflicts.py)).
  The function does not receive the actor's role.
- **Lesson list buttons show the subject.** `_list_label` uses
  `item.subject_label` unless the viewer is the teacher who owns the item
  ([telegram/dialogs/lessons/management.py:293-300](../../telegram/dialogs/lessons/management.py)).
  For a student, `teacher_id` is `None`, so the student's own name appears on
  every button (`event_list_data`, same file, `:316-322`).
- **Weekly lesson start date is typed.** `choose_weekly` →
  `_choose_kind` switches to `LessonScreens.start_date`
  ([telegram/dialogs/lessons/creation.py:453-461](../../telegram/dialogs/lessons/creation.py)).
  That window accepts a typed date via `start_date_input`, and it may route to
  `confirm_start_date` when the year is inferred (`:517-541`, window at `:1166-1168`).
  `edit_start_date` returns to the same window (`:782-790`).
  `DAY_NAMES` in [telegram/shared/inputs.py](../../telegram/shared/inputs.py)
  already holds short weekday names.
- **Lesson update returns to the detail card.** The successful lesson PUT in
  `submit_review` calls `_refresh_detail_after_write`, which switches to
  `LessonManagementScreens.detail`
  ([telegram/dialogs/lessons/management.py:1180](../../telegram/dialogs/lessons/management.py),
  `:1306-1338`). Creation already ends with a schedule redirect via
  `open_schedule_week` (`telegram/dialogs/lessons/creation.py:1034-1048`),
  imported at `:28`.

## Tasks

### 1. Let a student's vacation overlap a teacher's vacation
Backend only, no migration. In `validate_schedule_change`, when the write is a
`VACATION` and the actor is a `STUDENT`, exclude vacations owned by the teacher
from the applicable-overlap check (`backend/events/conflicts.py:228-243`).
Pass the actor role (or a boolean such as `actor_is_student`) into the function
from the vacation write path in `backend/vacations/` and `backend/events/mutations/`
rather than reading it inside `conflicts.py`. Keep the rule unchanged for
teacher-authored vacations and for one-off lessons/breaks, which must still
respect vacations. Existing one-off lesson checks keep hiding lessons under a
student's vacation (`backend/events/visibility.py`).
Reuse: `_find_overlaps`, `_vacation_applies`, `validate_schedule_change`.
Source: "when student creates vacation, his vacation may overlap with teacher's vacation".
Tests: one focused case in `tests/test_event_conflicts.py` — a student vacation
overlapping an existing teacher vacation is accepted; the same overlap for a
teacher-authored vacation is still rejected (if such a test does not already exist).

### 2. Show only dates for the teacher's own vacations in the list
Bot only. Mirror the `teacher_id` pattern from `_list_label`
(`telegram/dialogs/lessons/management.py:293-300`): pass the viewer's account id
into `_vacation_label` from `list_data` (`telegram/dialogs/vacations.py:905-911`)
and omit the subject when `item.user_id` equals the viewer's id. This covers both
the teacher's own vacations and a student's own vacations (decision 2). Button text
becomes `"{first} – {last}"` (for example `Dec 20 – Dec 27`). Vacations that belong
to another person (student vacations listed by the teacher) keep the name.
Reuse: `_format_date`, `_inclusive_end_date`, `EventManagementItem.user_id`.
Source: "do not write 'teacher vacation date date', ... button text can be just 'date date'."
Tests: none required beyond the existing bot suite unless a label-formatting
test already exists; this is presentation-only.

### 3. Remove the subject from student lesson list buttons
Bot only. In `_list_label` (`telegram/dialogs/lessons/management.py:293-300`),
for a student viewer omit the subject so the button reads
`"{Weekly|One time} · {date time}"`. Keep the teacher branch unchanged
(own lessons → `Lesson`, student lessons → student name). Pass a role or
`is_student` flag from `event_list_data` (`:316-322`) alongside `teacher_id`.
Keep the detail card (`:341`) unchanged, since the todo only covers buttons.
Reuse: existing `_format_list_datetime` and `recurrence` logic.
Source: "student's manage events screen: buttons should not display student's name…
display only type, date and time."

### 4. Pick a weekday instead of a start date for weekly lessons
Bot only, no backend change (the API still receives a date). In
`telegram/dialogs/lessons/creation.py`, when `kind == weekly`, replace the typed
start-date step (`LessonScreens.start_date` window, `:1166-1168`; `_choose_kind`,
`:459-461`; `edit_start_date`, `:782-790`) with seven weekday buttons (Mon–Sun).
Add a pure helper `next_weekday_strictly_after(today, weekday)` (location to be
chosen next to `_parse_local_date`, `:1067`) that uses the viewer's timezone
`datetime.now(ZoneInfo(tz)).date()`. Delta is `(weekday - today.weekday()) % 7`,
and `0` is replaced by `7`, so if today matches the chosen weekday the lesson starts
the following week (decision 1). The chosen date is written to
`dialog_data["start_date"]` and the flow continues to `_open_time_picker`
(`:552`). One-time lessons keep the typed date input.
Keep `start_date_input`'s confirm path for one-time lessons only.
Reuse: `DAY_NAMES` (`telegram/shared/inputs.py`), `_open_time_picker`, `_parse_local_date`
for one-time lessons.

Weekly breaks get the same weekday picker (decision 4). The break start-date
step lives in `telegram/dialogs/breaks.py`: `start_date_input` (`:365`), `edit_start_date`
(`:513`), and the typed window (`:1857`). Apply the same helper there for
`kind == weekly` and keep typed input for one-off breaks. Vacations are unchanged.
Source: "when adding weekly lesson - user should not pick start date, he should
pick weekday, closest weekday in future will become start date".
Tests: unit tests for the helper (today matches, next day, wraps at week end), in
the existing bot test module.

### 5. Return to the weekly schedule after lesson, occurrence and break updates
Bot only. The todo asks for lesson updates; decision 5 extends the same redirect to
occurrence move/cancel and break updates.
- Lessons: in `submit_review` (`telegram/dialogs/lessons/management.py:1180`), on the
  successful lesson PUT branch (both the recurrent and one-off `write_management_event`
  calls), replace `_refresh_detail_after_write` with the creation redirect:
  `await manager.done(show_mode=ShowMode.EDIT)` then
  `await open_schedule_week(callback, manager, start_day)`, where `start_day` is the
  updated lesson's start date in the viewer's timezone.
- Occurrence move and cancel: the same file's `_refresh_after_occurrence_action`
  (`:1341-1376`) and its callers (move branch in `submit_review`, cancel flow near `:1487`)
  use the same redirect, with `start_day` taken from the affected occurrence.
- Breaks: apply the same redirect to the break update and occurrence actions in
  `telegram/dialogs/breaks.py` (`submit_review` at `:1229`; `_refresh_detail` at
  `:1623`, used at `:1384`), replacing their detail refresh on success. Keep
  refresh on failure, reload and unknown-outcome paths, which must stay on the card.
- Import `open_schedule_week` from `telegram/dialogs/schedule/dialog.py` (same import as
  creation, `telegram/dialogs/lessons/creation.py:28`). Check that `manager.done` keeps the
  viewer state that `_schedule_role` reads from `dialog_data["view"]`.
Reuse: `open_schedule_week`, `reload_schedule_after_write` pattern
(`telegram/dialogs/lessons/creation.py:1043-1048`).
Source: "after lesson updated, user should be redirected to weekly schedule, not to edit lesson screen".
Tests: add one focused test if the bot test harness already drives lesson edits
(`tests/`); otherwise verify manually in the bot test transport.

## Validation (per task)
- Backend (task 1): `ruff check --fix backend && ruff format backend && mypy backend`;
  `uv run pytest -q tests/test_event_conflicts.py`, then `uv run pytest -q tests`.
- Bot (tasks 2–5): `uv run ruff check telegram tests`,
  `uv run ruff format --check telegram tests`, `uv run mypy telegram`,
  `uv run pytest -q tests`.
- No Alembic migration: no models change.

## Out of scope for this release
- Student detail card (`lessons/management.py:341`) — the name is only removed from buttons.
- Changing the backend vacation-vs-vacation rule beyond the student/teacher case.
- Changing the README scheduling rules or API timestamp formats.
- Vacation creation: the weekday picker does not apply to vacations.

## Decisions (answers to open questions)
1. **Closest weekday:** if today matches the chosen weekday, the weekly lesson
   starts the following week (task 4 helper `next_weekday_strictly_after`).
2. **Own vacations in lists:** a viewer's own vacations drop the subject label,
   for teachers and students alike (task 2).
3. **Student vacation overlap:** a student is still blocked from overlapping their
   own existing vacation; only overlap with the teacher's vacation is allowed (task 1).
4. **Weekday picker for breaks:** weekly breaks also use the weekday picker (task 4).
5. **Redirect scope:** lesson updates, occurrence move/cancel, and break updates
   all return to the weekly schedule (task 5).
