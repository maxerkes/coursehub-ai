# CourseHub AI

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
