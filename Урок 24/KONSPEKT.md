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

---

## 3. Модульна архітектура

### 3.1. Що це

**Модульна архітектура** — програму ділять на **модулі**: частини, кожна з
яких відповідає за **одну область** і спілкується з іншими лише через
**невеликий відкритий інтерфейс** (кілька функцій/класів), а не лізе в
їхні нутрощі.

Аналогія — системний блок: відеокарта, диск, пам'ять — окремі модулі з
роз'ємами (інтерфейс). Зламалась відеокарта — міняємо її, решту не
чіпаємо; перевірити диск можна окремо від усього комп'ютера.

Протилежність — **«великий клубок» (big ball of mud)**: усе знає про все,
одна функція в'юхи і рахує суму, і пише в базу, і шле лист, і ходить у
Stripe. Змінив одне місце — впало в трьох інших.

### 3.2. Дві головні властивості

| Властивість | Що означає | Добре |
|---|---|---|
| **Зв'язність (cohesion)** | наскільки все **всередині** модуля стосується однієї теми | **висока**: у `cart` — лише кошик |
| **Зачеплення (coupling)** | наскільки модулі **залежать один від одного** | **слабке**: `orders` знає про `cart` лише `Cart(request)`, `len`, ітерацію, `clear()` |

Формула: **висока зв'язність, слабке зачеплення** (high cohesion, low
coupling).

### 3.3. Модулі в Django — це застосунки (apps)

У Django модуль — це **застосунок** (`startapp`): свої моделі, в'юхи,
URL-и, шаблони, адмінка, тести, міграції. `INSTALLED_APPS` — список
модулів, з яких зібрано проєкт.

```text
ecommerce_shop/     — «збирач»: settings, кореневі urls, wsgi/asgi, celery
├── catalog/        — товари і категорії
├── cart/           — кошик у сесії
└── orders/         — замовлення, клієнти, оплата, листи
```

Усередині застосунку — ще шари: `models.py` (дані), `services.py` (бізнес-
логіка, урок 23 TDD/DDD), `views.py` (HTTP), `forms.py`, `utils.py`.
Наприклад, `orders/payments.py` можна замінити іншим платіжним
провайдером, не чіпаючи моделей і шаблонів.

### 3.4. Напрям залежностей — і що знайшли в нашому магазині

Правило: залежності йдуть **в одному напрямку**, від «вищого» модуля до
«базового», **без циклів**:

```text
задумано:   orders ──► cart ──► catalog        (catalog не знає нікого)
```

Перевірили імпорти (`grep "^from cart|catalog|orders"`):

```text
cart/cart.py        → catalog.models.Product       ✔ cart → catalog
orders/models.py    → catalog.models.Product       ✔ orders → catalog
orders/views.py     → cart.cart.Cart               ✔ orders → cart
catalog/views.py    → cart.forms.CartAddProductForm  ✘ catalog → cart (цикл!)
catalog/signals.py  → orders.models.OrderItem        ✘ catalog → orders (цикл!)
```

Насправді вийшло:

```text
           ┌──────────────┐
           ▼              │
orders ──► cart ──► catalog
  ▲                   │
  └───────────────────┘
```

- **Сигнал зменшення залишку** (`decrease_stock` на `post_save`
  `OrderItem`) лежить у `catalog`, хоча реагує на подію **замовлення**.
  Каталог тепер не можна взяти без `orders`. Місце сигналу — в
  `orders/signals.py`: замовлення вже знає про товар, зворотний зв'язок не
  потрібен.
- **Форма кошика** в `catalog/views.py` (кнопка «Додати в кошик» на
  сторінці товару) — каталог залежить від кошика. Варіанти: шаблонний тег
  у `cart` (`{% cart_add_form product %}`), або прийняти цю залежність
  свідомо (так зроблено в книжці «Django by Example», з якої цей магазин).
- Цикли тут не ламають запуск лише тому, що Python імпортує модулі по
  черзі, а Django — після завантаження всіх `models.py`. Але при першому ж
  `from orders.models import ...` на рівні `catalog/models.py` вийде
  `ImportError: cannot import name ... (most likely due to a circular
  import)`.

Код викладача не правили — зафіксовано тут.

### 3.5. Навіщо це (і до чого тут тести)

- **Тестувати окремо** — саме модульність дала змогу в розділі 1 писати
  unit-тести на `Cart` без в'юх і бази: у кошика вузький інтерфейс
  (`session` + `Product`), його легко підмінити (`SessionBase()`).
  Що тісніше зачеплення — то більше `mock` треба для одного тесту.
- **Міняти по частинах** — новий платіжний сервіс = новий `payments.py`.
- **Перевикористовувати** — `cart` можна перенести в інший проєкт.
- **Працювати командою** — кожен у своєму модулі, менше конфліктів у git.
- **Рости** — модуль з чіткими межами можна потім винести в окремий
  мікросервіс (урок 23, 8.1). Модульний моноліт — нормальний крок перед
  мікросервісами, а часто — і кінцева точка.

### 3.6. Модульний моноліт проти мікросервісів

| | Модульний моноліт | Мікросервіси |
|---|---|---|
| Як розгортається | **один** процес/контейнер | кожен модуль — окремий сервіс |
| Як модулі спілкуються | виклик функції Python | HTTP/черги (мережа) |
| Транзакція на кілька модулів | `transaction.atomic` | складно (саги, події) |
| Межі модулів | тримаються дисципліною (імпорти) | тримаються мережею |
| Для нашого магазину | ✔ | надмірно |

### 3.7. Як у 1С

| Django | 1С |
|---|---|
| застосунок (`catalog`, `orders`) | **підсистема** + її об'єкти |
| відкритий інтерфейс модуля | **програмний інтерфейс** загального модуля (область `ПрограммныйИнтерфейс`) |
| нутрощі модуля | область `СлужебныйПрограммныйИнтерфейс` / `СлужебныеПроцедурыИФункции` |
| залежності без циклів | БСП: підсистеми з `ОбщегоНазначения.ПодсистемаСуществует()` замість прямого виклику |
| сигнал замість прямого виклику | **підписка на подію** (`ПриЗаписи`) замість коду в модулі об'єкта |
| `INSTALLED_APPS` | склад конфігурації / функціональні опції |
| окремий застосунок, який можна перенести | **розширення** конфігурації або бібліотека (БСП) |

Різниця: у 1С можна звернутися до будь-якого об'єкта конфігурації звідусіль
(`Справочники.Товары`) — межі тримаються лише домовленістю і перевірками
АПК. У Python так само: заборони імпорту нема, межі — дисципліна
(або інструмент `import-linter`, який перевіряє правила імпортів у CI).

### 3.8. Питання для самоперевірки

1. Що таке висока зв'язність і слабке зачеплення? Приклад з магазину.
2. Чому сигнал `decrease_stock` краще перенести з `catalog` в `orders`?
3. Як модульність допомагає писати unit-тести?
4. Чим модульний моноліт відрізняється від мікросервісів?
5. Що в Django є модулем? А в 1С?

---

## 4. За викладачем: тести на pytest (скриншот 20:01)

Викладач почав **новий проєкт** `my_django_project` (Python 3.11 у нього,
у нас 3.12) і тестує його не `manage.py test`, а **pytest**.

Повторили: `Урок 24/практика/my_django_project`.

```powershell
django-admin startproject my_django_project
python manage.py startapp accounts
```

Структура, як на скриншоті:

```text
my_django_project/
├── accounts/
│   ├── tests/              ← пакет тестів замість одного tests.py
│   │   ├── __init__.py
│   │   ├── conftest.py     ← фікстури pytest (видно у вкладці)
│   │   ├── test_models.py
│   │   ├── test_forms.py
│   │   └── test_views.py
│   ├── admin.py, apps.py, models.py, views.py
├── my_django_project/      ← settings, urls
├── templates/
├── manage.py
├── pytest.ini              ← налаштування pytest
└── requirements.dev.txt    ← залежності лише для розробки: pytest==8.…
```

- **`tests/` пакетом** — коли тестів багато, їх ділять за тим, що
  перевіряють: моделі / форми / в'юхи. `tests.py`, створений `startapp`,
  видалено (інакше `tests.py` і `tests/` конфліктують: два модулі з одним
  ім'ям `accounts.tests`).
- **`requirements.dev.txt`** — окремо від `requirements.txt`: pytest
  потрібен розробнику і CI, але **не** на продакшн-сервері.
- **`pytest.ini`** — сюди піде `DJANGO_SETTINGS_MODULE` для
  `pytest-django`.
- **`conftest.py`** — спеціальне ім'я: pytest сам підвантажує з нього
  **фікстури** (заготовки даних/об'єктів) для всіх тестів у цій папці й
  нижче, без `import`.

### 4.1. `requirements.dev.txt` (скриншот 20:02)

```text
pytest==8.3.2
pytest-django==4.8.0
factory-boy==3.3.1
pytest-cov==5.0.0
pytest-mock==3.14.0
```

```powershell
pip install -r requirements.dev.txt
```

| Пакет | Навіщо | Аналог з розділу 1 |
|---|---|---|
| `pytest` | запускач тестів: прості функції `def test_...()` і звичайний `assert` замість `self.assertEqual` | `manage.py test` + `unittest` |
| `pytest-django` | піднімає Django, тестову базу; фікстури `client`, `db`, `admin_client`, `rf`, `settings`, `mailoutbox`; маркер `@pytest.mark.django_db` | `django.test.TestCase` |
| `factory-boy` | **фабрики** тестових об'єктів: `UserFactory()` замість `User.objects.create(...)` з усіма полями в кожному тесті; тягне за собою **Faker** (випадкові імена, email, адреси) | ручні `objects.create` у `setUp` |
| `pytest-cov` | покриття прямо з pytest: `pytest --cov=accounts` | `coverage run` + `coverage report` (1.7) |
| `pytest-mock` | фікстура `mocker`: `mocker.patch(...)` без декораторів і `with`, сам відкочує підміну після тесту | `unittest.mock.patch` (1.4) |

- Версії **зафіксовані через `==`** — щоб у всіх (і в CI) стояло те саме;
  оновлювати свідомо.
- У нашому спільному `.venv` стояли новіші `pytest 9.1.1` /
  `pytest-django 4.14.0` — `pip install -r` **понизив** їх до версій
  викладача. Окремий venv на проєкт цього б уникнув.
- `coverage 7.17.1` встановився як залежність `pytest-cov`.

### 4.2. Що взагалі робить викладач (план)

Він будує **інфраструктуру тестів** для нового застосунку `accounts`
(користувачі: реєстрація, вхід, профіль — найімовірніше) за схемою, яка
трапляється в реальних проєктах:

1. **Порожній проєкт + застосунок** — щоб тести було на чому показати.
2. **`requirements.dev.txt`** — інструменти лише для розробки.
3. **`pytest.ini`** — сказати pytest, де налаштування Django і які файли
   вважати тестами.
4. **`conftest.py`** — спільні **фікстури**: «дай мені користувача»,
   «дай клієнта, який уже увійшов».
5. **Три файли тестів за шарами**: `test_models.py` (unit: модель),
   `test_forms.py` (unit: валідація форми), `test_views.py`
   (integration: запит → в'юха → шаблон → база).
6. Запуск `pytest` і покриття `pytest --cov`.

Те саме, що ми робили в розділі 1 через `django.test.TestCase`, — але
стилем pytest. Різниця на одному тесті:

```python
# unittest / django.test (розділ 1)
class UserTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user('ihor', password='pass12345')

    def test_str(self) -> None:
        self.assertEqual(str(self.user), 'ihor')
```

```python
# pytest + pytest-django + factory-boy
@pytest.mark.django_db              # дозвіл на базу (як TestCase)
def test_str(user):                 # user — фікстура з conftest.py
    assert str(user) == user.username
```

- **Немає класу** — тест це просто функція `test_...`.
- **Звичайний `assert`** — pytest сам показує, що з чим не зійшлось.
- **Фікстури за іменем аргументу**: написали `user` у параметрах —
  pytest знайшов фікстуру `user` у `conftest.py` і підставив. Як
  `setUp`, але кожен тест бере лише те, що йому потрібно.
- **Без `django_db` база заборонена** — як `SimpleTestCase` (1.2).
- `manage.py test` такі функції **не бачить**; запускаються командою
  `pytest`. Зворотне працює: pytest запускає і старі `TestCase`-класи.

### 4.3. `pytest.ini` (скриншот 20:05)

```ini
[pytest]
DJANGO_SETTINGS_MODULE = my_django_project.settings
python_files = test_*.py *_tests.py
addopts =
```

(`addopts` викладач ще дописує.) Скриншот підтвердив: `conftest.py`
лежить у `accounts/tests/`, поруч із тестами.

| Рядок | Що робить |
|---|---|
| `[pytest]` | секція налаштувань; pytest шукає `pytest.ini` від поточної папки вгору — файл у корені (біля `manage.py`) робить цю папку **коренем** тестів |
| `DJANGO_SETTINGS_MODULE` | читає **pytest-django**: який `settings.py` завантажити перед тестами. Те саме, що `os.environ.setdefault(...)` у `manage.py`; без цього — `ImproperlyConfigured: Requested setting ..., but settings are not configured` |
| `python_files` | за якими **іменами файлів** шукати тести (через пробіл, шаблони). За замовчуванням `test_*.py *_test.py`; тут другий шаблон — `*_tests.py` (наприклад `user_tests.py`). Наші `test_models.py`, `test_forms.py`, `test_views.py` підходять під перший |
| `addopts` | **опції командного рядка за замовчуванням** — додаються до кожного запуску `pytest`, щоб не писати щоразу |

Типовий вміст `addopts` (що зазвичай пишуть — подивимось, що напише
викладач):

| Опція | Що дає |
|---|---|
| `-v` | ім'я кожного тесту і `PASSED`/`FAILED` |
| `--reuse-db` | не перестворювати тестову базу між запусками (як `--keepdb`) |
| `--nomigrations` | створювати таблиці з моделей напряму, без міграцій — швидше |
| `--cov=accounts` | покриття (`pytest-cov`) |
| `--cov-report=term-missing` | таблиця покриття з номерами непокритих рядків |
| `-x` | зупинитись на першому падінні (як `--failfast`) |

Ще поширені ключі файлу: `python_functions = test_*` (імена функцій),
`python_classes = Test*`, `testpaths = accounts` (де шукати),
`markers = slow: ...` (оголосити свої мітки, як `@tag` у 2.4).

Замість `pytest.ini` те саме можна тримати в `pyproject.toml`
(`[tool.pytest.ini_options]`) або `setup.cfg` (`[tool:pytest]`).

### 4.4. `accounts/tests/factories.py` — фабрика користувачів (скриншот 20:12)

```python
import factory
from django.contrib.auth import get_user_model

User = get_user_model()


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    first_name = factory.LazyAttribute(lambda obj: obj.first_name.title())
    last_name = "factory.LazyAttribute(lambda obj: obj.last_name.title())"
```

(Рядок 14 на скриншоті викладач саме редагує — вираз узято в лапки.)

**Що таке фабрика.** Клас, який **вміє робити тестові об'єкти** з
розумними значеннями за замовчуванням. У тесті пишемо лише те, що
важливо саме для нього:

```python
UserFactory()                    # створити і ЗБЕРЕГТИ в базу (потрібен django_db)
UserFactory.build()              # створити БЕЗ бази (unit-тести)
UserFactory(username='ihor')     # перевизначити одне поле
UserFactory.create_batch(5)      # п'ять користувачів
```

**Розбір рядків:**

- `get_user_model()` — модель користувача **проєкту** (стандартна
  `auth.User` або своя з `AUTH_USER_MODEL`). Не імпортувати `User`
  напряму — тоді фабрика не зламається, якщо модель замінять.
- `DjangoModelFactory` + `class Meta: model = User` — фабрика знає, яку
  модель створювати і що зберігати через `User.objects.create(...)`
  (як `ModelForm` з `Meta.model`).
- `factory.Sequence(lambda n: f"user{n}")` — **лічильник**: `user0`,
  `user1`, `user2`… Кожен виклик — новий `n`, тому `username` (він
  `unique`) ніколи не повториться.
- `factory.LazyAttribute(lambda obj: ...)` — значення **з інших полів**
  того ж об'єкта; `obj` — об'єкт, який збирається. `email` = `user0@example.com`.
  «Lazy» — рахується в останню чергу, коли `username` уже відомий.

**Помилка в рядку 13 (перевірили):**

```text
UserFactory.build()
→ CyclicDefinitionError: Cyclic lazy attribute definition for 'first_name';
  cycle found in ['first_name'].
```

`first_name` обчислюється **з самого себе**: щоб дізнатися
`obj.first_name`, треба спершу порахувати `first_name`, а для цього —
`obj.first_name`… factory_boy це помічає і зупиняє. `LazyAttribute`
має посилатися на **інші** поля.

Рядок 14 у лапках — це вже **звичайний рядок**: усі користувачі
отримають прізвище `"factory.LazyAttribute(lambda obj: obj.last_name.title())"`.
Помилки не буде, але це не те, що задумано.

Як зазвичай пишуть ім'я/прізвище — через **Faker** (встановився разом з
factory-boy):

```python
first_name = factory.Faker("first_name")        # "John"
last_name = factory.Faker("last_name")          # "Smith"
# з українськими даними:
first_name = factory.Faker("first_name", locale="uk_UA")   # "Олена"
```

Чекаємо, як викладач виправить, — у нас поки точно як на скриншоті.

**Як у 1С (до 4.4):** фабрика ≈ процедура в тестовому модулі
`СоздатьТестовогоПользователя(Имя = Неопределено)` з типовими значеннями
параметрів; `Sequence` ≈ лічильник для унікального коду
(`"user" + Формат(Н, "ЧГ=0")`).

### 4.5. Тести моделей: «перевірити бізнес-логіку полів» (слова викладача)

`test_models.py` — **unit-рівень**: модель окремо, без в'юх і HTTP.
Перевіряємо **наші правила**, а не те, що Django вміє зберігати рядок.

| Що перевіряти | Приклад | Навіщо |
|---|---|---|
| значення за замовчуванням | новий користувач `is_active is True`, `is_staff is False` | правило «новий — не адмін» |
| обмеження полів | `unique` на `username` → `IntegrityError` при дублі | захист від двох однакових логінів |
| валідатори | `full_clean()` на неправильному email → `ValidationError` | валідатори **не** спрацьовують у `save()`, лише в `full_clean()` / формі |
| `__str__`, методи, властивості | `str(user) == user.username`, `get_full_name()` | те, що бачать в адмінці й шаблонах |
| збереження пароля | `check_password('pass')`, у базі не відкритий текст | безпека |
| що генерує фабрика | email складено з username | фабрика — теж код, може бути з помилкою (4.4) |

**Чого не тестувати:** що `CharField` зберігає рядок, що `create()` додає
рядок у базу — це вже перевірив Django. Тест має падати, коли зламали
**наше** правило.

Шаблон pytest-тесту моделі (як це зазвичай виглядає; код викладача —
за скриншотом):

```python
import pytest
from django.db import IntegrityError

from .factories import UserFactory


@pytest.mark.django_db
def test_new_user_is_not_staff():
    user = UserFactory()
    assert user.is_active is True
    assert user.is_staff is False


@pytest.mark.django_db
def test_username_unique():
    UserFactory(username='ihor')
    with pytest.raises(IntegrityError):
        UserFactory(username='ihor')
```

- `@pytest.mark.django_db` — дозвіл на базу; після тесту — відкат (як
  `TestCase`).
- `pytest.raises(...)` — аналог `self.assertRaises(...)`.
- Помилка з 4.4 (`CyclicDefinitionError`) зламає **кожен** такий тест —
  поки фабрику не виправлено, жоден `UserFactory()` не працює.

### 4.6. `accounts/tests/test_models.py` (скриншот 20:17)

```python
import pytest
from accounts.tests.factories import UserFactory


@pytest.mark.django_db
class TestUserModel:
    def test_user_str_representation(self):
        """Check representation """
```

(Викладач ще пише — поки лише docstring.)

- **`class TestUserModel:`** — у pytest клас **без батьківського класу**
  (не `TestCase`). Лише щоб згрупувати тести; ім'я має починатися з
  `Test`, методи — з `test_`, і **не можна** мати `__init__`.
- **`@pytest.mark.django_db` над класом** — дозвіл на базу для **всіх**
  методів класу (не писати над кожним).
- **`self`** тут нічого не дає — `setUp` нема, дані беремо з фікстур
  (`conftest.py`) або фабрик.
- `from accounts.tests.factories import UserFactory` — абсолютний імпорт
  від кореня проєкту (поруч `manage.py`); працює, бо pytest-django
  додає корінь у `sys.path`. Відносний `from .factories import ...` теж
  працює (є `__init__.py`).

**Пастка — порожній тест проходить:**

```text
accounts/tests/test_models.py::TestUserModel::test_user_str_representation PASSED
```

Тест без жодного `assert` — **зелений**. Зелений тест не означає, що щось
перевірено. Тому TDD (урок 23, 9.1) вимагає спершу побачити тест
**червоним**.

Імпорт фабрики з помилкою (4.4) теж не падає: `CyclicDefinitionError`
з'явиться лише при **виклику** `UserFactory()`, не при імпорті.

Попередження редактора `Import "pytest" could not be resolved` — VS Code
дивиться в інший інтерпретатор (`.venv-1`), а pytest стоїть у `D:\PY\.venv`.

### 4.7. Два тести моделі (скриншот 20:2x)

```python
@pytest.mark.django_db
class TestUserModel:
    def test_user_str_representation(self):
        """Check representation of user... """
        user = UserFactory(username="Andriy")
        assert str(user) == "Andriy"

    def test_user_email_normalization(self):
        """Check normalization of user's email address."""
        user = UserFactory(email="TEST.User@example.com")
        assert user.email == "test.user@example.com"
```

- `UserFactory(username="Andriy")` — перевизначили одне поле, решта — з
  фабрики. Перевіряємо, що `User.__str__` повертає `username`.
- Другий тест — «бізнес-правило»: email має зберігатися **малими
  літерами**, щоб `Test@x.com` і `test@x.com` вважались одним
  користувачем.

**Запуск як у викладача — обидва червоні:**

```text
E  factory.errors.CyclicDefinitionError: Cyclic lazy attribute definition for 'first_name'
2 failed
```

Помилка фабрики з 4.4 (`first_name` з самого себе) валить **кожен**
тест, що викликає `UserFactory()`, — причому навіть той, де ім'я взагалі
не потрібне. Так одна помилка в `conftest`/фабриці «фарбує» червоним
весь набір.

**Якщо полагодити фабрику** (`factory.Faker("first_name")` /
`"last_name"`, перевірили на тимчасовій копії):

```text
E  AssertionError: assert 'TEST.User@example.com' == 'test.user@example.com'
1 failed, 1 passed
```

`test_user_str_representation` — зелений, а `test_user_email_normalization`
**червоний за суттю**, і це правильно: такого правила в коді **нема**.

- Фабрика зберігає через `User.objects.create(...)` — це звичайний
  `INSERT`, жодної нормалізації.
- Навіть `User.objects.create_user(...)` викликає
  `BaseUserManager.normalize_email()`, а той опускає в нижній регістр
  **лише домен**: `normalize_email('TEST.User@example.COM')` →
  `'TEST.User@example.com'` (перевірено). Частина до `@` за стандартом
  (RFC 5321) може бути чутливою до регістру, тому Django її не чіпає.

Отже це тест **на ще не написаний код** — як у TDD (урок 23, 9.1):
червоний тест описує правило, далі треба його реалізувати, наприклад
своєю моделлю користувача або в `save()`/формі:

```python
self.email = self.email.lower()
```

Подивимось, що зробить викладач (своя модель в `accounts/models.py`?).

### 4.8. Форма реєстрації — викладач пише її в `test_forms.py` (скриншот, у процесі)

```python
from django import forms


class UserRegistrationForm(forms.UserCreationForm):   # набирає «fo|UserCreationForm»
    email = forms.Email...                            # ще не дописано
```

- **`UserCreationForm`** — готова форма Django для реєстрації: поля
  `username`, `password1`, `password2`, перевіряє збіг паролів і
  валідатори паролів (`AUTH_PASSWORD_VALIDATORS`), у `save()` хешує
  пароль через `set_password`.
- Наслідуємо, щоб **додати поле `email`** (у стандартній формі його нема):
  `email = forms.EmailField(...)`.
- **Звідки імпорт:** `UserCreationForm` лежить у
  `django.contrib.auth.forms`, а не в `django.forms`. Тобто
  `forms.UserCreationForm` → `AttributeError: module 'django.forms' has no
  attribute 'UserCreationForm'`. Потрібно:

  ```python
  from django.contrib.auth.forms import UserCreationForm
  ```

  (червоний «1» праворуч угорі на скриншоті — PyCharm саме про це: ім'я
  не знайдено.)
- **Де має жити форма:** у `accounts/forms.py` — це код застосунку.
  Тест її **імпортує** (`from accounts.forms import UserRegistrationForm`)
  і перевіряє. Форма, оголошена всередині тестового файлу, перевіряє
  сама себе: в'юха реєстрації її не побачить, і тест нічого не скаже про
  справжній код. Можливо, викладач потім перенесе.

**Наступний скриншот — викладач передумав: звичайна `forms.Form`.**

```python
from django import forms


class UserRegistrationForm(forms.Form):
    username = forms.CharField(max_length=30)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if "admin" in username.  # ще набирає — найімовірніше .lower()
```

Тепер імпорт правильний (усе з `django.forms`), зауваження про
`UserCreationForm` вище — неактуальне.

- `forms.Form`, а не `ModelForm` — форма **не прив'язана до моделі**,
  `save()` нема (урок 12): лише поля і перевірки.
- `CharField(max_length=30)` — довше 30 символів → помилка поля.
- `EmailField()` — перевіряє формат адреси (`EmailValidator`).
- `CharField(widget=forms.PasswordInput)` — у HTML `<input type="password">`
  (крапки замість символів). Сам пароль форма не хешує і не перевіряє —
  на відміну від `UserCreationForm`, тут нема ні `password2`, ні
  валідаторів складності.
- `clean_username` — перевірка **одного поля** (урок 12): викликається
  `is_valid()` **після** вбудованих перевірок `CharField`; бізнес-правило
  «ім'я не може містити admin» — саме те, що треба тестувати.
- **Пастка:** якщо поле не пройшло вбудовану перевірку (порожнє,
  довше 30), `clean_username` **не викликається** зовсім, тому
  `.get('username')` тут не поверне `None`. Але й `None` у
  `"admin" in None.lower()` дав би `AttributeError` — тому
  `cleaned_data['username']` чи `.get()` тут без різниці.
- `clean_<поле>` **мусить `return`** значення — інакше в
  `cleaned_data['username']` буде `None`.

**Готова форма — перенесена в `accounts/forms.py`** (як і має бути):

```python
    def clean_username(self):
        username = self.cleaned_data.get('username')
        if "admin" in username.lower():
            raise forms.ValidationError("This username is already taken.")
        return username
```

- `.lower()` — `Admin`, `ADMIN` теж ловляться.
- `raise forms.ValidationError(...)` — `is_valid()` ловить і кладе текст у
  `form.errors['username']`; `return username` — значення в `cleaned_data`.

Перевірили вручну (`is_valid()`, `errors`):

| `username` | `is_valid()` | Помилка |
|---|---|---|
| `ihor` | `True` | — |
| `SuperAdmin` | `False` | This username is already taken. |
| `Badminton` | `False` | This username is already taken. ← **хибне спрацювання** |
| `''` | `False` | This field is required. (вбудована; `clean_username` не викликався) |
| 31 символ | `False` | Ensure this value has at most 30 characters (it has 31). |

**Що не так у формі:**

1. **Текст помилки бреше:** «already taken» (вже зайнято) — але ніхто не
   перевіряв базу; правило — «не можна містити admin». Користувач
   `superadmin` подумає, що ім'я зайняте, і спробує `superadmin2` — знов
   «зайнято». Чесно: `"Username cannot contain 'admin'."`
2. **`in` шукає підрядок:** `Badminton` (бадмінтон) містить `admin` →
   відмова. Якщо правило «не видавати себе за адміна» — точніше
   перевіряти `username.lower() == 'admin'` або `startswith('admin')`.
   Тест на `Badminton` якраз і покаже, яке правило задумано.
3. Справжньої перевірки «ім'я зайняте» (`User.objects.filter(username=...)
   .exists()`) нема — форма не знає про модель.

Код викладача не правили.

### 4.9. `accounts/tests/test_forms.py` (скриншот, у процесі)

```python
import pytest
from accounts.forms import UserRegistrationForm


class TestUserRegistrationForm:
    def test_form_valid_data(self):
        form_data = {
            "username": "valid_user",
            "email": "user@example.com",
            "password": "<PASSWORD>",    # виділено — заглушка PyCharm, викладач вписує пароль
        }
```

- **Без `@pytest.mark.django_db`** — і правильно: `forms.Form` у базу не
  ходить. Це чистий **unit-тест** (як `SimpleTestCase` у 1.2). Якби форма
  перевіряла `User.objects.filter(...).exists()`, без маркера впало б:
  `RuntimeError: Database access not allowed, use the "django_db" mark`.
- `form_data` — словник, як **`request.POST`**: ключі = імена полів форми.
  Далі буде `form = UserRegistrationForm(data=form_data)` і
  `assert form.is_valid()`.
- Пароль у тестових даних — **вигаданий**, не справжній; тримати його в
  коді тесту нормально.
- Поки тест знову **порожній за суттю** (нема `assert`) — `1 passed`
  (пастка з 4.6). `import pytest` поки не використовується — звідси
  жовті попередження PyCharm (`⚠2`).

**Дописані тести форми (наступний скриншот):**

```python
        form = UserRegistrationForm(data=form_data)
        assert form.is_valid() is True

    def test_form_invalid_username_constrains_admin(self):
        """Check custom validation for username constrains."""
        form_data = {
            "username": "superadmin",
            "email": "user@example.com",
            "password": "StrongPassword123",
        }
        form = UserRegistrationForm(data=form_data)
        assert form.is_valid() is False
        assert "username" in form.errors
        assert "Використання слова 'admin' заборонено!" in form.errors["username"]
```

- `UserRegistrationForm(data=form_data)` — **зв'язана** (bound) форма:
  є дані, можна перевіряти. `UserRegistrationForm()` без `data` —
  порожня форма для показу, `is_valid()` у неї завжди `False`.
- `is True` / `is False` — суворіше за `assert form.is_valid()`:
  перевіряє саме `bool`, а не «щось правдиве».
- **Три кроки перевірки негативного випадку**: невалідна → помилка
  саме **в потрібному полі** → **саме той текст**. Без другого й третього
  тест пройшов би, навіть якби форма впала через email.
- `form.errors` — словник `{поле: ErrorList}`; `ErrorList` — список
  рядків, тому `"текст" in form.errors["username"]` шукає **точний збіг
  рядка** серед помилок поля.
- Опечатка в назві: `constrains` (обмежує) → мало бути `constraints`
  (обмеження). На роботу не впливає.

**Запуск — `1 passed, 1 failed`:**

```text
E  assert "Використання слова 'admin' заборонено!" in ['This username is already taken.']
```

Тест чекає український текст, а в `forms.py` на скриншоті — англійський
`"This username is already taken."`. Тест **правильно** впав: текст
помилки — частина поведінки, яку бачить користувач. Або викладач поміняв
`forms.py` поза кадром, або побачить червоний тест і поміняє. Українське
повідомлення заодно виправляє «бреше» з 4.8 (тепер текст відповідає
правилу).

(Кракозябри у виводі консолі Windows замість кирилиці — кодування
терміналу, на тест не впливає; лікується `chcp 65001` або
`$env:PYTHONIOENCODING = "utf-8"`.)

### 4.10. `accounts/tests/test_views.py` — integration-тест в'юхи (скриншот 20:35)

```python
import pytest
from django.urls import reverse
from accounts.tests.factories import UserFactory


@pytest.mark.django_db
class TestUserDashboardViews:
    def test_dashboard_access_authenticated(self, client):
        user = UserFactory()
        client.force_login(user)
        url = reverse('dashboard')
        response = client.get(url)
```

- **`client` в аргументах** — **фікстура pytest-django**: тестовий
  клієнт, той самий, що `self.client` у `TestCase` (розділ 1). pytest
  бачить ім'я параметра `client` і сам його підставляє. Інші вбудовані:
  `admin_client` (уже увійшов як суперкористувач), `rf` (RequestFactory),
  `django_user_model`, `settings`, `mailoutbox`.
- **`force_login(user)`** — увійти **без пароля і форми входу**: одразу
  створює сесію. Пароль фабрики невідомий (ми його не задавали), тож
  `client.login(username=..., password=...)` не спрацював би.
  `force_login` — коли тестуємо **не вхід**, а те, що за ним.
- `reverse('dashboard')` — адреса за **іменем маршруту** (`name=` у
  `path`), без `app_name` — маршрут без простору імен.
- Сценарій «**увійшов → бачить кабінет**»; парний тест, який зазвичай
  пишуть поруч: «**не увійшов → редирект на логін**» (302).

**Запуск усіх тестів як у викладача — `4 failed, 1 passed`:**

| Тест | Причина |
|---|---|
| `test_user_str_representation` | `CyclicDefinitionError` (фабрика, 4.4) |
| `test_user_email_normalization` | `CyclicDefinitionError` (а після фабрики — нема правила, 4.7) |
| `test_dashboard_access_authenticated` | `CyclicDefinitionError`, після фабрики — `NoReverseMatch: Reverse for 'dashboard' not found` |
| `test_form_invalid_username_constrains_admin` | текст помилки англійський (4.9) |
| `test_form_valid_data` | ✔ |

### 4.11. Виправили помилки (у стилі викладача) — `5 passed`

Тести **не чіпали** (лише дописали `assert` у недописаний тест в'юхи) —
міняли **код під тести**, як у TDD.

**1. Фабрика** (`accounts/tests/factories.py`) — замість циклу — Faker:

```python
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
```

**2. Нормалізація email** — своя модель користувача
(`accounts/models.py`):

```python
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user"""

    def save(self, *args, **kwargs):
        self.email = self.email.lower()
        super().save(*args, **kwargs)
```

`settings.py`: `'accounts'` в `INSTALLED_APPS` і

```python
AUTH_USER_MODEL = 'accounts.User'
```

- `AbstractUser` — усі поля стандартного `User` (username, email,
  password, is_staff…), можна додавати свої. Документація Django **радить
  своя модель користувача на старті кожного проєкту**: замінити її
  пізніше, коли вже є міграції й дані, дуже важко. У нас база ще не
  створювалась — найкращий момент. `python manage.py makemigrations
  accounts` → `0001_initial.py`, `Create model User`.
- Фабрика і тести брали модель через `get_user_model()` — тому
  **нічого в них міняти не довелось**: вони самі підхопили
  `accounts.User` (те, про що 4.4).
- Правило в `save()` спрацює **будь-де**: фабрика, адмінка, форма,
  `create_user`. Але **не** в `bulk_create` і `queryset.update()` — вони
  `save()` не викликають (урок 23, 7.3).

**3. Текст помилки форми** (`accounts/forms.py`):

```python
            raise forms.ValidationError("Використання слова 'admin' заборонено!")
```

Тепер текст ще й відповідає правилу (зауваження 4.8).

**4. Кабінет `dashboard`** — в'юха, маршрут, шаблон:

```python
# accounts/views.py
@login_required
def dashboard(request):
    """User dashboard"""
    return render(request, "accounts/dashboard.html")
```

```python
# accounts/urls.py
urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
]

# my_django_project/urls.py
    path('accounts/', include('accounts.urls')),
```

`settings.py`: `'DIRS': [BASE_DIR / 'templates']` — шаблон
`templates/accounts/dashboard.html` у кореневій папці `templates/`
(вона була на скриншоті).

- `@login_required` — не увійшов → 302 на `settings.LOGIN_URL`
  (`/accounts/login/`); тест з `force_login` отримує 200.
- `accounts/urls.py` **без** `app_name` — бо тест викликає
  `reverse('dashboard')`, а не `reverse('accounts:dashboard')`.

У тест в'юхи дописали перевірку:

```python
        assert response.status_code == 200
```

**Результат:**

```text
test_models.py::TestUserModel::test_user_str_representation PASSED
test_models.py::TestUserModel::test_user_email_normalization PASSED
test_views.py::TestUserDashboardViews::test_dashboard_access_authenticated PASSED
test_forms.py::TestUserRegistrationForm::test_form_valid_data PASSED
test_forms.py::TestUserRegistrationForm::test_form_invalid_username_constrains_admin PASSED
5 passed
```

### 4.12. Дві перевірки в'юхи кабінету (скриншот 20:37) — `6 passed`

```python
    def test_dashboard_access_authenticated(self, client):
        user = UserFactory()
        client.force_login(user)
        url = reverse('dashboard')
        response = client.get(url)
        assert response.status_code == 200
        assert response.context["user"] == user

    def test_dashboard_redirect_unauthenticated(self, client):
        url = reverse('dashboard')
        response = client.get(url)
        assert response.status_code == 302
        assert "/accounts/login/" in response.url
```

Викладач дописав той самий `assert ... == 200`, що й ми в 4.11, і
ще дві перевірки.

- **`response.context["user"]`** — тестовий клієнт зберігає **контекст
  шаблону**, з яким рендерилась сторінка. `user` туди кладе контекст-
  процесор `django.contrib.auth.context_processors.auth` (є в
  `settings.TEMPLATES` за замовчуванням). Перевіряємо, що сторінка
  показує **саме того**, хто увійшов, а не когось іншого — захист від
  помилки «бачу чужий кабінет». Моделі порівнюються `==` **за `pk`**.
- `response.context` є лише коли в'юха рендерить **шаблон** (`render`);
  у `JsonResponse` чи редиректа він `None`.
- **Парний тест — не увійшов**: `@login_required` віддає **302** на
  `settings.LOGIN_URL` (за замовчуванням `/accounts/login/`).
  `response.url` — заголовок `Location`:

  ```text
  /accounts/login/?next=/accounts/dashboard/
  ```

  `?next=...` — куди повернути після входу. Тому `in`, а не `==`.
- Позитивний + негативний сценарій однієї в'юхи — класична пара: доступ
  є, де треба, і **нема**, де не треба.

**Пастка:** сторінки `/accounts/login/` у проєкті **нема** (маршрутів
входу не підключали) — тест перевіряє лише **адресу редиректу**, а не що
за нею щось відкривається. Перейди браузер туди — 404. Тест на «логін
відкривається» поки нема.

```text
test_models.py::TestUserModel::test_user_str_representation PASSED
test_models.py::TestUserModel::test_user_email_normalization PASSED
test_views.py::TestUserDashboardViews::test_dashboard_access_authenticated PASSED
test_views.py::TestUserDashboardViews::test_dashboard_redirect_unauthenticated PASSED
test_forms.py::TestUserRegistrationForm::test_form_valid_data PASSED
test_forms.py::TestUserRegistrationForm::test_form_invalid_username_constrains_admin PASSED
6 passed
```

### 4.13. Сервіс з зовнішнім API і мок `requests.post` (скриншот 20:50)

Викладач додав `accounts/services.py` і `accounts/tests/test_services.py`.

**Тест — точно як у викладача:**

```python
from accounts.services import send_welcome_email


def test_send_welcome_email_success(mocker):
    mock_post = mocker.patch('accounts.services.requests.post')
    mock_post.return_value.status_code = 200
    result = send_welcome_email("test@example.com")
    assert result is True
    mock_post.assert_called_once()
    _, kwargs = mock_post.call_args
    assert kwargs['data']['to'] == "test@example.com"
```

**`services.py` у кадрі не видно** — відновили за тестом і за звітом
покриття викладача (`accounts\services.py  4  0  100%` — 4 оператори):

```python
import requests


def send_welcome_email(email):
    response = requests.post("https://api.example.com/send-email", data={"to": email}, timeout=10)
    return response.status_code == 200
```

(Адреса — вигадана; `timeout=10` — наше: без нього `requests` чекає
відповіді **вічно**, і в'юха зависне разом із сервісом листів.)

**Розбір тесту рядок за рядком:**

- **`def test_...(mocker)`** — без класу і без `django_db`: сервіс у
  базу не ходить → чистий unit-тест. `mocker` — фікстура `pytest-mock`
  (5.4).
- **`mocker.patch('accounts.services.requests.post')`** — підмінили
  `post` **на час цього тесту**. Шлях — через модуль, **де викликають**
  (5.3): `services.py` робить `import requests` і звертається
  `requests.post(...)`. Реального HTTP-запиту **нема**.
- **`mock_post.return_value.status_code = 200`** — `requests.post(...)`
  повертає `response`; `return_value` — це і є той «response». Задали
  йому `status_code`. Решта атрибутів (`.json()`, `.text`) — теж
  існують, бо це `MagicMock`.
- **`assert result is True`** — наша логіка: 200 → `True`.
- **`assert_called_once()`** — запит пішов **рівно один раз** (не 0 і не
  два — захист від дублів листа).
- **`_, kwargs = mock_post.call_args`** — `call_args` розпаковується в
  `(args, kwargs)`: позиційні аргументи (`_` — не потрібні, там URL) і
  іменовані. Перевіряємо, що **в тілі запиту** правильний адресат:
  `kwargs['data']['to']`.
- Це перевірка «**як наш код говорить із зовнішнім світом**»: що
  відправили і як обробили відповідь, — без самого світу.

**Чого бракує (парний негативний тест, як у 4.12):**

```python
def test_send_welcome_email_failure(mocker):
    mock_post = mocker.patch('accounts.services.requests.post')
    mock_post.return_value.status_code = 500
    assert send_welcome_email("test@example.com") is False
```

і `side_effect=requests.ConnectionError` — зараз сервіс у такому
випадку **кидає виняток** далі (нема `try`), тест це б і показав.

**Звіт покриття викладача** (видно в терміналі — запускав з
`--cov` і `term-missing`, тобто `addopts` у `pytest.ini` уже заповнено):

| Файл | У викладача | Що означає |
|---|---|---|
| `accounts\services.py` | 4 / 0 / 100 % | новий сервіс покритий тестом |
| `accounts\views.py` | 1 / 1 / **0 %** | в'юхи в нього **нема** (порожній `views.py` з `startapp`) |
| `accounts\tests\test_views.py` | 17 / 6 / **65 %**, `12-14, 18-20` | обидва тести в'юхи падають на `reverse('dashboard')` (`NoReverseMatch`) — рядки після нього не виконувались |
| `accounts\admin.py` | 0 % | `admin.py` не імпортувався під час тестів (у нас — 100 %, бо адмінка робить `autodiscover`); причину зі скриншота не видно — `models.py` у нього 100 %, тож застосунок, найімовірніше, підключений |
| `manage.py` | 0 % | pytest не запускає `manage.py` — це нормально |

Покриття **тестових файлів** теж корисне: рядки тесту, які не
виконались, = тест упав посередині.

**У нас** (`pytest --cov=. --cov-report=term-missing`) — `7 passed`,
усе в `accounts` 100 %, разом 86 % (не покриті лише `manage.py`,
`asgi.py`, `wsgi.py` — їх тести й не запускають). Зазвичай їх
виключають у `.coveragerc` (`omit = manage.py, */asgi.py, */wsgi.py,
*/migrations/*`).

**Справжній `services.py` викладача (скриншот 20:54)** — замінили наш
відновлений варіант:

```python
import requests


def send_welcome_email(email):
    response = requests.post(
        "https://api.mailgun.net/v3/send/",
        data={"to": email, "subject": "Welcome!", "text": "Welcome back!"},
    )
    return response.status_code == 200
```

(Сіре `url:` перед адресою на скриншоті — **підказка PyCharm** з іменем
параметра (inlay hint), у коді його нема.)

- Тест з моком **не змінився і проходить** (`7 passed`): він перевіряє
  лише `data['to']` і обробку `status_code`, адреса й тема йому байдужі.
- **Mailgun** — реальний сервіс розсилки листів через HTTP API. Але
  цей виклик у житті **не спрацює**, і тест з моком цього не покаже
  (пастка «мок не схожий на оригінал», 5.7):
  - нема **ключа**: Mailgun вимагає `auth=("api", MAILGUN_API_KEY)` →
    без нього `401 Unauthorized`;
  - адреса має бути `https://api.mailgun.net/v3/<ваш-домен>/messages`,
    а не `/v3/send/` → `404`;
  - обов'язкове поле `from` (від кого).
- Нема `timeout` — якщо Mailgun не відповідає, запит висить **без
  кінця** разом з в'юхою.
- Помилка мережі (`requests.ConnectionError`) не ловиться — вилетить
  у в'юху як 500.
- Текст «Welcome back!» (з поверненням) для **вітального** листа після
  реєстрації — дрібниця, але дивно.

Ключ — **тільки з оточення** (`os.environ["MAILGUN_API_KEY"]`), не в
коді (урок 23, 8.2). Код викладача не правили.

**HTML-звіт покриття** — у дереві проєкту викладача з'явилась папка
`htmlcov/` (`index.html`, `z_..._test_views_py.html` …): він запустив
`pytest --cov=accounts --cov-report=html`. Відкрити `htmlcov/index.html`
у браузері — таблиця файлів, клік по файлу — код з **підсвіченими**
рядками: зелені виконались, червоні — ні. Coverage сам кладе в
`htmlcov/` файл `.gitignore` з `*` — у git папка не потрапить.

### 4.14. Як запускати тести pytest

**Терміналом** (PowerShell у PyCharm/VS Code), з папки, де `pytest.ini`:

```powershell
cd "D:\PY\Урок 24\практика\my_django_project"
D:\PY\.venv\Scripts\Activate.ps1        # або одразу: D:\PY\.venv\Scripts\python.exe -m pytest

pytest                                   # усі тести
pytest -v                                # ім'я кожного тесту + PASSED/FAILED
pytest accounts/tests/test_services.py   # один файл
pytest accounts/tests/test_views.py::TestUserDashboardViews::test_dashboard_redirect_unauthenticated
pytest -k email                          # лише тести, де в імені є "email"
pytest -x                                # зупинитись на першому падінні
pytest --lf                              # лише ті, що впали минулого разу (last failed)
pytest --cov=accounts --cov-report=term-missing    # з покриттям, як у викладача
pytest --cov=accounts --cov-report=html            # htmlcov/index.html
```

- Запускати **з кореня проєкту** (де `pytest.ini` і `manage.py`) — інакше
  pytest не знайде `pytest.ini`, і `DJANGO_SETTINGS_MODULE` не
  підхопиться.
- `pytest` = `python -m pytest`; другий варіант надійніший — точно бере
  pytest з **того** venv, чий `python`.
- `manage.py test` ці тести **не запустить** (функції `def test_...` і
  класи без `TestCase` він не бачить).
- Помилка `Activate.ps1 cannot be loaded because running scripts is
  disabled` — один раз: `Set-ExecutionPolicy -Scope CurrentUser
  RemoteSigned`.

**Кнопкою ▶ біля тесту:**

- **PyCharm:** Settings → Tools → Python Integrated Tools → **Default
  test runner = pytest**; інтерпретатор проєкту — `D:\PY\.venv`. Тоді
  зелений трикутник біля `def test_...`/`class Test...` (як у викладача
  на скриншотах) запускає один тест або клас.
- **VS Code:** Ctrl+Shift+P → *Python: Select Interpreter* →
  `D:\PY\.venv`; далі *Python: Configure Tests* → **pytest** → папка
  `Урок 24/практика/my_django_project`. З'явиться вкладка «Testing»
  (колба) і ▶ над кожним тестом. Оскільки `d:\PY` — корінь
  робочої області, а `pytest.ini` лежить глибше, у
  `.vscode/settings.json` вказують:
  `"python.testing.cwd": "${workspaceFolder}/Урок 24/практика/my_django_project"`.

### 4.15. DRF і JWT у залежностях (скриншот 20:58)

```text
pytest==8.3.2
pytest-django==4.8.0
factory-boy==3.3.1
pytest-cov==5.0.0
pytest-mock==3.14.0
djangorestframework==3.15.2
djangorestframework-simplejwt==5.3.1
```

| Пакет | Що це |
|---|---|
| `djangorestframework` (DRF) | API поверх Django: серіалізатори (модель ↔ JSON), `APIView`/`ViewSet`, права доступу; для тестів — **`APIClient`** (`rest_framework.test`), який шле й читає JSON (`client.post(url, data, format="json")`, `response.data`) |
| `djangorestframework-simplejwt` | вхід за **JWT-токеном**: `POST /api/token/` з логіном і паролем → `{"access": "...", "refresh": "..."}`; далі кожен запит з заголовком `Authorization: Bearer <access>`. Сесій і cookies нема — так працюють мобільні застосунки й фронтенд на React |

Найімовірніше, далі — **тести API**: отримати токен, звернутися до
захищеного ендпоінта з токеном (200) і без нього (401). У тестах токен
можна не отримувати через `/api/token/`, а зробити одразу:
`RefreshToken.for_user(user).access_token` або
`api_client.force_authenticate(user=user)` (аналог `force_login`, 4.10).

- **Не та папка:** DRF і SimpleJWT — залежності **самого застосунку**
  (без них сайт не запуститься на сервері), їм місце в
  `requirements.txt`, а не в `requirements.dev.txt` (там — лише
  інструменти розробника, 4.1). На продакшні ставлять тільки
  `requirements.txt` → `ModuleNotFoundError: No module named
  'rest_framework'`. Звично: `requirements.dev.txt` починається з
  `-r requirements.txt` і додає тестові пакети.
- **Сумісність:** DRF 3.15.2 офіційно підтримує Django до 5.1, у нас
  Django 6.1.1. Поставилось, імпорти (`APIClient`, `RefreshToken`)
  працюють, 7 тестів зелені — далі побачимо на ділі. `PyJWT 2.15.1` уже
  був (залежність з попередніх уроків).
- У викладача (скриншот 21:01) `pip install -r requirements.dev.txt`
  поставив ті самі `djangorestframework-3.15.2`,
  `djangorestframework-simplejwt-5.3.1` і **`pyjwt-2.15.1`** — бібліотеку,
  яка власне кодує/перевіряє JWT (SimpleJWT — обгортка над нею для DRF).
  `sqlparse`, `tzdata` — «already satisfied»: залежності Django, вже були.
- Щоб DRF запрацював, треба ще `'rest_framework'` (і для токенів
  `'rest_framework_simplejwt'` за бажанням) в `INSTALLED_APPS` і
  `REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": [...JWTAuthentication]}`
  у `settings.py` — чекаємо, як зробить викладач.

### 4.16. `rest_framework` в `INSTALLED_APPS`, `serializers.py` (скриншот 21:00)

```python
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'rest_'          # набирає → 'rest_framework'
]
```

- **`'rest_framework'`** — підключає DRF як застосунок: його шаблони
  (сторінка «Browsable API» у браузері), статика, команди. Без цього
  рядка імпорт `rest_framework` працює, але сторінки DRF не рендеряться
  (`TemplateDoesNotExist: rest_framework/api.html`).
- PyCharm підказує `restaurant_system` — це **папка** з іншого
  проєкту/робочої області викладача, не те, що потрібно (автодоповнення
  не розуміє, що тут рядок з іменем застосунку).
- У `accounts/` з'явився **`serializers.py`** — вміст поки не видно.
  Серіалізатор DRF ≈ `ModelForm` для JSON: перевіряє вхідні дані і
  перетворює модель ↔ словник. Створили порожній файл.

**Розгадка з 4.13:** у викладача в `INSTALLED_APPS` **нема
`django.contrib.admin`** — тому в його звіті `admin.py` покритий на 0 %:
адмінки нема, `autodiscover()` не запускається і `accounts/admin.py`
ніхто не імпортує. У нас адмінка підключена (і `path('admin/', ...)` в
`urls.py`) — лишили: без неї довелося б прибирати й маршрут, інакше
`ImproperlyConfigured`/помилка імпорту.

У нас: `'rest_framework'` додано, `manage.py check` — без помилок,
`7 passed` (DRF 3.15.2 + Django 6.1.1 поки уживаються).

### 4.17. `accounts/serializers.py` — серіалізатор DRF (скриншот 21:05)

```python
from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def validate_email(self, value):
        if not value.endswith("@company.com"):
            raise serializers.ValidationError("Дозволені лише корпоративні email-адреси")
```

**Що це.** Серіалізатор — «`ModelForm` для JSON»:

| Форма Django (урок 12) | Серіалізатор DRF |
|---|---|
| `forms.ModelForm` | `serializers.ModelSerializer` |
| `class Meta: model, fields` | те саме |
| `clean_email(self)` → `self.cleaned_data["email"]` | `validate_email(self, value)` — значення приходить **аргументом** |
| `forms.ValidationError` | `serializers.ValidationError` |
| `form.is_valid()`, `form.cleaned_data`, `form.errors` | `s.is_valid()`, `s.validated_data`, `s.errors` |
| `form.save()` | `s.save()` → `create()` / `update()` |
| дані з `request.POST` | дані з JSON (`request.data`) |

- `UserUpdateSerializer` — **оновлення профілю**: лише ім'я, прізвище,
  email (пароль, `is_staff` змінити через нього не можна — їх нема у
  `fields`; це і є захист).
- `validate_email` — бізнес-правило «тільки корпоративна пошта
  `@company.com`».

**Перевірили вручну (`is_valid()`):**

| email | `is_valid()` | Результат |
|---|---|---|
| `ihor@company.com` | `True` | `validated_data['email']` = **`None`** ✘ |
| `ihor@gmail.com` | `False` | «Дозволені лише корпоративні email-адреси» ✔ |
| `Ihor@Company.com` | `False` | відмова — `endswith` чутливий до регістру |
| `x@mycompany.com` | `False` | ✔ правильно — `@` у шаблоні рятує від «mycompany» |

**Помилка: нема `return value`.** `validate_<поле>` у DRF (як
`clean_<поле>` у формах, 4.8) **мусить повернути значення** — те, що
повернули, і кладеться у `validated_data`. Функція без `return`
повертає `None` → **правильний** email стирається. Далі `s.save()`:

- у нас — `User.save()` робить `self.email.lower()` →
  `AttributeError: 'NoneType' object has no attribute 'lower'`;
- без нашого `save()` — `IntegrityError: NOT NULL constraint failed:
  accounts_user.email` (поле `email` у `AbstractUser` — `blank=True`,
  але не `null=True`).

Тобто перевірка «пропускає» хороші адреси і ламає збереження — а
погані відсікає правильно. Саме те, що мають зловити тести: тест
«валідний email → `is_valid()` is True» **пройде**, і лише перевірка
`validated_data["email"] == ...` або `save()` покаже помилку. Ще один
аргумент перевіряти **результат**, а не лише `True/False`.

Правильно:

```python
    def validate_email(self, value):
        if not value.lower().endswith("@company.com"):
            raise serializers.ValidationError("Дозволені лише корпоративні email-адреси")
        return value
```

(Жовте `⚠1` у PyCharm на скриншоті — найімовірніше, саме про це:
функція не завжди повертає значення.) Код викладача поки не правили —
чекаємо тести.

### 4.18. `accounts/tests/test_serializers.py` (скриншот 21:09, у процесі)

```python
import pytest
from accounts.serializers import UserUpdateSerializer


@pytest.mark.django_db
class TestUserUpdateSerializer:
    def test_serializer_valid_data(self):
        data = {
            "first_name": "Іван",
            "last_name": "Довженко",
            "email": "ivan.d@company.cp",     # курсор після «cp» — ще набирає, мабуть «com»
        }
```

- **`@pytest.mark.django_db` тут потрібен?** Для `is_valid()` — ні:
  `ModelSerializer` у базу не ходить, поки нема `unique`-полів у `fields`
  (у `first_name`, `last_name`, `email` їх нема). Але якщо тест
  зробить `serializer.save()` — потрібна. Маркер «на всяк випадок» не
  шкодить, лише трохи сповільнює.
- `data` — те, що прийшло б JSON-ом у `request.data`. Далі буде
  `serializer = UserUpdateSerializer(data=data)` і
  `assert serializer.is_valid()`.
- Кирилиця в іменах — нормально: `CharField` зберігає Unicode.
- **Чого чекати (4.17):** з `@company.com` тест `is_valid() is True`
  **пройде**, хоча `validated_data["email"]` буде `None` (нема
  `return value`). Помилку покаже лише перевірка
  `serializer.validated_data["email"] == "ivan.d@company.com"` або
  `save()`. Якщо ж лишиться `company.cp` — `is_valid()` → `False` (не
  корпоративна адреса).
- Поки тест без `assert` → `8 passed` (пастка 4.6).

**Дописані тести (скриншот 21:12):**

```python
    def test_serializer_valid_data(self):
        data = {..., "email": "ivan.d@company.com"}
        serializer = UserUpdateSerializer(data=data)
        assert serializer.is_valid() is True
        assert serializer.validated_data['email'] == "ivan.d@company.com"

    def test_serializer_invalid_corporate_email(self):
        data = {..., "email": "ivan.d@gmail.com"}
        serializer = UserUpdateSerializer(data=data)
        assert serializer.is_valid() is False
        assert "email" in serializer.errors
        assert "Дозволені лише корпоративні email-адреси" == "ivan.d@company.com"   # ще правка
```

Рядок 26 — викладач скопіював рядок 15 і саме його переробляє (курсор
після «адреси»); найімовірніше, буде
`... in serializer.errors["email"]`.

**Запуск — `2 failed`:**

```text
test_serializer_valid_data:
E  AssertionError: assert None == 'ivan.d@company.com'        ← рядок 15

test_serializer_invalid_corporate_email:
E  AssertionError: assert 'Дозволені ли... email-адреси' == 'ivan.d@company.com'   ← рядок 26
```

- **Перший тест зловив помилку з 4.17.** `is_valid() is True` пройшов
  (рядок 14), а `validated_data['email']` — `None`, бо `validate_email`
  без `return value`. Саме тому викладач перевіряє **значення**, а не
  лише `True` — інакше помилка дійшла б до `save()`.
- Другий падає на недописаному рядку: порівнюються дві різні
  константи — такий `assert` завжди `False`, хоч би що робив код.
  (Перші два `assert` цього тесту пройшли: gmail відсікається.)

Що виправить обидва: у серіалізаторі `return value`, у тесті —
`assert "Дозволені лише корпоративні email-адреси" in serializer.errors["email"]`.
`serializer.errors["email"]` — список `ErrorDetail`; `ErrorDetail` —
підклас `str`, тому `"текст" in [...]` порівнює як рядки (як `ErrorList`
у формі, 4.9).

### 4.19. `accounts/tests/conftest.py` — свої фікстури (скриншот, у процесі)

```python
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from accounts.tests.factories import UserFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def authenticated_api_client(api_client):
    user = UserFactory()         # сіре на скриншоті — підказка PyCharm «Tab to complete»
```

**Фікстура** — функція з `@pytest.fixture`, яка **готує щось для
тесту**. Тест просить її **іменем параметра**:
`def test_x(api_client): ...` — pytest сам викличе `api_client()` і
передасть результат. Як `setUp` (розділ 1), але:

- кожен тест бере **лише потрібне**, а не все з `setUp`;
- фікстура може просити **іншу фікстуру** —
  `authenticated_api_client(api_client)`: спершу pytest зробить
  `api_client`, потім передасть його сюди (ланцюжок залежностей);
- з `conftest.py` фікстури видно **всім тестам цієї папки і нижче**
  без `import` (тому `conftest.py` — спеціальне ім'я, розділ 4);
- нова фікстура — **на кожен тест** (за замовчуванням `scope="function"`),
  тож тести не діляться станом.

Переглянути доступні фікстури: `pytest --fixtures accounts/tests` — у
списку з'явились `api_client` і `authenticated_api_client` («no
docstring available» — без docstring, тому опису нема).

- **`APIClient`** (DRF) — як тестовий `client` Django (4.10), але для
  API: `api_client.post(url, {...}, format="json")` шле JSON, а
  `response.data` — уже розібраний словник. Ще вміє
  `force_authenticate(user=...)` і `credentials(HTTP_AUTHORIZATION=...)`.
- **`RefreshToken`** (SimpleJWT) — поки сірий (не використаний).
  Найімовірніше далі:

  ```python
      refresh = RefreshToken.for_user(user)
      api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
      return api_client
  ```

  `RefreshToken.for_user(user)` — видати токени **без** логіну й пароля;
  `.access_token` — короткоживучий токен для запитів;
  `credentials(...)` — додавати заголовок `Authorization: Bearer ...` до
  **кожного** наступного запиту цього клієнта.
- **Пастка:** фікстура створює користувача (`UserFactory()` → база), тож
  тест, який її бере, мусить мати `@pytest.mark.django_db` — інакше
  `RuntimeError: Database access not allowed`. Маркер ставлять на тест,
  не на фікстуру.
- Поки фікстура нічого не повертає (`None`) — тест, що її візьме,
  отримає `None` замість клієнта.

Запуск: `2 failed, 7 passed` — падають ті самі два тести серіалізатора
(4.18); новий `conftest.py` нічого не зламав.

**Дописана фікстура (скриншот 21:19):**

```python
@pytest.fixture
def authenticated_api_client(api_client):
    user = UserFactory()
    refresh = RefreshToken.for_user(user)
    api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
    api_client.user = user
    return api_client
```

По рядках:

1. `UserFactory()` — новий користувач у тестовій базі.
2. `RefreshToken.for_user(user)` — видати пару токенів **без** логіну й
   пароля (у тесті нам не потрібно перевіряти вхід — це окремий тест).
   `refresh` — довгоживучий (за замовчуванням 1 день), `refresh.access_token` —
   короткоживучий (5 хв), саме ним ходять до API.
3. `credentials(HTTP_AUTHORIZATION=f'Bearer {...}')` — **запам'ятати
   заголовок** для всіх наступних запитів цього клієнта.
   `HTTP_AUTHORIZATION` — так заголовок `Authorization` називається в
   `request.META` Django (префікс `HTTP_`, великі літери).
4. `api_client.user = user` — **свій атрибут** на об'єкті клієнта
   (Python це дозволяє). У `APIClient` такого поля нема; викладач
   «причепив» користувача, щоб тест міг звіритися:
   `assert response.data["email"] == authenticated_api_client.user.email`.
   Інакше фікстура повертала б лише клієнта, і тест не знав би, **хто**
   увійшов. Альтернатива — окрема фікстура `user` і
   `authenticated_api_client(api_client, user)`.
5. `return api_client` — тест отримує готового клієнта з токеном.

`api_client` — «3 usages»: фікстуру вже використовують у тестах, яких
ще не бачили.

**Перевірили (тимчасовим тестом, потім видалили):** заголовок
`Bearer eyJhbGciOiJIUzI1NiIsInR...` справжній — `JWTAuthentication`
DRF розбирає його і знаходить **того самого** користувача
(`user0`, `user_id: 1`). Тобто з DRF 3.15.2 / SimpleJWT 5.3.1 на
Django 6.1.1 токени працюють.

Порівняння способів «увійти» в тесті:

| Спосіб | Що робить | Коли |
|---|---|---|
| `client.force_login(user)` (4.10) | сесія Django | звичайні в'юхи з шаблонами |
| `api_client.force_authenticate(user=user)` | DRF просто вважає запит автентифікованим, **без токена** | API, коли спосіб входу не важливий |
| `credentials(HTTP_AUTHORIZATION="Bearer ...")` (викладач) | справжній JWT у заголовку | коли треба перевірити, що **саме JWT** приймається (налаштування `DEFAULT_AUTHENTICATION_CLASSES`) |

Варіант викладача — найближчий до того, як ходить справжній фронтенд.
**Але:** щоб API його прийняв, у `settings.py` має бути
`REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES":
["rest_framework_simplejwt.authentication.JWTAuthentication"]}` — поки
нема, за замовчуванням DRF знає лише сесію і Basic, і заголовок
`Bearer` проігнорує → 401/403.

---

## 5. Моки (mock) — підробки для тестів

### 5.1. Що це

**Мок** — **об'єкт-підробка**, який підставляють у тест **замість
справжньої залежності**: платіжного сервісу, пошти, Redis, зовнішнього
API, часу, випадкових чисел. Він:

1. **відповідає**, що скажемо (`return_value`), або **кидає** помилку
   (`side_effect`);
2. **запам'ятовує**, як його викликали (`call_args`, `call_count`) — і
   це можна перевірити.

Аналогія — **манекен для краш-тесту**: машину перевіряють не на живій
людині, але манекен записує, які удари отримав.

**Навіщо:**

| Без мока | З моком |
|---|---|
| тест реально знімає гроші в Stripe | Stripe не викликається, гроші цілі |
| потрібна мережа, ключі, Redis у Docker | тест працює будь-де, в CI |
| SMTP відповідає 5 с — тест повільний | мілісекунди |
| як перевірити «а якщо Stripe впав»? | `side_effect=Exception(...)` — падає на замовлення |
| результат залежить від часу/випадку | `now()` і `random` підмінені — стабільно |

**Правило:** мокати **зовнішнє** (мережа, гроші, пошта, час), а **не**
свій код, який і тестуємо. Замокаєш усе — тест перевіряє лише сам себе.

### 5.2. `Mock` — основні вміння (перевірено на Python 3.12)

```python
from unittest.mock import Mock

m = Mock()
m.anything.deep(5)                     # → <Mock name='mock.anything.deep()'> — будь-який атрибут «є»

m.charge.return_value = {"id": "ch_1"}
m.charge(100, currency="uah")          # → {'id': 'ch_1'}
m.charge.assert_called_once_with(100, currency="uah")   # ✔ (інакше AssertionError)
m.charge.call_count                    # → 1
m.charge.call_args                     # → call(100, currency='uah')

m.fail.side_effect = ConnectionError("no net")
m.fail()                               # → ConnectionError: no net

m.seq.side_effect = [1, 2]
m.seq(), m.seq()                       # → 1, 2 — по черзі
```

| Що | Навіщо |
|---|---|
| `return_value` | що поверне виклик |
| `side_effect = Exception(...)` | виклик кидає виняток — тестуємо гілку `except` |
| `side_effect = [..]` | різні відповіді на 1-й, 2-й виклик («впав, потім вийшло») |
| `side_effect = функція` | відповідь залежить від аргументів |
| `assert_called_once_with(...)` | викликали рівно раз і саме з цими аргументами |
| `assert_not_called()` | **не** викликали (напр., лист не пішов при помилці) |
| `call_args`, `call_args_list`, `call_count` | подивитися виклики вручну |

- **`MagicMock`** — `Mock` + «магічні» методи (`len()`, `iter`, `with`,
  `[]`): `len(MagicMock())` → `0`, `list(MagicMock())` → `[]`. Потрібен,
  коли код робить `with conn.pipeline() as pipe:` (Redis, урок 23).
- **`spec`** — мок знає лише справжні атрибути: `Mock(spec=["charge"]).chrge()`
  → `AttributeError: Mock object has no attribute 'chrge'`. Без `spec`
  опечатка в коді **пройшла б тест**. Ще краще `autospec=True` у `patch` —
  перевіряє і кількість аргументів.
- Опечатки в самих **перевірках** (`m.assret_called_once()`,
  `m.called_once_with(...)`) Python 3.12 ловить сам:
  `AttributeError: 'called_once_with' is not a valid assertion ... Did you
  mean: 'assert_called_once_with'?` (у старих версіях частина таких
  рядків мовчки «проходила» — тест нічого не перевіряв).

### 5.3. `patch` — підмінити на час тесту

Мок мало створити — його треба **підставити** туди, звідки код бере
залежність. `patch("шлях.до.імені")` на час тесту замінює ім'я моком і
**сам повертає** справжнє після тесту.

```python
from unittest.mock import patch

# як декоратор — мок приходить аргументом
@patch("orders.utils.send_mail")
def test_text(self, send_mail):
    ...

# як with — підміна лише всередині блоку
with patch("orders.views.stripe.checkout.Session.create", return_value=session) as create:
    response = self.client.post(url)
create.assert_called_once()
```

**Головна пастка — де патчити.** Патчити **там, де ім'я
використовують**, а не там, де його оголошено:

```python
# orders/utils.py
from django.core.mail import send_mail     # utils отримав СВОЄ посилання на функцію
```

- `patch("django.core.mail.send_mail")` — ✘ підмінили оригінал, а
  `utils.py` тримає старе посилання → лист «справжній».
- `patch("orders.utils.send_mail")` — ✔ підмінили ім'я в модулі, де
  його викликають.

Якщо ж у коді `import stripe` і виклик `stripe.checkout.Session.create(...)` —
патчимо атрибут модуля (`"orders.views.stripe.checkout.Session.create"`),
бо ім'я шукається через `stripe.` у момент виклику.

### 5.4. `pytest-mock` — фікстура `mocker` (пакет викладача)

Те саме, що `patch`, але без декораторів і `with` — підміна знімається
сама після тесту:

```python
def test_email_error(mocker):
    send_mail = mocker.patch("orders.utils.send_mail", side_effect=SMTPException("down"))
    assert send_order_confirmation_email(order) is False
    send_mail.assert_called_once()


def test_spy(mocker):
    spy = mocker.spy(Cart, "add")       # справжній метод працює, виклики записуються
    ...
    spy.assert_called_once()
```

### 5.5. Де ми вже мокали

| Урок / файл | Що підмінено | Чим |
|---|---|---|
| 22–23, `orders/test_payments.py` | `stripe.checkout.Session.create`, `stripe.Webhook.construct_event` | `patch(..., return_value=...)` / `side_effect=ValueError` |
| 23, `catalog/test_tasks.py` | Redis (`get_redis_connection`) | `@patch` + `MagicMock` (бо `pipeline()` у `with`) |
| 24, `orders/test_unit.py` | `send_mail` + замовлення-підробка | `@patch(..., side_effect=SMTPException)`, `Mock(id=7, ...)` |
| 24, `orders/test_integration.py` | Stripe у наскрізному сценарії | `patch` — решта справжня |

### 5.6. Родичі мока (test doubles)

| Термін | Що робить | Приклад у нас |
|---|---|---|
| **Dummy** | лише заповнює параметр, не використовується | `None` замість непотрібного аргументу |
| **Stub** (заглушка) | повертає заготовлену відповідь, нічого не перевіряє | `patch(..., return_value=session)` |
| **Fake** (спрощена справжня реалізація) | працює по-справжньому, але просто | `locmem`-пошта (`mail.outbox`), SQLite у пам'яті, наш FakePay |
| **Spy** | справжній код + запис викликів | `mocker.spy` |
| **Mock** | підробка + **перевірка викликів** | `assert_called_once_with(...)` |

У Python `Mock` уміє бути всім цим; «мок» кажуть про будь-яку з ролей.

### 5.7. Пастки

- **Перемокали** — тест перевіряє моки, а не код (усе зелене, сайт не
  працює). Для цього й потрібні integration-тести (1.5).
- **Мок не схожий на оригінал** — Stripe змінив відповідь, мок старий →
  тести зелені, прод падає. Ліки: `spec`/`autospec`, контрактні тести
  (2.6), хоч один живий прогін (як Redis у Docker в уроці 23).
- **Не той шлях у `patch`** (5.3) — найчастіша помилка.
- Мок без жодного `assert_called...` — лише заглушка; іноді цього досить,
  іноді тест нічого не каже.

### 5.8. Як у 1С

| Python | 1С |
|---|---|
| `Mock` / `patch` | **Мокито** в YAxUnit: `Мокито.Обучение(Модуль).Когда(...).Вернуть(...)` |
| `assert_called_once_with` | `Мокито.Проверить(Модуль)...` — перевірка кількості викликів |
| підміна на час тесту | розширення з `&Вместо` у тестовій базі |
| fake-пошта, fake-платіжка | тестова обробка-заглушка замість HTTP-сервісу банку |

### 5.9. Питання для самоперевірки

1. Що таке мок і навіщо він? Що **не** варто мокати?
2. Чим `return_value` відрізняється від `side_effect`?
3. Чому `patch("orders.utils.send_mail")`, а не `patch("django.core.mail.send_mail")`?
4. Навіщо `spec` / `autospec`?
5. Коли потрібен `MagicMock` замість `Mock`?
6. Чим stub відрізняється від mock, а fake — від stub?
7. Як перемокані тести можуть бути зеленими при зламаному сайті?

---

## 6. Гринлети (greenlet) у Python

### 6.1. Що це

**Гринлет** («зелений потік», green thread) — **легка функція, яку
можна поставити на паузу і продовжити**, з перемиканням **вручну**, в
**одному** потоці ОС. Бібліотека `greenlet` (C-розширення, не входить у
стандартну бібліотеку; у нас 3.5.5 — встановилась як залежність
SQLAlchemy).

- **Не потік ОС:** нема паралельності, нема GIL-боротьби — у кожен
  момент виконується рівно один гринлет; тисячі гринлетів коштують
  кілька КБ кожен.
- **Кооперативна багатозадачність:** гринлет сам віддає керування
  (`switch()`), ніхто його не перериває посеред рядка.
- Те саме, що корутини `asyncio` (урок 23), але **без `async`/`await`**:
  перемикатися можна з глибини звичайної функції.

### 6.2. Голий `greenlet` — перемикання вручну (перевірено)

```python
from greenlet import greenlet


def ping():
    print("ping 1")
    pong_g.switch()          # пауза тут → перейти в pong
    print("ping 2")
    pong_g.switch()


def pong():
    print("  pong 1")
    ping_g.switch()          # пауза тут → назад у ping
    print("  pong 2")


ping_g = greenlet(ping)
pong_g = greenlet(pong)
ping_g.switch()
print("main: done", ping_g.dead, pong_g.dead)
```

```text
ping 1
  pong 1
ping 2
  pong 2
main: done False True
```

- `greenlet(функція)` — створити (ще не запущено); `.switch()` —
  запустити або **продовжити з місця паузи**.
- **Пастка, видна у виводі:** `ping_g.dead` — `False`. `pong`
  закінчився і повернув керування **батьку** (головному коду, де його
  створили), а не тому, хто перемкнув. `ping` так і завис після
  другого `switch()` назавжди. Ручне перемикання — легко загубити
  гринлет; тому напряму `greenlet` майже не пишуть.

### 6.3. `gevent` — гринлети + автоматичне перемикання (перевірено)

`gevent` (встановили 26.9.0) бере гринлети і **сам** перемикає їх, коли
код чекає на мережу/диск/`sleep`. Головний трюк — **monkey patching**:
підмінити стандартні `time.sleep`, `socket`, `ssl` на «зелені» версії.

```python
from gevent import monkey
monkey.patch_all()           # ПЕРШИМ рядком, до всіх інших імпортів

import time

import gevent


def task(name, seconds):
    print(f"{name}: start")
    time.sleep(seconds)      # звичайний sleep — але вже підмінений: віддає керування іншим
    print(f"{name}: end after {seconds}s")
    return name


start = time.perf_counter()
jobs = [gevent.spawn(task, f"t{i}", 1) for i in range(5)]
gevent.joinall(jobs)
print("results:", [j.value for j in jobs])
print(f"total: {time.perf_counter() - start:.2f}s")
```

```text
t0: start ... t4: start
t0: end after 1s ... t4: end after 1s
results: ['t0', 't1', 't2', 't3', 't4']
total: 1.06s                 ← 5 задач по 1 с — за 1 с, не за 5
```

- `gevent.spawn(f, *args)` — запустити гринлет; `joinall` — дочекатися;
  `.value` — що повернула функція.
- Без `monkey.patch_all()` той самий код ішов би **5 с**: справжній
  `time.sleep` блокує весь потік (урок 23, 1.3).
- `requests`, драйвери баз — **без жодної зміни коду** стають
  неблокуючими, бо під ними підмінений `socket`. У цьому й сила, і
  небезпека: «магія» неявна; C-бібліотеки, які ходять у мережу не через
  Python-`socket`, monkey patching не бачить і блокують усе.

### 6.4. Гринлети проти `asyncio` і потоків

| | Потоки (`threading`) | `asyncio` (урок 23) | Гринлети (`gevent`) |
|---|---|---|---|
| Хто перемикає | ОС, будь-коли | код, на `await` | бібліотека, на I/O (неявно) |
| Синтаксис | звичайний | `async def` / `await` скрізь | звичайний |
| Старий синхронний код | працює | треба переписати / `sync_to_async` | працює після `patch_all()` |
| Видно, де пауза | ні | так — кожен `await` | ні |
| Ціна одиниці | ~МБ стеку | ~КБ | ~КБ |
| Паралельність на CPU | ні (GIL) | ні | ні |

Обидва — `asyncio` і `gevent` — для **I/O-задач** (мережа, база,
файли), а не для обчислень. Для CPU — процеси (`multiprocessing`,
Celery-воркери).

### 6.5. Де трапляється в нашому світі

- **Celery на Windows** (урок 23, 12.5): ми запускали воркер з
  `--pool=solo` (одна задача за раз). Альтернатива —
  `celery -A ecommerce_shop worker --pool=gevent --concurrency=100`:
  сотні задач, що чекають мережу (листи, API), в одному процесі.
  Потрібен `pip install gevent`.
- **Gunicorn**: `gunicorn -k gevent my_django_project.wsgi` — WSGI-Django
  обслуговує тисячі повільних з'єднань без переходу на ASGI.
- **SQLAlchemy async** — усередині використовує `greenlet`, щоб
  синхронний код ORM працював поверх async-драйвера (тому `greenlet` у
  нас і встановився).
- **Playwright** (синхронний API) — теж на гринлетах.
- Django ORM з `gevent`: з'єднання до бази — по одному на гринлет;
  для PostgreSQL потрібен «зелений» драйвер (`psycogreen` для psycopg2)
  і пул з'єднань, інакше база швидко скаже «too many connections».

### 6.6. Як у 1С

Прямого аналога нема: 1С виконує код сеансу в одному потоці, а
очікування — через `Асинх`/`Ждать` (ближче до `asyncio`: пауза видна в
коді). Найближче до гринлетів за ідеєю — **фонові завдання** на сервері
1С, але це окремі потоки/процеси сервера, а не перемикання в одному
потоці.

### 6.7. Питання для самоперевірки

1. Чим гринлет відрізняється від потоку ОС?
2. Чому в прикладі 6.2 `ping_g.dead` — `False`?
3. Що робить `monkey.patch_all()` і чому його пишуть першим рядком?
4. Чим `gevent` відрізняється від `asyncio` — і що краще для старого
   синхронного коду?
5. Чому гринлети не прискорять обчислення (наприклад, підрахунок
   звіту)?
6. Як запустити Celery на Windows не по одній задачі?
