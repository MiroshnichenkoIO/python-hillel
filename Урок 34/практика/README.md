# Урок 34 — практика

Три частини: фронтенд до готового API, деплой фронтенду разом з API,
дипломна заготовка на FastAPI.

## 1. `frontend/` — React SPA до `core1` (урок 28)

Список книг, картка, вхід через JWT, нова книга. Vite проксує `/api/` на
Django, тому CORS у розробці не потрібен.

```powershell
# вікно 1 — API з уроку 28 (порт 8028)
cd "D:\PY\Урок 28\практика\core1"
& "D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8028

# вікно 2 — фронтенд (порт 5173)
cd "D:\PY\Урок 34\практика\frontend"
npm install
npm run dev
```

Відкрити http://localhost:5173. Докладно — конспект, розділ 3.

## 2. `deploy/` — SPA + DRF у Docker

nginx віддає зібраний фронтенд і проксує `/api/` на gunicorn, база —
PostgreSQL. Порядок: `db` → `migrate` → `backend` → `web`.

```powershell
cd "D:\PY\Урок 34\практика\deploy"
python make_env.py              # створює .env з випадковими ключами
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser --noinput
python smoke_test.py            # 8 перевірок
docker compose down
```

Відкрити http://localhost:8034. Логін і пароль адміна — у `.env`, який у git
не потрапляє.
Докладно — конспект, розділ 6.

## 3. `fullstack_task_manager/` — дипломна заготовка

Проєкт викладача (FastAPI + SQLModel) з виправленими помилками. Є
налаштування, база, таблиці `user`, `project`, `task`, ендпоінти `/` і
`/api/v1/health`.

```powershell
cd "D:\PY\Урок 34\практика\fullstack_task_manager"
.venv\Scripts\activate
cd backend; python -m app.core.init_db; cd ..      # створити таблиці
python -m uvicorn app.main:app --reload --app-dir backend
python -m pytest                                   # 9 тестів
```

Відкрити http://127.0.0.1:8000/docs. У VS Code — конфігурація запуску
«FastAPI: fullstack_task_manager» (F5).

Що виправлено порівняно з кодом викладача — конспект, розділ 9.12c.
