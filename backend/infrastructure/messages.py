"""UI and API strings. Russian is the default language; English is a full dictionary."""

from __future__ import annotations

LOCALES = ("ru", "en")
DEFAULT_LOCALE = "ru"

MESSAGES: dict[str, dict[str, str]] = {
    "ru": {
        "pages.landing.title": "QR-сайт",
        "pages.language.ru": "Русский",
        "pages.language.en": "English",
        "pages.landing.description": (
            "Каркас сервиса для QR-кодов. Публичное имя и домен ещё не выбраны."
        ),
        "pages.landing.heading": "QR-сайт",
        "pages.landing.workingName": "Рабочее название. Имя продукта и домен ещё не выбраны.",
        "pages.landing.lead": (
            "Сервис собирает статические и динамические коды. Публичное имя и домен ещё не выбраны."
        ),
        "pages.landing.openApp": "Открыть приложение",
        "pages.landing.privacy": "Политика конфиденциальности",
        "pages.landing.offer": "Оферта",
        "pages.landing.guide": "Формат ошибок API",
        "pages.landing.help": "Справка",
        "pages.theme.label": "Тема оформления",
        "pages.theme.blueprint": "Синька",
        "pages.theme.paper": "Светлый лист",
        "pages.theme.scan": "Плоский режим",
        "pages.help.title": "Справка",
        "pages.help.lead": "Короткие пояснения к предупреждениям. Это не юридический текст.",
        "pages.help.scanTitle": "Плохо сканируется",
        "pages.help.scanBody": (
            "Предупреждение всегда состоит из значка и слов. Цвета недостаточно. "
            "Плоский режим убирает эффекты и оставляет тёмный знак на светлом поле."
        ),
        "pages.help.dynamicTitle": "Динамический код",
        "pages.help.dynamicBody": (
            "Динамический адрес можно сменить после печати. Напечатанный рисунок "
            "тогда ведёт уже не туда, куда вёл в день печати."
        ),
        "pages.help.honestTitle": "Чего сервис не делает",
        "pages.help.honestBody": (
            "Сервис не выдаёт идентификатор СБП и не оформляет знаки под вид "
            "Честного ЗНАКа, ФНС или Госуслуг."
        ),
        "pages.help.printTitle": "Печать",
        "pages.help.printBody": (
            "Вокруг знака оставляют тихую зону и вылет. Для печати лучше вектор: "
            "SVG, PDF или EPS. Файл остаётся в цветах экрана, типография переводит его в краску."
        ),
        "pages.help.sizeTitle": "Размер",
        "pages.help.sizeBody": (
            "Стартовый ориентир для визитки и листовки — сторона не меньше 2 см. "
            "Дальше размер растёт вместе с дистанцией чтения. Это не замер камер и не гарантия."
        ),
        "pages.help.gostTitle": "Оплата по ГОСТ",
        "pages.help.gostBody": (
            "Строка ST00012 собирается в браузере. Перед тиражом откройте код в банковском "
            "приложении и сверьте получателя, счёт и сумму. Реквизиты на сервер не отправляются."
        ),
        "pages.help.sbpTitle": "СБП — только ссылка банка",
        "pages.help.sbpBody": (
            "Сервис не подключает СБП и не выдаёт QR_ID. Подходит только готовая ссылка банка. "
            "Из реквизитов такая ссылка не собирается."
        ),
        "pages.help.wifiCardTitle": "Карточка Wi-Fi",
        "pages.help.wifiCardBody": (
            "Макеты A5 и A6 держат крупный контрастный код, фразу «откройте камеру» и имя сети. "
            "Пароль можно скрыть. Перед печатью проверьте, что блок помещается на лист."
        ),
        "pages.help.rightsTitle": "Данные и согласия",
        "pages.help.rightsBody": (
            "Политика, оферта и порядок обращений — черновики до проверки юристом. "
            "Сбор событий и публичная регистрация остаются выключенными."
        ),
        "pages.help.supportTitle": "Поддержка",
        "pages.help.supportBody": (
            "Почтовый ящик поддержки не объявлен. Адрес берётся из PROJECT_CONTACT_EMAIL "
            "и может быть пустым. Срок ответа — черновое число из конфигурации, не договор."
        ),
        "pages.help.fallbackTitle": "Без объёмного вида",
        "pages.help.fallbackBody": (
            "Если нет WebGL или система просит меньше движения, остаются плоская схема, "
            "поля и скачивание. Проверка на бюджетном телефоне и в Safari — у владельца."
        ),
        "pages.help.launchTitle": "Публичное открытие",
        "pages.help.launchBody": (
            "Сборка не открыта публично. Регистрация, сбор, лиды, отзывы, счётчики "
            "и приём платежей выключены. Индексация витрины тоже выключена."
        ),
        "pages.support.title": "Сообщение о сбое",
        "pages.support.lead": (
            "Форма принимает файл кода, устройство и систему. Пока приём выключен, "
            "запись не создаётся. Ящик поддержки не назначен."
        ),
        "pages.support.device": "Устройство",
        "pages.support.os": "Система",
        "pages.support.note": "Что произошло",
        "pages.support.file": "Файл кода",
        "pages.support.send": "Отправить",
        "pages.support.closed": "Приём сообщений выключен. Файл не сохранён.",
        "pages.support.stored": "Файл записан в хранилище этого экземпляра.",
        "pages.support.invalid": "Проверьте файл, устройство и систему.",
        "pages.support.days": "Черновой срок ответа, дней:",
        "pages.help.disclaimer": "Оценка не является гарантией сканирования.",
        "pages.help.uniqueTitle": "Как считаются уникальные сканы",
        "pages.help.uniqueBody": (
            "Уникальный скан — это один и тот же усечённый сетевой адрес, устройство, "
            "система и язык в течение суток. Соль меняется по суткам, исходный адрес не хранится. "
            "Это предварительная методика. Кросс-сайтовый идентификатор не используется. "
            "Сбор событий выключен, пока его не включат в конфигурации."
        ),
        "pages.privacy.title": "Политика конфиденциальности",
        "pages.privacy.lead": (
            "Ниже черновик простым языком. Юрист его ещё не подписывал. "
            "Публичная регистрация, сбор событий, лиды и приём платежей выключены."
        ),
        "pages.privacy.body": (
            "Срок хранения, регион и получатели задаются конфигурацией и остаются открытыми, "
            "пока их не согласуют."
        ),
        "pages.offer.title": "Оферта",
        "pages.offer.lead": "Оферта ещё не опубликована. Приём платежей не ведётся.",
        "pages.offer.body": ("Реквизиты и тариф не заданы. Это заготовка, а не договор."),
        "pages.offer.requisitesMissing": "Реквизиты приёма оплаты не заданы.",
        "pages.offer.paymentsOff": "Приём платежей выключен.",
        "pages.offer.paymentsOn": (
            "Флаг приёма включён, но форма оплаты не подключена. Деньги не принимаются."
        ),
        "pages.rights.title": "Права субъекта данных",
        "pages.rights.lead": (
            "Доступ, исправление, удаление и выгрузка описаны как процедура продукта. "
            "Срок ответа — черновик из конфигурации, не заключение юриста."
        ),
        "pages.cookies.title": "Файлы сайта",
        "pages.cookies.body": (
            "Счётчики витрины не подключены. Выбор записывается в журнал согласий "
            "и ничего не включает."
        ),
        "pages.cookies.necessary": "Только необходимые",
        "pages.cookies.counters": "Разрешить счётчики, когда их включат",
        "pages.cookies.off": "Скрипты Метрики, Google и Meta на страницу не ставятся.",
        "pages.meta.notLegal": "Текст не является юридическим документом.",
        "pages.contact.label": "Контакт",
        "pages.contact.missing": "Контакт проекта не задан.",
        "pages.notFound.title": "Страница не найдена",
        "pages.notFound.body": "Такой страницы нет.",
        "pages.notFound.home": "На главную",
        "pages.app.title": "Приложение",
        "pages.app.lead": (
            "Сборка интерфейса не найдена. Соберите frontend и откройте приложение снова."
        ),
        "pages.redirect.title": "Код не найден",
        "pages.redirect.body": "Такого кода нет.",
        "pages.redirect.missingTitle": "Код не найден",
        "pages.redirect.missingBody": "Такого кода нет.",
        "pages.redirect.disabledTitle": "Код выключен",
        "pages.redirect.disabledBody": "Владелец выключил этот код.",
        "pages.redirect.expiredTitle": "Срок кода истёк",
        "pages.redirect.expiredBody": "Срок этого кода закончился.",
        "pages.redirect.retiredTitle": "Код снят",
        "pages.redirect.retiredBody": "Этот код снят и больше не открывается.",
        "pages.redirect.passwordTitle": "Нужен пароль",
        "pages.redirect.passwordBody": "Владелец закрыл код паролем.",
        "pages.redirect.passwordLabel": "Пароль",
        "pages.redirect.passwordSubmit": "Открыть",
        "pages.redirect.warningTitle": "Адрес заблокирован",
        "pages.redirect.warningBody": "Этот адрес есть в списке блокировки. Перехода нет.",
        "pages.redirect.report": "Жалоба",
        "pages.redirect.reportSubmit": "Отправить жалобу",
        "pages.redirect.reportedTitle": "Жалоба принята",
        "pages.redirect.reportedBody": "Сообщение записано.",
        "pages.forms.closed": "Сбор данных на странице выключен.",
        "pages.embed.title": "Встраивание кода",
        "pages.embed.lead": "Ссылка напечатанного кода.",
        "pages.status.title": "Состояние переходов",
        "pages.status.ok": "База отвечает.",
        "pages.status.down": "База не отвечает.",
        "pages.status.channelOn": "Канал оповещения задан.",
        "pages.status.channelOff": "Канал оповещения не задан.",
        "pages.status.instance": (
            "Служебная страница этого экземпляра. Публичной витрины статуса нет."
        ),
        "pages.status.storage": "Хранилище:",
        "pages.status.disk": "Свободно байт на диске хранилища:",
        "pages.status.diskUnknown": "Диск хранилища не измерен.",
        "pages.status.logs": "Ротация журнала, байт и число файлов:",
        "errors.forms_closed": "Сбор данных выключен",
        "errors.analytics_off": "Сбор событий выключен",
        "pages.place.title": "Место сканирования",
        "pages.place.lead": (
            "Точные координаты записываются только после отдельного согласия. "
            "Обычный переход координаты не запрашивает."
        ),
        "pages.place.consent": "Я соглашаюсь записать координаты этого скана",
        "pages.place.lat": "Широта",
        "pages.place.lng": "Долгота",
        "pages.place.send": "Отправить",
        "pages.place.saved": "Координаты записаны.",
        "pages.place.closed": "Сбор событий выключен.",
        "pages.place.missing": "Код не найден.",
        "pages.unsub.title": "Рассылка отключена",
        "pages.unsub.body": "Письма о сканах больше не отправляются.",
        "mail.digestSubject": "Сводка сканов",
        "mail.digestBody": "Сканов за период: {count}. Отписаться: {link}",
        "mail.alertSubject": "Порог сканов",
        "mail.alertBody": "Сканов за сутки: {count}. Отписаться: {link}",
        "pages.guide.title": "Формат ошибок API",
        "pages.guide.lead": (
            "Ответы об ошибках на /api/v1 устроены одинаково. "
            "Машинное поле code не переводится, message — на языке запроса."
        ),
        "pages.guide.fields": "Поля: code, message, fields, request_id.",
        "pages.guide.schema": "Схема OpenAPI",
        "pages.guide.keys": (
            "Программный доступ передаёт Authorization: Bearer. "
            "Секрет ключа показывается один раз и хранится как хеш."
        ),
        "pages.guide.idempotency": (
            "Повтор POST с тем же Idempotency-Key возвращает прежний ответ. "
            "Другое тело с тем же ключом отклоняется."
        ),
        "pages.limits.title": "Лимиты",
        "pages.limits.lead": (
            "Числовые лимиты читаются из конфигурации и не являются утверждённой квотой."
        ),
        "pages.limits.api": "Запросов ключа за окно",
        "pages.limits.api_unset": "Лимит ключа API не задан.",
        "pages.limits.bulk": "Строк в пакете",
        "pages.limits.bulk_unset": "Лимит строк пакета не задан.",
        "pages.limits.rules": "Правила адресов включены.",
        "pages.limits.rules_unset": "Правила адресов пустые и ничего не ограничивают.",
        "pages.errors.title": "Ошибки API",
        "pages.errors.lead": "Код ответа и поле code описывают ошибку. Текст зависит от языка.",
        "errors.conflict": "Повтор с другим телом",
        "errors.not_found": "Ресурс не найден",
        "errors.validation": "Данные не прошли проверку",
        "errors.rate_limited": "Слишком много запросов",
        "errors.internal": "Внутренняя ошибка",
        "errors.bad_request": "Некорректный запрос",
        "errors.unauthorized": "Нужен вход",
        "errors.forbidden": "Недостаточно прав",
        "errors.signup_closed": "Публичная регистрация закрыта",
        "errors.consent_required": "Для регистрации нужно отдельное согласие",
        "mail.confirmSubject": "Подтверждение почты",
        "mail.confirmBody": "Код подтверждения: {token}",
        "mail.resetSubject": "Сброс пароля",
        "mail.resetBody": "Код сброса пароля: {token}",
        "mail.inviteSubject": "Приглашение",
        "mail.inviteBody": "Код приглашения: {token}",
        "mail.orgInviteSubject": "Приглашение в организацию",
        "mail.orgInviteBody": "Код приглашения: {token}",
        "errors.plan_required": "Брендинг кабинета для этого тарифа не включён",
    },
    "en": {
        "pages.landing.title": "QR site",
        "pages.language.ru": "Русский",
        "pages.language.en": "English",
        "pages.landing.description": (
            "Skeleton of a QR-code service. The public name and domain are not chosen."
        ),
        "pages.landing.heading": "QR site",
        "pages.landing.workingName": "Working title. The product name and domain are not chosen.",
        "pages.landing.lead": (
            "The service builds static and dynamic codes. "
            "The public name and domain are not chosen."
        ),
        "pages.landing.openApp": "Open the app",
        "pages.landing.privacy": "Privacy policy",
        "pages.landing.offer": "Offer",
        "pages.landing.guide": "API error format",
        "pages.landing.help": "Help",
        "pages.theme.label": "Theme",
        "pages.theme.blueprint": "Blueprint",
        "pages.theme.paper": "Light sheet",
        "pages.theme.scan": "Flat scan mode",
        "pages.help.title": "Help",
        "pages.help.lead": "Short notes for the warnings. This is not a legal text.",
        "pages.help.scanTitle": "Scans poorly",
        "pages.help.scanBody": (
            "A warning is always an icon plus words. Color is not enough. "
            "Flat mode removes effects and keeps a dark mark on a light field."
        ),
        "pages.help.dynamicTitle": "Dynamic code",
        "pages.help.dynamicBody": (
            "A dynamic address can be changed after printing. The printed picture "
            "then no longer leads where it led on the day it was printed."
        ),
        "pages.help.honestTitle": "What this service does not do",
        "pages.help.honestBody": (
            "The service does not issue an SBP identifier and does not dress marks "
            "up to look like Chestny ZNAK, the tax service, or Gosuslugi."
        ),
        "pages.help.printTitle": "Print",
        "pages.help.printBody": (
            "Leave a quiet zone and a bleed around the mark. A vector file is better "
            "for print: SVG, PDF, or EPS. The file stays in screen colours; "
            "the shop converts it to ink."
        ),
        "pages.help.sizeTitle": "Size",
        "pages.help.sizeBody": (
            "A starting guide for a card or a flyer is a side of at least 2 cm. "
            "Beyond that the size grows with the reading distance. "
            "This is not a camera measurement and it is not a guarantee."
        ),
        "pages.help.gostTitle": "GOST payment",
        "pages.help.gostBody": (
            "The ST00012 string is built in the browser. Before a print run, open the code "
            "in a bank app and compare the recipient, the account, and the amount. "
            "The details are not sent to the server."
        ),
        "pages.help.sbpTitle": "SBP is a bank link only",
        "pages.help.sbpBody": (
            "The service does not connect SBP and does not issue a QR_ID. "
            "Only a link the bank already gave you is accepted. "
            "The link is not built from payment details."
        ),
        "pages.help.wifiCardTitle": "Wi-Fi card",
        "pages.help.wifiCardBody": (
            "The A5 and A6 sheets keep a large high-contrast code, the line about opening "
            "the camera, and the network name. The password can stay hidden. "
            "Check that the block fits the sheet before printing."
        ),
        "pages.help.rightsTitle": "Data and consents",
        "pages.help.rightsBody": (
            "The policy, the offer, and the appeal steps are drafts until a lawyer reviews them. "
            "Event collection and public registration stay off."
        ),
        "pages.help.supportTitle": "Support",
        "pages.help.supportBody": (
            "No support mailbox is announced. The address comes from PROJECT_CONTACT_EMAIL "
            "and may be empty. The response window is a draft number, not a contract."
        ),
        "pages.help.fallbackTitle": "Without the spatial view",
        "pages.help.fallbackBody": (
            "Without WebGL, or when the system asks for less motion, the flat drawing, "
            "the fields, and the download stay. A budget phone and Safari stay with the owner."
        ),
        "pages.help.launchTitle": "Public opening",
        "pages.help.launchBody": (
            "This build is not publicly open. Registration, collection, leads, reviews, "
            "counters, and payments stay off. Indexing of the public pages stays off too."
        ),
        "pages.support.title": "Bug report",
        "pages.support.lead": (
            "The form takes a code file, a device, and a system. While intake is off, "
            "nothing is stored. No support mailbox is assigned."
        ),
        "pages.support.device": "Device",
        "pages.support.os": "System",
        "pages.support.note": "What happened",
        "pages.support.file": "Code file",
        "pages.support.send": "Send",
        "pages.support.closed": "Intake is off. The file was not stored.",
        "pages.support.stored": "The file was written to this instance's storage.",
        "pages.support.invalid": "Check the file, the device, and the system.",
        "pages.support.days": "Draft response window, days:",
        "pages.help.disclaimer": "The score is not a guarantee that a camera will scan the code.",
        "pages.help.uniqueTitle": "How a unique scan is counted",
        "pages.help.uniqueBody": (
            "A unique scan is the same truncated network address, device, system, and language "
            "during one day. The salt changes each day, and the original address is not stored. "
            "This method is provisional. A cross-site identifier is not used. "
            "Event collection stays off until configuration turns it on."
        ),
        "pages.privacy.title": "Privacy policy",
        "pages.privacy.lead": (
            "The text below is a plain-language draft. A lawyer has not signed it. "
            "Public registration, event collection, leads, and payments stay off."
        ),
        "pages.privacy.body": (
            "Retention, region, and recipients come from configuration and stay open "
            "until they are agreed."
        ),
        "pages.offer.title": "Offer",
        "pages.offer.lead": "The offer is not published. Payments are not accepted.",
        "pages.offer.body": (
            "Payment details and a price plan are not set. This is a draft, not a contract."
        ),
        "pages.offer.requisitesMissing": "Payment details are not set.",
        "pages.offer.paymentsOff": "Payment acceptance is off.",
        "pages.offer.paymentsOn": (
            "The acceptance flag is on, but no payment form is connected. Money is not taken."
        ),
        "pages.rights.title": "Data-subject rights",
        "pages.rights.lead": (
            "Access, correction, deletion, and export are a product procedure. "
            "The response time is a draft from configuration, not a lawyer's conclusion."
        ),
        "pages.cookies.title": "Site files",
        "pages.cookies.body": (
            "Showcase counters are not connected. The choice is written to the consent journal "
            "and turns nothing on."
        ),
        "pages.cookies.necessary": "Necessary only",
        "pages.cookies.counters": "Allow counters when they are enabled",
        "pages.cookies.off": "Metrika, Google, and Meta scripts are not placed on the page.",
        "pages.meta.notLegal": "This text is not a legal document.",
        "pages.contact.label": "Contact",
        "pages.contact.missing": "The project contact is not set.",
        "pages.notFound.title": "Page not found",
        "pages.notFound.body": "That page does not exist.",
        "pages.notFound.home": "Back to the home page",
        "pages.app.title": "App",
        "pages.app.lead": (
            "The interface build was not found. Build the frontend and open the app again."
        ),
        "pages.redirect.title": "Code not found",
        "pages.redirect.body": "That code does not exist.",
        "pages.redirect.missingTitle": "Code not found",
        "pages.redirect.missingBody": "That code does not exist.",
        "pages.redirect.disabledTitle": "Code is off",
        "pages.redirect.disabledBody": "The owner turned this code off.",
        "pages.redirect.expiredTitle": "Code expired",
        "pages.redirect.expiredBody": "This code is past its end date.",
        "pages.redirect.retiredTitle": "Code removed",
        "pages.redirect.retiredBody": "This code was removed and no longer opens.",
        "pages.redirect.passwordTitle": "Password required",
        "pages.redirect.passwordBody": "The owner locked this code with a password.",
        "pages.redirect.passwordLabel": "Password",
        "pages.redirect.passwordSubmit": "Open",
        "pages.redirect.warningTitle": "Address blocked",
        "pages.redirect.warningBody": "This address is on the block list. There is no redirect.",
        "pages.redirect.report": "Report",
        "pages.redirect.reportSubmit": "Send the report",
        "pages.redirect.reportedTitle": "Report received",
        "pages.redirect.reportedBody": "The message was recorded.",
        "pages.forms.closed": "Collecting data on this page is off.",
        "pages.embed.title": "Embedded code",
        "pages.embed.lead": "Link of the printed code.",
        "pages.status.title": "Redirect status",
        "pages.status.ok": "The database answers.",
        "pages.status.down": "The database does not answer.",
        "pages.status.channelOn": "An alert channel is set.",
        "pages.status.channelOff": "An alert channel is not set.",
        "pages.status.instance": (
            "This is a service page for this instance. There is no public status site."
        ),
        "pages.status.storage": "Storage:",
        "pages.status.disk": "Free bytes on the storage disk:",
        "pages.status.diskUnknown": "The storage disk was not measured.",
        "pages.status.logs": "Log rotation, bytes and file count:",
        "errors.forms_closed": "Data collection is off",
        "errors.analytics_off": "Event collection is off",
        "pages.place.title": "Scan location",
        "pages.place.lead": (
            "Precise coordinates are stored only after a separate consent. "
            "An ordinary redirect does not ask for them."
        ),
        "pages.place.consent": "I agree to store the coordinates of this scan",
        "pages.place.lat": "Latitude",
        "pages.place.lng": "Longitude",
        "pages.place.send": "Send",
        "pages.place.saved": "The coordinates were stored.",
        "pages.place.closed": "Event collection is off.",
        "pages.place.missing": "The code was not found.",
        "pages.unsub.title": "Mailing is off",
        "pages.unsub.body": "Scan mail will not be sent.",
        "mail.digestSubject": "Scan summary",
        "mail.digestBody": "Scans in the period: {count}. Unsubscribe: {link}",
        "mail.alertSubject": "Scan threshold",
        "mail.alertBody": "Scans today: {count}. Unsubscribe: {link}",
        "pages.guide.title": "API error format",
        "pages.guide.lead": (
            "Error responses under /api/v1 share one shape. "
            "The code field is a machine token; message follows the request language."
        ),
        "pages.guide.fields": "Fields: code, message, fields, request_id.",
        "pages.guide.schema": "OpenAPI schema",
        "pages.guide.keys": (
            "Programmatic access sends Authorization: Bearer. "
            "The key secret is shown once and stored as a hash."
        ),
        "pages.guide.idempotency": (
            "Repeating POST with the same Idempotency-Key returns the previous response. "
            "A different body with the same key is rejected."
        ),
        "pages.limits.title": "Limits",
        "pages.limits.lead": (
            "Numeric limits are read from configuration and are not an approved quota."
        ),
        "pages.limits.api": "Key requests per window",
        "pages.limits.api_unset": "The API key limit is not set.",
        "pages.limits.bulk": "Rows in a batch",
        "pages.limits.bulk_unset": "The batch row limit is not set.",
        "pages.limits.rules": "Address rules are on.",
        "pages.limits.rules_unset": "Address rules are empty and enforce nothing.",
        "pages.errors.title": "API errors",
        "pages.errors.lead": (
            "The status and the code field describe the error. The message follows the language."
        ),
        "errors.conflict": "Repeat with a different body",
        "errors.not_found": "Resource not found",
        "errors.validation": "The submitted data is not valid",
        "errors.rate_limited": "Too many requests",
        "errors.internal": "Internal error",
        "errors.bad_request": "Bad request",
        "errors.unauthorized": "Sign in is required",
        "errors.forbidden": "You do not have access",
        "errors.signup_closed": "Public registration is closed",
        "errors.consent_required": "Registration needs its own consent",
        "mail.confirmSubject": "Confirm your email",
        "mail.confirmBody": "Confirmation code: {token}",
        "mail.resetSubject": "Reset your password",
        "mail.resetBody": "Password reset code: {token}",
        "mail.inviteSubject": "Invitation",
        "mail.inviteBody": "Invitation code: {token}",
        "mail.orgInviteSubject": "Organization invitation",
        "mail.orgInviteBody": "Invitation code: {token}",
        "errors.plan_required": "Cabinet branding is not enabled for this plan",
    },
}


def translate(locale: str, key: str) -> str:
    language = locale if locale in MESSAGES else DEFAULT_LOCALE
    table = MESSAGES[language]
    if key in table:
        return table[key]
    if key in MESSAGES[DEFAULT_LOCALE]:
        return MESSAGES[DEFAULT_LOCALE][key]
    raise KeyError(key)


def locale_from_request(request) -> str:
    query = (request.GET.get("lang") or "").lower()
    if query in MESSAGES:
        return query
    cookie = (request.COOKIES.get("qr_lang") or "").lower()
    if cookie in MESSAGES:
        return cookie
    header = request.headers.get("Accept-Language", "")
    for part in header.split(","):
        token = part.split(";", 1)[0].strip().lower()
        primary = token.split("-", 1)[0]
        if primary in MESSAGES:
            return primary
    return DEFAULT_LOCALE
