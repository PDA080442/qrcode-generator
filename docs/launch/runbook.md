# Эксплуатация

Кандидат к выпуску, не публичный запуск. Staging и production — те же образы, разные файлы Compose.

## Staging и production

```sh
sh deploy/up.sh -f deploy/docker-compose.staging.yml up --build
sh deploy/up.sh -f deploy/docker-compose.production.yml up --build
```

Production включает TLS `provided`, HSTS, Secure-cookie. Staging по умолчанию слушает HTTP. Секреты только из `.env`. Домен в образ не входит.

## Откат

1. Копия базы и хранилища.
2. `APP_VERSION` предыдущей метки.
3. `sh deploy/up.sh` с тем же дополнительным файлом Compose.
4. `GET /healthz` → `status=ok`.

Если миграция новой версии необратима, возврат кода без восстановления копии данные не вернёт.

## Наблюдение

| Сигнал | Где |
|---|---|
| Живость и версия | `GET /healthz` |
| Счётчики процесса | `GET /metrics` (nginx снаружи его не отдаёт) |
| База, очередь, хранилище, свободно на диске, размер ротации журнала | `GET /status/` |
| Ошибки | JSON-журнал, том `logs`, `RotatingFileHandler` |

`/status/` — служебная страница экземпляра. Публичной витрины статуса нет, канал `STATUS_CHANNEL` по умолчанию пуст. Процессор и «аптайм в процентах» страница не выдумывает. Срок сертификата смотрит тот, кто положил файлы в `TLS_CERT_DIR`.

Журнал режется `LOG_MAX_BYTES` (10 МиБ) и `LOG_BACKUP_COUNT` (5). Платёжная строка, vCard, пароль Wi-Fi и секрет ключа в текст журнала не попадают.

## Копии

Процедура — `docs/backup-restore.md` и `docs/self-host.md`. Тест круга есть. Боевое восстановление — пункт `docs/launch/OWNER.md`.

## Поддержка

`PROJECT_CONTACT_EMAIL` пуст, пока его не задали. Форма `/support/` просит файл PNG, устройство и систему. `SUPPORT_INTAKE=false`: отправка отвечает 403 и ничего не пишет. Срок ответа на странице — `SUBJECT_RESPONSE_DAYS`, это черновик, не договор.
