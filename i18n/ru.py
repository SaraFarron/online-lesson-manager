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
}
