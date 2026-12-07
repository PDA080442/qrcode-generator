"""Draft legal copy. A lawyer has not approved these paragraphs."""

from __future__ import annotations

Section = dict[str, str | list[str]]

_RU: list[Section] = [
    {
        "id": "what",
        "title": "Что может лежать на сервере",
        "paragraphs": [
            "Аккаунт: почта, имя для обращения, пароль в виде хеша, сессии.",
            "Коды, которые сохранили в кабинет, и загруженные файлы. Платёжная строка ГОСТ на "
            "сервер не отправляется.",
            "Журнал согласий, обращения субъекта и служебные журналы без текста кода.",
            "События сканов, письма, лиды и отзывы в схеме есть, но запись закрыта флагами.",
        ],
    },
    {
        "id": "why",
        "title": "Зачем",
        "paragraphs": [
            "Аккаунт нужен, чтобы хранить коды владельца и пускать его в кабинет.",
            "Согласие на аналитику и рассылку записывается отдельно и само по себе сбор не "
            "включает.",
            "Основание для каждого вида данных юрист ещё не выбирал. В инвентаре стоят "
            "черновые формулировки.",
        ],
    },
    {
        "id": "term",
        "title": "Сколько хранится",
        "paragraphs": [
            "Срок сырых событий и адрес сети не утверждены: SCAN_RETENTION_DAYS и "
            "SCAN_IP_MODE читаются из конфигурации.",
            "Ноль дней означает, что срок не задан и автоматическое удаление событий не "
            "запускается.",
            "После удаления аккаунта почта заменяется, а динамический код по умолчанию "
            "перестаёт открываться.",
        ],
    },
    {
        "id": "whom",
        "title": "Кому передаётся",
        "paragraphs": [
            "Почта уходит через MAIL_PROVIDER. По умолчанию это консоль процесса, не внешний "
            "сервис.",
            "Скрипты Метрики, Google Analytics, Meta Pixel и Google Ads на страницы не ставятся.",
            "Получатель, которого нет в конфигурации, в этот текст не добавляется.",
        ],
    },
    {
        "id": "delete",
        "title": "Как удалить и поправить",
        "paragraphs": [
            "В кабинете можно скачать свои данные, сменить имя обращения, записать согласие и "
            "отправить обращение.",
            "Смена почты не выполняется сама: её закрывает сотрудник в служебной консоли.",
            "Удаление аккаунта просит пароль и отдельное подтверждение.",
        ],
    },
    {
        "id": "region",
        "title": "Где лежат данные",
        "paragraphs": [
            "Регион размещения не выбран. Поле DATA_REGION пустое, это открытое решение, а не "
            "выбранный хост.",
            "Имя облака в код не записано.",
        ],
    },
]

_EN: list[Section] = [
    {
        "id": "what",
        "title": "What can sit on the server",
        "paragraphs": [
            "An account: email, a display name, a password hash, and sessions.",
            "Codes saved in the cabinet, and uploaded files. The GOST payment string is not "
            "sent to the server.",
            "The consent journal, subject requests, and service logs without the code text.",
            "Scan events, mail, leads, and reviews exist in the schema. Flags keep those "
            "writes closed.",
        ],
    },
    {
        "id": "why",
        "title": "Why",
        "paragraphs": [
            "An account exists so the owner can keep codes and open the cabinet.",
            "Analytics and mailing consents are stored separately. Storing them does not "
            "start collection.",
            "A lawyer has not chosen a legal basis. The inventory keeps draft wording.",
        ],
    },
    {
        "id": "term",
        "title": "How long",
        "paragraphs": [
            "Raw-event retention and the network address are not settled: SCAN_RETENTION_DAYS "
            "and SCAN_IP_MODE come from configuration.",
            "Zero days means the period is unset and automatic event deletion does not run.",
            "After account deletion the email is replaced, and a dynamic code stops opening "
            "under the default setting.",
        ],
    },
    {
        "id": "whom",
        "title": "Who receives it",
        "paragraphs": [
            "Mail goes through MAIL_PROVIDER. The default is the process console, not an "
            "outside service.",
            "Metrika, Google Analytics, Meta Pixel, and Google Ads scripts are not placed on "
            "pages.",
            "A recipient that is not in configuration is not added to this text.",
        ],
    },
    {
        "id": "delete",
        "title": "How to delete and correct",
        "paragraphs": [
            "The cabinet can download your data, change the display name, record a consent, "
            "and send a request.",
            "An email change is not applied by itself. A staff member closes it in the staff "
            "console.",
            "Account deletion asks for the password and a separate confirmation.",
        ],
    },
    {
        "id": "region",
        "title": "Where the data sits",
        "paragraphs": [
            "The hosting region is not chosen. DATA_REGION is empty. That is an open "
            "decision, not a selected host.",
            "No cloud name is written into the code.",
        ],
    },
]


def sections(locale: str) -> list[Section]:
    return _EN if locale == "en" else _RU


def section_ids() -> list[str]:
    return [str(item["id"]) for item in _RU]
