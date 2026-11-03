# Урок 24 — Тестування в Django: unit та integration тести

Конспект розібраного. Поповнюється по ходу заняття.

Практика: `практика/ecommerce_shop` — копія проєкту з уроку 23 (55 тестів).

---

## 0. Повторення уроку 23 — асинхронність у Django

### 0.1. Що було

```
async def / await           — корутина, цикл подій (event loop)
ASGI: Uvicorn / Daphne      — сервер для async (WSGI — лише sync)
sync_to_async / async_to_sync — мости між світами; async ORM (aget, acount…)
httpx.AsyncClient           — зовнішній API без блокування (external_api_view)
рівні ізоляції              — READ COMMITTED у PostgreSQL, select_for_update
bulk_create / bulk_update   — один запит на пачку, без save() і сигналів
TDD / DDD                   — на самостійне вивчення
Django Ninja, GraphQL       — API поверх Django
Celery + Redis              — фонові задачі, write-behind залишків
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Блокуючий код в `async def` | `time.sleep`, `requests`, звичайний ORM зупиняють **весь** цикл подій |
| ORM в async | `await Product.objects.aget(...)` або `sync_to_async(...)`; інакше `SynchronousOnlyOperation` |
| `thread_sensitive=True` | за замовчуванням: усі виклики в одному потоці (безпечно для ORM) |
| ASGI-сервер | `uvicorn ecommerce_shop.asgi:application`; `runserver` теж уміє async-в'юхи, але не для продакшну |
| Ізоляція | захист від «двох покупців на останній товар» — `atomic` + `select_for_update` (SQLite його ігнорує) |
| `bulk_create` | не викликає `save()`, сигнали `post_save`, не рахує `auto_now` по-своєму; `batch_size` для великих пачок |
| Celery | задачі — в `tasks.py` застосунку; `.delay()` кладе в чергу, воркер виконує; на Windows `--pool=solo` |
| Celery Beat | окремий процес-розклад (як регламентне завдання в 1С) |

### 0.3. Що знайшли у викладача

- задачі Celery написані у `views.py` — `autodiscover_tasks()` шукає
  `tasks.py`, воркер може сказати `Received unregistered task`;
- ключ Redis `f"product_stock: {product_id}"` — з пробілом після двокрапки;
- `flush_redis_stock_to_db` не дописана, немає `celery.py`, `CACHES`,
  `CELERY_BROKER_URL` — дописали самі (розділ 12.5 уроку 23).

### 0.4. Питання для самоперевірки

1. Чим корутина відрізняється від звичайної функції? Що станеться, якщо
   викликати `async def` без `await`?
2. Чому `time.sleep(5)` всередині async-в'юхи гальмує **всіх** відвідувачів?
3. Навіщо `sync_to_async` і що означає `thread_sensitive`?
4. Чим ASGI відрізняється від WSGI?
5. Що таке «неповторюване читання» і який рівень ізоляції від нього рятує?
6. Чого **не** робить `bulk_create` у порівнянні з `save()` у циклі?
7. Хто виконує задачу після `.delay()` — Django чи хтось інший?
8. Що таке write-behind і чим ми платимо за швидкість?

### 0.5. Місток до уроку 24 — а як довести, що це працює?

У минулому уроці Redis під час тестів **не запускали**: у
`catalog/test_tasks.py` його підмінили `unittest.mock`, і тест перевірив
лише, що наш код **правильно викликає** `set`/`hset`. А потім окремо,
вручну, запустили справжній Redis у Docker і воркер — і подивились, що
залишок дійшов до бази.

Це і є два рівні тестування, про які сьогоднішній урок:

| | Unit-тест (модульний) | Integration-тест (інтеграційний) |
|---|---|---|
| Що перевіряє | одну функцію/метод/клас **окремо** | як **кілька частин разом**: в'юха + форма + модель + база + шаблон |
| Зовнішнє (Redis, Stripe, пошта, API) | підмінене (`mock`, `locmem`, `outbox`) | справжнє або максимально близьке |
| Швидкість | мілісекунди | повільніше (база, HTTP-клієнт) |
| Коли падає | точно видно, **де** помилка | видно, **що** зламалось у сценарії |
| Приклад у нас | `test_order_item_str` — лише `__str__` | `test_checkout_snapshot_and_stock` — кошик → форма → замовлення → залишок |

Що вже вміємо (уроки 11–23): `django.test.TestCase`, `self.client`,
`reverse`, `assertContains`, `assertTemplateUsed`, `mail.outbox`,
`unittest.mock.patch`. Сьогодні — систематизувати: що тестувати unit-ом,
що integration-ом, як організувати тести (`setUpTestData`, фабрики,
фікстури), `SimpleTestCase` / `TestCase` / `TransactionTestCase` /
`LiveServerTestCase`, покриття (`coverage`), можливо `pytest-django`.

### 0.6. Як у 1С

| Django | 1С |
|---|---|
| unit-тест (`TestCase` з одним методом) | YAxUnit / xUnitFor1C — тест процедури загального модуля |
| integration-тест (`self.client.post(...)`) | Vanessa Automation — сценарій «відкрити форму, заповнити, провести» |
| тестова база, що створюється й видаляється | окрема порожня інформаційна база для тестів |
| `mock.patch` | підміна методу через розширення (`&Вместо`) на час тесту |
| відкат транзакції після кожного тесту в `TestCase` | `НачатьТранзакцию()` … `ОтменитьТранзакцию()` навколо тесту |

### 0.7. Повторення: WSGI і ASGI в Django (питання на занятті)

**Що це.** Не програми, а **домовленості (протоколи)** про те, як
веб-сервер передає запит Python-застосунку і забирає відповідь.
Django — застосунок, а сервер (gunicorn, uvicorn…) — окрема програма.
Між ними має бути спільна «мова» — це WSGI або ASGI.

```
браузер ──HTTP──► веб-сервер ──WSGI/ASGI──► Django (application) ──► в'юха
                (gunicorn / uvicorn)        ecommerce_shop/wsgi.py або asgi.py
```

**WSGI** (Web Server Gateway Interface, 2003) — **синхронний**:
`application` — звичайна функція, «запит прийшов → повернули відповідь».
Поки один запит обробляється (чекає базу, Stripe, пошту), цей
процес/потік зайнятий. Більше одночасних відвідувачів — більше
процесів/потоків.

```python
# ecommerce_shop/wsgi.py
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

**ASGI** (Asynchronous Server Gateway Interface, 2018) — **асинхронний**
наступник: `application` — `async`-функція. Поки один запит чекає
(`await httpx...`), той самий процес обслуговує інші. Ще вміє
**довгі з'єднання**: WebSocket, чат, живі сповіщення — WSGI їх не вміє
взагалі (там лише «запит → відповідь → кінець»).

```python
# ecommerce_shop/asgi.py
from django.core.asgi import get_asgi_application
application = get_asgi_application()
```

Django створює **обидва файли** в кожному проєкті (`startproject`).
Який використовується — вирішує **команда запуску сервера**:

| | WSGI | ASGI |
|---|---|---|
| Сервер | gunicorn, uWSGI, mod_wsgi (Apache) | uvicorn, daphne, hypercorn |
| Запуск | `gunicorn ecommerce_shop.wsgi:application` | `uvicorn ecommerce_shop.asgi:application` |
| `async def` в'юха | працює, але Django для кожного запиту запускає окремий цикл подій — виграшу нема | справжня асинхронність |
| Звичайна `def` в'юха | рідно | працює, Django сам обгортає в `sync_to_async` (ціна — перехід у потік) |
| WebSocket | ні | так (Django Channels) |
| У `settings.py` | `WSGI_APPLICATION = 'ecommerce_shop.wsgi.application'` — його читає `runserver` | `ASGI_APPLICATION` — потрібен лише Channels/daphne-`runserver` |
| Коли обирати | сайт без async (більшість проєктів) | async-в'юхи, зовнішні API, WebSocket |

**Ловушки:**
- `python manage.py runserver` — сервер **лише для розробки**, бере
  `WSGI_APPLICATION`; на продакшні — gunicorn/uvicorn.
- `wsgi.py` і `asgi.py` в одному проєкті — не конфлікт: це два «входи»
  в той самий Django, працює лише той, через який запустили.
- ASGI не робить код швидшим сам по собі: якщо всередині `time.sleep`
  чи звичайний `requests`, цикл подій все одно стоїть (урок 23, 1.3).

**Як у 1С:** WSGI/ASGI — як **модуль розширення веб-сервера** (`wsapch24.dll`
у `httpd.conf` Apache), що з'єднує Apache з платформою 1С. Сервер окремо,
застосунок окремо, між ними — домовленість. Різниця: у 1С такий модуль
один і синхронний, а в Python — два протоколи на вибір.

---

## 1. Unit та integration тести на нашому магазині

Практика: `ecommerce_shop/orders/test_unit.py` (10 тестів) і
`orders/test_integration.py` (4 тести, 1 з них — весь шлях покупця).
Разом з уроком 23 — **68 тестів, `OK`**.

### 1.1. Піраміда тестів

```text
          /\        E2E (браузер, Selenium/Playwright) — мало, повільні
         /  \
        /----\      integration — self.client, база, шаблони
       /      \
      /--------\    unit — функції, методи, форми окремо — багато, швидкі
```

Правило: **більшість — unit** (швидкі, точно показують місце помилки),
**кілька integration** на головні сценарії (купити, оплатити), E2E — лише
найкритичніше. Unit без integration — кожна деталь справна, а машина не
їде; integration без unit — знаємо, що зламалось, але шукаємо де.

### 1.2. Класи тестів у Django

| Клас | База | Що дає | Коли |
|---|---|---|---|
| `unittest.TestCase` | ні | чистий Python, без Django | утиліти без Django взагалі |
| `SimpleTestCase` | **заборонена** (запит → `AssertionError`) | `self.client`, `assertContains`, `override_settings` | unit: форми, методи на незбережених об'єктах, функції з mock |
| `TestCase` | так, кожен тест — у **транзакції з відкатом** | + `setUpTestData`, `assertNumQueries`, фікстури | майже всі тести з базою |
| `TransactionTestCase` | так, після тесту — **очищення таблиць** (повільно) | справжні `COMMIT`, `on_commit` спрацьовує | тести самих транзакцій, `select_for_update`, кілька потоків |
| `LiveServerTestCase` | так | піднімає справжній сервер (`self.live_server_url`) | E2E з браузером |

Ієрархія: `SimpleTestCase` ← `TransactionTestCase` ← `TestCase`; кожен
наступний уміє все, що попередній.

Перевірено (`test_db_is_forbidden`): у `SimpleTestCase`
`Order.objects.count()` → `AssertionError: Database queries to 'default'
are not allowed in SimpleTestCase`. Це **захист**: unit-тест, який
випадково пішов у базу, падає одразу, а не тихо сповільнюється.

### 1.3. `setUp` проти `setUpTestData`

```python
class CheckoutFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:          # один раз на весь клас
        category = Category.objects.create(name='Phones', slug='phones')
        cls.phone = Product.objects.create(..., stock=5)
```

- `setUp(self)` — перед **кожним** тестом. 20 тестів → 20 разів створюємо
  категорію і товар.
- `setUpTestData(cls)` — **один раз** на клас; дані — в транзакції класу,
  кожен тест — у вкладеній (savepoint), яка відкочується.
- `cls.phone` у кожному тесті — **свіжа копія** (Django 3.2+ робить
  `deepcopy`), тож зміна `self.phone.stock = 0` в одному тесті не видна
  в іншому. Перевірено парою `test_stock_is_fresh_for_each_test` /
  `test_stock_restored_after_previous_test`.
- Порядок тестів у класі — **за алфавітом** імен, і покладатися на нього
  не можна: кожен тест має бути незалежним.

### 1.4. Unit-тести без бази (`orders/test_unit.py`)

**Метод моделі** — об'єкт не зберігаємо:

```python
item = OrderItem(price=Decimal('199.99'), quantity=3)
self.assertEqual(item.get_cost(), Decimal('599.97'))
```

**Форма** — `is_valid()` не ходить у базу (у `OrderCreateForm` нема
унікальних полів):

```python
form = OrderCreateForm(data={**CUSTOMER, 'city': ''})
self.assertFalse(form.is_valid())
self.assertEqual(list(form.errors), ['city'])
```

**Кошик** — замість запиту об'єкт з однією властивістю `session`:

```python
self.cart = Cart(SimpleNamespace(session=SessionBase()))
self.phone = Product(id=1, price=Decimal('100.00'), stock=5)  # не в базі
```

> **Пастка (знайдено живцем):** спершу було `session={}` → `AttributeError:
> 'dict' object has no attribute 'modified'`. `Cart.save()` ставить
> `session.modified = True`, а у словника такого атрибута нема.
> `SessionBase()` — справжній базовий клас сесії Django: поводиться як
> словник, має `modified` і без `session_key` у базу не ходить.

**Лист** — замовлення-підробка (`Mock`) і підмінений `send_mail`:

```python
self.order = Mock(id=7, first_name='Ihor', ..., city='Kyiv')
self.order.get_global_cost.return_value = Decimal('399.98')

@patch('orders.utils.send_mail', side_effect=SMTPException('down'))
def test_smtp_error_returns_false(self, send_mail: Mock) -> None:
    self.assertFalse(send_order_confirmation_email(self.order))
```

- `Mock(...)` — будь-який атрибут/метод «є»; задали лише потрібні.
  `get_global_cost.return_value` — що поверне виклик методу.
- `side_effect=SMTPException(...)` — виклик **кидає** виняток: так
  перевіряємо гілку `except`, яку справжній SMTP не покаже на замовлення.
- `call_args.kwargs` — з якими аргументами викликали підробку
  (`recipient_list`, текст листа).
- **Патчити там, де ім'я використовують**, а не там, де визначили:
  `'orders.utils.send_mail'`, не `'django.core.mail.send_mail'` —
  `utils.py` зробив `from django.core.mail import send_mail` і тримає своє
  посилання.

### 1.5. Integration-тест: весь шлях покупця (`test_full_flow`)

```text
POST cart_add (2 шт.) → POST order_create (форма) → redirect на payment_process
→ POST payment_process (Stripe Session.create — підмінено) → redirect на Stripe
→ POST webhook (construct_event — підмінено) → order.paid, лист у outbox
```

Справжні тут: URL-и, в'юхи, форма, сесія, кошик, ORM, сигнал зменшення
залишку, шаблони, пошта (`locmem` — тестовий раннер сам підміняє бекенд,
лист потрапляє в `mail.outbox`). Підмінено лише **зовнішнє** — Stripe
(мережа і ключі). Перевіряємо **результат сценарію**: замовлення
оплачене, `stripe_id` збережено, залишок 5 → 3, сума в Stripe 19999
копійок × 2, лист з «399.98 грн».

> **Знайдено тестом — помилка у в'юсі викладача:**
> `return redirect(session.url, code=303)` віддає **302**, а не 303.
> Django-шний `redirect()` не має параметра `code` (є лише `permanent`
> і `preserve_request`); зайві `kwargs` передаються в `resolve_url` і для
> готової адреси мовчки ігноруються. `code=303` — це з Flask
> (`flask.redirect(url, code=303)`). Stripe радить 303, але браузер і з
> 302 піде за адресою методом GET — працює, тож помилку видно лише тестом.
> Правильно в Django: `HttpResponseRedirect(session.url, status=303)`.
> Код викладача не правили; тест фіксує фактичні 302.

### 1.6. Запуск тестів

```powershell
python manage.py test                              # усі
python manage.py test orders                       # застосунок
python manage.py test orders.test_unit             # файл
python manage.py test orders.test_unit.CartUnitTests.test_limited_by_stock
python manage.py test -v 2                         # ім'я кожного тесту
python manage.py test -k flow                      # лише тести, де в імені "flow"
python manage.py test --keepdb                     # не перестворювати тестову базу
python manage.py test --parallel                   # у кількох процесах
python manage.py test --failfast                   # зупинитись на першому падінні
```

- Тестовий раннер шукає файли **`test*.py`** у застосунках — тому
  `test_unit.py`, `test_integration.py` знаходяться самі. Можна й пакет
  `tests/` з `__init__.py`.
- Тестова база — окрема (`test_<ім'я>`; для SQLite — у пам'яті), робоча
  `db.sqlite3` не чіпається.
- `print` у коді (`Помилка відправки емейла: down`) потрапляє у вивід
  тестів — тому в коді краще `logging`, а не `print`.

### 1.7. Покриття коду — `coverage`

```powershell
pip install coverage
coverage run --source=cart,catalog,orders --omit="*/migrations/*,*/test*.py" manage.py test
coverage report -m          # таблиця + номери непокритих рядків
coverage html               # htmlcov/index.html — підсвічені рядки
```

Наш результат: **86 %**. Що показали непокриті рядки:

| Файл | Не виконувалось | Що це означає |
|---|---|---|
| `catalog/management/commands/seed_catalog.py` | усе (0 %) | команду наповнення ніхто не тестує |
| `orders/services.py` | 25–27, **33–35** | у `create_order` перевірено лише помилки; **успішна гілка не виконувалась жодного разу** — в'юха `order_create` цю функцію не викликає, у неї своя копія логіки |
| `orders/views.py` | 127, 131–132, 185–186 | `order_pay` через GET і `PaymentNotAllowedError`; 400/404 у `fakepay_webhook` |

- Покриття показує, **що не запускалось**, а не що перевірено: рядок
  «покритий», навіть якщо тест нічого не `assert`-ить.
- 100 % — не мета; мета — щоб гілки з грошима й залишками були покриті.
- `.coverage` і `htmlcov/` — у `.gitignore`.

### 1.8. Як у 1С

| Django | 1С |
|---|---|
| `SimpleTestCase` | тест YAxUnit процедури загального модуля без звернення до бази |
| `TestCase` + відкат | тест у транзакції: `НачатьТранзакцию()` … `ОтменитьТранзакцию()` |
| `setUpTestData` | `ПередВсемиТестами` — створити дані один раз |
| `setUp` | `ПередКаждымТестом` |
| `Mock` / `patch` | мок-об'єкти YAxUnit (`Мокито`) або розширення з `&Вместо` |
| сценарій через `self.client.post(...)` | сценарій Vanessa Automation (Gherkin: «Дано… Когда… Тогда…») |
| `coverage` | замір покриття через налагоджувач (Coverage41C) |

### 1.9. Питання для самоперевірки

1. Чим unit-тест відрізняється від integration-тесту? Наведіть приклад
   кожного з нашого магазину.
2. Що станеться, якщо в `SimpleTestCase` звернутися до ORM? Чому це добре?
3. Коли потрібен `TransactionTestCase` замість `TestCase`?
4. Чим `setUpTestData` кращий за `setUp` і чому зміна `self.phone` в
   одному тесті не видна в іншому?
5. Чому патчимо `'orders.utils.send_mail'`, а не
   `'django.core.mail.send_mail'`?
6. Чим `return_value` відрізняється від `side_effect`?
7. Чому в `test_full_flow` підмінено Stripe, але не пошту і не базу?
8. 86 % покриття — це добре? Що саме не покрито в `services.py` і що це
   каже про код?

---

## 2. Види тестування

Один і той самий тест можна описати з кількох боків: **на якому рівні**,
**що перевіряє**, **чи знаємо код**, **коли запускаємо**, **хто/як
запускає**. Тому «види» — не один список, а кілька класифікацій.

### 2.1. За рівнем (що береться в тест)

| Рівень | Що перевіряє | У Django | У нас |
|---|---|---|---|
| **Unit** (модульне) | одну функцію/метод/клас окремо | `SimpleTestCase`, `TestCase`, `mock` | `test_unit.py` |
| **Integration** (інтеграційне) | кілька частин разом: в'юха + форма + ORM + шаблон | `TestCase` + `self.client` | `test_integration.py` |
| **System / E2E** (системне, наскрізне) | увесь застосунок як користувач: браузер, JS, сервер, база | `LiveServerTestCase` + Selenium / Playwright | ще нема |
| **Acceptance** (приймальне) | чи зроблено те, що просив замовник | сценарії Gherkin (`behave`, `pytest-bdd`) або вручну | — |

### 2.2. За метою: функціональне і нефункціональне

**Функціональне** — *що* робить система: «додали 2 телефони → у кошику
2, сума 399.98». Усі наші 68 тестів — функціональні.

**Нефункціональне** — *як* вона це робить:

| Вид | Питання | Інструменти |
|---|---|---|
| Продуктивності (performance) | скільки триває запит | `assertNumQueries`, Django Debug Toolbar, `silk` |
| Навантажувальне (load) | чи витримає 500 покупців одночасно | Locust, k6, JMeter |
| Стрес (stress) | де межа і як система **падає** за неї | ті самі, але навантаження понад норму |
| Безпеки (security) | SQL-ін'єкції, XSS, CSRF, доступ до чужих замовлень | `manage.py check --deploy`, Bandit, OWASP ZAP |
| Зручності (usability) | чи зрозуміло людині | вручну, на живих користувачах |
| Сумісності (compatibility) | різні браузери, телефони, версії Python/Django | Playwright у кількох браузерах, `tox` |

Приклад «продуктивності» в unit-тесті — уже знайомий з уроку 17:

```python
with self.assertNumQueries(2):
    self.client.get(reverse('orders:order_detail', args=[order.pk]))
```

### 2.3. За знанням коду: чорна, біла, сіра скринька

- **Чорна скринька (black box)** — код не дивимось; лише вхід → вихід.
  `test_full_flow`: POST-и → замовлення оплачене. Так тестує QA-інженер.
- **Біла скринька (white box)** — знаємо код і пишемо тест на кожну
  гілку `if`/`except`. `test_smtp_error_returns_false` існує лише тому,
  що ми бачили `except Exception` в `utils.py`. Покриття (`coverage`) —
  інструмент білої скриньки.
- **Сіра** — знаємо частково (наприклад, структуру бази, але не код
  в'юхи).

### 2.4. За моментом запуску

| Вид | Коли і навіщо |
|---|---|
| **Smoke** (димове) | швидко «чи взагалі живе»: сайт відкривається, логін працює. Після кожного деплою. Назва — з електроніки: увімкнули плату — чи не пішов дим |
| **Sanity** (санітарне) | вузько, після конкретного виправлення: «знижка тепер рахується?» |
| **Re-test** (повторне) | той самий тест, що падав, — після виправлення |
| **Regression** (регресійне) | **усі** старі тести після будь-якої зміни: чи не зламали те, що працювало. Наші 55 тестів уроку 23 стали регресійними для уроку 24 |

Smoke у Django — один-два тести з міткою, щоб запускати окремо:

```python
from django.test import TestCase, tag


@tag('smoke')
class SmokeTests(TestCase):
    def test_catalog_opens(self) -> None:
        self.assertEqual(self.client.get('/').status_code, 200)
```

```powershell
python manage.py test --tag=smoke            # лише smoke
python manage.py test --exclude-tag=slow     # усе, крім повільних
```

### 2.5. Ручне і автоматизоване, статичне і динамічне

- **Ручне** — людина клікає за чек-листом. Потрібне для зручності й
  дослідження («а що як ввести емодзі в місто?» — exploratory testing).
- **Автоматизоване** — код перевіряє код; запускається в CI (GitHub
  Actions) на кожен коміт.
- **Статичне** — код **не запускається**: рев'ю, лінтери (`flake8`,
  `ruff`, PEP 8), типи (`mypy`), `manage.py check`. Ловить помилки до
  тестів: `AttributeError` на `get_total_cost` (урок 22) `mypy` знайшов би.
- **Динамічне** — код запускається (усі `manage.py test`).

### 2.6. Ще кілька, які трапляться

| Вид | Ідея | Інструмент |
|---|---|---|
| **TDD** | спершу тест (червоний) → код (зелений) → рефакторинг | урок 23, 9.1 |
| **BDD** | тести як сценарії мовою бізнесу: «Дано кошик… Коли оплатив… Тоді лист» | `behave`, `pytest-bdd` |
| **Контрактне** | чи відповідає API домовленості з іншим сервісом (Stripe, мікросервіси) | Pact, JSON-схема відповіді |
| **Property-based** | не 3 приклади, а сотні випадкових входів і правило, яке завжди істинне («кількість у кошику ≤ stock») | `hypothesis` |
| **Мутаційне** | інструмент псує код (`<` → `<=`) і дивиться, чи впаде хоч один тест — перевірка **якості тестів** | `mutmut` |
| **Альфа / бета** | альфа — свої співробітники, бета — частина справжніх клієнтів | — |
| **A/B** | дві версії сторінки різним відвідувачам — яка краще продає | не про помилки, про бізнес |

### 2.7. Як у 1С

| Вид | У 1С |
|---|---|
| Unit | YAxUnit, xUnitFor1C |
| Integration / E2E / BDD | Vanessa Automation (Gherkin, клікає форми в клієнті) |
| Smoke | «Дымовые тесты» у Vanessa-ADD: відкрити кожну форму, чи без помилок |
| Статичне | перевірка конфігурації (`CheckConfig`), АПК, BSL Language Server, EDT |
| Навантажувальне | Тест-центр (КИП), APDEX |
| Регресійне | прогін усіх тестів перед оновленням з хранилища |
| Ручне | тестувальник за чек-листом у тестовій базі |

### 2.8. Питання для самоперевірки

1. Чим smoke відрізняється від регресійного тестування?
2. `test_full_flow` — чорна чи біла скринька? А `test_smtp_error_returns_false`?
3. Навантажувальне і стрес — у чому різниця?
4. Що перевіряє мутаційне тестування — код чи тести?
5. Чому лінтер і `mypy` — теж тестування, хоча нічого не запускають?
6. Як запустити лише тести з міткою `smoke`?
