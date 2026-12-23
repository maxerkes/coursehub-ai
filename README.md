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
Операции магазина доступны только внутри Python.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Тесты самостоятельно создают базы в каталогах pytest и имитируют ответы LLM.
Запуск Bionic и создание рабочей базы для тестов не требуются.
