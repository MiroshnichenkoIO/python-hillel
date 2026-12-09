# Урок 7 — Что такое FastAPI и почему все о нём говорят

Конспект разобранного. Пополняется по ходу занятия.

---

## 0. Повторение урока 6

### Что нужно помнить

**Зачем фреймворк.** На уроке 5 сервер поднимали руками: `socket` → принять
байты → разобрать строку `GET / HTTP/1.1` → склеить ответ. Flask забирает себе
таблицу маршрутов, разбор запроса, коды статусов и 404, а нам оставляет только
обработчики.

**WSGI.** Договор между веб-сервером и Python-приложением: сервер зовёт
приложение как функцию `app(environ, start_response)`. `environ` — словарь с
данными запроса, `start_response` — способ отдать статус и заголовки. Flask —
это WSGI-приложение, встроенный `app.run()` — сервер для разработки, в бою
вместо него gunicorn/uWSGI.

**Минимальное приложение.**

```python
from flask import Flask

app = Flask(__name__)


@app.route("/")
def index() -> str:
    return "Привіт!"


if __name__ == "__main__":
    app.run(debug=True)
```

**REST.** Ресурсы вместо действий: не `/getUser?id=1`, а `GET /users/1`.
Шесть ограничений (клиент-сервер, stateless, кэширование, единый интерфейс,
слои, code-on-demand), уровни зрелости Ричардсона. Метод + статус говорят
всё: `GET` — прочитать, `POST` — создать (201), `PUT` — заменить целиком,
`PATCH` — часть, `DELETE` — удалить. `GET`, `PUT`, `DELETE` идемпотентны,
`POST` — нет.

**Модуль и пакет.** Модуль — один `.py`-файл; пакет — папка с `__init__.py`
(он же точка, где пакет решает, что показать наружу). Импорт бывает
абсолютный (`from shop.cart import Cart`) и относительный (`from .cart import
Cart`); Python ищет модуль по `sys.path`. `import module` против
`from module import name` — во втором случае имя копируется в наше
пространство имён.

**Библиотека против фреймворка.** Библиотеку зовём мы, фреймворк зовёт нас
(инверсия управления). `requests` — библиотека: мы решаем, когда сделать
запрос. Flask — фреймворк: он решает, когда вызвать нашу функцию-обработчик.
API — договор, SDK — набор инструментов вокруг него.

**Микросервисы.** Монолит — всё в одном процессе, микросервисы — несколько
маленьких сервисов, общающихся по HTTP. Плюс — независимый деплой и отказ,
минус — сеть между ними: упал сосед, и запрос падает, если нет таймаутов и
запасного поведения. Мелкому проекту монолит честнее.

**MVC и родня.** Model — данные и правила, View — как показать, Controller —
принять запрос и связать одно с другим. Flask — MVC-подобный (Blueprint +
фабрика приложения), Django — MVT (Template вместо View, View играет роль
контроллера). Смысл паттерна один: не смешивать «где данные», «как показать»
и «кто решает».

**HTML.** Скелет `<!DOCTYPE html>` → `<html>` → `<head>` (метаданные) +
`<body>` (содержимое). Тег — разметка, атрибут — уточнение, элемент — тег с
содержимым. Форма отправляет данные на `action` методом `method`; ключ в
словаре запроса — это `name` поля, не `id`.

**Форма и `action`.** GET-форма кладёт данные в адресную строку (`request.args`),
POST-форма — в тело (`request.form`), файлы — в `request.files`, и для них
нужен `enctype="multipart/form-data"`. После POST — редирект (паттерн PRG),
иначе F5 повторяет отправку.

**CSS.** Три способа подключить (инлайн, `<style>`, внешний файл через
`url_for("static", ...)`). Селекторы, блочная модель (`content` → `padding` →
`border` → `margin`) — главная причина «почему съезжает», переменные
`--name`, каскад и специфичность решают, кто победит.

**Bootstrap.** Готовые классы вместо своего CSS: подключается двумя строками,
сетка на 12 колонок (`container` → `row` → `col-*`), компоненты (`card`,
`navbar`, `btn`). Свой CSS остаётся для того, чего в наборе нет.

**JavaScript.** Работает в браузере, страница — дерево объектов (DOM),
`document.querySelector` находит узел, `addEventListener` вешает реакцию на
событие, `fetch` ходит на сервер без перезагрузки. Отсюда два подхода:
классический (форма → редирект → новая страница) и AJAX (fetch → JSON →
перерисовали кусок).

**Jinja2.** `{{ ... }}` — вывести значение, `{% ... %}` — управляющая
конструкция. Фильтры через `|`, автоэкранирование спасает от XSS,
наследование `extends`/`block`, макросы — «функции для разметки»,
`url_for` — строить адреса, а не писать строками. Внутри шаблон
компилируется в Python-код, `Environment` — сердце шаблонизатора, куда
добавляют свои фильтры и тесты.

**Функции высшего порядка и декораторы.** Функция — обычный объект: можно
передать аргументом, вернуть из другой функции, замкнуть переменную.
Декоратор — функция, которая принимает функцию и возвращает новую; `@wraps`
сохраняет имя и docstring. `functools.partial` закрепляет аргумент.

**Два режима.** `debug=True` даёт автоперезагрузку и отладчик в браузере — и
он же дыра, если включён наружу: через консоль отладчика выполняется
произвольный код. Настройки держат в классах конфигурации (`Development`,
`Production`, `Testing`), а не в `if` по всему коду.

**Маршрутизация.** Динамические части и конвертеры (`<int:book_id>`),
правило слэша в конце (адрес со слэшем редиректит на себя, без слэша —
строгий), `methods=[...]`, `url_for` вместо ручных строк, `app.url_map` —
вся таблица маршрутов, `redirect` + `url_for` — переход.

**`route` изнутри.** `@app.route("/x")` — это два вызова: сначала
`app.route("/x")` возвращает декоратор, потом декоратор применяется к
функции и внутри зовёт `add_url_rule`. Endpoint — внутреннее имя маршрута,
по умолчанию имя функции; именно его берёт `url_for`.

**Запуск и остановка.** `python app.py`, `flask --app app run`, из VS Code;
Ctrl+C останавливает. «Address already in use» — старый процесс жив, порт
занят.

**Домашка урока 6.** Flask-магазин: каталог, карточка товара, заказы,
шаблоны с наследованием и свой CSS.

### Вопросы для самопроверки

1. Что такое WSGI и кто кого вызывает — сервер приложение или наоборот?
2. Чем библиотека отличается от фреймворка? Приведи по примеру.
3. Что делает `__init__.py` и чем абсолютный импорт отличается от
   относительного?
4. Куда попадут данные формы: `request.args`, `request.form` или
   `request.files` — и от чего это зависит?
5. Зачем после POST делать редирект? Как называется паттерн?
6. Что напечатает `url_for("book", book_id=3)` и почему это лучше строки
   `"/book/3"`?
7. Во что превращается `@app.route("/")` — сколько здесь вызовов?
8. Чем `{{ }}` отличается от `{% %}` в Jinja2?
9. Почему `debug=True` нельзя оставлять на боевом сервере?
10. В MVC: кто принимает запрос, кто хранит правила, кто рисует страницу?

### Мостик к уроку 7

На уроке 6 в `app_rest.py` мы писали примерно такое:

```python
data = request.get_json(silent=True) or {}
if "title" not in data:
    abort(400, description="Поле title обов'язкове")
```

Это ручная проверка. Дальше — ручная проверка типа, ручная проверка
диапазона, ручное описание API в README, ручной список полей в документации.
FastAPI забирает всё это себе: мы пишем **тип**, а фреймворк из типа делает
разбор, проверку, ответ 422 с объяснением и страницу документации.

Второе отличие — асинхронность. Flask на каждый запрос занимает поток целиком.
FastAPI умеет `async def`: пока обработчик ждёт ответа от базы или чужого API,
сервер берёт следующий запрос. Отсюда и разговоры о скорости.

---

## 1. Что такое FastAPI

FastAPI — веб-фреймворк для Python, вышел в 2018 году (автор — Себастьян
Рамирес). Он собран из двух готовых кусков и своей склейки:

| Слой | Кто | Что делает |
|---|---|---|
| Веб | **Starlette** | маршруты, запрос/ответ, middleware, ASGI |
| Данные | **Pydantic** | разбор и проверка данных по типам |
| Склейка | FastAPI | читает аннотации функции и связывает одно с другим |

Ключевая идея одна: **аннотация типа — это контракт**. Написали
`book_id: int` — получили конвертацию строки из URL в число, проверку,
ошибку 422 с объяснением и строчку в документации. Одна аннотация вместо
четырёх ручных действий.

Почему о нём говорят:

1. **Скорость разработки.** Меньше кода на те же проверки — примерно вдвое
   против Flask на типичном CRUD.
2. **Скорость работы.** ASGI + `async def`: сервер не простаивает, пока
   обработчик ждёт сеть или базу.
3. **Документация из воздуха.** `/docs` со Swagger UI и `/redoc` появляются
   сами, без единой строки от нас.
4. **Типы, которые работают.** Аннотации в Python обычно просто украшение —
   их никто не проверяет. Здесь они впервые что-то делают.

Чего в FastAPI **нет** (и это нормально): своей ORM, своих миграций, своей
админки, шаблонов «из коробки» как главного сценария. Это фреймворк для API,
а не для сайтов со страницами. Django даёт всё сразу, FastAPI — только слой
API, остальное подбираешь сам (SQLAlchemy, Alembic и т. д.).

---

## 2. Установка и первый запуск

```bash
pip install fastapi "uvicorn[standard]"
```

`uvicorn` — сервер. Сам FastAPI, как и Flask, запросы из сети не принимает:
он только приложение, а слушает порт сервер.

**Файл `практика/app_hello.py`:**

```python
from fastapi import FastAPI

app = FastAPI(title="Перший FastAPI", version="1.0.0")


@app.get("/")
def index() -> dict[str, str]:
    """Повертає словник — FastAPI сам перетворює його на JSON."""
    return {"message": "Привіт, FastAPI!"}


@app.get("/books/{book_id}")
def get_book(book_id: int) -> dict[str, int | str]:
    return {"id": book_id, "title": f"Книга №{book_id}"}
```

Запуск:

```bash
uvicorn app_hello:app --reload
```

Разбор команды: `app_hello` — имя **модуля** (файл без `.py`), `app` — имя
**переменной** в нём, `--reload` — перезапуск при изменении файла (аналог
`debug=True` во Flask, и точно так же **только для разработки**).

Что проверили на живом сервере:

```text
GET /             -> 200 {"message": "Привіт, FastAPI!"}
GET /books/5      -> 200 {"id": 5, "title": "Книга №5"}
GET /books/abc    -> 422
GET /docs         -> 200   (Swagger UI)
GET /redoc        -> 200   (ReDoc)
GET /openapi.json -> 200   (схема API в JSON)
```

Обрати внимание: **словарь возвращается как JSON сам**. Во Flask нужен был
`jsonify`, здесь — нет.

**Важно.** Если порт занят — `[Errno 13] error while attempting to bind on
address ('127.0.0.1', 8000)`. Лечится `--port 8001` или остановкой старого
процесса. У нас на 8077 как раз висел чужой сервис — сервер молча не
поднялся, а запросы уходили в чужое приложение.

---

## 3. WSGI против ASGI

На уроке 6 разбирали WSGI: сервер вызывает приложение как обычную функцию
`app(environ, start_response)`. Функция **синхронная** — пока она не вернула
результат, поток занят.

ASGI — тот же договор, но асинхронный:

```python
async def app(scope, receive, send):
    ...
```

- `scope` — словарь с данными о соединении (аналог `environ`);
- `receive` — корутина «дай следующее событие от клиента»;
- `send` — корутина «отправь событие клиенту».

Три следствия:

1. Обработчик может **приостановиться** на `await` и отдать поток другому
   запросу.
2. ASGI умеет то, чего WSGI не умеет в принципе: WebSocket, Server-Sent
   Events, долгоживущие соединения.
3. Серверы разные: WSGI — gunicorn, uWSGI, `flask run`; ASGI — uvicorn,
   hypercorn, daphne.

| | WSGI (Flask) | ASGI (FastAPI) |
|---|---|---|
| Вызов | обычная функция | корутина |
| Один запрос занимает | поток целиком | поток только на время работы CPU |
| WebSocket | нет | есть |
| Сервер | gunicorn, uWSGI | uvicorn, hypercorn |

**Почему так.** WSGI придуман в 2003 году, когда веб был «запрос — страница —
конец». Долгие соединения и тысячи ожидающих клиентов в эту модель не
укладываются: каждый ждущий клиент держит поток, а потоки дорогие. ASGI
переносит ожидание в цикл событий, где ждущих может быть десятки тысяч.

---

## 4. Аннотация типа как контракт

Главный приём фреймворка. FastAPI смотрит на **сигнатуру** функции и решает,
откуда взять каждый аргумент:

| Где объявлено | Откуда берётся |
|---|---|
| имя совпадает с частью пути `{...}` | из пути |
| простой тип (`int`, `str`, `bool`), не в пути | из строки запроса |
| модель Pydantic | из тела запроса |
| `Form(...)`, `File(...)` | из формы |
| `Header(...)`, `Cookie(...)` | из заголовков и cookie |
| `Depends(...)` | из другой функции |

**Файл `практика/app_params.py`** — по одному примеру на каждый случай:

```python
@app.get("/books/{book_id}")
def get_book(book_id: int) -> dict[str, int | str]:
    """book_id узятий зі шляху: рядок з URL стає int або летить 422."""
    return {"id": book_id, "type": type(book_id).__name__}


@app.get("/search")
def search(
    q: Annotated[str | None, Query(min_length=2, max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, object]:
    return {"q": q, "limit": limit, "offset": offset}
```

`Annotated[тип, Query(...)]` — современная запись: сначала тип, потом
уточнения. `ge` — «больше или равно», `le` — «меньше или равно», `gt`/`lt` —
строго. Это те же ограничения, что мы во Flask писали цепочкой `if`.

Что показала проверка (`test_client_demo.py`):

```text
GET /books/7                200  {"id":7,"type":"int"}
GET /books/abc              422  тип int_parsing, loc ["path","book_id"]
GET /search?q=ше&limit=5    200  {"q":"ше","limit":5,"offset":0}
GET /search?limit=999       422  "Input should be less than or equal to 50"
GET /genre/comedy           422  "Input should be 'poetry', 'prose' or 'drama'"
GET /tags?tag=xix&tag=ukr   200  {"tags":["xix","ukr"]}
GET /flag?only_free=yes     200  {"only_free":true}
```

Три вещи, которые стоит заметить:

- `type(book_id).__name__` вернул `int` — значит преобразование настоящее, а
  не «строка, похожая на число»;
- `Enum` в аннотации сам стал списком допустимых значений;
- `only_free=yes` превратилось в `True` — FastAPI понимает `true/false`,
  `1/0`, `yes/no`, `on/off`.

**Почему так.** Аннотации типов существуют в Python с версии 3.5, но
интерпретатор их игнорирует. FastAPI читает их через `typing.get_type_hints`
и `inspect.signature` — то есть использует то, что раньше было просто
комментарием для человека. Отсюда ощущение «я ничего не писал, а оно
работает».

---

## 5. Pydantic: схема вместо цепочки `if`

Данные посложнее одного числа описываются моделью — классом, унаследованным
от `BaseModel`.

**Файл `практика/app_pydantic.py`:**

```python
class Author(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    country: str = "Україна"


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0, description="Ціна у гривнях")
    author: Author
    tags: list[str] = []

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Назва не може складатись із пробілів")
        return cleaned
```

Что здесь есть, кроме типов:

- **вложенность** — `author: Author`, то есть внутри JSON ожидается объект;
- **значения по умолчанию** — поле необязательное;
- **`Field(...)`** — ограничения и описание для документации;
- **свой валидатор** — `@field_validator`, когда правило не выражается
  ограничением.

Полезные методы модели:

| Метод | Что делает |
|---|---|
| `model_dump()` | модель → словарь |
| `model_dump_json()` | модель → строка JSON |
| `model_validate(data)` | словарь → модель с проверкой |
| `model_copy(update={...})` | копия с изменёнными полями |
| `model_dump(exclude_unset=True)` | только реально переданные поля |

Последний — важный. Он отличает «поле прислали со значением `null`» от «поле
вообще не присылали». Именно на нём держится `PATCH`.

**Почему так.** Во Flask валидация — это код, который надо написать,
поддерживать и продублировать в документации. В Pydantic валидация — это
**описание данных**. Одно описание работает сразу в трёх местах: проверка,
преобразование типов и схема OpenAPI. Плюс v2 написан на Rust, поэтому
проверка не становится узким местом.

---

## 6. Ошибка 422 — как она выглядит и почему не 400

Когда данные не проходят проверку, обработчик **не вызывается вообще**.
Клиент получает 422 и подробный разбор:

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["body", "year"],
      "msg": "Input should be greater than or equal to 1450",
      "input": 999,
      "ctx": {"ge": 1450}
    }
  ]
}
```

- `type` — машинное имя правила;
- `loc` — где именно: `["body", "year"]`, `["query", "limit"]`,
  `["path", "book_id"]`;
- `msg` — человеческое объяснение;
- `input` — что прислали.

Ошибок в списке может быть несколько сразу — клиент видит все проблемы за
один раз, а не по одной за запрос.

**Почему 422, а не 400.** 400 Bad Request — «запрос вообще сломан»: битый
JSON, обрезанные заголовки. 422 Unprocessable Content — «запрос понят
синтаксически, но данные не годятся по смыслу». FastAPI держит это различие,
Flask обычно сваливает всё в 400.

Формат можно переопределить своим обработчиком (`практика/app_errors.py`):

```python
@app.exception_handler(RequestValidationError)
async def validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    problems = [
        {"field": ".".join(str(p) for p in error["loc"][1:]), "msg": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=jsonable_encoder({"error": "validation_failed", "problems": problems}),
    )
```

Проверка показала:

```text
POST /orders {"title":"","quantity":0}
422  {"error":"validation_failed","problems":[
       {"field":"title","msg":"String should have at least 1 character"},
       {"field":"quantity","msg":"Input should be greater than or equal to 1"}]}
```

**Важно.** В свежих версиях Starlette константа переименована:
`HTTP_422_UNPROCESSABLE_ENTITY` объявлена устаревшей, правильно —
`HTTP_422_UNPROCESSABLE_CONTENT`. Старое имя пока работает, но предупреждает.

---

## 7. `response_model` — что уходит клиенту

Аннотация возвращаемого значения (или параметр `response_model`) — это
фильтр на выходе. Пример из `app_pydantic.py`:

```python
class UserIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    email: EmailStr


@app.post("/users", response_model=UserOut)
def create_user(user: UserIn) -> UserIn:
    return user          # возвращаем с паролем...
```

…а клиент получает только `email`. Пароль физически не попадает в ответ,
даже если мы забыли его убрать. Это не косметика, а защита от утечки:
типичная авария — вернуть объект из базы целиком вместе с хэшем пароля и
внутренними полями.

Отсюда правило: **на вход и на выход — разные модели**. `BookIn` (что
принимаем), `Book`/`BookOut` (что отдаём), `BookPatch` (частичное
изменение). Наследование помогает не дублировать поля:

```python
class Book(BookIn):
    id: int
```

Полезные параметры декоратора маршрута:

| Параметр | Зачем |
|---|---|
| `response_model` | схема ответа и фильтр полей |
| `status_code` | код по умолчанию (`201` для создания, `204` для удаления) |
| `tags` | группировка в `/docs` |
| `summary`, `description` | текст в документации |
| `response_model_exclude_none=True` | не показывать пустые поля |

---

## 8. Автодокументация: `/docs`, `/redoc`, OpenAPI

FastAPI строит из наших аннотаций **схему OpenAPI** — стандартное описание
API в JSON. Она отдаётся по `/openapi.json`, а две страницы её рисуют:

- `/docs` — Swagger UI, где каждый маршрут можно вызвать прямо из браузера
  кнопкой «Try it out»;
- `/redoc` — ReDoc, вид «документация для чтения».

Файл `практика/openapi_demo.py` печатает схему без запуска сервера:

```python
schema = app.openapi()
print(schema["openapi"])            # 3.1.0
for path, methods in schema["paths"].items():
    print(path, ", ".join(m.upper() for m in methods))
```

Вывод:

```text
Версія OpenAPI: 3.1.0
Назва сервісу: Бібліотека

Маршрути:
  /api/books               GET, POST
  /api/books/{book_id}     GET, PUT, PATCH, DELETE

Схеми, зібрані з моделей Pydantic:
  Book
  BookIn
  BookPatch
  HTTPValidationError
  ValidationError
```

А вот во что превратилась модель `BookIn`:

```json
{
  "properties": {
    "title": {"type": "string", "maxLength": 200, "minLength": 1},
    "author": {"type": "string", "maxLength": 120, "minLength": 1},
    "year": {"type": "integer", "maximum": 2100, "minimum": 1450}
  },
  "required": ["title", "author", "year"],
  "description": "Дані, які надсилає клієнт при створенні або заміні."
}
```

Обрати внимание: **docstring функции и модели попал в документацию**. То
есть комментарии для себя одновременно стали описанием API.

Зачем это на практике: по `openapi.json` генерируются клиенты (TypeScript,
Python, Java), пишутся автотесты контракта, настраиваются шлюзы. Написали
API — бесплатно получили машиночитаемый договор.

---

## 9. CRUD целиком: то же самое, что на уроке 6

`практика/app_books.py` — тот же API книг, что был на Flask.

```python
@app.post(
    "/api/books",
    response_model=Book,
    status_code=status.HTTP_201_CREATED,
    tags=["books"],
)
def create_book(payload: BookIn, response: Response) -> Book:
    global next_id

    book = Book(id=next_id, **payload.model_dump())
    books[book.id] = book
    next_id += 1

    response.headers["Location"] = f"/api/books/{book.id}"
    return book


@app.patch("/api/books/{book_id}", response_model=Book, tags=["books"])
def update_book(book_id: int, payload: BookPatch) -> Book:
    """Змінює лише передані поля."""
    book = get_or_404(book_id)
    updated = book.model_copy(update=payload.model_dump(exclude_unset=True))
    books[book_id] = updated
    return updated
```

Что показала проверка:

```text
GET    /api/books/99                 404  {"detail":"Книгу не знайдено"}
POST   /api/books (валидные данные)  201  {...,"id":3}
       Location                           /api/books/3
PATCH  /api/books/3 {"year": 1929}   200  остальные поля не тронуты
PUT    /api/books/3 {"title":"..."}  422  Field required: author, year
POST   /api/books {"year": 999}      422  ge=1450
DELETE /api/books/3                  204  пустое тело
GET    /api/books/3                  404
```

Разница с Flask по строчкам: пропали `jsonify`, `request.get_json`, ручные
проверки, `abort(400, ...)` и ручные словари ошибок. Осталась только логика.

**Про `PUT` и `PATCH`.** `PUT` требует все поля (`BookIn`) — это замена
целиком. `PATCH` берёт `BookPatch`, где все поля `None` по умолчанию, и
применяет только реально присланные благодаря `exclude_unset=True`.

**Про `Response` в аргументах.** Чтобы добавить заголовок, объявляем
параметр `response: Response` — FastAPI подставит объект ответа. Тот же
приём для cookie: `response.set_cookie(...)`.

---

## 10. Асинхронность: `def` против `async def`

Самая обсуждаемая часть FastAPI и главный источник путаницы.

### Правило маршрута

- **`async def`** — обработчик выполняется в цикле событий. Внутри можно
  `await`. Блокирующих вызовов внутри быть **не должно**.
- **`def`** — FastAPI сам уносит функцию в пул потоков (через `anyio`), и
  цикл событий не блокируется.

То есть неправильно не «использовать `def`», а «положить блокирующий вызов
внутрь `async def`».

### Измерено на нашем коде

`практика/app_async.py` — три маршрута, каждый ждёт одну секунду.
`практика/bench_async.py` шлёт по три одновременных запроса (httpx ходит в
приложение напрямую, сервер поднимать не нужно):

```text
/async-sleep     3 запити за 1.00 с, потоків: 1
/sync-sleep      3 запити за 1.01 с, потоків: 3
/async-blocking  3 запити за 3.00 с, потоків: 1
```

Читается так:

1. `async def` + `await asyncio.sleep(1)` — один поток обслужил три запроса
   за секунду. Пока один ждёт, работают другие.
2. Обычный `def` + `time.sleep(1)` — тоже секунда, но ценой **трёх потоков**:
   FastAPI раскидал вызовы по пулу. Работает, но потоки конечны (по
   умолчанию 40).
3. `async def` + `time.sleep(1)` — **три секунды**. Блокирующий вызов
   остановил цикл событий целиком: остальные запросы просто стояли в
   очереди. Это и есть главная ловушка FastAPI.

### Что делать с блокирующим кодом

```python
from anyio import to_thread

@app.get("/report")
async def report() -> dict[str, str]:
    data = await to_thread.run_sync(heavy_blocking_call)
    return {"data": data}
```

Либо просто объявить обработчик как обычный `def` — FastAPI сделает то же
самое сам.

**Когда `async def` даёт выигрыш:** ждём сеть, базу, файл, чужой API — то
есть **ввод-вывод**. Когда не даёт: считаем числа, жмём картинки — тут
процессор занят, и ждать нечему; нужны процессы, а не корутины.

**Почему так.** Один поток Python выполняет один байт-код за раз (GIL).
Асинхронность не добавляет ядер — она убирает **простой**. Три официанта,
которые стоят у столика и ждут, пока гость решит, — это `def` с потоками.
Один официант, который отходит к другому столику, пока первый думает, — это
`async def`.

---

## 11. Функция `sleep`: две разные и почему это важно

Отдельно, потому что на ней ломаются все.

| | `time.sleep(1)` | `asyncio.sleep(1)` |
|---|---|---|
| Что делает | усыпляет **поток** | усыпляет **корутину** |
| Кто продолжает работать | никто в этом потоке | все другие корутины |
| Где писать | в `def` | в `async def`, только с `await` |
| Без `await` | — | ничего не произойдёт |

`практика/async_basics.py` показывает это без веба вообще:

```python
async def async_wait(name: str, seconds: float) -> str:
    """Корутина: asyncio.sleep віддає керування циклу подій."""
    await asyncio.sleep(seconds)
    return f"{name} готово за {seconds} с"


async def run_async_parallel() -> float:
    """gather запускає всі три одразу: час дорівнює найдовшому."""
    started = time.perf_counter()
    await asyncio.gather(
        async_wait("кава", 1),
        async_wait("чай", 1),
        async_wait("какао", 1),
    )
    return time.perf_counter() - started
```

Запуск `python async_basics.py`:

```text
1. sync по черзі:            3.00 с
2. async по черзі:           3.00 с
3. async через gather:       1.00 с
4. time.sleep у корутині:    3.00 с

async_wait(...) повертає coroutine, а не рядок
після await:             тест готово за 0 с
```

Четыре вывода из четырёх строк:

1. Обычный код ждёт по очереди — секунды складываются.
2. **`async` сам по себе ничего не ускоряет.** Если делать `await` по
   очереди — те же три секунды. Ускоряет не `async`, а `gather`.
3. `gather` запускает три ожидания одновременно — общее время равно самому
   долгому.
4. `time.sleep` внутри корутины убивает всю затею.

И отдельная строка про то, что вызов корутины **не выполняет** её: он
возвращает объект `coroutine`. Работа начинается на `await` (или внутри
`asyncio.run` / `gather`). Забытый `await` — самая частая ошибка: код молча
ничего не делает, а в консоли появляется `RuntimeWarning: coroutine was
never awaited`.

**Ключевые слова, которые надо знать:**

- `async def` — объявление корутины;
- `await` — «подожди здесь, отдай управление другим»;
- `asyncio.run(main())` — запустить цикл событий (одна точка входа на
  программу);
- `asyncio.gather(...)` — запустить несколько корутин вместе;
- `asyncio.create_task(...)` — отправить корутину работать в фоне;
- `asyncio.TaskGroup` — современная замена `gather` с нормальной обработкой
  ошибок (Python 3.11+).

---

## 12. `Depends` — внедрение зависимостей

Второй фирменный приём FastAPI. Идея: обработчику нужны не только данные
запроса, но и «обвязка» — сессия базы, проверка прав, параметры пагинации.
Вместо того чтобы вызывать это внутри, мы **объявляем** это в сигнатуре.

`практика/app_depends.py`:

```python
def get_session() -> Iterator[FakeSession]:
    """Залежність із прибиранням: усе після yield виконається після відповіді."""
    session = FakeSession()
    try:
        yield session
    finally:
        session.close()


def require_token(x_token: Annotated[str | None, Header()] = None) -> str:
    if x_token != "secret-123":
        raise HTTPException(status_code=401, detail="Потрібен заголовок x-token")
    return x_token


SessionDep = Annotated[FakeSession, Depends(get_session)]
TokenDep = Annotated[str, Depends(require_token)]


@app.get("/private")
def private(token: TokenDep, session: SessionDep) -> dict[str, Any]:
    """Без правильного заголовка тіло функції навіть не почнеться."""
    return {"items": session.all_books(), "token": token}
```

Три формы зависимости:

1. **Функция** — самая частая.
2. **Функция с `yield`** — ресурс с закрытием: код после `yield` выполняется
   уже после отправки ответа. Так открывают и закрывают соединение с базой.
3. **Класс** — `Annotated[Pagination, Depends()]`: FastAPI разберёт
   `__init__` как обычную сигнатуру и соберёт объект из параметров запроса.

Ещё две мелочи:

- зависимости **вложенные**: одна может зависеть от другой, FastAPI построит
  цепочку сам;
- если результат не нужен, а проверка нужна — пишем в декоратор:
  `@app.get("/admin", dependencies=[Depends(require_token)])`;
- результат одной зависимости в пределах одного запроса **кэшируется**:
  объявили её пять раз — вызовется один.

**Почему так.** Это тот же принцип инверсии управления, что и с маршрутами
(урок 6: «фреймворк зовёт нас»). Функция не идёт за сессией сама — сессию ей
приносят. Плюс: в тестах зависимость подменяется одной строкой
(`app.dependency_overrides[get_session] = fake_session`), и настоящая база не
нужна.

---

## 13. Ошибки: `HTTPException` и свои обработчики

```python
raise HTTPException(
    status_code=404,
    detail="Книгу не знайдено",
    headers={"X-Error": "book-missing"},
)
```

`HTTPException` — это `raise`, а не `return`. Он прерывает выполнение из
любой глубины вложенности, поэтому общую проверку удобно выносить в функцию:

```python
def get_or_404(book_id: int) -> Book:
    book = books.get(book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return book
```

Свои исключения предметной области отделяют логику от HTTP:

```python
class OutOfStock(Exception):
    def __init__(self, title: str) -> None:
        self.title = title


@app.exception_handler(OutOfStock)
async def out_of_stock_handler(request: Request, exc: OutOfStock) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"error": "out_of_stock", "title": exc.title},
    )
```

Логика кидает `OutOfStock` и ничего не знает про коды статусов; про них знает
один обработчик. Проверено:

```text
POST /orders {"title":"Кобзар","quantity":5}  409  {"error":"out_of_stock",...}
GET  /boom                                    500  Internal Server Error
```

Последняя строка важна: незловленное исключение наружу отдаёт только
`500 Internal Server Error` без подробностей. Подробности идут в лог сервера
— клиенту внутренности не показывают. Это правильное поведение, в отличие от
Flask с `debug=True`.

---

## 14. Формы, файлы, заголовки, cookie

Не всё приходит в JSON. `практика/app_forms_files.py`:

```python
@app.post("/login")
def login(
    username: Annotated[str, Form(min_length=2)],
    password: Annotated[str, Form(min_length=4)],
) -> dict[str, str]:
    """Дані форми — це не JSON: для них окремий тип Form."""
    return {"user": username, "password_length": str(len(password))}


@app.post("/upload")
async def upload(file: Annotated[UploadFile, File()]) -> dict[str, str | int]:
    content = await file.read()
    return {"filename": file.filename or "", "size": len(content)}


@app.get("/whoami")
def whoami(
    user_agent: Annotated[str | None, Header()] = None,
    session: Annotated[str | None, Cookie()] = None,
) -> dict[str, str | None]:
    return {"user_agent": user_agent, "session": session}
```

Что помнить:

- для форм и файлов нужен пакет **`python-multipart`**, иначе FastAPI при
  старте скажет об этом прямо;
- `UploadFile` читается через `await` и не держит весь файл в памяти —
  большие файлы уходят на диск;
- имя параметра `user_agent` автоматически превращается в заголовок
  `User-Agent`: подчёркивания становятся дефисами;
- JSON и `Form` в одном обработчике **несовместимы** — тело одно, формат
  один.

Отдавать можно не только JSON: `response_class=HTMLResponse` вернёт страницу,
есть также `PlainTextResponse`, `RedirectResponse`, `FileResponse`,
`StreamingResponse`. Шаблоны Jinja2 из урока 6 тоже работают — через
`fastapi.templating.Jinja2Templates`.

---

## 15. Большой проект: `APIRouter`, middleware, `lifespan`

Пакет `практика/shop_api/` — как выглядит проект, когда он перерос один файл:

```text
shop_api/
├── __init__.py
├── main.py          ← сборка приложения
├── schemas.py       ← модели Pydantic
├── storage.py       ← данные (на уроке 8 здесь будет база)
└── routers/
    ├── __init__.py
    ├── products.py
    └── orders.py
```

`APIRouter` — прямой аналог `Blueprint` из урока 6:

```python
router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[Product])
def list_products(in_stock: bool = False) -> list[Product]:
    ...
```

а в `main.py` они подключаются:

```python
app.include_router(products.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
```

Итоговый адрес складывается из трёх частей: `/api` + `/products` + `""`.

**`lifespan`** — код на старте и на остановке приложения:

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    print("[lifespan] застосунок стартує: тут відкривають з'єднання з базою")
    yield
    print("[lifespan] застосунок зупиняється: тут їх закривають")


app = FastAPI(lifespan=lifespan)
```

До `yield` — открыть пул соединений, прогреть кэш, загрузить модель. После —
закрыть. Старые `@app.on_event("startup")` объявлены устаревшими.

**Middleware** — обёртка вокруг каждого запроса (то же, что декоратор, но
для всего приложения):

```python
@app.middleware("http")
async def add_timing(request: Request, call_next) -> Response:
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = f"{time.perf_counter() - started:.4f}"
    return response
```

В ответе появился заголовок `X-Process-Time: 0.0006`.

**CORS** — если фронтенд живёт на другом адресе (например, React на
`localhost:3000`), браузер заблокирует запросы, пока сервер не разрешит:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**`BackgroundTasks`** — работа после ответа:

```python
@app.get("/")
def index(background: BackgroundTasks) -> dict[str, str]:
    background.add_task(write_log, "хтось зайшов на головну")
    return {"service": "shop", "docs": "/docs"}
```

Клиент получает ответ сразу, запись в файл происходит после. Для тяжёлого и
важного этого мало — там нужна очередь (Celery, RQ, ARQ), потому что
фоновая задача умрёт вместе с процессом.

Проверка всего пакета:

```text
[lifespan] застосунок стартує
GET  /                          200  {"service":"shop","docs":"/docs"}
     X-Process-Time                  0.0006
GET  /api/products?in_stock=true 200  два товара из трёх
POST /api/orders {"product_id":1,"quantity":2}  201  {"total":500.0}
POST /api/orders {"product_id":3,"quantity":1}  409  "На складі лише 0 шт."
[lifespan] застосунок зупиняється
```

---

## 16. Тесты без сервера: `TestClient`

```python
from fastapi.testclient import TestClient

client = TestClient(app_books.app)
response = client.get("/api/books/99")
assert response.status_code == 404
```

`TestClient` не открывает порт и не ходит по сети — он вызывает приложение
напрямую. Поэтому тесты быстрые и не зависят от занятых портов.

Две тонкости, на которые наткнулись:

- `raise_server_exceptions=False` — иначе ошибка 500 не вернётся ответом, а
  вылетит исключением в тест;
- `with TestClient(app) as client:` — контекстный менеджер нужен, чтобы
  отработал `lifespan`. Без `with` старт и остановка приложения не
  выполняются.

Файл `практика/test_client_demo.py` прогоняет все примеры урока разом:
`python test_client_demo.py`. Это не настоящие тесты (нет `assert`), а
демонстрация — но пишутся настоящие точно так же, только через `pytest`.

---

## 17. Запуск по-настоящему

```bash
# разработка
uvicorn app_books:app --reload

# бой
uvicorn shop_api.main:app --host 0.0.0.0 --port 8000 --workers 4

# бой через gunicorn (менеджер процессов) + uvicorn (воркеры)
gunicorn shop_api.main:app -k uvicorn.workers.UvicornWorker -w 4
```

- `--reload` и `--workers` вместе не работают — это разные режимы;
- `--workers` = отдельные **процессы**, обходят GIL; типичный старт —
  по числу ядер;
- за uvicorn обычно ставят nginx: TLS, статика, ограничение скорости;
- `--host 0.0.0.0` открывает сервис наружу — на публичной машине только
  осознанно.

Чек-лист перед выкладыванием (продолжение списка из урока 6):

1. `--reload` выключен;
2. секреты в переменных окружения, а не в коде;
3. CORS перечисляет конкретные адреса, а не `["*"]`;
4. `/docs` закрыт или спрятан, если API внутренний (`docs_url=None`);
5. настроено логирование итехнический маршрут `/health`.

---

## 18. Когда FastAPI, когда Flask, когда Django

| Задача | Чем брать |
|---|---|
| REST API для мобилки или фронтенда | **FastAPI** |
| Микросервис, который ждёт другие сервисы | **FastAPI** (async) |
| WebSocket, стриминг, чат | **FastAPI** |
| Маленький сайт со страницами, пара форм | **Flask** |
| Быстро вставить веб-морду в готовый скрипт | **Flask** |
| Большой сайт: админка, пользователи, ORM, миграции | **Django** |
| Тяжёлые вычисления, ML-инференс | FastAPI + отдельные воркеры |

Честно про «FastAPI быстрее»: быстрее он на задачах с ожиданием ввода-вывода.
На чистом счёте разница между фреймворками ничтожна — там всё решает Python
и алгоритм. Цифра из бенчмарков «в 3 раза быстрее Flask» получена на
маршрутах, которые почти ничего не делают.

---

## 19. Частые ошибки новичка

1. **Блокирующий вызов в `async def`** — `time.sleep`, `requests.get`,
   обычный драйвер базы. Сервер встаёт колом (наши 3.00 с против 1.00 с).
2. **Забытый `await`** — функция «не работает», в логе
   `coroutine was never awaited`.
3. **Порядок маршрутов.** `/books/{book_id}` объявлен раньше `/books/new` —
   и `new` уйдёт в `book_id` как строка, будет 422. Конкретные пути
   объявляй выше динамических.
4. **Одна модель на вход и выход** — рано или поздно наружу уедет пароль
   или внутреннее поле.
5. **`response_model` забыт** — ответ не фильтруется и не попадает в
   документацию.
6. **Изменяемое значение по умолчанию** в обычной функции (`def f(x=[])`) —
   в Pydantic-моделях это безопасно (там копия на каждый объект), но в
   собственных функциях остаётся классической ловушкой из урока 3.
7. **`uvicorn file.py`** вместо `uvicorn file:app` — uvicorn ждёт
   `модуль:переменная`.
8. **Занятый порт** — сервер не поднялся, а запросы уходят в чужое
   приложение (наш случай с 8077).

---

## 20. Шпаргалка

```python
from fastapi import (
    FastAPI, APIRouter, Depends, HTTPException, status,
    Query, Path, Body, Form, File, UploadFile, Header, Cookie,
    Request, Response, BackgroundTasks,
)
from pydantic import BaseModel, Field, field_validator
```

| Нужно | Как |
|---|---|
| маршрут | `@app.get("/path")`, `.post`, `.put`, `.patch`, `.delete` |
| параметр из пути | `def f(item_id: int)` при `/items/{item_id}` |
| параметр из запроса | `def f(limit: int = 10)` |
| тело запроса | `def f(payload: BookIn)` |
| ограничения | `Field(ge=1, le=100, min_length=1)` |
| код ответа | `status_code=status.HTTP_201_CREATED` |
| ошибка | `raise HTTPException(404, "Не знайдено")` |
| схема ответа | `response_model=Book` |
| зависимость | `Annotated[Session, Depends(get_session)]` |
| запуск | `uvicorn модуль:app --reload` |
| документация | `/docs`, `/redoc`, `/openapi.json` |
| тест | `TestClient(app).get("/path")` |

**Три главные мысли урока:**

1. Аннотация типа перестаёт быть комментарием и начинает работать: разбор,
   проверка, документация.
2. `async` не ускоряет вычисления — он убирает простой на ожидании. И ломается
   от одного блокирующего вызова.
3. Разные модели на вход и выход — не педантизм, а защита от утечки данных.

---

## 21. Преимущества и недостатки

### Преимущества

**1. Валидация из типов.** Одна аннотация вместо четырёх ручных действий:
разбор, преобразование, проверка, сообщение об ошибке. На нашем CRUD книг
это примерно вдвое меньше кода, чем во Flask, — и убраны именно те строки,
где чаще всего ошибаются.

**2. Документация сама.** `/docs`, `/redoc` и `openapi.json` появляются без
единой строки от нас, причём из docstring'ов, которые мы и так пишем. Фронтенд
получает не «спроси у Игоря», а машиночитаемый контракт, по которому можно
сгенерировать клиента.

**3. Асинхронность как штатный режим.** ASGI + `async def`: сервис, который
ходит в другие сервисы и базу, обслуживает те же запросы меньшим числом
потоков (наши 1.00 с против 3.00 с при трёх одновременных запросах).
WebSocket и стриминг доступны, а не «через костыль».

**4. Скорость.** На задачах с ожиданием — один из самых быстрых Python-
фреймворков. Pydantic v2 написан на Rust, поэтому проверка данных не съедает
выигрыш.

**5. Внедрение зависимостей.** `Depends` даёт настоящую развязку: сессия базы,
авторизация, пагинация объявляются, а не создаются внутри. В тестах любая
зависимость подменяется одной строкой — не нужны ни база, ни моки-костыли.

**6. Современный Python.** Аннотации, `Annotated`, дженерики, `async` —
фреймворк подталкивает писать так, как в 2026 году и пишут. Хорошие типы
означают, что IDE и mypy реально помогают, а не молчат.

**7. Ошибки — вменяемые.** 422 со списком проблем, полем и присланным
значением. Клиент за один запрос узнаёт всё, что не так.

**8. Тестируемость.** `TestClient` работает без сервера и без сети.

### Недостатки

**1. Только API.** Нет ORM, миграций, админки, аутентификации из коробки,
формы и шаблоны — на правах гостя. Всё это подбирается и склеивается руками:
SQLAlchemy, Alembic, `fastapi-users` и так далее. Django даёт это сразу.

**2. Нужно понимать асинхронность.** Один `time.sleep` или обычный
`requests.get` внутри `async def` — и производительность падает втрое (мы это
измерили). Причём ошибка тихая: код работает, просто медленно. Для новичка это
главный риск.

**3. Асинхронность требует асинхронной экосистемы.** Хочешь выигрыш — нужен
асинхронный драйвер базы (`asyncpg`, `aiomysql`), `httpx` вместо `requests`,
async-совместимая ORM. Половина примеров из интернета — синхронная.

**4. Молодость.** 2018 год против 2010 (Flask) и 2005 (Django). Меньше
готовых рецептов, меньше книг, меньше вопросов на Stack Overflow ровно про
твой случай. Плагинов на порядок меньше, чем у Flask.

**5. Магия аннотаций.** Пока всё работает — прекрасно; когда сломалось —
приходится разбираться, как FastAPI разобрал сигнатуру, откуда он решил взять
параметр и почему подставил не то. Стек ошибок Pydantic бывает нечитаемым.

**6. Ломающие изменения.** Переход Pydantic v1 → v2 переписал половину API
моделей (`.dict()` → `.model_dump()`, `@validator` → `@field_validator`).
Половина туториалов в сети — на v1. Внутри Starlette тоже идут переименования
(`HTTP_422_UNPROCESSABLE_ENTITY` уже устарела).

**7. Автор и «bus factor».** Фреймворк долгое время держался на одном
человеке. Сейчас есть компания и команда, но зависимость от ключевых людей
выше, чем у Django с его фондом.

**8. Не для страниц.** Если задача — сайт с формами и HTML, FastAPI будет
работать против тебя: придётся вручную приделывать то, что во Flask и Django
уже есть.

### Итог одной строкой

FastAPI — лучший выбор, когда пишешь **API** и понимаешь `async`. Плохой
выбор, когда нужен **сайт целиком** и хочется, чтобы ORM, админка и
пользователи уже были в коробке.

---

## 22. Что сломалось на практике и почему

Разбор реальных ошибок этого занятия — они типовые, повторятся ещё не раз.

### `{"detail": "Not Found"}` в браузере

Это **не сбой**, а честный ответ FastAPI: «такого маршрута у меня нет».
Причины по частоте:

1. **У приложения нет корня.** В `app_books.py` объявлены только
   `/api/books` и `/api/books/{book_id}`. Заход на `/` даёт 404 — так и
   задумано.
2. **На порту сидит чужое приложение.** У нас на 8000 работал посторонний
   сервис. Проверяется так:

   ```bash
   curl http://127.0.0.1:8000/openapi.json
   ```

   Пришло `title: Unified Server` вместо нашего `Перший FastAPI` — значит
   отвечает не наш сервер.
3. **Опечатка в адресе.** `/api/book` вместо `/api/books`.

Универсальный ответ на «какие тут вообще адреса» — **`/docs`**. Там список
всех маршрутов этого приложения, и каждый вызывается кнопкой.

### `Could not import module "app_pydantic"`

```text
uvicorn app_pydantic:app --reload
ERROR: Error loading ASGI app. Could not import module "app_pydantic".
```

Uvicorn ищет модуль в **текущей папке терминала**. Команда запускалась из
`D:\PY`, а файл лежит в `D:\PY\Урок 7\практика`. Лечится переходом в папку:

```bash
cd "d:\PY\Урок 7\практика"
uvicorn app_pydantic:app --reload
```

Формат аргумента — `модуль:переменная`: до двоеточия имя файла без `.py`,
после — имя переменной с приложением.

### `python app_hello.py` ничего не запускает

И не должен. Flask умеет `app.run()` внутри файла, FastAPI — **нет**:
приложение отдельно, сервер отдельно. Python выполнит файл, создаст объект
`app` и выйдет.

Запускать нужно через uvicorn. Если очень хочется кнопкой Run в IDE, в конец
файла добавляют блок:

```python
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, port=8019)
```

С `reload=True` так не выйдет: перезагрузчик заново импортирует модуль по
имени и снова ищет его в текущей папке. Либо `os.chdir` на папку файла, либо
без `reload`. В итоге мы этот блок из примеров **убрали** — в боевых
проектах запуск живёт снаружи (uvicorn, gunicorn, Docker), а не в модуле.

### `ModuleNotFoundError: No module named 'fastapi'`

Пакеты стояли в `.venv`, а запуск шёл из `.venv-1` — в проекте оказалось два
окружения с одинаковым Python 3.12.9. Проверка, где что:

```bash
python -c "import sys; print(sys.executable)"
pip list
```

Вывод: следи, какое окружение активно (оно написано в скобках перед
приглашением терминала), и по возможности держи одно.

### `SyntaxError: invalid decimal literal`

```text
File "task_endpoints_async.py", line 15
    async def about() -> dict[str, 3str | int]:
                                   ^
```

В аннотацию случайно попала цифра. Важно другое: **сервер при этом не
поднялся вообще**, а браузер показал «не удалось подключиться». Причина
всегда пишется в том терминале, где запускался uvicorn, — туда и надо
смотреть первым делом.

### Как освободить порт

```powershell
# кто занял
Get-NetTCPConnection -LocalPort 8000 -State Listen |
    Select-Object OwningProcess, @{n='Имя';e={(Get-Process -Id $_.OwningProcess).ProcessName}}

# убить
Get-NetTCPConnection -LocalPort 8000 -State Listen |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

Старый способ: `netstat -ano | findstr :8000`, затем `taskkill /PID <номер> /F`.

Но правильнее не воевать за порт, а взять свободный: `--port 8010`. Мы так и
сделали — каждому примеру свой порт.

---

## 23. Задание: три эндпоинта, один пустой

Файлы: `практика/task_endpoints.py`, асинхронный вариант —
`практика/task_endpoints_async.py`, описание — `практика/README_task.md`.

```python
@app.get("/")
def index() -> dict[str, str]:
    return {"message": "Привіт, FastAPI!"}


@app.get("/about")
def about() -> dict[str, str | int]:
    return {"author": "Ігор", "lesson": 7, "topic": "FastAPI"}


@app.get("/empty", status_code=status.HTTP_204_NO_CONTENT)
def empty() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)
```

### Что значит «пустой»

Пустой ответ — это **не** пустой словарь:

| Что вернули | Что уйдёт клиенту |
|---|---|
| `return {}` | тело `{}`, статус 200, `Content-Length: 2` |
| `return None` | тело `null`, статус 200 |
| `Response(status_code=204)` | тела нет вообще, `Content-Length` отсутствует |

204 No Content означает «сделал, показывать нечего». Так отвечают после
`DELETE` (см. `app_books.py`) или после действия без результата. Правило
протокола: при 204 тела быть не должно — поэтому мало поставить
`status_code=204`, надо вернуть настоящий `Response`.

Проверка:

```text
/        200  {"message":"Привіт, FastAPI!"}   Content-Length: 36
/about   200  {"author":"Ігор","lesson":7,...} Content-Length: 50
/empty   204  <пусто>                          Content-Length: None
```

### `status.HTTP_204_NO_CONTENT` — что это

Именованная константа для числа. Внутри обычный `int`:

```python
from fastapi import status

status.HTTP_204_NO_CONTENT   # 204
status.HTTP_201_CREATED      # 201
```

`status_code=204` и `status_code=status.HTTP_204_NO_CONTENT` работают
одинаково — разница в читаемости и в том, что опечатку `240` вместо `204`
интерпретатор поймает сразу: такого имени просто нет. Живёт `status` в
Starlette, FastAPI его переэкспортирует.

### Асинхронная версия

```python
@app.get("/about")
async def about() -> dict[str, str | int]:
    await asyncio.sleep(0.5)
    return {"author": "Ігор", "lesson": 7, "topic": "FastAPI"}
```

Измерено на живом сервере: **пять** одновременных запросов к `/about`, где
каждый ждёт 0.5 с, выполнились за **0.54 с** вместо 2.5 — пока один ждёт на
`await`, сервер берёт следующий.

И сразу видно границу применимости: маршрут `/` тоже объявлен `async def`,
но внутри ждать нечего — там `async` не даёт ничего. Асинхронность окупается
только там, где есть ожидание.

---
