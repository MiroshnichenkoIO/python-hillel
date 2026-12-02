# Урок 32 — Практика: `ci_cd_demo`

Проєкт викладача, повторений за скриншотами (01.12.2026). Стан файлів —
на кінець заняття (21:47), **з навмисними поломками і недоглядами викладача** (розбір — у
`KONSPEKT.md`, розділи 5–13).

## Запуск

```powershell
cd "Урок 32\практика\ci_cd_demo"
.\.venv\Scripts\Activate.ps1          # Python 3.11, як у викладача
pip install -r requirements.txt pytest-cov ruff
pytest -v
pytest --cov=calculator --cov-report=term-missing
```

`git init` тут **не робили**: папка лежить усередині репозиторію курсу
`d:\PY`, вийшов би вкладений репозиторій. `.venv`, `.idea`, кеші ігнорує
кореневий `d:\PY\.gitignore`.

## Файли

| Файл | Що | Розділ конспекту |
|---|---|---|
| `calculator/operations.py` | `add`, `subtract`, `multiply`, `divide` з анотаціями типів | 5.3 |
| `tests/test_operations.py` | 5 тестів; імпорти відсортовано `ruff check --fix` | 5.4, 10.2 |
| `requirements.txt` | `pytest==8.3.5` | 5.2 |
| `.github/workflows/tests.yml` | job'и `quality`, `tests`, `security` | 7, 9.2, 12 |
| `pyproject.toml` | налаштування Ruff | 11 |
| `bad_code.py` | файл з помилками для демонстрації Ruff | 10.4 |
| `Jenkinsfile` | той самий конвеєр для Jenkins | 13 |
| `.gitignore` | порожній — як у викладача | 6.2 |

## Що зламано навмисно (демонстрація викладача)

| Що | Результат | Як повернути |
|---|---|---|
| `add` повертає `a - b` (коміт «Introduce calculation bug») | `pytest` → `1 failed, 4 passed` (`assert 5 == 15`) | `return a + b` |
| `bad_code.py` | `ruff check` → 4 помилки (I001, F401 ×2, F841) | `ruff check . --fix --unsafe-fixes` або видалити файл |

## Що схоже на недогляд (розбір — KONSPEKT 14.5)

| Що | Результат | Як виправити |
|---|---|---|
| `indent_style` у `pyproject.toml` | `ruff` не запускається: `TOML parse error at line 16` | `indent-style = "space"` |
| `pytest-cov` і `ruff` не в `requirements.txt` | у CI / Jenkins: `unrecognized arguments: --cov`, `'ruff' is not recognized` | додати в `requirements.txt` |
| `target-version = "py312"` при Python 3.11 | Ruff може запропонувати синтаксис 3.12 | `"py311"` |
| `.gitignore` порожній | `.idea`, `__pycache__`, `.coverage` потрапляють у git | заповнити (розділ 6.2) |
