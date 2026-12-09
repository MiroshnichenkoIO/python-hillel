# Перенос курса на другой компьютер

## Вариант 1: через GitHub (основной)

На новом компьютере:

```powershell
git clone https://github.com/MiroshnichenkoIO/python-hillel.git D:\PY
cd D:\PY
git checkout lesson_9
powershell -ExecutionPolicy Bypass -File tools\restore_course.ps1
```

Скрипт создаст все виртуальные окружения из снимков `tools\venvs` с теми же версиями пакетов.
Окружения, папок которых нет в git (например, клон MDN в `Урок 1\homework\django`),
он пропустит: они переезжают только архивом.

## Вариант 2: архив (полная копия, включая то, чего нет в git)

На старом компьютере:

```powershell
powershell -ExecutionPolicy Bypass -File D:\PY\tools\archive_course.ps1 -Destination E:\
```

Скрипт:
1. обновит снимки окружений;
2. создаст `PY_course_<дата>.zip`, куда войдут весь курс с `.git` и локальные базы `db.sqlite3`.
   Без `.venv`, `node_modules` и кешей. Получится около 150 МБ.

Ключ `-Extra <папка>` добавит в архив любую дополнительную папку (ляжет в `extra/`).

Файлы `.env` в архив не попадают, их список скрипт выводит в конце.
С ключом `-WithSecrets` он сложит эти файлы в отдельный `PY_secrets_<дата>.7z` под паролем.
Для этого нужен установленный 7-Zip; пароль спросит сам 7-Zip.

На новом компьютере:
1. распакуйте zip в `D:\` (появятся `D:\PY` и, если был `-Extra`, `D:\extra`);
2. запустите `D:\PY\tools\restore_course.ps1`, он создаст окружения;
3. выполните `git fetch --all`, чтобы подтянуть свежие ветки.

Что не переносится: файлы `*.dpapi` (зашифрованы под учётную запись Windows) и данные в томах Docker.
