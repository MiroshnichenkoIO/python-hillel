# Завдання: три ендпоінти

Файл: `task_endpoints.py`

## Що треба було зробити

Створити застосунок на FastAPI з трьома ендпоінтами. Один із них — порожній.

## Як запустити

З папки «практика»:

```bash
uvicorn task_endpoints:app --reload --port 8018
```

Асинхронний варіант — у `task_endpoints_async.py`:

```bash
uvicorn task_endpoints_async:app --reload --port 8019
```

## Що перевіряти

| Адреса | Що буде |
|---|---|
| <http://127.0.0.1:8018/> | `{"message": "Привіт, FastAPI!"}` |
| <http://127.0.0.1:8018/about> | `{"author": "Ігор", "lesson": 7, "topic": "FastAPI"}` |
| <http://127.0.0.1:8018/empty> | нічого, статус 204 |
| <http://127.0.0.1:8018/docs> | документація з кнопкою «Try it out» |

## Чому третій порожній

`{}` і `None` — це теж тіло відповіді. Щоб тіла не було зовсім, потрібен
статус 204 і `Response`:

```python
@app.get("/empty", status_code=status.HTTP_204_NO_CONTENT)
def empty() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)
```

204 означає «зробив, показувати нема чого». Так відповідають після видалення.
