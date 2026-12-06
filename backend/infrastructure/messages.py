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
            "Это каркас будущего сервиса. Создание кодов, кабинет и перенаправления "
            "подключаются на следующих этапах сборки."
        ),
        "pages.landing.openApp": "Открыть приложение",
        "pages.landing.privacy": "Политика конфиденциальности",
        "pages.landing.offer": "Оферта",
        "pages.landing.guide": "Формат ошибок API",
        "pages.privacy.title": "Политика конфиденциальности",
        "pages.privacy.lead": (
            "Текст политики ещё не подготовлен. Его нужно согласовать до начала "
            "сбора персональных данных."
        ),
        "pages.privacy.body": (
            "Сейчас сервис не регистрирует пользователей и не собирает аналитику сканов. "
            "Эта страница — заготовка, а не действующая политика."
        ),
        "pages.offer.title": "Оферта",
        "pages.offer.lead": "Оферта ещё не опубликована. Приём платежей не ведётся.",
        "pages.offer.body": (
            "Текст договора появится до приёма денег, если платные планы будут включены. "
            "Эта страница — заготовка."
        ),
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
        "pages.redirect.title": "Адрес зарезервирован",
        "pages.redirect.body": "Перенаправление по этому адресу ещё не включено.",
        "pages.guide.title": "Формат ошибок API",
        "pages.guide.lead": (
            "Ответы об ошибках на /api/v1 устроены одинаково. "
            "Машинное поле code не переводится, message — на языке запроса."
        ),
        "pages.guide.fields": "Поля: code, message, fields, request_id.",
        "pages.guide.schema": "Схема OpenAPI",
        "errors.not_found": "Ресурс не найден",
        "errors.validation": "Данные не прошли проверку",
        "errors.rate_limited": "Слишком много запросов",
        "errors.internal": "Внутренняя ошибка",
        "errors.bad_request": "Некорректный запрос",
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
            "This is the service skeleton. Code creation, the account area, and redirects "
            "arrive in later build stages."
        ),
        "pages.landing.openApp": "Open the app",
        "pages.landing.privacy": "Privacy policy",
        "pages.landing.offer": "Offer",
        "pages.landing.guide": "API error format",
        "pages.privacy.title": "Privacy policy",
        "pages.privacy.lead": (
            "The policy text is not written yet. It has to be agreed before any personal "
            "data is collected."
        ),
        "pages.privacy.body": (
            "The service does not register users and does not collect scan analytics yet. "
            "This page is a placeholder, not a policy in force."
        ),
        "pages.offer.title": "Offer",
        "pages.offer.lead": "The offer is not published. Payments are not accepted.",
        "pages.offer.body": (
            "The contract text will be published before any money is taken, if paid plans "
            "are enabled. This page is a placeholder."
        ),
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
        "pages.redirect.title": "Address reserved",
        "pages.redirect.body": "Redirects on this address are not enabled yet.",
        "pages.guide.title": "API error format",
        "pages.guide.lead": (
            "Error responses under /api/v1 share one shape. "
            "The code field is a machine token; message follows the request language."
        ),
        "pages.guide.fields": "Fields: code, message, fields, request_id.",
        "pages.guide.schema": "OpenAPI schema",
        "errors.not_found": "Resource not found",
        "errors.validation": "The submitted data is not valid",
        "errors.rate_limited": "Too many requests",
        "errors.internal": "Internal error",
        "errors.bad_request": "Bad request",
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
