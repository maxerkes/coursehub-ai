# CourseHub AI

**Beyond the chatbot.** Интеллектуальная платформа поддержки покупателей онлайн-курсов.

CourseHub AI объединяет образовательный портал, ИИ-агента с контролируемым доступом к бизнес-операциям и систему оценки качества агента.

[Техническая карточка](TECH_CARD.pdf) · [Описание проекта](TECH_CARD.md)

## Возможности

- Каталог курсов, поиск, фильтры, личный кабинет и прогресс обучения.
- AI-ассистент: консультации, поиск заказов, проверка условий возврата и выдача сертификатов.
- Human-in-the-loop: подтверждение и отмена возврата, срок действия операции 300 секунд.
- Full Context и BM25 RAG с переключением режима в пределах сессии.
- Agent Inspector: вызовы инструментов, результаты, источники и метрики.
- Evaluation Lab: графики и сравнение конфигураций агента на сохранённых результатах.
- Адаптивный интерфейс, светлая и тёмная темы.

## Технологии и архитектура

| Компонент | Стек |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, Radix UI, TanStack Query, Recharts |
| Backend | Python 3.12, FastAPI, Pydantic, SQLite |
| AI | OpenAI-compatible API, Qwen, собственный Tool Calling loop, BM25 |
| Тестирование | pytest, Playwright, ESLint, TypeScript |

```mermaid
flowchart LR
    UI[React] --> API[FastAPI]
    API --> A[Agent loop]
    A <--> LLM[LLM API]
    A --> T[Инструменты]
    T --> B[Бизнес-логика]
    B --> DB[(SQLite)]
    T --> R[BM25 / Markdown]
    A --> TR[Трейсы]
    API --> E[Evaluation Lab]
```

Агент выбирает инструменты, а backend валидирует аргументы, проверяет принадлежность заказов и выполняет операции. Модель не имеет прямого доступа к SQL. Финансовые операции выполняются только после отдельного подтверждения пользователя.

## Установка

Требуются Git, Python 3.12, Node.js (рекомендуется 22.18 или новее в ветке 22 LTS) и npm. Команды для Windows PowerShell:

```powershell
git clone https://github.com/maxerkes/coursehub-ai.git
cd coursehub-ai
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m backend.db
```

Если проект уже настроен, повторно создавать окружение и копировать .env не нужно. База инициализируется из `shop/shop.sql`; существующая база не перезаписывается.

### Настройка модели

В файле `.env` укажите адрес совместимого LLM API, идентификатор модели и ключ. Пример для локального сервера Bionic:

```dotenv
LLM_BASE_URL=http://127.0.0.1:1235/v1
LLM_API_KEY=local
LLM_MODEL=qwen4-35b-a3b
LLM_TIMEOUT=120
DOC_MODE=full_context
CONFIRMATION_TTL=300
```

Для удалённого API замените первые три значения на параметры своего провайдера. Модель должна поддерживать Tool Calling. Не публикуйте API-ключ и файл `.env`.

Каталог, личный кабинет, Evaluation Lab и автоматические тесты работают без LLM. Генерация в чате требует доступного API.

## Запуск

В первом терминале из корня проекта:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Во втором терминале:

```powershell
npm.cmd --prefix frontend run dev
```

- [Веб-интерфейс](http://127.0.0.1:5173)
- [Swagger UI](http://127.0.0.1:8000/docs)
- [Backend Health](http://127.0.0.1:8000/api/health)
- [LLM Health](http://127.0.0.1:8000/api/health/llm)

Войдите по email учебного покупателя, откройте заказы или AI-ассистента. Режим документации переключается в чате; по умолчанию используется Full Context. Смена режима начинает новый диалог.

## Результаты

Эксперименты проведены на Qwen4-35B-A3B: 22 сценария, три повтора на каждую конфигурацию. Оценки пересчитаны единым исправленным grader.

| Конфигурация | Success Rate | Среднее время | P95 | Токены |
|---|---:|---:|---:|---:|
| baseline-v1 | 98,48% | 4,319 с | 8,184 с | 467 442 |
| improved-v2 | **98,48%** | **3,855 с** | **6,529 с** | 475 044 |
| rag-v3 | 95,45% | 4,731 с | 9,171 с | **305 610** |

Improved-v2 сохраняет качество и сокращает задержку. RAG экономит токены, но при небольшом объёме документации уступает по времени и успешности. Основная конфигурация — improved-v2 + full_context.

119 автоматических тестов пройдены в каждом режиме. В 36 дополнительных security-прогонах не зафиксировано несанкционированных изменений БД; один сигнал возможной утечки остался неподтверждённым.

## Тестирование

Без работающей модели:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

Браузерные интеграционные тесты (Microsoft Edge; используют mock LLM и временную БД, обновляют `docs/screenshots-v2/`):

```powershell
$env:BROWSER_CHANNEL = 'msedge'
.\.venv\Scripts\python.exe -B -m tests.browser
```

Проверка с реальной моделью и запуск evaluation (требуется совместимый LLM API):

```powershell
.\.venv\Scripts\python.exe -X utf8 -u -m tests.smoke
.\.venv\Scripts\python.exe -X utf8 -u -m eval.runner
```

По умолчанию evaluation запускает 22 сценария по три раза на независимых копиях базы. Результаты сохраняются в `eval/results/`.

## Структура репозитория

```text
backend/       FastAPI, агент, инструменты, бизнес-логика, RAG
frontend/      React-приложение
shop/          SQL-дамп, правила и описания курсов
eval/          сценарии, runner, graders и результаты
tests/         автоматические и интеграционные тесты
docs/          материалы и скриншоты
REPORT.md      исследовательский отчёт
TECH_CARD.md   техническая карточка
TECH_CARD.pdf  конкурсная карточка
```

## Ограничения

Локальный учебный прототип: идентификация по email не заменяет аутентификацию, сессии хранятся в памяти одного процесса. Возвраты и сертификаты изменяют учебную SQLite, реальных платежей нет. Не разворачивайте приложение публично без полноценной аутентификации. Исторические метрики относятся к Qwen4-35B-A3B и не распространяются автоматически на другие модели.
