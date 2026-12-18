from collections.abc import Mapping

from i18n.types import Message, PluralForms

MESSAGES: Mapping[str, Message] = {
    # Genitive month names used in "4 мая"; short forms are used in compact labels.
    "date.month.1": "января",
    "date.month.2": "февраля",
    "date.month.3": "марта",
    "date.month.4": "апреля",
    "date.month.5": "мая",
    "date.month.6": "июня",
    "date.month.7": "июля",
    "date.month.8": "августа",
    "date.month.9": "сентября",
    "date.month.10": "октября",
    "date.month.11": "ноября",
    "date.month.12": "декабря",
    "date.month_short.1": "янв.",
    "date.month_short.2": "февр.",
    "date.month_short.3": "мар.",
    "date.month_short.4": "апр.",
    "date.month_short.5": "мая",
    "date.month_short.6": "июн.",
    "date.month_short.7": "июл.",
    "date.month_short.8": "авг.",
    "date.month_short.9": "сент.",
    "date.month_short.10": "окт.",
    "date.month_short.11": "нояб.",
    "date.month_short.12": "дек.",
    # ISO weekday numbers: 1 is Monday.
    "date.weekday_short.1": "Пн",
    "date.weekday_short.2": "Вт",
    "date.weekday_short.3": "Ср",
    "date.weekday_short.4": "Чт",
    "date.weekday_short.5": "Пт",
    "date.weekday_short.6": "Сб",
    "date.weekday_short.7": "Вс",
    "date.day_month": "{day} {month}",
    "date.weekday_day_month": "{weekday}, {day} {month}",
    "date.day_month_time": "{day} {month} в {time}",
    "date.weekday_time": "{weekday} {time}",
    # Shared bot helpers.
    "shared.none": "Нет",
    "shared.working_days_invalid": "Рабочие дни должны быть номерами ISO от 1 до 7.",
    "shared.duration_negative": "Продолжительность не может быть отрицательной.",
    "shared.duration.hours": PluralForms(
        one="{count} час", few="{count} часа", many="{count} часов"
    ),
    "shared.duration.minutes": PluralForms(
        one="{count} минута", few="{count} минуты", many="{count} минут"
    ),
    "shared.date_format_hint": (
        "Введите дату в формате ДД ММ, ДД:ММ или ДД/ММ, при необходимости с годом."
    ),
    "shared.date_next_year_missing": (
        "Эта дата не наступит в следующем году; укажите год явно."
    ),
    "shared.date_invalid": "Введите корректную календарную дату.",
    "shared.date_next_year_confirm": (
        "{date} — в следующем году. Подтвердите дату или вернитесь назад."
    ),
    "shared.date_label": "Дата: {date}",
    "shared.fold_first": " (первое вхождение)",
    "shared.fold_second": " (второе вхождение)",
    "shared.time_hint": "Введите время в формате ЧЧ:ММ или ЧЧ ММ.",
    "shared.time_hint_flexible": "Введите время в формате ЧЧ:ММ, ЧЧ ММ или ЧЧ/ММ.",
    "shared.clock_range": "Часы должны быть от 0 до 23, минуты от 0 до 59.",
    "shared.lesson_duration_range": (
        "Продолжительность урока вне допустимого диапазона."
    ),
    "shared.lesson_duration_positive": "Продолжительность урока должна быть больше нуля.",
    "shared.timezone_label": "{interval}\nЧасовой пояс: {timezone}",
    "shared.timezone_invalid": (
        "Введите корректный часовой пояс IANA, например Asia/Bangkok."
    ),
    "shared.timezone_preset.london": "Лондон",
    "shared.timezone_preset.belgrade": "Белград",
    "shared.timezone_preset.moscow": "Москва",
    "shared.timezone_preset.krasnoyarsk": "Красноярск",
    "shared.timezone_preset.shanghai": "Шанхай",
    "shared.timezone_preset.vladivostok": "Владивосток",
    "shared.whole_number": "Введите целое число.",
    "shared.value_range": "Значение должно быть от {minimum} до {maximum}.",
    "shared.feedback_error": "❌ Ошибка",
    "shared.feedback_warning": "⚠️ Внимание",
    "shared.page_label": "Страница {page} из {pages}",
    "shared.slot_toggle_5": "Показать времена с шагом 5 мин",
    "shared.slot_toggle_15": "Показать времена с шагом 15 мин",
    "shared.slot_previous": "◀ Назад",
    "shared.slot_next": "Далее ▶",
    "shared.input_not_removed": (
        "Ввод принят, но Telegram не смог удалить ваше сообщение. "
        "Удалите его вручную, если нужно."
    ),
    # Backend client errors and status text.
    "api.backend_unavailable": (
        "Бэкенд недоступен. Повторите попытку позже; вход без сервера невозможен."
    ),
    "api.backend_contract_error": (
        "Бэкенд вернул ответ, который не удалось проверить."
    ),
    "api.outcome_unknown": (
        "Результат сохранения неизвестен. Перезагрузите последние данные перед новой "
        "попыткой; не повторяйте действие."
    ),
    "api.homework_outcome_unknown_key": (
        "Результат сохранения домашнего задания неизвестен. Повторяйте только с тем же "
        "ключом операции, чтобы не создать дубликат."
    ),
    "api.homework_outcome_unknown": (
        "Результат действия с домашним заданием неизвестен. Перезагрузите актуальное "
        "состояние, прежде чем решать, повторять ли действие."
    ),
    "api.broadcast_outcome_unknown": (
        "Результат рассылки неизвестен. Сверьте эту операцию, прежде чем начинать "
        "другую рассылку."
    ),
    "api.removal_outcome_unknown": (
        "Результат удаления неизвестен. Повторите только это же подтверждение."
    ),
    "api.homework_attachment_too_large": (
        "Вложения к домашнему заданию должны быть не больше 20 МиБ."
    ),
    "api.broadcast_preview_stale": (
        "Список получателей или текст изменились. Предпросмотрите рассылку снова."
    ),
    "api.default.400": "Аккаунт неактивен или запрос не разрешён.",
    "api.default.401": (
        "Ошибка аутентификации. Проверьте настройки бота или перезапустите командой /start."
    ),
    "api.default.403": "Доступ запрещён.",
    "api.default.404": "Аккаунт или приглашение не найдены.",
    "api.default.409": "Аккаунт уже зарегистрирован.",
    "api.default.422": (
        "Некорректные настройки. Проверьте значения перед повторной отправкой."
    ),
    "api.schedule.400": "Этот аккаунт не может просматривать расписание.",
    "api.schedule.401": (
        "Ошибка аутентификации расписания. Повторите попытку или перезапустите командой /start."
    ),
    "api.schedule.403": "У этого аккаунта нет доступа к расписанию.",
    "api.schedule.404": "Связанный преподаватель недоступен для просмотра расписания.",
    "api.schedule.409": "Связанный преподаватель не может предоставить расписание.",
    "api.schedule.422": "Запрос расписания или данные календаря некорректны.",
    "api.scheduling.400": "Это действие с расписанием не разрешено для этого аккаунта.",
    "api.scheduling.401": (
        "Ошибка аутентификации. Перезапустите командой /start и откройте событие заново."
    ),
    "api.scheduling.403": "У этого аккаунта нет прав на управление этим событием.",
    "api.scheduling.404": "Выбранный ученик или событие больше недоступны.",
    "api.scheduling.409": (
        "Запрос конфликтует с текущим расписанием. Обновите данные и попробуйте снова."
    ),
    "api.scheduling.422": "Проверьте дату, время и выбранного ученика.",
    "api.settings.400": "Этот аккаунт не может изменять эти настройки.",
    "api.settings.401": (
        "Ошибка аутентификации. Обновите настройки или перезапустите командой /start."
    ),
    "api.settings.403": "Этот аккаунт не может изменять выбранный профиль.",
    "api.settings.404": "Аккаунт или профиль больше недоступны.",
    "api.settings.409": (
        "Настройки изменились или конфликтуют с сохранёнными значениями. "
        "Обновите и проверьте их."
    ),
    "api.settings.422": (
        "Некорректные настройки. Проверьте значения и итоговые ограничения перед "
        "сохранением."
    ),
    "api.homework.400": "Это действие с домашним заданием не разрешено для этого аккаунта.",
    "api.homework.401": (
        "Ошибка аутентификации домашних заданий. Перезапустите командой /start и "
        "обновите список."
    ),
    "api.homework.403": "У этого аккаунта нет доступа к этому домашнему заданию.",
    "api.homework.404": (
        "Это домашнее задание или вложение больше недоступно. Обновите список заданий."
    ),
    "api.homework.409": (
        "Домашнее задание изменилось или уже выполнено. Обновите его перед повторной "
        "попыткой."
    ),
    "api.homework.413": "Вложение превышает допустимый лимит 20 МиБ.",
    "api.homework.422": (
        "Проверьте содержимое домашнего задания, вложения и ограничения по размеру файлов."
    ),
    "api.broadcast.400": "Это действие с рассылкой не разрешено для этого аккаунта.",
    "api.broadcast.401": (
        "Ошибка аутентификации рассылки. Перезапустите командой /start и повторите попытку."
    ),
    "api.broadcast.403": "Этот аккаунт не может опубликовать эту рассылку.",
    "api.broadcast.404": "Операция рассылки не найдена.",
    "api.broadcast.409": "Запрос рассылки конфликтует с предыдущей операцией.",
    "api.broadcast.422": "Проверьте текст рассылки и предпросмотр получателей.",
    "api.student_schedule_conflict": "Это время недоступно. Выберите другое.",
    "api.policy.teacher_hours_missing": "Рабочие часы преподавателя не настроены.",
    "api.policy.teacher_days_missing": "Рабочие дни преподавателя не настроены.",
    "api.policy.non_working_day": "Эта дата не входит в рабочие дни преподавателя.",
    "api.policy.before_work_hours": "Это время раньше рабочих часов преподавателя.",
    "api.policy.after_work_hours": "Это время позже рабочих часов преподавателя.",
    "api.policy.crosses_midnight": (
        "Урок не может проходить через полночь по местному времени преподавателя."
    ),
    "api.policy.duration_must_match": (
        "Используйте продолжительность урока, заданную преподавателем."
    ),
    "api.policy.default_duration_range": (
        "Заданная преподавателем продолжительность урока вне допустимого диапазона."
    ),
    "api.policy.vacation_overlap": "Это время попадает в действующий отпуск.",
    "api.policy.automatic_break_overlap": (
        "Это время пересекается с автоматическим перерывом после урока. "
        "Выберите другое время."
    ),
    "api.policy.automatic_break_conflict": (
        "Автоматический перерыв после этого урока будет конфликтовать с другим событием. "
        "Выберите другое время или продолжительность."
    ),
    "api.policy.non_lesson_overlap": "Это время пересекается с другим событием.",
    "api.policy.event_overlap": "Это время пересекается с другим событием.",
    # Backend client messages (telegram/api/client.py).
    "api.review_affected_lessons": (
        "Проверьте затронутые уроки перед подтверждением этого перерыва."
    ),
    "api.event_changed": "Это событие изменилось. Обновите его перед редактированием.",
    "api.occurrence_cancelled": ("Этот урок в серии уже отменён. Обновите серию."),
    "api.break_not_found": "Этот перерыв больше недоступен. Вернитесь к списку.",
    "api.vacation_not_found": "Этот отпуск больше недоступен. Вернитесь к списку.",
    "api.lesson_not_found": "Этот урок больше недоступен. Вернитесь к списку.",
    "api.schedule_changing": "Расписание меняется. Обновите данные и попробуйте снова.",
    "api.daily_limit": "Дневной лимит уроков преподавателя был бы превышен.",
    "api.consecutive_limit": "Лимит подряд идущих уроков преподавателя был бы превышен.",
    "api.backend_rejected": "Бэкенд отклонил запрос.",
    "api.schedule_access_denied": "У этого аккаунта нет доступа к расписанию.",
    "notification.open_instruction": "Откройте /start в Telegram, чтобы посмотреть подробности.",
    "notification.page_label": "Часть {index} из {total}",
    "notification.title.daily_digest": "Расписание занятий на сегодня",
    "notification.title.lesson_reminder": "Напоминание о занятии",
    "notification.title.homework_reminder": "Напоминание о невыполненном домашнем задании",
    "notification.title.assignment_created": "Новое домашнее задание",
    "notification.title.submission_received": "Получено решение домашнего задания",
    "notification.title.teacher_broadcast": "Сообщение от преподавателя",
    "notification.date": "{day} {month} {year}",
    "notification.datetime": "{weekday}, {day} {month} {year} в {time}",
    "notification.schedule_for": "Расписание на {date}",
    "notification.no_events": "Занятий на этот день нет.",
    "notification.event.LESSON": "Занятие",
    "notification.event.BREAK": "Перерыв",
    "notification.event.VACATION": "Отпуск",
    "notification.incomplete_homework": "Невыполненное домашнее задание к занятию в {time}: {count}",
    "notification.lesson_starts": "Ваше занятие начинается {start} и заканчивается в {end} ({timezone}).",
    "notification.from": "От: {name}",
    "notification.from_teacher": "вашего преподавателя",
    "notification.from_student": "вашего ученика",
    "notification.lesson_line": "Занятие: {start} ({timezone})",
    "notification.solution_version": "Версия решения: {version}",
    "notification.assignment_heading": "Задание:",
    "notification.student_solution_heading": "Решение ученика:",
    "notification.text": "Текст: {text}",
    "notification.materials": "Материалы: {names}",
    "notification.no_content": "Текст и материалы отсутствуют.",
    "date.weekday_full.1": "понедельник",
    "date.weekday_full.2": "вторник",
    "date.weekday_full.3": "среда",
    "date.weekday_full.4": "четверг",
    "date.weekday_full.5": "пятница",
    "date.weekday_full.6": "суббота",
    "date.weekday_full.7": "воскресенье",
    # Bot dialogs shared by onboarding, home, settings, and broadcast.
    "bot.common.back": "Назад",
    "bot.common.cancel": "Отмена",
    "bot.common.next": "Далее",
    "bot.common.disable": "Отключить",
    "bot.common.on": "включено",
    "bot.common.off": "выключено",
    "bot.common.not_confirmed": "не подтверждено",
    "bot.common.utc_unconfirmed": "UTC (требуется подтверждение)",
    "bot.common.role_teacher": "Преподаватель",
    "bot.common.role_student": "Ученик",
    "bot.common.hours_button": "Часы",
    "bot.common.minutes_button": "Минуты",
    "bot.common.unit_hours": "часы",
    "bot.common.unit_minutes": "минуты",
    "bot.common.choose_unit": "Сначала выберите часы или минуты.",
    "bot.common.select_working_day": "Выберите хотя бы один рабочий день.",
    "bot.common.work_end_after_start": "Конец работы должен быть позже начала.",
    "bot.common.work_start_before_end": "Начало работы должно быть раньше конца.",
    "bot.settings.consecutive_exceeds_daily": (
        "Лимит уроков подряд не может быть больше дневного лимита уроков."
    ),
    "bot.common.days": PluralForms(
        one="{count} день", few="{count} дня", many="{count} дней"
    ),
    # Onboarding wizard.
    "bot.onboarding.step.timezone.title": "Часовой пояс",
    "bot.onboarding.step.timezone.hint": (
        "Выберите часовой пояс ниже, введите название IANA (например, Asia/Bangkok) "
        "или подтвердите UTC."
    ),
    "bot.onboarding.step.work_start.title": "Начало работы",
    "bot.onboarding.step.work_start.hint": "Введите ЧЧ:ММ, ЧЧ ММ или ЧЧ/ММ.",
    "bot.onboarding.step.work_end.title": "Конец работы",
    "bot.onboarding.step.work_end.hint": (
        "Введите время позже начала работы в тот же день."
    ),
    "bot.onboarding.step.working_days.title": "Рабочие дни",
    "bot.onboarding.step.working_days.hint": "Выберите хотя бы один день недели.",
    "bot.onboarding.step.lesson_length.title": "Длительность урока",
    "bot.onboarding.step.lesson_length.hint": (
        "Введите положительное количество минут."
    ),
    "bot.onboarding.step.between_lessons_break.title": "Перерыв между уроками",
    "bot.onboarding.step.between_lessons_break.hint": (
        "Введите минуты; 0 отключает перерыв."
    ),
    "bot.onboarding.step.max_consecutive_lessons.title": "Уроков подряд",
    "bot.onboarding.step.max_consecutive_lessons.hint": (
        "Введите положительное количество уроков."
    ),
    "bot.onboarding.step.max_lessons_per_day.title": "Уроков в день",
    "bot.onboarding.step.max_lessons_per_day.hint": (
        "Должно быть не меньше лимита уроков подряд."
    ),
    "bot.onboarding.step.notification_lessons_today.title": "Ежедневная сводка",
    "bot.onboarding.step.notification_lessons_today.hint": (
        "Введите местное время ЧЧ:ММ, ЧЧ ММ или ЧЧ/ММ, либо отключите сводку."
    ),
    "bot.onboarding.step.notification_lesson.title": "Напоминание об уроке",
    "bot.onboarding.step.notification_lesson.hint": (
        "Выберите часы или минуты явно. Максимум 10 часов / 600 минут."
    ),
    "bot.onboarding.step.notification_homework.title": (
        "Напоминание о домашнем задании"
    ),
    "bot.onboarding.step.notification_homework.hint": (
        "Введите положительное количество дней до урока или отключите напоминание."
    ),
    "bot.onboarding.input_unit": "Единица ввода: {unit}",
    "bot.onboarding.unit_not_chosen": "сначала выберите единицу",
    "bot.onboarding.summary_teacher": "Преподаватель: {name}",
    "bot.onboarding.teacher_fallback": "Преподаватель",
    "bot.onboarding.invalid_invitation": (
        "Приглашение недействительно. Введите код преподавателя."
    ),
    "bot.onboarding.invalid_code": (
        "Некорректный код преподавателя. Используйте код, который дал вам преподаватель."
    ),
    "bot.onboarding.daily_limit_below_consecutive": (
        "Дневной лимит уроков не может быть меньше лимита уроков подряд."
    ),
    "bot.onboarding.consecutive_exceeds_daily": (
        "Лимит подряд не может быть больше дневного лимита. Сначала измените дневной лимит."
    ),
    "bot.onboarding.code_prompt": "{feedback}Введите код приглашения преподавателя.",
    "bot.onboarding.confirm_teacher": (
        "{feedback}Зарегистрироваться учеником преподавателя {teacher_name}?"
    ),
    "bot.onboarding.confirm_teacher_button": "Подтвердить преподавателя",
    "bot.onboarding.change_code_button": "Изменить код",
    "bot.onboarding.input_window": (
        "{feedback}{title}\n{hint}\nТекущее значение или по умолчанию: {value}"
    ),
    "bot.onboarding.use_default_button": "Использовать текущее или по умолчанию",
    "bot.onboarding.working_days_window": "{feedback}Рабочие дни",
    "bot.onboarding.reminder_unit_window": (
        "{feedback}Напоминание об уроке\nТекущее значение или по умолчанию: {value}\n"
        "Выберите единицу ввода или подтвердите показанное значение в минутах."
    ),
    "bot.onboarding.use_default_reminder_button": "Использовать текущие минуты или выкл.",
    "bot.onboarding.review_window": (
        "{feedback}Проверка\n{summary}\nВыберите настройку для изменения.\n"
        "Настройки только сохраняются. Уведомления и соблюдение расписания пока не активны."
    ),
    "bot.onboarding.register_button": "Зарегистрироваться",
    # Home screens.
    "bot.home.welcome": (
        "Online Lesson Manager\nНастройки регистрации сохраняются на сервере."
    ),
    "bot.home.register_teacher_button": "Зарегистрироваться как преподаватель",
    "bot.home.register_student_button": "Зарегистрироваться как ученик",
    "bot.home.continue_button": "Продолжить",
    "bot.home.details": (
        "Часовой пояс: {timezone}\nПодтвердите часовой пояс перед регистрацией."
    ),
    "bot.home.timezone_button": "Часовой пояс",
    "bot.home.timezone_window": (
        "{feedback}Выберите часовой пояс ниже или введите название IANA, "
        "например Asia/Bangkok."
    ),
    "bot.home.use_utc_button": "Использовать UTC",
    "bot.home.registered_account": "Зарегистрированный аккаунт",
    "bot.home.timezone_line": "Часовой пояс: {timezone}",
    "bot.home.digest_line": "Ежедневная сводка (местное время): {digest}",
    "bot.home.already_registered": (
        "Вы уже зарегистрированы. Это приглашение не изменило вашу роль или преподавателя."
    ),
    "bot.home.teacher_code": "Код преподавателя: {code}",
    "bot.home.work_hours": "Рабочие часы: {start}–{end}",
    "bot.home.workdays": "Рабочие дни: {days}",
    "bot.home.lesson_break_minutes": "Урок/перерыв, минуты: {lesson}/{break_minutes}",
    "bot.home.limits": "Лимиты подряд/в день: {consecutive}/{daily}",
    "bot.home.teacher_profile_unavailable": "Профиль преподавателя недоступен.",
    "bot.home.student_profile_unavailable": "Профиль ученика недоступен.",
    "bot.home.lesson_reminder_line": "Напоминание об уроке: {value}",
    "bot.home.homework_reminder_line": "Напоминание о домашнем задании: {value}",
    "bot.home.student_invitation": "Приглашение для ученика: {invitation}",
    "bot.home.add_lesson_button": "Добавить урок",
    "bot.home.manage_events_button": "Управление событиями",
    "bot.home.teacher_homework_button": "Задать домашнее задание",
    "bot.home.manage_homework_button": "Управление домашними заданиями",
    "bot.home.students_button": "Ученики",
    "bot.home.broadcast_button": "Рассылка",
    "bot.home.student_homework_button": "Домашние задания",
    "bot.home.breaks_button": "Перерывы",
    "bot.home.today_button": "Сегодня",
    "bot.home.week_button": "Эта неделя",
    "bot.home.offline_window": (
        "{feedback}Здесь доступны только ранее сохранённые расписания. Отправьте /start, "
        "когда сервер будет доступен, чтобы вернуть действия с аккаунтом."
    ),
    "bot.home.unavailable_window": (
        "{feedback}Отправьте /start, чтобы повторить попытку. Офлайн-аккаунт не создаётся."
    ),
    # Settings.
    "bot.settings.field.work_start": "Начало работы",
    "bot.settings.field.work_end": "Конец работы",
    "bot.settings.field.lesson_length": "Длительность урока",
    "bot.settings.field.between_lessons_break": "Перерыв между уроками",
    "bot.settings.field.max_consecutive_lessons": "Лимит уроков подряд",
    "bot.settings.field.max_lessons_per_day": "Уроков в день",
    "bot.settings.field.working_days": "Рабочие дни",
    "bot.settings.field.timezone": "Часовой пояс",
    "bot.settings.field.notification_lessons_today": "Время ежедневной сводки",
    "bot.settings.field.notification_lesson": "Напоминание об уроке",
    "bot.settings.field.notification_homework": "Напоминание о домашнем задании",
    "bot.settings.prompt.timezone": (
        "Введите корректный часовой пояс IANA, например Asia/Bangkok."
    ),
    "bot.settings.prompt.clock": "Введите время в формате ЧЧ:ММ, ЧЧ ММ или ЧЧ/ММ.",
    "bot.settings.prompt.positive_minutes": "Введите положительное количество минут.",
    "bot.settings.prompt.between_lessons_break": (
        "Введите минуты; 0 допустим. Это относится только к новым урокам; существующие "
        "уроки и серии сохраняют свою длительность перерыва."
    ),
    "bot.settings.prompt.positive_lessons": "Введите положительное количество уроков.",
    "bot.settings.prompt.lesson_reminder_hours": (
        "Введите положительное количество часов."
    ),
    "bot.settings.prompt.lesson_reminder_minutes": (
        "Введите положительное количество минут."
    ),
    "bot.settings.prompt.positive_days": "Введите положительное количество дней.",
    "bot.settings.field_window": (
        "{feedback}{title}\n{hint}\nТекущее значение: {value}\n"
        "Часовой пояс: {timezone}\n{notice}"
    ),
    "bot.settings.work_start_end_missing": "Укажите начало и конец работы.",
    "bot.settings.working_days_window": (
        "{feedback}Рабочие дни\nВыберите хотя бы один день недели."
    ),
    "bot.settings.apply_working_days_button": "Применить рабочие дни",
    "bot.settings.reload_failed_after_save": (
        "{message} Текущие настройки не удалось перезагрузить."
    ),
    "bot.settings.reloaded_after_save": "{message} Текущие настройки перезагружены.",
    "bot.settings.outcome_unknown": (
        "Результат сохранения неизвестен. Перезагрузите последние настройки перед "
        "повтором; запись повторяться не будет."
    ),
    "bot.settings.saved_account": "Настройки аккаунта сохранены.",
    "bot.settings.no_account_changes": "Нет изменений аккаунта для сохранения.",
    "bot.settings.saved_teacher": "Настройки преподавателя сохранены.",
    "bot.settings.between_lessons_break_note": (
        "Это изменение применяется только к новым урокам; существующие уроки и серии "
        "не меняются."
    ),
    "bot.settings.no_teacher_changes": (
        "Нет изменений профиля преподавателя для сохранения."
    ),
    "bot.settings.saved_student": "Настройки уведомлений ученика сохранены.",
    "bot.settings.no_student_changes": (
        "Нет изменений уведомлений ученика для сохранения."
    ),
    "bot.settings.changes_discarded": "Несохранённые изменения отменены.",
    "bot.settings.reload_error": "Не удалось перезагрузить настройки: {error}",
    "bot.settings.reloaded": "Последние настройки загружены с сервера.",
    "bot.settings.menu_window": "{feedback}{title}\n{notice}",
    "bot.settings.menu_title_teacher": "Настройки преподавателя",
    "bot.settings.menu_title_student": "Уведомления ученика",
    "bot.settings.account_button": "Настройки аккаунта",
    "bot.settings.teacher_button": "Настройки преподавателя",
    "bot.settings.student_button": "Уведомления ученика",
    "bot.settings.reload_button": "Перезагрузить настройки",
    "bot.settings.home_button": "На главную",
    "bot.settings.account_window": (
        "{feedback}Настройки аккаунта\nЧасовой пояс: {timezone}\n"
        "Ежедневная сводка (местное время): {digest}\n"
        "Отключение времени сводки также отключает напоминания о невыполненных домашних "
        "заданиях, которые используют это время отправки.\n"
        "Смена часового пояса не переносит сохранённые моменты событий.\n{notice}"
    ),
    "bot.settings.change_timezone_button": "Сменить часовой пояс",
    "bot.settings.change_digest_button": "Изменить время сводки",
    "bot.settings.disable_digest_button": "Отключить сводку",
    "bot.settings.save_account_button": "Сохранить настройки аккаунта",
    "bot.settings.cancel_changes_button": "Отменить изменения",
    "bot.settings.teacher_window": "{feedback}Настройки преподавателя\n{profile}\n{notice}",
    "bot.settings.working_days_line": "Рабочие дни: {days}",
    "bot.settings.solution_alerts_line": "Уведомления о решениях учеников: {state}",
    "bot.settings.solution_alerts_turn_on": "Включить уведомления о решениях учеников",
    "bot.settings.solution_alerts_turn_off": "Выключить уведомления о решениях учеников",
    "bot.settings.save_teacher_button": "Сохранить настройки преподавателя",
    "bot.settings.student_window": (
        "{feedback}Уведомления ученика\nНапоминание об уроке: {reminder}\n"
        "Напоминание о невыполненном домашнем задании: {homework}\n"
        "Уведомления о новых заданиях: {assignment_alerts}\n"
        "Напоминания об уроках и невыполненных заданиях требуют текущего видимого "
        "связанного урока. Уведомления о новых заданиях независимы.\n{notice}"
    ),
    "bot.settings.change_lesson_reminder_button": "Изменить напоминание об уроке",
    "bot.settings.disable_lesson_reminder_button": "Отключить напоминание об уроке",
    "bot.settings.change_homework_reminder_button": (
        "Изменить напоминание о домашнем задании"
    ),
    "bot.settings.disable_homework_reminder_button": (
        "Отключить напоминание о домашнем задании"
    ),
    "bot.settings.assignment_alerts_turn_on": "Включить уведомления о новых заданиях",
    "bot.settings.assignment_alerts_turn_off": "Выключить уведомления о новых заданиях",
    "bot.settings.save_student_button": "Сохранить уведомления ученика",
    "bot.settings.reminder_unit_window": (
        "{feedback}Напоминание об уроке: {current}\nВыберите единицу ввода явно."
    ),
    "bot.settings.unavailable_window": (
        "{feedback}Повторите загрузку настроек с сервера."
    ),
    # Broadcast.
    "bot.broadcast.status.pending": "Ожидает",
    "bot.broadcast.status.retrying": "Повтор",
    "bot.broadcast.status.sent": "Отправлено",
    "bot.broadcast.status.suppressed": "Подавлено",
    "bot.broadcast.status.failed": "Ошибка",
    "bot.broadcast.status.unknown": "Неизвестно",
    "bot.broadcast.student_fallback": "Ученик",
    "bot.broadcast.message_label": "Сообщение",
    "bot.broadcast.results_loading": "Загружаем результаты доставки…",
    "bot.broadcast.queued_status": (
        "Поставлено в очередь на доставку; «Отправлено» означает, что Telegram принял "
        "сообщение от бота."
    ),
    "bot.broadcast.not_queued": "Рассылка пока не поставлена в очередь.",
    "bot.broadcast.preview_counts": (
        "Получатели: {recipients}; доступны для отправки: {eligible}; "
        "недоступны: {unsendable}."
    ),
    "bot.broadcast.results_unavailable": "Результаты доставки пока недоступны.",
    "bot.broadcast.no_recipient_results": "(На этой странице нет результатов по получателям.)",
    "bot.broadcast.counts": (
        "Ожидает: {pending}; повтор: {retrying}; отправлено: {sent}; "
        "подавлено: {suppressed}; ошибка: {failed}; неизвестно: {unknown}."
    ),
    "bot.broadcast.review_again": (
        "Проверьте сообщение и запросите предпросмотр заново перед отправкой."
    ),
    "bot.broadcast.operation_unrecoverable": (
        "Ожидающую операцию невозможно восстановить. Обратитесь в поддержку."
    ),
    "bot.broadcast.operation_invalid": "Ожидающая операция некорректна: {error}",
    "bot.broadcast.operation_key_missing": "Ключ ожидающей операции отсутствует.",
    "bot.broadcast.no_publication_yet": (
        "Публикация пока не зафиксирована. Повторите только эту же операцию."
    ),
    "bot.broadcast.broadcast_key_missing": "Ключ операции рассылки отсутствует.",
    "bot.broadcast.compose_window": (
        "{feedback}Составьте текст рассылки без форматирования (1–4096 символов), "
        "затем проверьте точный текст и количество получателей.\n"
        "{text_heading}{text_page}"
    ),
    "bot.broadcast.previous_message_button": "Предыдущее сообщение",
    "bot.broadcast.next_message_button": "Следующее сообщение",
    "bot.broadcast.preview_button": "Предпросмотр",
    "bot.broadcast.review_window": (
        "{feedback}Только предпросмотр — ничего не отправлено.\n"
        "{preview_counts}\n{text_heading}{text_page}"
    ),
    "bot.broadcast.confirm_button": "Подтвердить рассылку",
    "bot.broadcast.outcome_window": (
        "{feedback}Результат публикации неизвестен. Не начинайте новую рассылку. "
        "Проверьте или повторите именно эту операцию.\n"
        "Ключ операции: {operation_key}"
    ),
    "bot.broadcast.check_status_button": "Проверить статус публикации",
    "bot.broadcast.retry_same_button": "Повторить ту же операцию",
    "bot.broadcast.results_window": (
        "{feedback}{status_text}\n{result_counts}\n{result_page}{recipient_lines}"
    ),
    "bot.broadcast.previous_results_button": "Предыдущие результаты",
    "bot.broadcast.next_results_button": "Следующие результаты",
    "bot.broadcast.home_button": "На главную",
    # Schedule viewer.
    "bot.schedule.event.lesson": "Урок",
    "bot.schedule.event.break": "Перерыв",
    "bot.schedule.event.vacation": "Отпуск",
    "bot.schedule.automatic_break": "Автоматический перерыв",
    "bot.schedule.day_title": "Расписание на {date}",
    "bot.schedule.week_title": "Неделя с {date}",
    "bot.schedule.offline_title": "ОФЛАЙН — сохранённое расписание",
    "bot.schedule.snapshot_status": (
        "Снимок на {date} в {time} ({timezone}); статусы событий актуальны на это время"
    ),
    "bot.schedule.timezone_line": "Часовой пояс: {timezone}",
    "bot.schedule.updated_line": "Обновлено {date} в {time}",
    "bot.schedule.no_events": "Событий нет",
    "bot.schedule.now": "СЕЙЧАС",
    "bot.schedule.authorization_lost": (
        "Прежний доступ к расписанию больше не действует. "
        "Отправьте /start, чтобы подключиться снова."
    ),
    "bot.schedule.response_unavailable": "Не удалось показать ответ с расписанием.",
    "bot.schedule.range_unavailable": (
        "Этот диапазон расписания недоступен; подходящей сохранённой копии нет."
    ),
    "bot.schedule.use_view_buttons": (
        "Используйте кнопки просмотра расписания, чтобы переключить вид, "
        "или вернитесь в меню расписания."
    ),
    "bot.schedule.previous_button": "◀ Назад",
    "bot.schedule.next_button": "Далее ▶",
    "bot.schedule.previous_week_button": "◀ Предыдущая неделя",
    "bot.schedule.next_week_button": "Следующая неделя ▶",
    "bot.schedule.today_button": "Сегодня",
    "bot.schedule.week_button": "Эта неделя",
    "bot.schedule.home_button": "На главную",
    # Vacation management.
    "bot.vacations.personal_subject": "Личный отпуск",
    "bot.vacations.my_subject": "Мой отпуск",
    "bot.vacations.subject_fallback": "выбранный человек",
    "bot.vacations.error_select_student": "Выберите ученика с текущей страницы.",
    "bot.vacations.error_reload_select": "Обновите список и выберите текущий отпуск.",
    "bot.vacations.error_start_after_end": (
        "Дата начала отпуска не может быть позже даты окончания."
    ),
    "bot.vacations.error_end_before_start": (
        "Последний день отпуска не может быть раньше даты начала."
    ),
    "bot.vacations.error_end_out_of_range": (
        "Последний день отпуска вне поддерживаемого диапазона."
    ),
    "bot.vacations.review_interval": (
        "Первый день отпуска: {first}\n"
        "Последний день отпуска: {last}\n"
        "Часовой пояс: {timezone}"
    ),
    "bot.vacations.save_unknown_warning": (
        "Результат сохранения неизвестен. Текущие отпуска перезагружены; "
        "запись повторно не отправляется."
    ),
    "bot.vacations.delete_unknown_warning": (
        "Результат удаления неизвестен. Текущие отпуска перезагружены; "
        "удаление повторно не отправляется."
    ),
    "bot.vacations.changed_elsewhere_save": (
        "Отпуск изменили в другом месте. Актуальные данные загружены; "
        "проверьте их перед повторным сохранением."
    ),
    "bot.vacations.changed_elsewhere_delete": (
        "Отпуск изменили в другом месте. Актуальные данные загружены; "
        "проверьте их перед повторным удалением."
    ),
    "bot.vacations.updated_notice": "Отпуск обновлён.",
    "bot.vacations.created_notice": "Отпуск создан.",
    "bot.vacations.deleted_notice": (
        "Отпуск удалён. Строки занятий не изменены; события, которые остались, "
        "снова видны."
    ),
    "bot.vacations.refresh_failed_warning": (
        "Отпуск сохранён, но свежие данные загрузить не удалось."
    ),
    "bot.vacations.empty_list": "Отпусков нет.",
    "bot.vacations.students_page": "Ученики {first}–{last} из {total}",
    "bot.vacations.no_students": "К этому преподавателю не привязано учеников.",
    "bot.vacations.detail_text": (
        "{subject}\n"
        "Первый день отпуска: {first}\n"
        "Последний день отпуска: {last}\n"
        "Часовой пояс: {timezone}"
    ),
    "bot.vacations.detail_hides_events": (
        "Этот отпуск скрывает пересекающиеся события расписания, не удаляя их."
    ),
    "bot.vacations.delete_warning": (
        "Удалить этот отпуск? Существующие события снова появятся. "
        "Занятия, удалённые или отменённые более ранним подтверждённым перерывом, "
        "не будут восстановлены."
    ),
    "bot.vacations.date_format_hint": "в формате ДД ММ, ДД:ММ или ДД/ММ, при необходимости с годом",
    "bot.vacations.start_date_prompt": "Введите дату начала отпуска {hint}.",
    "bot.vacations.end_date_prompt": (
        "Введите последний день отпуска (включительно) {hint}."
    ),
    "bot.vacations.list_window": "{feedback}Текущий отпуск: {subject_label}\n{page}",
    "bot.vacations.detail_window": "{feedback}{detail_text}\n{notice}",
    "bot.vacations.prompt_window": "{feedback}{prompt}",
    "bot.vacations.confirm_date_window": (
        "{feedback}{confirmation}\n"
        "Подтвердите дату: она определена как дата следующего года."
    ),
    "bot.vacations.review_window": (
        "{feedback}Проверьте отпуск для {subject_label}\n{review}\n{notice}"
    ),
    "bot.vacations.delete_window": "{feedback}{warning}",
    "bot.vacations.previous_button": "◀ Назад",
    "bot.vacations.next_button": "Далее ▶",
    "bot.vacations.add_button": "Добавить отпуск",
    "bot.vacations.reload_button": "Обновить отпуски",
    "bot.vacations.home_button": "На главную",
    "bot.vacations.edit_button": "Изменить отпуск",
    "bot.vacations.delete_button": "Удалить отпуск",
    "bot.vacations.reload_one_button": "Обновить отпуск",
    "bot.vacations.back_to_list_button": "К списку",
    "bot.vacations.change_assignee_button": "Изменить ученика",
    "bot.vacations.confirm_date_button": "Подтвердить дату",
    "bot.vacations.change_date_button": "Изменить дату",
    "bot.vacations.save_button": "Сохранить отпуск",
    "bot.vacations.change_start_button": "Изменить дату начала",
    "bot.vacations.change_end_button": "Изменить последний день отпуска",
    "bot.vacations.confirm_delete_button": "Подтвердить удаление",
    # Student profiles.
    "bot.profiles.unknown_time": "неизвестно",
    "bot.profiles.username_line": "Имя пользователя: {username}",
    "bot.profiles.added_line": "Добавлен: {date}",
    "bot.profiles.homework_line": (
        "Домашние задания: выполнено {completed} из {assigned}, "
        "не выполнено {incomplete} (учеником: {by_student}, преподавателем: {by_teacher})"
    ),
    "bot.profiles.actions_heading": "История действий",
    "bot.profiles.reference_unavailable": "недоступно",
    "bot.profiles.reference_account": "аккаунт",
    "bot.profiles.removed_line": "Удалён: {date}",
    "bot.profiles.former_read_only": "Бывший ученик. Данные доступны только для чтения.",
    "bot.profiles.impact_text": (
        "Предпросмотр удаления:\n"
        "• одноразовых уроков будет удалено: {one_off}\n"
        "• регулярных серий будет обрезано: {truncate}\n"
        "• регулярных серий будет удалено: {series_delete}\n"
        "• будущих отмен будет удалено: {cancellations}\n"
        "• загрузок будет отозвано: {uploads}\n"
        "• уведомлений будет подавлено: {notifications}"
    ),
    "bot.profiles.result_text": (
        "Ученик удалён: {removed_at}.\nУдалено одноразовых уроков: {one_off}."
    ),
    "bot.profiles.action.account_registered": "Регистрация аккаунта",
    "bot.profiles.action.teacher_linked": "Привязка к преподавателю",
    "bot.profiles.action.account_profile_updated": "Обновление профиля",
    "bot.profiles.action.student_profile_created": "Создание профиля ученика",
    "bot.profiles.action.student_settings_updated": "Обновление настроек ученика",
    "bot.profiles.action.lesson_created": "Создан урок",
    "bot.profiles.action.lesson_updated": "Урок изменён",
    "bot.profiles.action.lesson_deleted": "Урок удалён",
    "bot.profiles.action.lesson_series_created": "Создана серия уроков",
    "bot.profiles.action.lesson_series_updated": "Серия уроков изменена",
    "bot.profiles.action.lesson_series_deleted": "Серия уроков удалена",
    "bot.profiles.action.lesson_occurrence_cancelled": "Отменено занятие серии",
    "bot.profiles.action.lesson_occurrence_moved": "Перенесено занятие серии",
    "bot.profiles.action.vacation_created": "Создан отпуск",
    "bot.profiles.action.vacation_updated": "Отпуск изменён",
    "bot.profiles.action.vacation_deleted": "Отпуск удалён",
    "bot.profiles.action.homework_submission_created": "Отправлено решение домашнего задания",
    "bot.profiles.action.homework_completed": "Домашнее задание выполнено",
    "bot.profiles.resource.lesson": "урок",
    "bot.profiles.resource.lesson_series": "серия уроков",
    "bot.profiles.resource.vacation": "отпуск",
    "bot.profiles.resource.homework": "домашнее задание",
    "bot.profiles.resource.homework_submission": "решение",
    "bot.profiles.students_count": PluralForms(
        one="· {count} ученик", few="· {count} ученика", many="· {count} учеников"
    ),
    "bot.profiles.no_students": "В этом списке нет учеников.",
    "bot.profiles.active_list_title": "Ученики",
    "bot.profiles.former_list_title": "Бывшие ученики (только чтение)",
    "bot.profiles.select_student": "Выберите ученика.",
    "bot.profiles.select_from_page": "Выберите ученика с текущей страницы.",
    "bot.profiles.status_changed": "Статус ученика изменился. Список обновлён.",
    "bot.profiles.no_longer_active": "Этот ученик больше не активен. Список обновлён.",
    "bot.profiles.only_active_removable": "Удалить можно только активного ученика.",
    "bot.profiles.request_fresh_preview": (
        "Запросите новый предпросмотр удаления перед подтверждением."
    ),
    "bot.profiles.confirmation_unavailable": (
        "Данные подтверждения недоступны. Запросите новый предпросмотр."
    ),
    "bot.profiles.impact_changed": (
        "Ученик или последствия изменились. Проверьте обновлённый профиль "
        "и запросите новый предпросмотр."
    ),
    "bot.profiles.retry_same_warning": "{error} Повторите только то же подтверждение.",
    "bot.profiles.cleanup_incomplete": (
        "Удаление выполнено, но очистка загруженных файлов не завершена."
    ),
    "bot.profiles.removal_confirmed": "Удаление ученика подтверждено.",
    "bot.profiles.no_active_preview": "Нет активного предпросмотра.",
    "bot.profiles.result_unavailable": "Результат удаления недоступен.",
    "bot.profiles.preview_expires": "Предпросмотр действителен пять минут.",
    "bot.profiles.unavailable_text": "Повторите, когда сервер будет доступен.",
    "bot.profiles.active_students_button": "Активные ученики",
    "bot.profiles.close_button": "Закрыть",
    "bot.profiles.retry_button": "Повторить",
    "bot.profiles.view_homework_button": "Домашние задания",
    "bot.profiles.remove_student_button": "Удалить ученика",
    "bot.profiles.back_to_list_button": "К списку",
    "bot.profiles.confirm_removal_button": "Подтвердить удаление",
    "bot.profiles.retry_same_button": "Повторить подтверждение",
}
