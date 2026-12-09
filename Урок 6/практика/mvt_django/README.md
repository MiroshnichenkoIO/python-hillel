# Пример MVT (Django)

Это **образец раскладки файлов**, а не запускаемый проект: Django в наше
виртуальное окружение пока не установлен, и здесь нет `settings.py`,
`manage.py` и миграций.

Чтобы превратить образец в живой проект:

```text
pip install django
django-admin startproject config .
python manage.py startapp books
```

Дальше файлы отсюда кладутся в приложение `books`, приложение прописывается в
`INSTALLED_APPS`, а `urls.py` подключается в корневой `config/urls.py` через
`include("books.urls")`. Потом:

```text
python manage.py makemigrations
python manage.py migrate
python manage.py runserver
```

Разбор кода — в `KONSPEKT.md`, раздел 10.
