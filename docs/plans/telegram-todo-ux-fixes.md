# Telegram bot UX fixes from todo.txt — Plan

## Goal
Remove teacher-only scheduling details from student views, cut noisy and
redundant bot messages, and make registration faster and cleaner (timezone
presets, deleted teacher-code messages, weekday labels on lesson dates).

## Scope (README.md sections covered)
- Student settings / Schedule viewing / Telegram bot sections of
  [README.md](../../README.md) (Russian). The teacher's post-lesson break is
  a teacher setting (`between_lessons_break`) and must stay hidden from
  students.
- Source items: [todo.txt](../../todo.txt). Each item maps to one task below.

## Current state (verified in code)
- Backend `get_schedule` calls `load_raw_occurrences(..., include_automatic_breaks=True)`
  for every viewer, including students (`backend/schedule/service.py:45-56`).
- Bot schedule labels students' automatic breaks as "Teacher's automatic break"
  (`telegram/dialogs/schedule/formatting.py:23-26`, `:200-201`).
- Student lesson creation shows "Autobreak after new lesson" from the teacher's
  booking context (`telegram/dialogs/lessons/creation.py:139`, `:221-241`).
  The `is_teacher` flag already exists in dialog data (`creation.py:87`).
- Lesson management builds the same automatic-break text for detail views
  (`telegram/dialogs/lessons/management.py:277-283`, callers at `:358-392`,
  `:948-963`, `:1194`). Whether students reach these callers must be checked.
- Main menu for students appends "Preferences saved. Lesson booking and schedule
  viewing are available..." (`telegram/dialogs/home.py:85-89`).
- `/start` first sends a `…` message with `ReplyKeyboardRemove`, then deletes it
  (`telegram/runtime.py:89`, `telegram/shared/command_cleanup.py:10`, `:34-44`).
  This is the only call site of `remove_stale_reply_keyboard`.
- Teacher code is entered via a text input; the message is never deleted
  (`telegram/dialogs/onboarding.py:244-250`, `resolve_code` at `:222-241`).
  `delete_command_message` already exists in `telegram/shared/command_cleanup.py:21-31`.
- Timezone is entered as free text in two places: the wizard step
  (`telegram/dialogs/onboarding.py:45-47`, `:280-281`) and the pre-registration
  details screen (`telegram/dialogs/home.py:178-200`). Only "Use UTC" exists as a button.
- Date messages use `format_human_date` / `format_local_interval` without a
  weekday (`telegram/shared/inputs.py`, used by `telegram/dialogs/lessons/creation.py:171-215`).
  Short weekday names already exist via `DAY_NAMES` in `inputs.py`.

## Tasks

### 1. Hide teacher automatic breaks from student schedules
Backend: in `get_schedule`, include automatic breaks only for teachers
(compute `is_student` before loading and pass `include_automatic_breaks=not is_student`).
Bot: remove the `STUDENT` entry from `_AUTOMATIC_BREAK_LABELS` and the
automatic-break label branch once unreachable for students (keep the teacher label).
Reuse `OccurrenceSourceKind.AUTOMATIC_BREAK` for the filter if filtering is done post-load.
Source: "in student's today/week schedule do not show teacher's automatic breaks."

### 2. Hide the teacher's post-lesson break from students
- Lesson creation (`telegram/dialogs/lessons/creation.py`): skip the
  "No automatic break…" / "Autobreak after…" review lines and the
  `between_lessons_break` read when `is_teacher` is false.
- Lesson management (`telegram/dialogs/lessons/management.py`): gate every
  `_automatic_break_text` call on the teacher role (reuse the existing
  `is_teacher`/`account.role` pattern).
- Backend `read_teacher_booking_context`: do not expose `between_lessons_break`
  to students if the bot no longer needs it (see open question 2).
Source: "do not show afterbreak to student when creating lesson."

### 3. Remove the "Preferences saved" status lines from the main menu
Delete the student branch (`telegram/dialogs/home.py:85-89`) and the ADMIN
branch (`:90-94`, "Booking rules and notifications are not active yet."). Keep the
`warnings` path (`Student profile unavailable.`) so real problems still appear.
Source: "do not show this. only show if something is wrong or unusual."

### 4. Remove the `…` keyboard-removal step on `/start`
Stop calling `remove_stale_reply_keyboard` in `telegram/runtime.py:89` and delete
the helper and `_KEYBOARD_REMOVAL_TEXT` from `telegram/shared/command_cleanup.py`
if nothing else uses them (grep first). Update `tests/test_bot_commands.py`
(`:12`, `:199`, `:258-260`) to assert `/start` sends no extra message. Keep
`delete_command_message` and the command-message middleware.
Source: "skip the ... step, just return main menu. if there are other places with such behavior - remove it."

### 5. Delete the teacher-code message after it is checked
In `telegram/dialogs/onboarding.py` `code_input`, after `resolve_code` runs,
call `delete_command_message(message)` from `telegram/shared/command_cleanup.py`.
Only text-input messages are deleted; the `/start` payload path
(`resolve_code` from `start_data`) has no user message. Deletion failures are
logged and must not block the flow (existing helper behaviour).
Source: "after checking code, delete user's message that contains teacher code to avoid spam."

### 6. Add timezone preset buttons during registration
Add a shared list of presets (London → `Europe/London`, Belgrade →
`Europe/Belgrade`, Moscow → `Europe/Moscow`, Krasnoyarsk → `Asia/Krasnoyarsk`,
China → `Asia/Shanghai`, Vladivostok → `Asia/Vladivostok`) and
render them as buttons next to the text input in both the wizard timezone step
(`telegram/dialogs/onboarding.py`) and the pre-registration timezone window
(`telegram/dialogs/home.py:184-200`). Each button sets the value through the
same path as typed input (`parse_timezone` / `timezone_input`). Keep "Use UTC".
Source: "when choosing timezone, add buttons with default locations: ..."

### 7. Show the weekday in lesson-creation date messages
Add an optional weekday (short name, e.g. `Mon`, `Tue`) to the date formatting
used by lesson creation: the review in `creation.py` `lesson_data`, the
"next year" confirmation (`format_schedule_date_confirmation` in
`telegram/shared/inputs.py`), and the slot prompts (`creation.py` around
`:1062-1063`). Use an opt-in parameter so breaks, vacations and schedule views
are unchanged (decision 3: lesson creation only). Reuse `DAY_NAMES` in `inputs.py`.
Source: "when creating lesson, after user entered date, ... also show weekday (mon, tue...)."

## Validation (per task)
- Backend: `ruff check --fix backend && ruff format backend && mypy backend`;
  `uv run pytest -q tests` (add one focused test for student schedule without
  automatic breaks, if none exists).
- Bot: `uv run ruff check telegram tests`, `uv run ruff format --check telegram tests`,
  `uv run mypy telegram`, `uv run pytest -q tests`.

## Out of scope for this release
- Settings-screen timezone editing (`telegram/dialogs/settings.py`).
- Breaks and vacations date formatting (weekday only for lesson creation).
- Settings-screen timezone editing.
- No schema changes or migrations are expected.

## Decisions (answers from the user)
1. **China preset:** `Asia/Shanghai`.
2. **Student leakage:** Students must not receive break information. Stop returning
   `between_lessons_break` to students in the booking context, and replace the
   conflict error "Automatic post-lesson break overlaps…" (`telegram/api/messages.py:78-79`)
   with a generic message for students. This is part of task 2 and adds backend work
   in `read_teacher_booking_context` and the conflict-message path.
3. **Weekday scope:** Lesson creation only. Breaks and vacations stay unchanged.
4. **Invalid teacher codes:** Delete the message after every check, valid or not.
5. **Reply keyboard:** The bot never sends a reply keyboard (no `ReplyKeyboardMarkup`
   in `telegram/`). `ReplyKeyboardRemove` in `/start` only clears keyboards left by
   older versions. Removing the `…` step is safe. Task 4 stands as written.
6. **ADMIN main-menu line:** Remove it too (task 3).
