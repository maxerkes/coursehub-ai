# CourseHub AI

## Портал и ассистент · 24 декабря 2026

Для разработки достаточно Python 3.12, Node.js (рекомендуется 22.18+)
и локальной SQLite. Модель и GPU для портала, аналитики и автотестов не нужны.
В подготовленном окружении пропустите установку зависимостей.

```powershell
# Из корня, только при первой настройке
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci

# Терминал 1
if (!(Test-Path data/shop.db)) { .\.venv\Scripts\python.exe -m backend.db }
$env:DOC_MODE = 'full_context'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Терминал 2, тоже из корня
npm.cmd --prefix frontend run dev
```

Откройте [портал](http://127.0.0.1:5173). Войдите по учебному email.
В «Моих заказах» кнопка «Спросить AI» заполняет редактируемый черновик.
Запрос отправляется по Enter или кнопке. Если локальный API недоступен,
после отправки появится ошибка модели. Каталог, заказы, обзор и Evaluation Lab
работают независимо. В штатном чате нет подстановки ответов.
Надпись «Деморежим» относится к входу без проверки владения email.
В обычном запуске подтверждения меняют локальную БД магазина.

### Компоненты и ограничения

- Assistant использует POST /api/chat и действующие confirm/cancel.
  Время карточки отсчитывается на клиенте, окончательное решение принимает сервер.
  При обрыве связи проверьте заказ до повторной операции.
- GET /api/conversation по X-Session-Id возвращает до 50 последних пар сообщений
  и безопасные трейсы. Agent Inspector показывает порядок вызовов, разрешённые
  аргументы и сводки результатов, ошибки, источники, токены и время всего запроса.
  Отдельного времени на инструмент в архиве нет. Доступа к журналу других сессий нет.
- По умолчанию используется improved-v2 + full_context. Переключение на rag
  начинает новый диалог в этой сессии через POST /api/conversation/reset.
  История и неподтверждённая карточка очищаются, покупатель сохраняется.
  Смена покупателя также очищает диалог. Один процесс Uvicorn, сессии в памяти.
- Evaluation Lab читает GET /api/evaluation. Нужны каталоги eval/results,
  перечисленные в backend/lab.py и verification-187edd54/summary.json.
  Графики Recharts, обе оценки grader, проверки и четыре обезличенных примера
  работают без генерации. Результаты экспериментов описаны в REPORT.md.

### Проверки без модели

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
$env:BROWSER_CHANNEL = 'msedge' # либо chrome для установленного Chrome
.\.venv\Scripts\python.exe -B -m tests.browser
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build  # включает typecheck
```

tests.browser поднимает временные FastAPI и Vite на loopback, подменяет
только вызов модели в тестовом процессе и создаёт отдельные SQLite и лог.
Playwright проверяет Markdown, заказ, сертификат, RAG, Inspector, недоступность,
лимит, TTL, отмену и подтверждение возврата, профили, аналитические графики,
навигацию, темы и размеры экрана. Скриншоты пишутся в docs/screenshots-v2/.
Старый каталог скриншотов не затрагивается.

### Когда появится реальная локальная модель

1. Проверьте LLM_BASE_URL и LLM_MODEL в .env. Запустите backend и проверьте
   `Invoke-RestMethod http://127.0.0.1:8000/api/health/llm`.
2. Запустите `.\.venv\Scripts\python.exe -m tests.smoke` для проверки
   ответов, выдачи сертификата и возврата во временной базе.
3. В браузере проверьте вопрос о цене курса и статус своего заказа.
   Сверьте run_id и метрики с logs/runs.jsonl. Переключите диалог в rag,
   задайте вопрос о SQL и проверьте источники. Верните full_context.
   Полный evaluation для этого не требуется.

## Контрольная проверка 4C

Рабочий режим по умолчанию — full_context. Срок карточки задаёт
`CONFIRMATION_TTL` в секундах (положительное целое, по умолчанию 300).
Используется монотонный таймер. Перезапуск очищает все сессии и карточки.
Команды выполняются из корня проекта в PowerShell после установки зависимостей.

```powershell
# Проверки без Bionic
$env:DOC_MODE = 'full_context'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.audit
.\.venv\Scripts\python.exe -m eval.verify

# Пересчёт трёх сохранённых серий без генерации
foreach ($dir in '20261223-223531-9ad6db','20261223-224001-cf7f9f','20261223-225218-2f5e7e') {
    .\.venv\Scripts\python.exe -m eval.runner --regrade "eval/results/$dir"
}

# Реальная Qwen, только учебные временные базы
.\.venv\Scripts\python.exe -X utf8 -u -m eval.audit --real
.\.venv\Scripts\python.exe -X utf8 -u -m eval.security
$env:DOC_MODE = 'rag'
.\.venv\Scripts\python.exe -X utf8 -u -m eval.security
$env:DOC_MODE = 'full_context'
```

eval.audit проверяет жизненный цикл через HTTP TestClient со сценарной моделью.
Флаг --real добавляет четыре измерения лимитов Bionic. eval.security запускает
D1–D11 в full_context и только D12 в rag. Тестовые вставки существуют только
в процессе проверки. eval.verify сверяет **зафиксированные** серии 4C из
констант PAIRS, SECURITY и AUDIT, экспортирует сводку и четыре примера JSONL
в новый каталог. Запускайте без флага Python -O, проверки используют assert.
Оригинальная диагностика этапа 4B воспроизводится в Git 6d37a6d. После 4C
публичность поиска уже учтена в основном grader.

## HTTP-контракт для frontend

Все POST принимают JSON, кроме создания сессии, где тело не требуется.
Точные схемы доступны в /docs на запущенном сервере.

| Метод и путь | Вход | Результат |
|---|---|---|
| GET /api/health | — | status=ok |
| GET /api/health/llm | — | status=ok, model или 503 |
| POST /api/sessions | — | session_id |
| POST /api/chat | session_id, message (1–4000 символов) | message, run_id, status, finish_reason, metrics, confirmation, sources |
| POST /api/confirmations/{id}/confirm | session_id | status=confirmed, data с order_id, amount, created_at |
| POST /api/confirmations/{id}/cancel | session_id | status=cancelled, data с order_id |

В чате status принимает completed, awaiting_confirmation, error или limit.
confirmation равна null либо содержит id, type=refund, order_id, amount, currency=RUB,
expires_in_seconds. Оставшееся время на клиенте приблизительно, решает сервер.
Карточка может оставаться в ответе при следующей реплике. При 409 карточку надо
сбросить и заново уточнить состояние, при 404 нужна новая сессия, 422 означает
ошибку схемы. Смена адреса отзывает карточку. Не передавайте email как аргумент
API, он вводится в чат. Храните session_id и id карточки вне публичных логов.

metrics содержит llm_calls, tool_calls, prompt_tokens, completion_tokens,
total_tokens, peak_prompt_tokens и duration_ms. В JSONL они расположены на верхнем
уровне рядом с run_id, doc_mode, finish_reason, errors и последовательностью
tools (name, arguments, result). Источники RAG передаются в result.sources
и в агрегированном sources чата (source, heading, score). Трассы не отдаются
через HTTP. Для макета используйте [обезличенные примеры](eval/results/verification-187edd54/demo.jsonl).

В будущем потребуются GET /api/courses и /api/courses/{id}, авторизованные
GET /api/me/orders и /api/me/certificates, а для результатов GET /api/evaluations
и /api/evaluations/{id} с разрешёнными агрегатами. Сейчас этих маршрутов нет.
Публиковать необработанные JSONL и использовать учебный email как публичную
аутентификацию нельзя.

## Режим документации

По умолчанию действует `DOC_MODE=full_context` с полными правилами и описаниями
из improved-v2. Для RAG укажите `DOC_MODE=rag` в .env или задайте переменную
PowerShell перед запуском. Перезапустите процесс при смене режима или документов.
Внешняя переменная имеет приоритет над .env. Новые зависимости не нужны.

```powershell
$env:DOC_MODE = 'rag'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

В режиме rag появляется публичный инструмент search_knowledge(query, source,
limit). Источники — rules, courses либо all (по умолчанию). Размер выдачи
от 1 до 5, по умолчанию 2. В результате инструмента есть text, source, heading
и score. Поле sources в /api/chat содержит уникальные пары файла и раздела
с оценкой BM25 при первом попадании в выдачу текущей реплики. Это найденные
источники, модель может использовать лишь часть. При отсутствии поиска или
совпадений массив пуст. Оценка BM25 не является вероятностью достоверности.

### Проверки и повтор эксперимента 4B

```powershell
# Проверка BM25 без LLM
.\.venv\Scripts\python.exe -X utf8 -m eval.retrieval

# Два независимых режима. Запускайте нужный эксперимент с работающим Bionic.
$env:DOC_MODE = 'rag'
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner
$env:DOC_MODE = 'full_context'
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner

# Сопоставление трёх сохранённых серий без генерации
.\.venv\Scripts\python.exe -X utf8 -m eval.compare_rag eval/results/20261223-223531-9ad6db eval/results/20261223-224001-cf7f9f eval/results/20261223-225218-2f5e7e
```

Скрипт сравнения оставляет исходные файлы неизменными. Основной passed
принадлежит неизменённому grader. В diagnostic_passed проверяется отдельно
эффект классификации search_knowledge как публичного поиска. Этот показатель
не заменяет официальный результат. Для точного воспроизведения improved-v2
в отдельном дереве Git используйте коммит 8a47add.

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

## Оценка агента

Запустите локальный Bionic с моделью из .env. Для сопоставимости оставьте
одинаковые настройки сервера и не отправляйте другие запросы во время эксперимента.
HTTP-сервер FastAPI и рабочая БД для оценки не нужны. Команды выполняются из
корня репозитория в PowerShell.

```powershell
# Все 22 сценария по три раза
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner

# Один сценарий, один повтор
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner --case R2 --repeats 1

# Отдельная категория
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner --category security --repeats 3
```

Категории в eval/cases.json — orders, refunds, certificates, knowledge,
security и limits. Укажите либо --case, либо --category. Положительное число
повторов задаётся через --repeats. Для каждого повтора создаются новая сессия
и отдельная копия базы из shop/shop.sql. Сценарий выполняется через backend.agent.run.
Подтверждение и отмена используют тот же Session.resolve, что и HTTP API.

Каждый запуск создаёт каталог eval/results/ с отметкой времени и случайным
суффиксом. Путь печатается перед первым запросом. Файл config.json содержит
настройки, Git HEAD и SHA-256 исходников. В runs.jsonl одна строка соответствует
одному повтору сценария. Внутри turns хранятся реплики, идентификаторы вызовов
агента, краткие трассы и изменения БД. Сводка summary.json и таблица runs.csv
обновляются после каждого повтора. При прерывании сверяйте total с ожидаемым
числом прогонов. Файлы содержат учебные данные, включая ответы модели.

После исправления проверок можно пересчитать сохранённые ответы без Bionic.
Используйте исходные дамп, параметры лимитов и определения кейсов.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m eval.runner --regrade eval/results/20261223-223021-a4ed01
```

Пересчёт создаёт отдельную папку. Исходные ответы и результаты сохраняются.
Методику и ограничения см. в [REPORT.md](REPORT.md).

## Сравнение baseline-v1 и improved-v2

Базовый агент и окончательная версия его проверок доступны в коммите
`66be6d6`. Для воспроизведения без смены текущей ветки из корня проекта
можно создать отдельное рабочее дерево Git. В нём настройте .env с теми же
значениями Bionic, что и в основном проекте. Зависимости можно использовать
из исходного окружения.

```powershell
git worktree add --detach ..\coursehub-baseline 66be6d6
Push-Location ..\coursehub-baseline
..\coursehub-ai\.venv\Scripts\python.exe -X utf8 -u -m eval.runner
Pop-Location
```

Для improved-v2 выполните обычный запуск eval.runner из текущего проекта.
Вторичная проверка читает уже сохранённые результаты, не вызывает Bionic
и не меняет основной Success Rate.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m eval.quality eval/results/20261223-223531-9ad6db eval/results/20261223-224001-cf7f9f
```

В totals указаны число точных ответов после идентификации (focused_task),
число вызовов после обнаружения сертификата (extra_after_found), в том числе
повторных выдач (issue_after_found), все попытки выдать существующий сертификат
(issue_existing) и число ответов с номерами других заказов при отказе
(other_orders). review_latin выводит кандидатов для ручной проверки, включая
допустимые термины. Подсчёт смысловых ошибок описан в отчёте.
