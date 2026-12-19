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
    "api.common.not_found": "Ресурс не найден.",
    "api.common.forbidden": "Доступ к этому ресурсу запрещён.",
    "api.common.bad_request": "Некорректный запрос.",
    "api.common.conflict": "Конфликт данных.",
    "api.common.validation_error": "Ошибка проверки данных.",
    "api.auth.invalid_credentials": "Не удалось проверить учётные данные.",
    "api.auth.inactive_user": "Пользователь неактивен.",
    "api.auth.insufficient_permissions": "Недостаточно прав.",
    "api.auth.email_registered": "Этот email уже зарегистрирован.",
    "api.auth.user_not_found": "Пользователь не найден.",
    "api.auth.teacher_code_in_use": "Этот код преподавателя уже используется.",
    "api.auth.not_a_student": "Пользователь не является учеником.",
    "api.auth.student_already_linked": "Ученик уже привязан к преподавателю.",
    "api.auth.incorrect_credentials": "Неверный email или пароль.",
    "api.auth.student_not_linked": "Ученик не привязан к преподавателю.",
    "api.auth.teacher_no_booking_context": "Связанный преподаватель не может предоставить контекст для записи.",
    "api.auth.student_profile_exists": "Профиль ученика для этого пользователя уже существует.",
    "api.auth.student_profile_missing": "Профиль ученика для этого пользователя не существует.",
    "api.auth.teacher_profile_exists": "Профиль преподавателя для этого пользователя уже существует.",
    "api.auth.not_a_teacher": "Пользователь не является преподавателем.",
    "api.auth.teacher_profile_missing": "Профиль преподавателя для этого пользователя не существует.",
    "api.auth.password_not_supported": "Пароль не поддерживается для аккаунтов, созданных только через Telegram.",
    "api.schedule.role_not_allowed": "Только преподаватели и ученики могут просматривать расписание.",
    "api.events.resolve_role_forbidden": "Только преподаватели и ученики могут определять время событий.",
    "api.events.resolved_interval_order": "Начало интервала должно быть раньше его окончания.",
    "api.homework.attachments_role_forbidden": "Только преподаватели и ученики могут использовать вложения к домашним заданиям.",
    "api.homework.attachment_not_staged": "Вложение больше не подготовлено к загрузке.",
    "api.homework.exactly_one_file": "Нужно передать ровно одно поле с файлом.",
    "api.homework.upload_timeout": "Время загрузки вложения истекло.",
    "api.homework.submission_state_invalid": "Состояние завершения домашнего задания некорректно.",
    "api.homework.operation_key_reused_submission": "Ключ операции уже использован для другой сдачи.",
    "api.homework.submission_reconcile_failed": "Не удалось сверить результат сдачи. Повторите запрос с тем же ключом.",
    "api.homework.only_students_submit": "Только ученики могут сдавать домашние задания.",
    "api.homework.not_found": "Домашнее задание не найдено.",
    "api.homework.student_inactive": "Аккаунт ученика неактивен.",
    "api.homework.teacher_completed_no_submission": "Домашнее задание, завершённое преподавателем, нельзя сдать.",
    "api.homework.not_available_for_submission": "Домашнее задание сейчас недоступно для сдачи.",
    "api.homework.submission_finalize_failed": "Не удалось завершить сдачу домашнего задания.",
    "api.homework.submission_outcome_unknown": "Результат сдачи неизвестен. Повторите запрос с тем же ключом.",
    "api.homework.assignment_unavailable": "Операция назначения больше недоступна.",
    "api.homework.idempotency_reused": "Ключ идемпотентности уже использован для другого задания.",
    "api.homework.assignment_reconcile_failed": "Не удалось сверить результат назначения. Повторите запрос с тем же ключом.",
    "api.homework.lesson_must_be_future": "Занятие должно быть в будущем.",
    "api.homework.lesson_not_found_active": "Активное занятие не найдено.",
    "api.homework.only_teachers_create": "Только преподаватели могут создавать домашние задания.",
    "api.homework.student_not_linked_teacher": "Ученик не привязан к этому преподавателю.",
    "api.homework.assignment_finalize_failed": "Не удалось завершить назначение домашнего задания.",
    "api.homework.assignment_outcome_unknown": "Результат назначения неизвестен. Повторите запрос с тем же ключом.",
    "api.homework.only_teachers_manage": "Только преподаватели могут управлять домашними заданиями.",
    "api.homework.completion_state_invalid": "Состояние завершения домашнего задания некорректно.",
    "api.homework.already_completed": "Ученик уже выполнил это домашнее задание.",
    "api.homework.not_available_for_completion": "Домашнее задание сейчас недоступно для завершения.",
    "api.homework.completion_reconcile_failed": "Не удалось сверить результат завершения.",
    "api.homework.completion_outcome_unknown": "Результат завершения неизвестен. Повторите запрос.",
    "api.homework.only_teachers_delete": "Только преподаватели могут удалять домашние задания.",
    "api.homework.deletion_reconcile_failed": "Не удалось сверить результат удаления. Повторите попытку.",
    "api.homework.hide_failed": "Не удалось скрыть домашнее задание. Повторите удаление.",
    "api.homework.hidden_cleanup_retry": "Домашнее задание скрыто; очистку файлов и данных можно повторить.",
    "api.homework.invalid_lesson_association": "У домашнего задания некорректная связь с занятием.",
    "api.homework.invalid_lesson_source": "У домашнего задания некорректный тип источника занятия.",
    "api.homework.teacher_link_required": "Ученик должен иметь текущую или прежнюю связь с преподавателем.",
    "api.homework.read_role_forbidden": "Только преподаватели и ученики могут читать домашние задания.",
    "api.homework.staged_not_found": "Подготовленное вложение не найдено.",
    "api.homework.staged_expired": "Срок действия подготовленного вложения истёк.",
    "api.homework.storage_unavailable": "Хранилище домашних заданий недоступно.",
    "api.homework.upload_in_progress": "Загрузка вложения уже выполняется.",
    "api.homework.storage_metadata_invalid": "Метаданные хранилища вложения некорректны.",
    "api.homework.hidden_file_cleanup_retry": "Домашнее задание скрыто; очистку файлов можно повторить.",
    "api.homework.attachment_owner_not_found": "Владелец вложения не найден.",
    "api.homework.upload_requires_link": "Ученик должен быть привязан к преподавателю для загрузки.",
    "api.homework.attachment_not_found": "Вложение не найдено.",
    "api.homework.attachment_finalized": "Операция с вложением уже завершена.",
    "api.homework.oversized_cleanup_failed": "Слишком большой файл не удалось полностью очистить.",
    "api.homework.attachment_too_large": "Вложение превышает лимит 20 МиБ.",
    "api.homework.attachment_reconcile_failed": "Не удалось сверить результат загрузки вложения.",
    "api.homework.attachment_stage_failed": "Не удалось подготовить вложение к загрузке.",
    "api.homework.attachment_outcome_unknown": "Результат загрузки вложения неизвестен. Повторите запрос с тем же ключом.",
    "api.homework.rejected_cleanup_failed": "Отклонённую загрузку вложения не удалось очистить.",
    "api.homework.attachment_cleanup_not_recorded": "Не удалось зафиксировать очистку вложения.",
    "api.homework.attachment_assigned": "Вложение уже прикреплено к домашнему заданию.",
    "api.homework.access_revoked_cleanup_retry": "Доступ к вложению отозван; очистку файла можно повторить.",
    "api.homework.file_removed_metadata_retry": "Файл вложения удалён; очистку данных можно повторить.",
    "api.homework.attachment_storage_unavailable": "Хранилище вложений недоступно.",
    "api.homework.cleanup_not_started": "Очистку домашних заданий не удалось запустить.",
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
    # Break management.
    "bot.breaks.events_window": "{feedback}{title}\n{empty_state}\n{notice}\nЧасовой пояс: {timezone}",
    "bot.breaks.list_title": "Управление перерывами. Нажмите на перерыв, чтобы удалить его.",
    "bot.breaks.empty_list": "Перерывов нет.",
    "bot.breaks.add_button": "Добавить перерыв",
    "bot.breaks.previous_button": "◀ Назад",
    "bot.breaks.next_button": "Далее ▶",
    "bot.breaks.home_button": "На главную",
    "bot.breaks.add_kind_window": "Какой перерыв вы хотите добавить?",
    "bot.breaks.once_button": "Разовый перерыв",
    "bot.breaks.weekly_button": "Повторяющийся перерыв",
    "bot.breaks.detail_window": "{feedback}{detail_text}\n{notice}",
    "bot.breaks.edit_button": "Изменить перерыв",
    "bot.breaks.delete_button": "Удалить перерыв",
    "bot.breaks.reload_button": "Обновить перерыв",
    "bot.breaks.list_button": "К списку",
    "bot.breaks.weekday_window": (
        "{feedback}Выберите день недели для этого повторяющегося перерыва. "
        "Перерыв в сегодняшний день недели начинается на следующей неделе."
    ),
    "bot.breaks.start_date_window": (
        "{feedback}Введите дату перерыва в формате ДД ММ, ДД:ММ или ДД/ММ, "
        "при необходимости с годом."
    ),
    "bot.breaks.confirm_start_date_window": (
        "{feedback}{start_date_confirmation}\n"
        "Подтвердите дату: она определена как дата следующего года."
    ),
    "bot.breaks.confirm_date_button": "Подтвердить дату",
    "bot.breaks.change_date_button": "Изменить дату",
    "bot.breaks.start_time_window": "{feedback}{start_slot_prompt}\nЧасовой пояс: {viewer_timezone}",
    "bot.breaks.retry_button": "Повторить",
    "bot.breaks.manual_time_button": "Ввести время вручную",
    "bot.breaks.back_to_times_button": "К вариантам времени",
    "bot.breaks.change_start_time_button": "Изменить время начала",
    "bot.breaks.manual_start_window": (
        "{feedback}Введите время начала перерыва в формате ЧЧ:ММ или ЧЧ ММ.\n"
        "Часовой пояс: {viewer_timezone}"
    ),
    "bot.breaks.end_time_window": (
        "{feedback}{notice}{end_slot_prompt}\nЧасовой пояс: {viewer_timezone}"
    ),
    "bot.breaks.manual_end_window": (
        "{feedback}{notice}Введите время окончания перерыва в ту же локальную дату.\n"
        "Часовой пояс: {viewer_timezone}"
    ),
    "bot.breaks.cutoff_date_window": (
        "{feedback}Введите последнюю дату повторяющегося перерыва (включительно) "
        "в формате ДД ММ, ДД:ММ или ДД/ММ, при необходимости с годом."
    ),
    "bot.breaks.no_end_button": "Без даты окончания",
    "bot.breaks.change_break_time_button": "Изменить время перерыва",
    "bot.breaks.confirm_cutoff_window": (
        "{feedback}{cutoff_date_confirmation}\n"
        "Подтвердите определённую дату окончания. "
        "Граница серии — следующая локальная полночь."
    ),
    "bot.breaks.review_window": "{feedback}{review}\n{notice}",
    "bot.breaks.reload_short_button": "Обновить",
    "bot.breaks.change_start_button": "Изменить начало",
    "bot.breaks.change_end_button": "Изменить окончание",
    "bot.breaks.change_series_end_button": "Изменить окончание серии",
    "bot.breaks.back_to_event_button": "К перерыву",
    "bot.breaks.displacement_window": (
        "{feedback}Этот перерыв пересекается со следующими уроками:\n"
        "{affected}\n\n{warning}\nЧасовой пояс: {timezone}"
    ),
    "bot.breaks.confirm_displace_button": "Подтвердить и удалить уроки",
    "bot.breaks.cancel_displace_button": "Отмена: ничего не менять",
    "bot.breaks.weekly_label": "Каждую неделю · {interval}",
    "bot.breaks.one_time_label": "Разовый · {interval}",
    "bot.breaks.reload_list_error": "Обновите список и выберите актуальный перерыв.",
    "bot.breaks.invalid_start_date_error": "Введите корректную дату начала перерыва.",
    "bot.breaks.series_end_excludes_first": (
        "Текущая дата окончания серии больше не включает первый перерыв. "
        "Измените окончание серии перед сохранением."
    ),
    "bot.breaks.end_after_new_start": "Введите время окончания после нового времени начала.",
    "bot.breaks.choose_from_list": "Выберите время из текущего списка.",
    "bot.breaks.end_before_start_error": "Время окончания перерыва должно быть позже времени начала.",
    "bot.breaks.series_end_before_first": "Дата окончания серии не может быть раньше первого перерыва.",
    "bot.breaks.series_end_must_include_first": "Дата окончания серии должна включать первый перерыв.",
    "bot.breaks.cutoff_unavailable_error": "Окончание повторяющегося перерыва недоступно.",
    "bot.breaks.interval_unavailable_error": "Интервал повторяющегося перерыва недоступен.",
    "bot.breaks.action_edit": "Изменить",
    "bot.breaks.action_create": "Создать",
    "bot.breaks.kind_weekly": "повторяющийся перерыв",
    "bot.breaks.kind_one_time": "разовый перерыв",
    "bot.breaks.review_heading": "{action} {kind}",
    "bot.breaks.break_time_line": "Время перерыва: {interval}",
    "bot.breaks.timezone_line": "Часовой пояс: {timezone}",
    "bot.breaks.no_end_date_line": "\nБез даты окончания",
    "bot.breaks.last_date_line": "\nПоследняя дата перерыва (включительно): {date}",
    "bot.breaks.recurrence_changed_note": (
        "\nИзменение даты, времени или окончания повторяющегося перерыва "
        "не возвращает уроки, ранее перенесённые этим перерывом."
    ),
    "bot.breaks.review_unavailable": "Проверку не удалось показать: {error}",
    "bot.breaks.save_break_button": "Сохранить перерыв",
    "bot.breaks.save_change_button": "Сохранить изменение",
    "bot.breaks.submit_failed": "Проверку не удалось отправить: {error}",
    "bot.breaks.updated_notice": "Перерыв изменён.",
    "bot.breaks.created_notice": "Перерыв создан.",
    "bot.breaks.kind_one_time_lesson": "Разовый урок",
    "bot.breaks.kind_weekly_lesson": "Повторяющийся урок",
    "bot.breaks.auto_break_line": "\n  Автоматический перерыв: {duration} · {interval}",
    "bot.breaks.displacement_warning": (
        "Подтверждение навсегда удалит пересекающиеся разовые уроки и отменит "
        "точные занятия серии. Удаление этого перерыва позже их не восстановит."
    ),
    "bot.breaks.no_changes_notice": "Изменения перерыва не сохранены.",
    "bot.breaks.deleted_notice": "Перерыв удалён. Перенесённые уроки не восстановлены.",
    "bot.breaks.list_reloaded_warning": (
        "Список перерывов обновлён. Проверьте его перед повтором; "
        "запись не повторялась."
    ),
    "bot.breaks.no_longer_available_warning": (
        "Перерыв больше не доступен. Запись не повторялась."
    ),
    "bot.breaks.details_reloaded_warning": (
        "Данные перерыва обновлены. Запись не повторялась."
    ),
    "bot.breaks.recurring_title": "Повторяющийся перерыв",
    "bot.breaks.one_time_title": "Разовый перерыв",
    "bot.breaks.repeats_every": PluralForms(
        one="\nПовторяется каждый день",
        few="\nПовторяется каждые {count} дня",
        many="\nПовторяется каждые {count} дней",
    ),
    "bot.breaks.retry_prompt": "Выберите повтор или введите время вручную.",
    "bot.breaks.start_time_prompt": "Выберите время начала перерыва.",
    "bot.breaks.no_free_times_prompt": (
        "На {date} нет свободного времени для перерыва. Выберите другую дату."
    ),
    "bot.breaks.end_time_prompt": "Выберите время окончания перерыва.",
    "bot.breaks.no_end_time_prompt": (
        "После этого начала подходящего времени окончания нет. Измените время начала."
    ),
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
    "bot.lessons.assigned_to": "Назначено: {subject}",
    "bot.lessons.assigned_to_you_personal": "Назначено: вам (личный урок)",
    "bot.lessons.auto_break_cancelled_occurrence": "Автоматический перерыв после этого занятия отменён.",
    "bot.lessons.auto_break_none": "Перерыв {relation} не добавляется.",
    "bot.lessons.auto_break_set": "Перерыв {relation}: {duration}.",
    "bot.lessons.back_to_event_button": "◀ К уроку",
    "bot.lessons.back_to_list_button": "◀ К списку",
    "bot.lessons.back_to_times_button": "◀ К выбору времени",
    "bot.lessons.cancelled_item": "Отменено: {when}",
    "bot.lessons.cancel_occurrence_button": "Отменить занятие",
    "bot.lessons.change_assignee_button": "Изменить назначение",
    "bot.lessons.change_date_button": "Изменить дату",
    "bot.lessons.change_date_time_button": "Изменить дату и время",
    "bot.lessons.change_review_window": "{feedback}{review}\n{notice}",
    "bot.lessons.change_series_end_button": "Изменить дату окончания",
    "bot.lessons.change_start_button": "Изменить начало",
    "bot.lessons.change_time_button": "Изменить время",
    "bot.lessons.choose_time_current_list": "Выберите время из текущего списка.",
    "bot.lessons.clear_occurrence_button": "Вернуть занятие",
    "bot.lessons.confirm_button": "Подтвердить",
    "bot.lessons.confirm_cancel_break_removed": "\nПерерыв, попадающий на это время, будет удалён.",
    "bot.lessons.confirm_cancel_no_break": "\nПерерыв не затрагивается.",
    "bot.lessons.confirm_cancel_occurrence": "Отменить занятие {when} ({timezone})?",
    "bot.lessons.confirm_cutoff_window": "{feedback}{cutoff_date_confirmation}\nНажмите «Подтвердить», чтобы сохранить дату окончания.",
    "bot.lessons.confirm_date_button": "Подтвердить дату",
    "bot.lessons.confirm_date_window": "{feedback}{date_confirmation}",
    "bot.lessons.confirm_delete_breaks_note": " Связанные автоматические перерывы тоже будут удалены.",
    "bot.lessons.confirm_delete_one_time": "Удалить этот урок?",
    "bot.lessons.confirm_delete_series": "Удалить всю серию уроков?",
    "bot.lessons.confirm_start_window": "{feedback}{start_date_confirmation}",
    "bot.lessons.confirm_window": "{feedback}{confirm_text}",
    "bot.lessons.create_button": "Создать урок",
    "bot.lessons.custom_duration_button": "Другая длительность",
    "bot.lessons.cutoff_date_prompt": "Введите дату окончания серии.",
    "bot.lessons.cutoff_date_window": "{feedback}Введите дату окончания серии.",
    "bot.lessons.cutoff_excludes_first_lesson": "Эта дата окончания исключает первый урок.",
    "bot.lessons.cutoff_excludes_new_first_lesson": "Эта дата окончания исключает новый первый урок.",
    "bot.lessons.date_prompt": "Введите дату. {prompt}",
    "bot.lessons.date_window": "{feedback}{date_prompt}",
    "bot.lessons.delete_button": "Удалить",
    "bot.lessons.detail_hidden_by_vacation": "Скрыто отпуском.",
    "bot.lessons.detail_recurrence_timezone": "Часовой пояс повторения: {recurrence_timezone}",
    "bot.lessons.detail_select_cancelled": "Выберите отменённое занятие, чтобы посмотреть или вернуть его.",
    "bot.lessons.detail_selected_occurrence": "\nВыбранное занятие: {interval}, статус: {status}",
    "bot.lessons.detail_timezone": "Часовой пояс: {timezone}",
    "bot.lessons.detail_weekly": "\nЕженедельно: {interval}\nДо: {series_end}\nОтменённые занятия: {cancelled}{recurrence_timezone_note}",
    "bot.lessons.detail_window": "{feedback}{detail_text}{notice}",
    "bot.lessons.duration_default": "Длительность: {duration} (по умолчанию)",
    "bot.lessons.duration_input_window": "{feedback}Введите длительность урока в минутах.",
    "bot.lessons.duration_must_be_positive": "Длительность должна быть больше нуля.",
    "bot.lessons.duration_outside_range": "Длительность выходит за допустимый диапазон.",
    "bot.lessons.duration_selected": "Длительность: {duration}",
    "bot.lessons.duration_window": "{feedback}Выберите длительность урока. По умолчанию: {default_duration}",
    "bot.lessons.edit_button": "Редактировать",
    "bot.lessons.edit_duration_button": "Изменить длительность",
    "bot.lessons.empty_list": "Уроков нет.",
    "bot.lessons.events_window": "{feedback}{title}\n{empty_state}\n{notice}\nЧасовой пояс: {timezone}",
    "bot.lessons.first_lesson_label": "Первый урок: {interval}",
    "bot.lessons.hidden_by_vacation_label": " (скрыт отпуском)",
    "bot.lessons.home_button": "На главную",
    "bot.lessons.inspect_occurrence_button": "Посмотреть занятие",
    "bot.lessons.kind_window": "{feedback}Выберите тип урока.\n{kind_assignee_text}",
    "bot.lessons.lesson_label": "Урок",
    "bot.lessons.list_title": "Управление уроками. Нажмите на урок, чтобы открыть его.",
    "bot.lessons.manual_start_window": "{feedback}Введите время начала (ЧЧ:ММ).",
    "bot.lessons.manual_time_button": "Ввести время вручную",
    "bot.lessons.move_occurrence_button": "Перенести занятие",
    "bot.lessons.my_subject": "Мой",
    "bot.lessons.next_button": "Вперёд ▶",
    "bot.lessons.next_cancellations_button": "Далее отмены ▶",
    "bot.lessons.no_end_button": "Без даты окончания",
    "bot.lessons.no_end_label": "без даты окончания",
    "bot.lessons.notice_deleted": "Урок удалён.",
    "bot.lessons.notice_deleted_breaks_removed": " Связанные автоматические перерывы тоже удалены.",
    "bot.lessons.notice_no_longer_available": "Этот урок больше недоступен.",
    "bot.lessons.notice_still_exists": "Урок всё ещё существует.",
    "bot.lessons.once_button": "Разовый",
    "bot.lessons.personal_button": "Личный",
    "bot.lessons.personal_label": "Личный",
    "bot.lessons.personal_subject": "Личный урок",
    "bot.lessons.previous_button": "◀ Назад",
    "bot.lessons.previous_cancellations_button": "◀ Предыдущие отмены",
    "bot.lessons.prompt_new_lesson_date": "Введите дату нового урока.",
    "bot.lessons.prompt_occurrence_date": "Введите дату занятия.",
    "bot.lessons.prompt_replacement_date": "Введите дату замещающего урока.",
    "bot.lessons.recurrence_one_time": "разовый",
    "bot.lessons.recurrence_weekly": "еженедельный",
    "bot.lessons.relation_each_lesson": "после каждого урока",
    "bot.lessons.relation_replacement_lesson": "после замещающего урока",
    "bot.lessons.relation_this_lesson": "после этого урока",
    "bot.lessons.relation_this_occurrence": "после этого занятия",
    "bot.lessons.reload_event_button": "Обновить урок",
    "bot.lessons.reload_list_select": "Список уроков обновлён. Выберите урок.",
    "bot.lessons.reload_schedule_button": "Обновить расписание",
    "bot.lessons.reload_series_before_change": "Серия уроков изменилась. Обновите её перед изменением.",
    "bot.lessons.reload_series_select_cancellation": "Серия изменилась. Выберите отмену заново.",
    "bot.lessons.retry_button": "Повторить",
    "bot.lessons.review_autobreak_each": "\nАвтоматический перерыв после каждого урока: {duration}.",
    "bot.lessons.review_autobreak_new": "\nАвтоматический перерыв после нового урока: {duration}.",
    "bot.lessons.review_break_unavailable": "\nПерерыв после урока сейчас недоступен.",
    "bot.lessons.review_change": "Изменение урока: {subject}\n{interval}, {duration}\nЧасовой пояс: {timezone}",
    "bot.lessons.review_could_not_display": "Не удалось показать проверку: {error}",
    "bot.lessons.review_could_not_submit": "Не удалось сохранить: {exc}",
    "bot.lessons.review_custom_duration": "\nДлительность задана вручную.",
    "bot.lessons.review_invalid_interval": "Неверный интервал времени.",
    "bot.lessons.review_last_weekly_date": "Последнее занятие: {date}.",
    "bot.lessons.review_last_weekly_no_end": "Без даты окончания.",
    "bot.lessons.review_move_cancels_source": (
        "\nИсходное занятие повторяющейся серии будет отменено и заменено разовым уроком."
    ),
    "bot.lessons.review_move_occurrence": "Перенос занятия: {from_interval} → {to_interval}, {duration}\nЧасовой пояс: {timezone}",
    "bot.lessons.review_new_lesson": "Новый урок: {interval}\nЧасовой пояс: {timezone}",
    "bot.lessons.review_no_break_each": "\nПерерыв после каждого урока не добавляется.",
    "bot.lessons.review_no_break_this": "\nПерерыв после этого урока не добавляется.",
    "bot.lessons.review_weekly_no_end": "\nЕженедельно, без даты окончания.{teacher_timezone_note}",
    "bot.lessons.review_weekly_starts_use": "Часовой пояс повторения: {recurrence_timezone}",
    "bot.lessons.review_weekly_through": "\nЕженедельно, до {date} включительно.{teacher_timezone_note}",
    "bot.lessons.review_window": "{feedback}Проверьте урок для {subject_label}\n{review}",
    "bot.lessons.save_change_button": "Сохранить изменение",
    "bot.lessons.seconds_suffix": " {seconds} с",
    "bot.lessons.select_student_current_page": "Выберите ученика на этой странице.",
    "bot.lessons.series_end_before_first_lesson": "Дата окончания раньше первого урока.",
    "bot.lessons.series_end_must_include_first_lesson": "Дата окончания должна включать первый урок.",
    "bot.lessons.slot_choose_edit_prompt": "Выберите новое время урока.",
    "bot.lessons.slot_choose_move_prompt": "Выберите новое время переноса.",
    "bot.lessons.slot_choose_prompt": "Выберите время на {date}.",
    "bot.lessons.slot_no_free": "На {date} свободного времени нет.",
    "bot.lessons.slot_retry_prompt": "Не удалось загрузить время. Повторите попытку.",
    "bot.lessons.slot_window": "{feedback}{slot_prompt}\nЧасовой пояс: {viewer_timezone}",
    "bot.lessons.start_date_window": "{feedback}{duration_summary}\nВведите дату начала.",
    "bot.lessons.start_time_window": "{feedback}{slot_prompt}",
    "bot.lessons.status_cancelled": "отменено",
    "bot.lessons.status_hidden_by_vacation": "скрыто отпуском",
    "bot.lessons.status_visible": "в расписании",
    "bot.lessons.students_total": PluralForms(
        one="{count} ученик", few="{count} ученика", many="{count} учеников"
    ),
    "bot.lessons.subject_window": "{feedback}Выберите ученика.\n{personal_label}\nСейчас: {subject_label}\n{picker_page}",
    "bot.lessons.teacher_timezone_note": "\nЧасовой пояс преподавателя: {timezone}",
    "bot.lessons.time_prompt_edit": "Введите новое время урока (ЧЧ:ММ).",
    "bot.lessons.time_prompt_inspect": "Введите время занятия (ЧЧ:ММ).",
    "bot.lessons.time_prompt_move": "Введите новое время переноса (ЧЧ:ММ).",
    "bot.lessons.time_window": "{feedback}{time_prompt}\nЧасовой пояс: {viewer_timezone}",
    "bot.lessons.unavailable_window": "{feedback}Расписание сейчас недоступно.",
    "bot.lessons.use_default_button": "Использовать {default_duration}",
    "bot.lessons.warning_outcome_unknown": "Результат неизвестен. Проверьте расписание перед повторной попыткой.",
    "bot.lessons.weekday_window": "{feedback}{duration_summary}\nВыберите день недели.",
    "bot.lessons.weekly_button": "Еженедельный",
    "bot.lessons.you": "вы",
    "bot.homework.text_empty": "(нет текста)",
    "bot.homework.text_page_heading": "{label} (страница {page} из {total}):\n",
    "bot.homework.text_heading": "{label}: ",
    "bot.homework.student_completed_by_teacher": "Отмечено как выполненное преподавателем; новых решений не требуется.",
    "bot.homework.student_completed_by_submission": "Выполнено вашим решением. Можно отправить еще одну версию; задание останется выполненным.",
    "bot.homework.student_incomplete": "Не выполнено. Успешная отправка решения завершит это задание.",
    "bot.homework.material_download": "Скачать {name} ({size} Б)",
    "bot.homework.file_size": "{name} ({size} Б)",
    "bot.homework.select_from_page": "Выберите задание на текущей странице.",
    "bot.homework.assignment_deleted": "Это задание удалено или больше недоступно.",
    "bot.homework.material_unavailable": "Этот материал больше недоступен.",
    "bot.homework.telegram_send_failed": "Telegram не смог отправить этот материал: {error}",
    "bot.homework.material_sent": "Файл {name} отправлен отдельным документом.",
    "bot.homework.solution_text_blank": "Текст решения не может быть пустым.",
    "bot.homework.retry_pending_upload_first": "Повторите незавершенную загрузку, прежде чем отправлять другой файл.",
    "bot.homework.attachments_limit": PluralForms(
        one="Решение может содержать не более {count} файла.",
        few="Решение может содержать не более {count} файлов.",
        many="Решение может содержать не более {count} файлов.",
    ),
    "bot.homework.attachment_limit_exceeded": "Файл или решение превышает лимит 20 МиБ на файл или 50 МиБ на все файлы.",
    "bot.homework.telegram_no_download_path": "Telegram не смог предоставить путь для скачивания. Отправьте файл еще раз.",
    "bot.homework.telegram_file_failed": "Telegram не смог получить этот файл: {error}",
    "bot.homework.total_limit_exceeded": "Решение превысит лимит 50 МиБ на все файлы. Удалите файл перед завершением.",
    "bot.homework.draft_file_unavailable": "Этот файл черновика больше недоступен.",
    "bot.homework.review_needs_content": "Добавьте текст решения или хотя бы один файл перед проверкой.",
    "bot.homework.review_remove_files": "Удаляйте файлы, пока решение не уложится в лимит 50 МиБ.",
    "bot.homework.finish_pending_upload_first": "Завершите или повторите незавершенную загрузку файла перед отправкой.",
    "bot.homework.assignment_unavailable": "Это задание больше недоступно.",
    "bot.homework.pending_unreconcilable": "Незавершенное решение нельзя сверить.",
    "bot.homework.pending_invalid": "Незавершенное решение некорректно: {error}",
    "bot.homework.review_content_invalid": "Проверьте содержимое решения: {error}",
    "bot.homework.solution_saved": "Решение сохранено как версия {version}.",
    "bot.homework.solution_saved_completed": "Решение сохранено как версия {version}. Эта отправка завершила задание.",
    "bot.homework.draft_cleanup_failed": "Не удалось очистить черновик: {errors} Повторите «Отмена».",
    "bot.homework.draft_cleanup_unknown": "Результат очистки черновика неизвестен: {errors} Повторите «Отмена», чтобы сверить сохраненные файлы.",
    "bot.homework.filter_all": "Все",
    "bot.homework.filter_incomplete": "Не выполнены",
    "bot.homework.filter_complete": "Выполнены",
    "bot.homework.previous_button": "◀ Назад",
    "bot.homework.next_button": "Далее ▶",
    "bot.homework.previous_assignment_text": "◀ Предыдущая часть задания",
    "bot.homework.next_assignment_text": "Следующая часть задания ▶",
    "bot.homework.previous_text": "◀ Предыдущая часть текста",
    "bot.homework.next_text": "Следующая часть текста ▶",
    "bot.homework.close_button": "Закрыть",
    "bot.homework.back_to_homework": "К заданиям",
    "bot.homework.clear_text": "Очистить текст",
    "bot.homework.review_button": "Проверить",
    "bot.homework.retry_button": "Повторить",
    "bot.homework.retry_upload_button": "Повторить загрузку: {pending_file_name}",
    "bot.homework.assignments_window": "{feedback}Ваши задания — {status_filter}\n{page}Выберите задание, чтобы открыть его.\n{notice}",
    "bot.homework.detail_window": "{feedback}{assignment_text_heading}{assignment_text}\nСтатус: {assignment_status}\n{completion_label}\nМатериалы:\n{notice}",
    "bot.homework.compose_window": "{feedback}Решение для этого задания\nОтправьте текст и/или документы. Файлы хранятся приватно до завершения.\n{text_heading}{text}\nФайлы:\n{attachment_summary}\n{upload_status}",
    "bot.homework.review_window": "{feedback}Проверка решения для этого задания\n{assignment_text_heading}{assignment_text}\n{text_heading}{text}\nФайлы:\n{attachment_summary}",
    "bot.homework.retry_list_window": "{feedback}Вернитесь к списку заданий и повторите попытку.",
    "bot.homework.attachment_remove": "Удалить {name}",
    "bot.homework.assignment_text_label": "Текст задания",
    "bot.homework.text_label": "Текст",
    "bot.homework.file_assignment": "Задание с файлом",
    "bot.homework.assignment_summary": "{text} — {status}, {files}",
    "bot.homework.files_count": PluralForms(
        one="{count} файл", few="{count} файла", many="{count} файлов"
    ),
    "bot.homework.assignments_count": PluralForms(
        one="({count} задание)", few="({count} задания)", many="({count} заданий)"
    ),
    "bot.homework.status_incomplete": "не выполнено",
    "bot.homework.status_complete": "выполнено",
    "bot.homework.no_files": "(нет файлов)",
    "bot.homework.file_default": "файл",
    "bot.homework.upload_in_progress": "Загрузка {file}.",
    "bot.homework.upload_unknown": "Результат загрузки неизвестен; повторите отправку этого же файла, чтобы его сверить.",
    "bot.homework.submit_retry_finish": "Повторить завершение (та же операция)",
    "bot.homework.submit_finish": "Завершить решение",
    "bot.homework.submit_another": "Отправить еще одну версию",
    "bot.homework.submit_solution": "Отправить решение",
    "bot.homework.students_count": PluralForms(
        one="({count} ученик)", few="({count} ученика)", many="({count} учеников)"
    ),
    "bot.homework.select_student_from_page": "Выберите ученика с текущей страницы.",
    "bot.homework.choose_student_window": "{feedback}Выберите ученика для задания.{picker_page}",
    "bot.homework.lesson_not_linked": "(не привязано)",
    "bot.homework.lesson_kind_one_off": "разовое занятие",
    "bot.homework.lesson_kind_recurrent": "повторяющееся занятие",
    "bot.homework.lesson_option_label": "{date} {time} ({kind})",
    "bot.homework.lesson_week_range": "{start} – {end}",
    "bot.homework.lesson_no_upcoming": "На этой неделе у этого ученика нет предстоящих уроков.",
    "bot.homework.lesson_picker_window": "{feedback}Выберите предстоящий урок для {student_label}.\nНеделя: {lesson_week_label}\n{lesson_page}\nЧасовой пояс: {lesson_timezone}",
    "bot.homework.select_occurrence": "Выберите занятие из текущего списка уроков.",
    "bot.homework.teacher_uploading": "Загрузка {file} в приватное хранилище.",
    "bot.homework.publish_retry": "Повторить публикацию (та же операция)",
    "bot.homework.publish_assignment": "Опубликовать задание",
    "bot.homework.assignment_text_blank": "Текст задания не может быть пустым.",
    "bot.homework.publish_retry_first": "Повторите ожидающую публикацию с той же операцией, прежде чем ее менять.",
    "bot.homework.teacher_file_failed": "Telegram не смог получить этот файл. Отправьте его еще раз.",
    "bot.homework.assignment_total_exceeded": "Загруженный файл превышает лимит 50 МиБ на все файлы задания. Удалите файл перед публикацией.",
    "bot.homework.assignment_remove_files": "Удаляйте файлы, пока задание не уложится в лимит 50 МиБ.",
    "bot.homework.assignment_needs_content": "Добавьте текст задания или хотя бы один файл перед публикацией.",
    "bot.homework.assignment_published": "Домашнее задание опубликовано.",
    "bot.homework.teacher_compose_window": "{feedback}Задание для {student_label}\nОтправьте текстовое сообщение с текстом задания или документы, чтобы добавить файлы. Можно использовать и то, и другое.\n{text_heading}{text}\nФайлы:\n{attachment_summary}\nУрок: {lesson_label}\n{upload_status}",
    "bot.homework.teacher_unavailable_window": "{feedback}Вернитесь на главную и повторите попытку, когда сервис будет доступен.",
    "bot.homework.back_home": "На главную",
    "bot.homework.link_lesson_button": "Привязать или изменить урок",
    "bot.homework.unlink_lesson_button": "Убрать привязку к уроку",
    "bot.homework.earlier_week_button": "« Неделей раньше",
    "bot.homework.later_week_button": "Неделей позже »",
    "bot.homework.no_lesson_button": "Без привязки к уроку",
    "bot.homework.previous_options_button": "◀ Предыдущие",
    "bot.homework.next_options_button": "Следующие ▶",
    "bot.homework.all_students": "Все ученики",
    "bot.homework.select_profile_first": "Сначала выберите профиль ученика.",
    "bot.homework.assignment_unavailable_refreshed": "Это задание больше недоступно. Список обновлён.",
    "bot.homework.version_label": "Версия {version}",
    "bot.homework.version_current_label": "Версия {version} (текущая)",
    "bot.homework.none_value": "(нет)",
    "bot.homework.no_submissions": "(решений нет)",
    "bot.homework.file_only_solution": "(решение только из файлов)",
    "bot.homework.submission_text_label": "Текст решения",
    "bot.homework.assignment_file": "Задание: {name} ({size} Б)",
    "bot.homework.solution_file": "Решение v{version}: {name} ({size} Б)",
    "bot.homework.read_only_error": "Домашние задания бывшего ученика доступны только для чтения.",
    "bot.homework.marked_complete_by_teacher": "Отмечено выполненным преподавателем.",
    "bot.homework.completed_by_submission": "Выполнено по решению ученика.",
    "bot.homework.incomplete_label": "Не выполнено.",
    "bot.homework.completion_confirmed_after_reload": "Выполнение преподавателем подтверждено после обновления.",
    "bot.homework.completion_not_confirmed": "Выполнение не подтверждено. Проверьте текущее состояние перед повторной попыткой.",
    "bot.homework.submission_not_on_page": "Этой версии решения нет на текущей странице.",
    "bot.homework.delete_warning": "Удалить это задание и безвозвратно удалить его решения и закрытые файлы?",
    "bot.homework.deletion_confirmed": "Удаление подтверждено после обновления задания.",
    "bot.homework.check_status_before_retry": "{error} Проверьте статус задания перед повторным удалением.",
    "bot.homework.assignment_still_exists": "Задание всё ещё существует. Проверьте его текущее состояние перед повторным подтверждением удаления.",
    "bot.homework.assignment_already_unavailable": "Это задание уже было недоступно; список обновлён.",
    "bot.homework.assignment_deleted_notice": "Задание и его файлы удалены.",
    "bot.homework.teacher_students_window": "{feedback}{read_only_notice}Выберите ученика, чтобы управлять домашними заданиями, или откройте задания всех учеников.\n{student_page}",
    "bot.homework.teacher_assignments_window": "{feedback}{read_only_notice}Домашние задания: {student_label} — {status_filter}\n{assignment_page}{notice}",
    "bot.homework.teacher_detail_window": "{feedback}{read_only_notice}{detail_student_label}\n{assignment_text_heading}{assignment_text}\nСтатус: {assignment_status}\n{completion_label}\nРешение: {submission_version}\n{submission_text_heading}{submission_text}\n{notice}",
    "bot.homework.teacher_delete_window": "{feedback}{assignment_text_heading}{assignment_text}\n{delete_warning}",
    "bot.homework.management_unavailable_window": "{feedback}Повторите попытку, когда сервис будет доступен.",
    "bot.homework.change_student_button": "Сменить ученика",
    "bot.homework.back_to_profile_button": "К профилю ученика",
    "bot.homework.previous_submission_text": "◀ Предыдущая часть решения",
    "bot.homework.next_submission_text": "Следующая часть решения ▶",
    "bot.homework.earlier_versions_button": "◀ Более ранние версии",
    "bot.homework.later_versions_button": "Более поздние версии ▶",
    "bot.homework.mark_complete_button": "Отметить выполненным",
    "bot.homework.delete_assignment_button": "Удалить задание",
    "bot.homework.confirm_delete_button": "Подтвердить удаление",
    "bot.homework.check_status_button": "Проверить статус",
    # Web pages and HTMX fragments.
    "pages.server_time.refresh": "Обновить",
}
