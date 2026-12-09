# Практика урока 7 — FastAPI

## Установка

```bash
pip install fastapi "uvicorn[standard]" "pydantic[email]" httpx python-multipart
```

## Что где лежит

| Файл | О чём | Как запустить |
|---|---|---|
| `app_hello.py` | первое приложение, `/docs` | `uvicorn app_hello:app --reload` |
| `flask_vs_fastapi.py` | один маршрут на двух фреймворках | читать глазами |
| `app_params.py` | параметры пути и запроса, `Query`, `Path`, `Enum` | `uvicorn app_params:app --reload` |
| `app_pydantic.py` | модели, валидаторы, `response_model` | `uvicorn app_pydantic:app --reload` |
| `app_books.py` | полный CRUD (аналог урока 6) | `uvicorn app_books:app --reload` |
| `app_errors.py` | `HTTPException`, свои обработчики ошибок | `uvicorn app_errors:app --reload` |
| `app_depends.py` | `Depends`: сессия, авторизация, пагинация | `uvicorn app_depends:app --reload` |
| `app_forms_files.py` | формы, файлы, заголовки, cookie | `uvicorn app_forms_files:app --reload` |
| `app_async.py` | `def` против `async def` | `uvicorn app_async:app --reload` |
| `shop_api/` | пакет: роутеры, middleware, lifespan | `uvicorn shop_api.main:app --reload` |
| `async_basics.py` | asyncio без веба, две `sleep` | `python async_basics.py` |
| `bench_async.py` | замер параллельных запросов | `python bench_async.py` |
| `openapi_demo.py` | схема OpenAPI в консоли | `python openapi_demo.py` |
| `test_client_demo.py` | прогон всех примеров без сервера | `python test_client_demo.py` |
| `task_endpoints.py` | задание урока: три эндпоинта, один пустой | `uvicorn task_endpoints:app --reload --port 8018` |
| `task_endpoints_async.py` | то же самое, но `async def` | `uvicorn task_endpoints_async:app --reload --port 8019` |

## Что смотреть в браузере

- <http://127.0.0.1:8000/docs> — Swagger UI, кнопка «Try it out»
- <http://127.0.0.1:8000/redoc> — ReDoc
- <http://127.0.0.1:8000/openapi.json> — схема API

## Если порт занят

```bash
uvicorn app_hello:app --reload --port 8001
```
