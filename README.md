# CourseHub AI

## Установка в Windows

Выполняйте команды PowerShell из корня проекта. Требуется Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Для существующего окружения пропустите создание .venv. Если .env отсутствует,
скопируйте .env.example в .env и проверьте настройки Bionic.

```dotenv
LLM_BASE_URL=http://127.0.0.1:1235/v1
LLM_API_KEY=local
LLM_MODEL=qwen4-35b-a3b
LLM_TIMEOUT=120
```

## База данных и запуск

Один раз создайте data/shop.db из shop/shop.sql. Скрипт проверяет целостность
и внешние ключи. Если файл уже существует, скрипт завершится без перезаписи.

```powershell
.\.venv\Scripts\python.exe -m backend.db
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

В другом окне PowerShell проверьте API.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/health/llm
```

Первый маршрут проверяет FastAPI. Второй ищет модель в списке Bionic без
генерации ответа. При недоступности сервера или модели он возвращает HTTP 503.

## Чат и подтверждение возврата

Запускайте один процесс Uvicorn. Сессии и карточки хранятся в памяти до перезапуска.
Идентификация по email из чата годится только для локального учебного стенда.
Смена адреса очищает историю и отменяет ожидающую операцию. Не публикуйте API в сети.
Выдача сертификата меняет рабочую базу сразу, подтверждение возврата тоже меняет её.

```powershell
$api = "http://127.0.0.1:8000/api"
$session = Invoke-RestMethod -Method Post "$api/sessions"
$headers = @{ "Content-Type" = "application/json; charset=utf-8" }
$body = @{ session_id = $session.session_id; message = "boris.kovalev@example.com. Подготовь возврат A-102" } | ConvertTo-Json
$reply = Invoke-RestMethod -Method Post "$api/chat" -Headers $headers -Body ([Text.Encoding]::UTF8.GetBytes($body))
$reply
$reply.confirmation
```

Для следующей реплики отправьте новый message с тем же session_id. При наличии
карточки проверьте номер заказа и сумму. Пример отмены операции:

```powershell
$id = $reply.confirmation.id
Invoke-RestMethod -Method Post "$api/confirmations/$id/cancel" -Headers $headers -Body ($session | ConvertTo-Json)
```

Для явного подтверждения вместо cancel используйте confirm. Карточка одноразовая.
Текст в чате не подтверждает возврат. При смене суммы или условий создайте новую карточку.

Настройки .env по умолчанию:

```dotenv
MAX_LLM_CALLS=6
MAX_TOOL_CALLS=10
MAX_TOKENS=1024
RUN_TIMEOUT=180
CONTEXT_WINDOW=16384
```

RUN_TIMEOUT задаётся в секундах. Сверяйте CONTEXT_WINDOW с lms ps при смене модели.
Оба документа входят целиком. Для системного текста и схем зарезервировано 6000
токенов. История оценивается по размеру JSON в байтах UTF-8 с запасом.
Старые реплики удаляются целиком. Это оценка без токенизатора Qwen.
В logs/runs.jsonl записываются метрики на реплику, краткие результаты инструментов
и коды ошибок. peak_prompt_tokens относится к одному вызову, total_tokens суммируется.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Тесты самостоятельно создают базы в каталогах pytest и имитируют ответы LLM.
Запуск Bionic и создание рабочей базы для тестов не требуются.

Отдельная ручная проверка с запущенным Bionic использует временную базу из дампа
и автоматически подтверждает тестовый возврат A-102 только в этой базе.

```powershell
.\.venv\Scripts\python.exe -X utf8 -u -m tests.smoke
```
