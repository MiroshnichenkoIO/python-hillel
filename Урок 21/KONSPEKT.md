# Урок 21 — Інтеграція платежів та транзакційність

Конспект розібраного. Поповнюється по ходу заняття.

Практика — `Урок 21/практика/` (продовження `ecommerce_shop` з уроку 20).

---

## 0. Повторення уроку 20 — бізнес-логіка e-commerce та кошик

### 0.1. Що ми побудували

```
Category 1───* Product
Customer 1───* Order 1───* OrderItem *───1 Product
Cart (сесія): {product_id: quantity}
```

- три додатки: `catalog` (каталог), `cart` (кошик у сесії), `orders`
  (покупець, замовлення, рядки);
- правила живуть у **моделях і сервісах**, view — тонкі.

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Гроші | `DecimalField`, `Decimal('19.99')` з **рядка**, не `float` |
| Кількість | `PositiveIntegerField` + `MinValueValidator(1)` |
| Один товар — один рядок | `UniqueConstraint(cart, product)` |
| Ціна в замовленні | **знімок** у `OrderItem.price`, не `product.price` |
| Статуси | `TextChoices`: created → paid → shipped → completed / canceled |
| Кошик у сесії | зберігає `product_id: quantity`, ціну беремо з бази |
| Залишок | `F('stock') - qty` — віднімання в базі, без гонки покупців |

### 0.3. Сигнали

`post_save` + `sender=OrderItem` + `if created` → списання `stock`.
Файл `signals.py` оживає лише після імпорту в `AppConfig.ready()`.
Старе місце списання (у `create_order`) прибирають — інакше подвійне.

### 0.4. Перевірка тестами

`TestCase` → окрема тестова база, відкат після кожного тесту.
Підсумок уроку 20: **20 тестів, `OK`** (`test_rollback_on_out_of_stock`,
`test_signals` та ін.).

### 0.5. Питання для самоперевірки

1. Чому ціна в `OrderItem` — окреме поле?
2. Навіщо `if created` у сигналі `post_save`?
3. Що буде, якщо забути `ready()` у `apps.py`? Помилка чи тиша?
4. Чому `F('stock') - n` краще за `product.stock -= n; product.save()`?
5. У `create_order` ми вже згадували `transaction.atomic()` — що саме він
   відкотить, якщо товару не вистачило посеред замовлення?

### 0.6. Місток до уроку 21 — замовлення є, а гроші?

Замовлення створюється зі статусом `created`, а `paid` ми поки ставимо руками
в адмінці. Урок 21 закриває цю дірку:

- **платіжний провайдер** (Stripe / LiqPay / WayForPay / Monobank): як
  сайт передає покупця на сторінку оплати й дізнається, що гроші прийшли;
- **webhook / callback** — провайдер сам стукає на наш URL; перевірка
  підпису, ідемпотентність (повторний виклик не має оплатити двічі);
- **транзакційність**: `transaction.atomic()` докладно, `on_commit`,
  `select_for_update`, рівні ізоляції — щоб статус, залишок і платіж не
  розійшлись.

Як у 1С: `atomic` — це `НачатьТранзакцию()` / `ЗафиксироватьТранзакцию()`
/ `ОтменитьТранзакцию()`; webhook — обмін з зовнішньою системою, де
повторне повідомлення не має задвоїти документ.

---

## 1. Транзакції

Транзакція — група операцій з базою, яка виконується **все або нічого**
(A з ACID: atomicity). Гроші й залишок — головний приклад: списали товар,
а замовлення не створилось — база бреше.

Django за замовчуванням працює в **autocommit**: кожен `save()` / `update()`
— це окрема мікротранзакція, що фіксується одразу. Для кількох залежних
записів потрібна одна спільна транзакція.

### 1.1. `transaction.atomic`

```python
@transaction.atomic
def create_order(cart, customer_data, user=None) -> Order:
    ...
```

`orders/services.py` з уроку 20 уже так працює. Що відбувається:

1. вхід у функцію → `BEGIN`;
2. усе проходить → вихід з функції → `COMMIT`;
3. **будь-який виняток** (`OutOfStockError`, `EmptyCartError`) → `ROLLBACK`:
   `Order`, усі створені `OrderItem` і списання `stock` зникають.

Три форми запису: декоратор, контекст `with transaction.atomic():`,
глобально `ATOMIC_REQUESTS = True` у `DATABASES` (кожен запит — у транзакції;
зручно, але тримає з'єднання довше).

**Пастка:** `try/except` потрібен **зовні** `atomic`, а не всередині:

```python
try:
    with transaction.atomic():
        ...            # впало тут
except OutOfStockError:
    ...                # відкат уже відбувся, показуємо повідомлення
```

Якщо проковтнути виняток усередині блоку, Django не дізнається про помилку
і виконає `COMMIT` половини роботи.

Вкладені `atomic` — це **savepoint**: внутрішній блок можна відкотити окремо,
не чіпаючи зовнішній.

### 1.2. `select_for_update` — гонка двох покупців

```python
product = Product.objects.select_for_update().get(pk=row['product'].pk)
if product.stock < row['quantity']:
    raise OutOfStockError(product.name)
```

Сценарій без блокування: на складі 1 шт., двоє одночасно читають `stock = 1`,
обидва проходять перевірку, обидва створюють `OrderItem` → `stock = -1`.

`select_for_update()` блокує рядок `Product` **до кінця транзакції**: другий
покупець чекає, поки перший зробить `COMMIT`, потім читає вже `stock = 0` і
отримує `OutOfStockError`.

- працює **тільки всередині `atomic`** (інакше `TransactionManagementError`);
- у **PostgreSQL** це справжнє блокування рядка; **SQLite** його ігнорує
  (блокує всю базу цілком) — тому гонку видно лише на PostgreSQL (урок 19);
- `F('stock') - n` у сигналі `decrease_stock` — друга половина захисту:
  віднімання робить сама база, а не Python.

Як у 1С: `select_for_update` — керовані блокування (`БлокировкаДанных`
перед читанням залишку), `atomic` — `НачатьТранзакцию` /
`ЗафиксироватьТранзакцию` / `ОтменитьТранзакцию`.

### 1.3. Сигнал і транзакція

`decrease_stock` (`post_save` на `OrderItem`) виконується **всередині**
транзакції, у якій збережено рядок. Тому відкат `create_order` скасує і
списання. Це добре для бази.

### 1.4. `transaction.on_commit` — побічні дії тільки після фіксації

База відкочується, а лист клієнту чи запит до платіжки — ні. Тому
зовнішні дії відкладають до успішного `COMMIT`:

```python
transaction.on_commit(lambda: send_order_email(order.pk))
```

- функція виконається **тільки якщо** транзакція зафіксована; при відкаті —
  ніколи;
- передавайте `pk`, а не об'єкт, і перечитуйте з бази: до моменту виклику
  дані можуть змінитись;
- у `TestCase` (він сам обгорнутий у транзакцію) `on_commit` **не
  спрацьовує** — використовують
  `with self.captureOnCommitCallbacks(execute=True):`.

### 1.5. Словник термінів транзакції

**ACID** — чотири властивості надійної транзакції:

| Літера | Властивість | Приклад |
|---|---|---|
| A | atomicity — усе або нічого | замовлення і списання `stock` разом |
| C | consistency — правила бази не порушені | `stock` не мінусовий, `UniqueConstraint` цілий |
| I | isolation — паралельні транзакції не заважають | покупець Б не бачить половину замовлення А |
| D | durability — після `COMMIT` дані пережили збій | вимкнули живлення — замовлення на місці |

- `BEGIN` — початок, `COMMIT` — зафіксувати, `ROLLBACK` — скасувати все
  з моменту `BEGIN`.
- **Savepoint** — точка збереження всередині транзакції; вкладений `atomic`
  відкочує тільки свій шматок («Ctrl+Z» до певного місця).
- **Autocommit** — режим Django за замовчуванням: кожен `save()`
  фіксується одразу; `atomic` об'єднує кілька операцій в одну.
- **Блокування** — поки транзакція тримає рядок (`select_for_update`),
  інша чекає її `COMMIT`/`ROLLBACK`.
- **Рівні ізоляції**: `read committed` (PostgreSQL за замовчуванням —
  бачиш лише зафіксоване іншими), `serializable` (ніби по черзі, найстрогіший
  і найповільніший). У Django зазвичай достатньо значення за замовчуванням.

Як у 1С: `НачатьТранзакцию` / `ЗафиксироватьТранзакцию` /
`ОтменитьТранзакцию`, блокування — `БлокировкаДанных`.

### 1.6. Питання

1. Що станеться з `Order`, якщо `OutOfStockError` вилетить на другому
   товарі?
2. Чому `try/except` ставлять зовні `atomic`?
3. Навіщо `select_for_update`, якщо вже є перевірка `stock < quantity`?
4. Чому в SQLite гонку не відтворити?
5. Коли використовувати `on_commit`, а коли достатньо сигналу?

---

## 2. Редіректи в оплаті

### 2.1. Post/Redirect/Get (PRG)

У `order_create` (урок 20) після успішного `POST` стоїть
`return redirect('orders:order_detail', pk=order.pk)`. Це патерн **PRG**:

1. `POST` — обробили форму, створили замовлення;
2. `redirect` — відповідь `302` з новою адресою, **без** сторінки;
3. `GET` — браузер сам іде на `/orders/<pk>/` і показує результат.

Навіщо: якщо відповісти сторінкою прямо на `POST`, то F5 (оновити) повторить
`POST` і створить **друге замовлення**. Після редіректу F5 лише повторює
безпечний `GET`. Для оплати це критично — повторний платіж.

Помилки (порожній кошик, немає на складі) редіректом **не** обробляються:
форму показують знову тією ж відповіддю з текстом помилки — користувач не
втрачає введене.

### 2.2. Схема оплати: два редіректи

```
Сайт                  Браузер               Платіжка
 │ POST /orders/create/  │                      │
 │── створити Order (created) ──────────────────│
 │── 302 → URL оплати ──▶│── GET сторінка оплати ▶│
 │                       │   (клієнт вводить картку на їхньому боці)
 │◀──────────── webhook (сервер → сервер): "оплачено" ─│
 │   Order → paid                                │
 │                       │◀── 302 → success_url ─│
 │◀── GET /orders/<pk>/paid/ ────────────────────│
```

- **Редірект 1 (на платіжку):** після `create_order` повертаємо
  `redirect(payment_url)`. Картку вводять на сайті провайдера — наш сервер
  її **не бачить** (менше відповідальності за дані картки).
- **Редірект 2 (назад):** провайдер повертає клієнта на `success_url` або
  `cancel_url`, які ми передали при створенні платежу.
- `redirect()` приймає: об'єкт моделі (`get_absolute_url`), ім'я url
  (`'orders:order_detail'`), повний URL (`'https://pay...'`).
  Зовнішній URL — просто рядок.

### 2.3. Головна пастка: редірект не доводить оплату

`success_url` відкриває **браузер клієнта**. Його можна:

- відкрити вручну, не заплативши (`/orders/5/paid/`);
- не дійти до нього: закрили вкладку, пропав інтернет після списання.

Тому **статус `paid` ставить тільки webhook** (запит від сервера провайдера
з перевіркою підпису), а не сторінка `success`. Сторінка успіху лише
показує поточний статус: «оплата обробляється» або «оплачено».

### 2.4. Безпека редіректів

- `redirect(request.GET['next'])` без перевірки — **open redirect**:
  зловмисник дає посилання на ваш сайт, що веде на фішинг. Перевіряють
  `url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()})`
  з `django.utils.http`.
- `success_url` будуємо через `request.build_absolute_uri(reverse(...))`:
  платіжка вимагає **повну** адресу з доменом.
- `302` — тимчасовий редірект (за замовчуванням, для PRG), `301` —
  постійний (для зміни адрес сайту), не для оплати.
- Редірект із `POST` на зовнішній сайт — завжди `GET` (`302/303`); дані
  картки так не передаються, їх вводять на стороні платіжки.

### 2.5. Що змінимо в проєкті (план)

1. `Order.status`: додати `pending` (чекає оплати), поле з ідентифікатором
   платежу (`payment_id`, унікальне).
2. `order_create` → після `create_order` створити платіж у провайдера й
   `redirect(payment_url)`.
3. View `payment_success` / `payment_cancel` — лише показують статус.
4. View `payment_webhook` (`@csrf_exempt`, `POST`) — перевірка підпису,
   `select_for_update` замовлення, `paid = True` у `atomic`,
   ідемпотентність: повторний webhook нічого не змінює.

### 2.6. Питання

1. Чому після `POST` роблять `redirect`, а не `render`?
2. Чому сторінка `success_url` не може ставити `paid`?
3. Що таке open redirect і як від нього захищатись?
4. Чому `success_url` має бути повною адресою?
5. Що станеться, якщо провайдер надішле той самий webhook двічі?

---

## 3. Ідемпотентність

**Ідемпотентна** операція: повторний виклик з тими самими даними дає той
самий результат, що й перший.

- ідемпотентно: «встановити статус `paid`» (хоч 5 разів — `paid`);
- не ідемпотентно: «додати 100 грн на баланс», «списати 2 шт.» — кожен
  повтор змінює результат.

### 3.1. Навіщо в оплаті

Платіжка надсилає webhook «оплачено». Якщо наш сервер не відповів `200`
вчасно, вона **повторює** той самий webhook (кілька разів). Клієнт також
може двічі натиснути «Оплатити». Без захисту — подвійна відправка товару,
листа, чека.

### 3.2. Як робити

1. **Унікальний ключ:** `payment_id` провайдера в полі `unique=True` —
   повторна вставка дає `IntegrityError` = «подію вже оброблено».
2. **Перевірка статусу під блокуванням:** якщо замовлення вже `paid` —
   відповісти `200` і нічого не робити.
3. **Idempotency-Key:** заголовок у запиті до платіжки; той самий ключ =
   той самий платіж, другий не створюється.

```python
@csrf_exempt
@transaction.atomic
def payment_webhook(request):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status == 'paid':
        return HttpResponse(status=200)   # вже оброблено
    order.status = 'paid'
    order.paid = True
    order.save()
    return HttpResponse(status=200)
```

`select_for_update` потрібен, щоб два одночасні webhook не пройшли
перевірку статусу обидва разом.

Як у 1С: обмін між базами — повторне завантаження того самого
повідомлення не має створити документ вдруге (шукають за унікальним
ідентифікатором).

### 3.3. Питання

1. Чому webhook можуть прийти двічі?
2. Чому «встановити `paid`» ідемпотентно, а «списати зі складу» — ні?
3. Навіщо блокування рядка в webhook, якщо вже є перевірка статусу?

---

## 4. Практика: оплата в `ecommerce_shop`

Проєкт скопійовано з уроку 20 у `Урок 21/практика/ecommerce_shop`. Справжнього
провайдера поки немає, тому платіжку імітує **FakePay** (наш власний view) —
схема та сама, що й у реальній: редірект на сторінку оплати + підписаний
webhook.

| Що | Де |
|---|---|
| статус `pending`, поле `payment_id` (`unique`, `null`) | `orders/models.py`, міграція `0007` |
| `start_payment`, `handle_event`, підпис HMAC-SHA256 | `orders/payments.py` |
| `order_pay` → редірект на `gateway/<payment_id>/` | `orders/views.py` |
| `gateway` — «сторінка платіжки», кнопки Сплатити / Скасувати | `orders/views.py`, `gateway.html` |
| `payment_webhook` (`@csrf_exempt`, `POST`, заголовок `X-Signature`) | `orders/views.py` |
| секрет підпису `PAYMENT_SECRET` з оточення | `settings.py` |

Потік: `created` → кнопка «Сплатити» → `pending` (+ `payment_id`) → редірект
на FakePay → «Сплатити» → `handle_event` → `paid` → редірект назад на
замовлення. «Скасувати» повертає `created` і знімає `payment_id`, щоб можна
було спробувати знову.

Як усе зі сторінок 1–3 лягло в код:
- **`atomic` + `select_for_update`** у `start_payment` та `handle_event`;
- **ідемпотентність:** якщо статус уже `paid` — `handle_event` повертає
  `False` і нічого не змінює;
- **підпис:** `hmac.compare_digest`, невірний — `400`;
- **сума:** `paid` лише якщо `amount` у webhook = `get_global_cost()`;
- **статус ставить webhook-логіка**, а не сторінка після редіректу.

Тести `orders/test_payments.py` (9): `pending`, `paid`, повторний webhook,
невірний підпис, неправильна сума, повтор після відмови, оплачене не
оплатити знову, повний потік з редіректами, endpoint webhook.
Разом з попередніми — **30 тестів, `OK`.**

Що залишилось для реального провайдера: замінити `gateway` на запит до
API провайдера (отримати `payment_url`), підпис звіряти за його схемою,
`success_url`/`cancel_url` будувати через `build_absolute_uri`.

---

## 5. За викладачем: Stripe

Викладач для оплати бере **Stripe** (платіжний сервіс з хостингом сторінки
оплати — Checkout). Скриншот 19:58, `orders/models.py`, у `Order` між
`city` і `created_at` з'являється поле:

```python
stripe_id = models.CharField(max_length=250, blank=True)
```

(рядок на екрані ще не дописаний: `blank=` — далі, імовірно, `True`.)

- **Навіщо `stripe_id`:** Stripe має власний ідентифікатор платежу/сесії
  (`cs_test_...`, `pi_...`). Ми зберігаємо його в замовленні, щоб за
  webhook від Stripe знайти наше замовлення і щоб у адмінці можна було
  відкрити платіж у кабінеті Stripe.
- **`max_length=250`** — з запасом, довжина id у Stripe не фіксована.
- **`blank=True`** — поле порожнє, поки замовлення ще не відправлено до
  Stripe (у формі/адмінці не обов'язкове). `null=True` для рядкових полів
  не ставлять: порожнє значення — `''`, а не `NULL`.
- Це те саме місце, що в нашій імітації FakePay займав `payment_id`.
  `payment_id` у нас `unique, null` (шукаємо за ним замовлення); у викладача
  `stripe_id` без `unique`.

У практиці поле `stripe_id` додано (міграція `0008`); `payment_id` поки
лишається для FakePay. Далі за викладачем: бібліотека `stripe`, ключі в
оточенні (не в git), створення Checkout Session, редірект, webhook.

### 5.1. View `order_create` у викладача: `@transaction.atomic`

Скриншот 20:02, `orders/views.py`:

```python
from django.db import transaction
from .models import OrderItem, Customer
from .forms import OrderCreateForm
from cart.cart import Cart


@transaction.atomic
def order_create(request):
    cart = Cart(request)
    if len(cart) == 0:
        return redirect('cart:cart_detail')
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            if request.user.is_authenticated:
                customer, _ = Customer.objects.get_or_create(
                    user=request.user,
                    defaults={
                        'first_name': order.first_name,
                        'last_name': order.last_name,
                        'email': order.email,
                        'phone': order.phone,
                        'address': order.address,
                        'city': order.city,
                    }
                )
                order.customer = customer
            order.save()

            for item in cart:
                ...        # далі рядки замовлення (поки не видно)
```

Що тут відбувається:

- **`@transaction.atomic` на view:** уся функція — одна транзакція. Якщо
  усередині вилетить виняток (500), `Order`, `Customer` і всі `OrderItem` з
  сигналами списання **відкотяться разом**.
- **Порожній кошик:** `len(cart) == 0` → `redirect('cart:cart_detail')`,
  замовлення не створюється. У нас те саме робить `EmptyCartError`.
- **`form.save(commit=False)`:** форма (`ModelForm`) будує об'єкт `Order`,
  але **не пише в базу**: спершу треба дописати `customer`. Запис —
  пізніше, `order.save()`.
- **`get_or_create(user=..., defaults={...})`:** знайти профіль `Customer`
  цього користувача, а якщо немає — створити з даними з форми. `defaults`
  застосовуються **тільки при створенні**. Повертає пару `(об'єкт, created)`,
  друге значення тут не потрібне → `_`.
- **Гість:** якщо користувач не залогінений, `order.customer` лишається
  `None` (у моделі `null=True`, `SET_NULL`).
- **`for item in cart:`** далі створюються `OrderItem` з ціною-знімком;
  при `post_save` кожного спрацьовує сигнал `reduce_product_stock`.

**Порівняння з нашим варіантом (урок 20):**

| | Викладач | Наш `create_order` |
|---|---|---|
| Де логіка | у view | у `orders/services.py` |
| Транзакція | `@atomic` на view | `@atomic` на функції сервісу |
| Перевірка залишку | немає (лише списання сигналом) | `select_for_update` + `OutOfStockError` |
| Тестувати | лише через клієнта | функцію напряму |

**Обережно:** `@atomic` на view тримає транзакцію відкритою і під час
**рендеру шаблону та запитів до зовнішніх сервісів**. Для оплати
(виклик API Stripe) краще викликати зовнішній сервіс **після** `COMMIT`
(`transaction.on_commit`) або після виходу з атомарного блоку.

Для Stripe це важливо: створення Checkout Session — мережевий запит, і
тримати заради нього блокування рядків не варто.


### 5.2. `order_create`: готово, редірект на оплату

Скриншот 20:05 — продовження 5.1:

```python
            for item in cart:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    price=item['price'],
                    quantity=item['quantity'],
                )
            cart.clear()
            # return render(request, 'orders/created.html', {'order': order})
            return redirect("orders:payment_process", order_id=order.id)
    else:
        initial_data = {}
        if request.user.is_authenticated and hasattr(request.user, 'customer_profile'):
            c = request.user.customer_profile
            initial_data = {
                'first_name': c.first_name, 'last_name': c.last_name,
                'email': c.email, 'phone': c.phone,
                'address': c.address, 'city': c.city,
            }
        form = OrderCreateForm(initial=initial_data)
    return render(request, 'orders/created.html', {'cart': cart, 'form': form})
```

Що важливо:

- **Рядки замовлення:** для кожної позиції кошика — `OrderItem` з **ціною-
  знімком** `item['price']` (урок 20, 2.4). Кожен `create` запускає
  сигнал `reduce_product_stock`.
- **`cart.clear()`** — кошик очищається вже після створення рядків.
- **Було/стало:** закоментований `return render(... 'created.html' ...)` —
  стара сторінка «замовлення створено». Тепер замість неї
  **`redirect("orders:payment_process", order_id=order.id)`** — перший
  редірект зі схеми 2.2: клієнта ведуть на **оплату**. Це PRG (2.1): після
  `POST` не рендер, а редірект.
- **`order_id=order.id`:** ключове слово має збігатися з іменем параметра в
  `urls.py` (`path('<int:order_id>/payment/', ...)`) і в view
  `payment_process(request, order_id)`. Цього url ще немає — його викладач
  напише далі.
- **Гілка `else` (GET):** порожня форма. Якщо користувач залогінений і має
  `customer_profile`, поля **підставляються з профілю** (`initial=`) —
  зручність, що ми вже робили в уроці 20.
- **Фінальний `render`** показує форму: шаблон `orders/created.html` (назва
  в нього така, хоч це форма оформлення) отримує `cart` і `form`.
- **Помилка форми:** якщо `is_valid()` = `False`, виконання падає до того ж
  `render` з уже заповненою формою (з помилками).

**Транзакція і редірект:** `@atomic` фіксує `COMMIT` при виході з функції,
тобто **до** того, як браузер піде на `payment_process`. Тому на сторінці
оплати замовлення вже гарантовано є в базі. Якщо ж усередині станеться
виняток — відкотиться все, і редіректу не буде.

**Порівняйте з нашим варіантом:** у нас `order_create` після
`create_order` редіректить на `order_detail`, а оплата — кнопка «Сплатити»
(`order_pay`). У викладача оплата починається **автоматично** одразу після
оформлення. Це легко повторити: у `else` гілки успіху замінити
`redirect('orders:order_detail', ...)` на редірект у `payment_process`.

### 5.3. Міграція для `stripe_id`

Після появи поля в моделі — дві команди (урок 20, розділ 7):

```powershell
python manage.py makemigrations orders -n order_stripe_id
python manage.py migrate
```

Файл `orders/migrations/0008_order_stripe_id.py`:

```python
migrations.AddField(
    model_name='order',
    name='stripe_id',
    field=models.CharField(blank=True, max_length=250, verbose_name='Stripe ID'),
)
```

- **Чому не питає значення за замовчуванням:** `CharField(blank=True)` без
  `default` — Django для вже наявних рядків підставляє `''` (порожній
  рядок). Для `blank=True` у рядкових полях це дозволено. Для `IntegerField`
  без `default` довелося б відповідати на запит.
- **`sqlmigrate orders 0008`** показує SQL. У SQLite бачимо перебудову
  таблиці (`new__orders_order` → `INSERT ... SELECT ... , ''` → `DROP` →
  `RENAME`): SQLite не вміє `ALTER ... ADD` з усіма обмеженнями, тому Django
  копіює таблицю. У PostgreSQL це був би один `ALTER TABLE ADD COLUMN`.
- **Перевірка:** `showmigrations orders` — біля `0008` має стояти `[X]`.
- **Пастка:** міграція лежить у git, а `db.sqlite3` — ні. На іншому
  комп'ютері (і в цій папці уроку 21, де бази ще не було) потрібен свій
  `migrate`; без нього адмінка впаде з `no such column: orders_order.stripe_id`.

Виконано: у `Урок 21/практика/ecommerce_shop` створено нову `db.sqlite3` і
застосовано `0001`–`0008`, статус `[X]` для всіх.

### 5.4. Наш `order_create` переписано за викладачем

`orders/views.py` тепер повторює скриншоти 5.1–5.2: `@transaction.atomic` на
view, `form.save(commit=False)`, `get_or_create` профілю, цикл `OrderItem`,
`cart.clear()`, `redirect('orders:payment_process', order_id=order.id)`.
Шаблон `create.html` перейменовано в `created.html` (як у викладача).
Додано `payment_process` + url `payment/<int:order_id>/` — поки він веде на
імітацію FakePay (`start_payment` → `gateway`); коли викладач покаже Stripe,
тіло цієї view замінимо на створення Checkout Session.

Що змінилось порівняно з уроком 20 (два тести довелося поправити):

1. **Порожній кошик → редірект** на `cart:cart_detail` навіть для GET.
   Тест «форма підставляється з профілю» тепер спершу кладе товар у кошик.
2. **Профіль не доповнюється.** Сигнал при реєстрації вже створив **порожній**
   `Customer`; `get_or_create` його знаходить і нічого не записує
   (`defaults` діють лише при створенні). Адреса з замовлення в профіль не
   потрапляє, а в уроці 20 наш `create_order` її дописував. Тест тепер
   перевіряє лише, що обидва замовлення прив'язані до одного користувача.
3. **Немає перевірки залишку** (`OutOfStockError`): сервіс `create_order`
   і його тести лишились, але view його більше не викликає.

Підсумок: **30 тестів, `OK`.**

### 5.5. Ключі Stripe в `settings.py`

Скриншот 20:11, кінець `settings.py`:

```python
CART_SESSION_ID = 'cart'
STRIPE_PUBLISHABLE_KEY = 'pk_test_51MockPublishableKeyForDevelopment'
STRIPE_SECRET_KEY = "sk_test_51MockSecretKeyForDevelopment"
STRIPE_WEBHOOK_SECRET = "whsec_MockWebhoo...   # рядок ще не дописаний
```

| Ключ | Префікс | Призначення |
|---|---|---|
| `STRIPE_PUBLISHABLE_KEY` | `pk_` | публічний, потрапляє в браузер |
| `STRIPE_SECRET_KEY` | `sk_` | секретний, лише на сервері, для запитів до API |
| `STRIPE_WEBHOOK_SECRET` | `whsec_` | перевірка підпису webhook (наш `PAYMENT_SECRET` з FakePay — те саме за змістом) |

`test` у префіксі — тестовий режим Stripe (гроші не списуються), `Mock...` —
вигадані значення для розробки.

**У нас:** ключі читаються з оточення, а в коді лежать лише такі самі
вигадані значення за замовчуванням (`os.environ.get(...)`). Справжні
`sk_live_...` у git класти не можна — тільки змінні оточення / `.env`.
Рядок `whsec_` у викладача обірваний; ми взяли `whsec_MockWebhookSecretForDevelopment`
(це наше припущення).

### 5.6. `views.py` у викладача: підключення Stripe і початок `payment_process`

Скриншот 20:19. Зверху файлу з'являються імпорти й налаштування ключа:

```python
import stripe
from django.contrib.messages import success
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.conf import settings
from django.urls import reverse
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import OrderItem, Customer, Order
from .forms import OrderCreateForm
from cart.cart import Cart

stripe.api_key = settings.STRIPE_SECRET_KEY
```

- **`import stripe`** — офіційна бібліотека (`pip install stripe`, у нас
  `stripe==16.0.0` додано в `requirements.txt`).
- **`stripe.api_key = settings.STRIPE_SECRET_KEY`** — один раз на рівні
  модуля: усі наступні виклики `stripe.checkout.Session.create(...)` самі
  підписуються цим секретним ключем. Ключ береться з `settings` (5.5), а не
  пишеться в коді view.
- **`JsonResponse`, `HttpResponse`, `csrf_exempt`** — заготовка під webhook
  (`POST` від Stripe без CSRF-токена, відповідь `200`).
- **`messages.success`** — повідомлення «оплачено» користувачу.
- **`reverse`** — для побудови адрес повернення.

Початок view:

```python
def payment_process(request, order_id):
    """Create session for paid in Stripe Checkout"""
    order = get_object_or_404(Order, id=order_id)

    if request.method == "POST":
        success_url = request.build_absolute_uri(reverse("orders:payment_completed", args=[order.id]))
        canceled_url = request.build_absolute_uri(reverse("orders:payment_completed", args=[order.id]))
        ...
```

- **Метод `POST`:** оплата стартує **кнопкою** («Сплатити») на сторінці
  `payment_process`, а не автоматично. На `GET` сторінка лише показує
  замовлення з кнопкою — тому до оплати не доходить від випадкового
  відкриття адреси (див. 2.1).
- **`build_absolute_uri(reverse(...))`** — повна адреса з доменом: Stripe
  повертає клієнта саме туди (2.4). `args=[order.id]` — номер замовлення в
  адресі.
- У `canceled_url` на екрані тимчасово той самий `payment_completed` — рядок
  ще пишеться (підказка IDE `canceled_url`); імовірно, далі буде окрема
  адреса скасування (`payment_canceled`).

Що з цього вже в нашій практиці: `import stripe`, `stripe.api_key` у
`orders/views.py`. Наш `payment_process` поки лишається на FakePay — замінимо,
коли побачимо створення сесії до кінця.

### 5.7. `payment_process`: дані сесії Stripe

Скриншот 20:21 — продовження 5.6 (підтвердилось припущення: окрема адреса
скасування, змінна названа `cancel_url`):

```python
def payment_process(request, order_id):
    """Create session for paid in Stripe Checkout"""
    order = get_object_or_404(Order, id=order_id)

    if request.method == "POST":
        success_url = request.build_absolute_uri(reverse("orders:payment_completed", args=[order.id]))
        cancel_url = request.build_absolute_uri(reverse("orders:payment_canceled", args=[order.id]))

        session_data = {
            'mode': 'payment',
            'client_reference_id': order.id,
            'success_url': success_url,
            'cancel_url': cancel_url,
            'line_items': []      # ще порожній, далі заповнюється
        }
```

`session_data` — словник параметрів для `stripe.checkout.Session.create(**session_data)`:

| Ключ | Значення |
|---|---|
| `mode: 'payment'` | разова оплата (є ще `subscription` — підписка, `setup` — збереження картки) |
| `client_reference_id` | **наш** номер замовлення; Stripe поверне його у webhook, і ми знайдемо `Order` |
| `success_url` | куди повернути клієнта після успішної оплати → `orders:payment_completed` |
| `cancel_url` | куди повернути, якщо клієнт натиснув «назад» → `orders:payment_canceled` |
| `line_items` | список позицій для чека (назва, ціна, кількість) — по одній на товар замовлення |

- **Два окремі адреси** потрібні, бо результат різний: «оплачено» і
  «скасовано» — різні сторінки. Це перший і другий редірект зі схеми 2.2
  (на платіжку — створенням сесії, назад — `success_url`/`cancel_url`).
- **`client_reference_id` важливіший за `stripe_id`:** він зв'язує платіж з
  замовленням ще до відповіді Stripe. `stripe_id` ми запишемо вже **після**
  створення сесії (`order.stripe_id = session.id`).
- **Нагадування (2.3):** `success_url` лише показує сторінку; статус
  `paid` поставить webhook Stripe.
- Адрес `orders:payment_completed` і `orders:payment_canceled` у `urls.py`
  ще треба буде додати — викладач їх покаже.

### 5.8. `payment_process`: `line_items` — позиції чека

Скриншот 20:23 — продовження 5.7 (код ще пишеться, є червоні підкреслення):

```python
        session_data = {
            'mode': 'payment',
            'client_reference_id': order.id,
            'success_url': success_url,
            'cancel_url': cancel_url,
            'line_items': []
        }

        for item in order.items.all():
            session_data['line_items'].append({
                'price_data': {
                    'unit_amount': int(item.price * 100),
                    'currency': uah,          # без лапок — ще недописано
                    'pr_...                    # імовірно 'product_data'
                }
            })
```

- **Цикл по `order.items.all()`:** по одному запису `line_items` на кожну
  позицію замовлення (`OrderItem`). Це той самий зв'язок `related_name='items'`
  з моделі.
- **`price_data`** — ціна «на льоту», без заздалегідь створеного в кабінеті
  Stripe товару (інакше довелося б вказувати `price: 'price_...'`).
- **`unit_amount: int(item.price * 100)`** — Stripe приймає суму в **найменших
  одиницях валюти** (копійки/центи), цілим числом: `199.99 грн` →
  `19999`. Звідси `* 100` і `int()`.
  - Працює точно, бо `item.price` — `Decimal` (урок 20, 2.1):
    `Decimal('199.99') * 100 = Decimal('19999.00')` → `19999`. З `float` було б
    `19998.999...` і `int()` дав би `19998` — ще одна причина не
    використовувати `float` для грошей.
- **`currency`:** код валюти **рядком в нижньому регістрі** — `'uah'`. На
  екрані `uah` без лапок підкреслено червоним: це було б ім'я змінної, а не
  рядок (`NameError`).
- **Далі** імовірно: `'product_data': {'name': item.product.name}` — назва
  в чеку, і `'quantity': item.quantity` (на рівні позиції, поруч із
  `price_data`). Підтвердимо за наступним скриншотом.

### 5.9. `payment_process`: створення сесії Stripe

Скриншот 20:26 — продовження 5.8; припущення про `product_data` і `quantity`
підтвердились:

```python
        for item in order.items.all():
            session_data['line_items'].append({
                'price_data': {
                    'unit_amount': int(item.price * 100),
                    'currency': 'uah',
                    'product_data': {
                        'name': item.product.name,
                    },
                },
                'quantity': item.quantity,
            })

        try:
            session = stripe.checkout.Session.create(**session_data)
            order.stripe_id = session.id
            order.save(update_fields=['stripe_id'])
            return          # ← ще пишеться (імовірно редірект на session.url)
        except:
            pass            # ← заглушка
```

**Позиція чека** тепер повна: `price_data` (сума в копійках, валюта `'uah'`,
`product_data.name` — назва в чеку) + `quantity` **поруч** з `price_data`,
а не всередині. Загальна сума в Stripe = сума позицій `unit_amount × quantity`.

**Створення сесії:**

- `stripe.checkout.Session.create(**session_data)` — **мережевий запит** до
  API Stripe; `**` розпаковує словник у іменовані аргументи. У відповіді —
  об'єкт сесії з `id` (`cs_test_...`) і `url` (сторінка оплати на боці
  Stripe).
- `order.stripe_id = session.id` + `order.save(update_fields=['stripe_id'])` —
  зберігаємо id сесії в замовленні (поле з 5, міграція 5.3).
  `update_fields` оновлює **лише** цю колонку (швидше й не зачепить інші
  поля, якщо вони змінились паралельно).
- Далі, імовірно, `return redirect(session.url, code=303)` — другий редірект
  зі схеми 2.2, цього разу на **зовнішній** сайт Stripe. Рядок `return` на
  екрані ще порожній.

**Зауваження до заглушки `except: pass`:**

- голий `except` ловить **усе**, навіть помилку в самому коді, а `pass`
  мовчки її ковтає — клієнт натисне «Сплатити», а нічого не станеться;
- правильно ловити конкретну помилку Stripe (`stripe.StripeError`),
  логувати її і показувати користувачу повідомлення;
- Stripe-запит тут **не** у транзакції (`payment_process` без `@atomic`) —
  це правильно (див. 5.1): мережевий виклик не тримає блокувань бази.

### 5.10. `payment_process` готовий: редірект, помилка, заготовки

Скриншот 20:29 — функція дописана:

```python
        try:
            session = stripe.checkout.Session.create(**session_data)
            order.stripe_id = session.id
            order.save(update_fields=['stripe_id'])
            return redirect(session.url, code=303)
        except Exception as ex:
            return render(request, 'orders/payment_error.html', {'error': str(ex)})

    return render(request, 'orders/process.html', {'order': order})


def payment_completed_    # починає
def payment_canceled()    # починає
```

- **`redirect(session.url, code=303)`** — клієнта ведуть на сторінку оплати
  Stripe (`session.url`). Це другий (зовнішній) редірект зі схеми 2.2.
- **`except Exception as ex`** — заглушку `pass` замінено: помилка Stripe
  показується шаблоном `orders/payment_error.html` з текстом `str(ex)`.
  Краще, ніж мовчати (5.9), хоч `Exception` ширший, ніж `stripe.StripeError`.
- **Фінальний `return render(... 'orders/process.html', {'order': order})`**
  — це гілка **GET**: сторінка з кнопкою «Сплатити» (форма `POST`).
- **`payment_completed` і `payment_canceled`** — дві нові view, які
  викладач починає писати (на екрані тільки заголовки).

**Тонкість, перевірена тестом:** `code=303` у Django **не працює**. Параметра
`code` у `django.shortcuts.redirect` немає (це прийом з Flask): значення
тихо ігнорується і відповідь іде зі статусом **302**. Для оплати це не
заважає — браузер після `302` на `POST` робить `GET` на Stripe. Якщо справді
потрібен `303`, пишуть `HttpResponseRedirect(session.url, status=303)`
(`HttpResponseRedirect` приймає `status`) або
`redirect(...)` з окремим класом. Тест перевіряє `302`.

**У нашій практиці перенесено:**

| Що | Де |
|---|---|
| `payment_process` (GET — сторінка, POST — сесія Stripe) | `orders/views.py` |
| `payment_completed`, `payment_canceled` (прості заглушки; тіла наші, викладач ще не показав) | `orders/views.py` |
| url `payment/<id>/`, `.../completed/`, `.../canceled/` | `orders/urls.py` |
| шаблони `process.html`, `payment_error.html`, `completed.html`, `canceled.html` | `orders/templates/orders/` |
| тести з підміною `stripe.checkout.Session.create` (`unittest.mock.patch`): редірект на `session.url`, `stripe_id`, `unit_amount = 10000`, показ помилки | `orders/test_payments.py` |

Підсумок: **32 тести, `OK`.** Справжній запит до Stripe у тестах **не
робиться** (підмінено), з вигаданими ключами з 5.5 він і не пройшов би.

Наша імітація FakePay (`order_pay`, `gateway`, webhook із HMAC) лишилась у
коді як окремий шлях і не заважає; `payment_process` тепер веде на Stripe.

### 5.11. `payment_completed`: початок

Скриншот 20:31 — викладач пише view для `success_url`:

```python
def payment_completed(request, ...):
    """Page for success_url"""
    order = get_object_or_404(...)      # аргументи ще не введені (IDE підказує klass, *args)


def payment_canceled():
    pass                                 # поки заглушка
```

- Докстрінг **«Page for success_url»** — це саме та адреса, яку ми передали
  Stripe у `session_data['success_url']` (5.7). Після оплати Stripe повертає
  клієнта сюди.
- `get_object_or_404(Order, id=order_id)` — знову знайти замовлення за
  номером з адреси (`args=[order.id]` у `reverse`).
- `payment_canceled` ще порожня: `pass`, без параметрів.
- Підказка IDE `klass: Type[_T] | Manager[_T] | QuerySet[_T]` — перший
  аргумент `get_object_or_404` може бути моделлю, менеджером або QuerySet.

Нагадування (2.3): ця сторінка лише **показує** результат; статус `paid`
ставить webhook Stripe. У нашій практиці view та шаблони `completed.html` /
`canceled.html` уже є (5.10); коли викладач допише своє — звіримо.

### 5.12. `payment_completed` готова, початок `payment_canceled`

Скриншот 20:32:

```python
def payment_completed(request, order_id):
    """Page for success_url"""
    order = get_object_or_404(Order, id=order_id)
    return render(request, 'orders/completed.html', {'order': order})


def payment_canceled():
    """Page for cancel_url"""
    order = get_object_or_404(Order, )      # пишеться
```

- `payment_completed` — рівно те, що ми вже мали: знайти замовлення,
  показати `orders/completed.html`. Докстрінги в практиці вирівняно під
  викладача («Page for success_url» / «Page for cancel_url»).
- `payment_canceled` на екрані ще **без параметрів** (`()` — імовірно
  дійде до `(request, order_id)`, інакше `reverse(..., args=[order.id])`
  не зможе передати номер). Далі: `get_object_or_404(Order, id=order_id)` і
  `render(... 'orders/canceled.html' ...)`.
- Шаблони `completed.html` і `canceled.html` викладач, очевидно, покаже
  окремо; у нас вони вже є.

### 5.13. `payment_canceled` готова, початок `payment_webhook`

Скриншот 20:34:

```python
def payment_canceled(request, order_id):
    """Page for cancel_url"""
    order = get_object_or_404(Order, id=order_id)
    return render(request, 'orders/canceled.html', {'order': order})


@csrf_exempt
def payment_webhook():
    pass
```

- `payment_canceled` — як і передбачалось (5.12): `(request, order_id)`,
  шаблон `orders/canceled.html`. Збігається з нашою.
- **`@csrf_exempt` на `payment_webhook`** — повторення схеми 2.5: запит
  надсилає **сервер Stripe**, у нього немає CSRF-токена нашої сесії, тож
  без винятку Django відповів би `403`. Захист тут — не CSRF, а **підпис**
  запиту (`STRIPE_WEBHOOK_SECRET`, 5.5).
- Параметрів у функції поки нема (`()`) — буде `request`. Далі очікуємо:
  читання `request.body`, заголовок `Stripe-Signature`,
  `stripe.Webhook.construct_event(...)`, обробка події
  `checkout.session.completed` — за `client_reference_id` знайти замовлення
  і поставити `paid` (з ідемпотентністю, розділ 3).
- У нашому коді вже є `payment_webhook` для FakePay (HMAC); коли викладач
  допише Stripe-версію, замінимо її тіло, залишивши ім'я та `@csrf_exempt`.

### 5.14. `payment_webhook`: перевірка підпису Stripe

Скриншот 20:38:

```python
@csrf_exempt
def payment_webhook(request):
    """Safety handler for webhook..."""
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    event = None

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        return HttpResponse(status=400)
    ...                      # далі — обробка події
```

- **`request.body`** — **сирі байти** тіла запиту. Підпис рахується саме від
  них, тому JSON не розбирають (`json.loads`) і не перекодовують до
  перевірки: зміниться хоч пробіл — підпис не збіжиться.
- **`request.META.get("HTTP_STRIPE_SIGNATURE")`** — заголовок
  `Stripe-Signature`. У Django довільні заголовки лежать у `request.META`
  з префіксом `HTTP_`, дефіси → підкреслення, регістр верхній.
  (Сучасніше: `request.headers.get('Stripe-Signature')`, як у нашому
  FakePay-webhook.) Містить мітку часу і підпис: `t=...,v1=...`.
- **`stripe.Webhook.construct_event(payload, sig_header, secret)`** —
  перевіряє підпис секретом `whsec_...` (`STRIPE_WEBHOOK_SECRET`, 5.5),
  перевіряє, що запит не застарілий (захист від повтору старого), і повертає
  об'єкт `event`. Те саме, що наш `hmac.compare_digest` у FakePay, але з
  часом і форматом Stripe.
- **Дві помилки → `400`:**
  - `ValueError` — тіло не є коректним JSON;
  - `SignatureVerificationError` — підпис невірний (підробка або не той
    секрет).
  `400` кажуть Stripe «запит поганий» — і він такий запит не повторює як
  валідний. Нічого в базі при цьому не змінюється.
- **`event = None`** до `try` — щоб змінна існувала в усіх гілках (звичка
  з прикладу з документації Stripe).
- Перед обробкою перевірка підпису **обов'язкова**: webhook-адреса
  відкрита всьому інтернету і `@csrf_exempt`; без підпису будь-хто міг би
  надіслати «оплачено» і отримати товар безкоштовно (2.3).

**Перевірено в нашому середовищі:** у `stripe==16.0.0` є і
`stripe.error.SignatureVerificationError`, і короткий
`stripe.SignatureVerificationError` — це один і той самий клас, тож запис
викладача працює.

Далі очікуємо: `if event['type'] == 'checkout.session.completed':` — взяти
`session = event['data']['object']`, за `session.client_reference_id`
знайти `Order`, поставити `paid` і т. д. (з ідемпотентністю, розділ 3).

### 5.15. Webhook Stripe перенесено в практику

`orders/views.py` тепер має `payment_webhook` за викладачем (5.14):
`request.body` → `HTTP_STRIPE_SIGNATURE` → `stripe.Webhook.construct_event`
→ `400` при `ValueError` / `SignatureVerificationError`.

Те, що викладач ще **не показав** (написано нами за документацією Stripe —
звіримо, коли він допише):

```python
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        if session['mode'] == 'payment' and session['payment_status'] == 'paid':
            with transaction.atomic():
                order = Order.objects.select_for_update().filter(
                    id=session['client_reference_id']).first()
                if order is not None and not order.paid:
                    order.status = 'paid'
                    order.paid = True
                    order.save(update_fields=['status', 'paid', 'updated_at'])
    return HttpResponse(status=200)
```

- подія **`checkout.session.completed`** — Stripe надсилає її, коли клієнт
  завершив Checkout; `payment_status == 'paid'` — гроші справді отримані
  (для відкладених методів оплати подія може прийти зі статусом `unpaid`);
- замовлення шукаємо за **`client_reference_id`** (5.7) — наш номер, який
  ми самі передали Stripe;
- **ідемпотентність** (розділ 3): `select_for_update` + `if not order.paid`;
  повторний webhook нічого не змінює і отримує той самий `200`;
- на інші типи подій теж відповідаємо `200`, щоб Stripe не повторював їх.

Через це FakePay-webhook перейменовано в `fakepay_webhook`
(url `fakepay-webhook/`, ім'я `fakepay_webhook`); Stripe-версія займає
`webhook/` (ім'я `webhook`).

Тести (`StripeWebhookTests`, підпис підмінюється): оплата ставить `paid` і
повтор нічого не ламає; `unpaid` та інші події ігноруються; невірний підпис
і зіпсоване тіло → `400`. Разом **37 тестів, `OK`.**

**Як перевірити з реальним Stripe (коли будуть справжні тестові ключі):**
`stripe listen --forward-to localhost:8000/orders/webhook/` — CLI друкує
`whsec_...`; його кладуть у змінну оточення `STRIPE_WEBHOOK_SECRET`.

### 5.16. `payment_webhook`: обробка `checkout.session.completed`

Скриншот 20:40 — викладач дописує обробку події:

```python
    if event["type"] == 'checkout.session.completed':
        session = event['data']['object']
        if session.mode == 'payment' and session.payment_status == 'paid':
            order_id = session.get('client_reference_id')
            if_                      # пишеться: перевірка, що order_id є
```

- **`event["type"] == 'checkout.session.completed'`** — Stripe шле багато
  типів подій; нас цікавить завершений Checkout.
- **`session = event['data']['object']`** — сама сесія з тими полями, які
  ми передавали в 5.7.
- **`session.mode == 'payment'` і `session.payment_status == 'paid'`** —
  тільки разова оплата і тільки якщо гроші справді отримані. Звернення
  через **крапку** (`session.mode`), бо об'єкти бібліотеки (`StripeObject`)
  підтримують і атрибути, і ключі словника; `session.get(...)` — як у
  словника.
- **`order_id = session.get('client_reference_id')`** — наш номер
  замовлення (5.7). `.get` не падає, якщо ключа раптом нема (повертає
  `None`) — тому наступний `if` (на екрані `if_`) ймовірно перевірить
  `if order_id:` / знайде `Order`.
- Далі очікуємо: знайти `Order`, поставити `paid = True`, зберегти.

У практиці `payment_webhook` вирівняно під цей стиль (крапкова нотація,
`.get('client_reference_id')`), блокування `select_for_update` і перевірка
`not order.paid` лишились наші (ідемпотентність, розділ 3). У тестах
сесія — `AttrDict` (словник з доступом через крапку, як `StripeObject`).
**37 тестів, `OK`.**

### 5.17. `orders/urls.py`: початок

Скриншот 20:44 — викладач переходить до адрес:

```python
from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('create/', views.order_create, name='order_create'),
    # сюди додаватимуться адреси оплати
]
```

- **`app_name = 'orders'`** — простір імен: усі `reverse('orders:...')` з
  view оплати (`orders:payment_process`, `orders:payment_completed`,
  `orders:payment_canceled`) беруться саме звідси. Без запису адрес у
  `urlpatterns` ці `reverse` дадуть `NoReverseMatch`.
- Поки є тільки `create/` (оформлення, 5.1). Очікуємо ще чотири адреси:
  `payment_process`, `payment_completed`, `payment_canceled`, `webhook`.
  Для перших трьох потрібен номер замовлення в адресі:
  `path('payment/<int:order_id>/', ...)` — ім'я параметра має збігатися з
  аргументом view (`order_id`).
- У нашій практиці всі ці адреси вже додані (`orders/urls.py`); коли
  викладач допише свій файл, звіримо імена шляхів.

### 5.18. `orders/urls.py`: адреси оплати

Скриншот 20:46:

```python
urlpatterns = [
    path('create/', views.order_create, name='order_create'),
    path('process/<int:order_id>/', views.payment_process, name="payment_process"),
    path("completed/<int:order_id>", views.payment_completed, name='payment_completed'),
    path("completed/<int:order_id>", views.payment_completed, name='payment_completed'),
]
```

- **`process/<int:order_id>/`** → `payment_process` (сторінка з кнопкою і
  створення сесії Stripe). Повна адреса: `/orders/process/5/`. Конвертер
  `<int:order_id>` віддає у view **число**, ім'я збігається з параметром view.
- **`completed/<int:order_id>`** → `payment_completed` (`success_url`).
  Увага: **без кінцевого `/`** — на відміну від `process/.../`. Різнобій:
  звичайно в Django адреси закінчують на `/` (інакше запит `/completed/5/`
  дасть 404, а `APPEND_SLASH` працює лише в бік додавання).
- **Четвертий рядок — копія третього** (копіпаст): імовірно, наступним кроком
  його перейменують на `canceled/<int:order_id>` → `payment_canceled`.
  Два шляхи з однаковим `name` — не помилка запуску, але `reverse` бере
  один із них.
- Адреси `webhook` ще нема — вона потрібна, бо Stripe має знати, куди
  стукати: `path('webhook/', views.payment_webhook, name='stripe-webhook')`
  (ім'я у викладача, імовірно, буде таким або схожим).

**У практиці** шляхи вирівняно під викладача: `process/<int:order_id>/`,
`completed/<int:order_id>/`, `canceled/<int:order_id>/` (кінцевий `/`
залишено скрізь). Імена (`payment_process`, `payment_completed`,
`payment_canceled`) збігаються, тож `reverse` у view працюють. **37 тестів,
`OK`.**

### 5.19. `orders/urls.py`: готово, `stripe_webhook`

Скриншот 20:48:

```python
urlpatterns = [
    path('create/', views.order_create, name='order_create'),
    path('process/<int:order_id>/', views.payment_process, name="payment_process"),
    path("completed/<int:order_id>", views.payment_completed, name='payment_completed'),
    path("canceled/<int:order_id>", views.payment_canceled, name='payment_canceled'),
    path("webhook/", views.payment_webhook, name='stripe_webhook'),
]
```

| Адреса (з префіксом `/orders/`) | View | Хто викликає |
|---|---|---|
| `create/` | `order_create` | клієнт: оформлення |
| `process/<id>/` | `payment_process` | клієнт: кнопка «Сплатити» |
| `completed/<id>` | `payment_completed` | **браузер клієнта**, повертає Stripe (`success_url`) |
| `canceled/<id>` | `payment_canceled` | **браузер клієнта** (`cancel_url`) |
| `webhook/` | `payment_webhook` | **сервер Stripe** (не браузер) |

- Дві «клієнтські» адреси повернення і одна «серверна» — різниця з 2.3:
  `completed` лише показує сторінку, а `paid` ставить `webhook/`.
- **Ім'я `stripe_webhook`** (а не `webhook`) — у викладача так; корисно,
  коли в проєкті буде ще й інший webhook (як наш FakePay). Адреса
  `/orders/webhook/` — саме її вписують у кабінеті Stripe (Developers →
  Webhooks) або в `stripe listen --forward-to`.
- Різнобій лапок (`'...'` / `"..."`) і відсутність кінцевого `/` у
  `completed` і `canceled` — у викладача; у нашій практиці лапки
  одинарні (PEP 8 / стиль проєкту), `/` лишено.

**У практиці:** ім'я `webhook` → `stripe_webhook`, тести оновлено.
**37 тестів, `OK`.** Ліворуч в обох файлах, `urls.py` і `views.py`, набір
функцій викладача вже відтворено; залишаються шаблони `process.html`,
`payment_error.html`, `completed.html`, `canceled.html` (у нас прості,
викладач їх ще не показав) і посилання з сайту на оплату.

## 6. Шаблони оплати

### 6.1. Файли шаблонів

Скриншот 20:50: викладач створює три шаблони в **кореневій** папці
`templates/orders/` (поруч із `templates/base.html`, а не в
`orders/templates/orders/`):

```
templates/
└── orders/
    ├── canceled.html
    ├── completed.html
    └── process.html
```

- Імена збігаються з тими, що вже названі у view: `orders/process.html`
  (`payment_process`), `orders/completed.html` (`payment_completed`),
  `orders/canceled.html` (`payment_canceled`). `payment_error.html` буде
  поруч.
- PyCharm створює порожній каркас:
  `<!DOCTYPE html> <html lang="en"> <head> <meta charset="UTF-8">
  <title>Title</title> </head> <body></body> </html>` — `Title` треба
  замінити, а `body` наповнити. Каркас без `{% extends 'base.html' %}`
  означає окрему повну сторінку; чи успадковує він `base.html`, побачимо
  далі.
- **Два місця для шаблонів у Django:** `DIRS` у `TEMPLATES` (кореневі,
  `BASE_DIR / 'templates'`) і `APP_DIRS=True` (папка `templates` у кожному
  додатку). Шлях у `render(request, 'orders/process.html')` однаковий в
  обох; Django шукає спочатку в `DIRS`, потім у додатках.

**У практиці** `process.html`, `completed.html`, `canceled.html`,
`payment_error.html` перенесено в `templates/orders/`, як у викладача.
Решта шаблонів `orders/` (`created.html`, `order_detail.html`,
`gateway.html`) лишаються в додатку. Тести: **37, `OK`.**

### 6.2. Каркаси шаблонів — точно як у викладача

`templates/orders/process.html`, `completed.html`, `canceled.html` у практиці
приведено до **порожнього каркаса PyCharm**, як на скриншоті 20:50 (мій
попередній текст замінено):

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Title</title>
</head>
<body>

</body>
</html>
```

До появи його наповнення ці сторінки порожні (кнопки «Сплатити» немає —
оплату з браузера поки не запустити). `payment_error.html` викладач ще не
створював, тому лишається наш простий варіант. У тесті сторінки оплати
замість тексту «Stripe» тепер перевіряється `assertTemplateUsed`.
**37 тестів, `OK`.** Наповнення підставимо зі скриншотів.

### 6.3. `process.html`: шапка і Bootstrap

Скриншот 20:53 — викладач наповнює `templates/orders/process.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Оплата замовлення №{{ order.id }}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
</head>
<body class="bg-light">
    <div class="con...">     <!-- IDE підказує content/container; імовірно container -->

</body>
</html>
```

- **`{{ order.id }}` у `<title>`** — змінна з контексту view
  (`render(request, 'orders/process.html', {'order': order})`): у вкладці
  браузера буде «Оплата замовлення №5».
- **Bootstrap 5.3 з CDN** — підключення стилів одним `<link>` (урок 6:
  Bootstrap). Версію зафіксовано в адресі (`@5.3.0`), щоб оновлення CDN не
  зламало вигляд.
- **`class="bg-light"`** на `body` — світло-сірий фон.
- **`<div class="container">`** — центральна колонка Bootstrap з
  відступами. Закінчення класу на екрані ще не набране (`"con"`), `container`
  — наше припущення; у практиці div закрито `</div>`.
- Шаблон **не успадковує** `base.html` — окрема повна сторінка зі своїм
  Bootstrap (на відміну від наших шаблонів з `{% extends 'base.html' %}`).
- Підкреслення в IDE (`!1`, `⚠1`) — незавершена розмітка.

**У практиці** `process.html` приведено до цього вигляду; `completed.html` і
`canceled.html` поки лишаються порожніми каркасами. **37 тестів, `OK`.**

### 6.4. `process.html`: картка по центру

Скриншот 20:55 — тіло сторінки (Bootstrap-сітка):

```html
<body class="bg-light">
    <div class="container mt-5">
        <div class="row justify-content-center">
            <div class="col-md-6">
                <div class="card shadow-sm">
                    <div class="card-body text-...">   <!-- пишеться; імовірно text-center -->

                    </div>
                </div>
            </div>
        </div>
    </div>
</body>
```

Класи Bootstrap (урок 6):

| Клас | Що робить |
|---|---|
| `container` | центральна колонка фіксованої ширини |
| `mt-5` | верхній відступ (margin-top) 3 rem |
| `row` | рядок сітки (12 колонок) |
| `justify-content-center` | розташувати вміст рядка **по центру** |
| `col-md-6` | колонка на 6 з 12 (половина ширини) від середніх екранів, на телефоні — на всю ширину |
| `card` | картка (рамка, фон, скруглення) |
| `shadow-sm` | легка тінь |
| `card-body` | внутрішні відступи картки |
| `text-...` | вирівнювання тексту (`text-center` — по центру; на екрані ще не дописано) |

Підсумок: у центрі сторінки, на половину ширини, лежить біла картка з
легкою тінню — у ній буде замовлення і кнопка «Сплатити». Усередині
`card-body` поки порожньо.

**У практиці** `process.html` відтворено цією розміткою (`text-center` —
наше припущення). **37 тестів, `OK`.**

### 6.5. Де шукати класи Bootstrap

Скриншот 21:01 — викладач відкрив у браузері **довідник Bootstrap 5.3**
(`getbootstrap.su/docs/5.3/`, російськомовний переклад офіційної
документації). Це не код проєкту, а підказка, звідки брати класи для
шаблонів `process.html`, `completed.html`, `canceled.html`:

- зліва — розділи документації (початок роботи, кастомізація, компоненти,
  утиліти); вгорі — «Документація», «Приклади», «Іконки», «Шпаргалка»;
- на кожній сторінці — приклад **з готовим HTML**, який копіюється кнопкою
  праворуч (іконка буфера) і вставляється в шаблон;
- версія в селекторі (`v5.3`) має збігатися з підключеною в `<link>`
  (`bootstrap@5.3.0`, 6.3) — інакше класи з новішої версії можуть не
  працювати;
- офіційний першоджерело — `getbootstrap.com/docs/5.3/`.

Для сторінок оплати знадобляться компоненти **Cards** (`card`,
`card-body`, `card-title`), **Buttons** (`btn btn-primary`) і **Alerts**
(`alert alert-success` / `alert-danger` для «оплачено» / «скасовано»), а
також утиліти тексту й відступів (`text-center`, `mt-5`, `mb-3`).

### 6.6. `process.html`: вміст картки і кнопка «Сплатити через Stripe»

Скриншот 21:02 — `card-body` наповнено:

```html
<div class="card-body text-center">
    <h2 class="card-title mb-4">Оплата замовлення №{{ order.id }}</h2>
    <p class="text-muted">Сума до сплати: <strong>{{ order.get_total_cost }} грн</strong></p>
    <form action="{% url 'orders:payment_process' order.id %}" method="post">
        {% csrf_token %}
        <button type="submit" class="btn btn-success btn-lg w-100 mt-3">Сплатити через Stripe</button>
    </form>
    <a><9...        <!-- пишеться наступний елемент: посилання -->
</div>
```

- **`text-center`** — припущення з 6.4 підтвердилось.
- **`card-title mb-4`** — заголовок картки з нижнім відступом; **`text-muted`**
  — приглушений сірий текст; **`<strong>`** — жирна сума.
- **Форма з `method="post"`**: кнопка відправляє `POST` на
  `{% url 'orders:payment_process' order.id %}` — на ту саму адресу, що
  показала цю сторінку (GET). У view `payment_process` саме `POST` створює
  сесію Stripe і редіректить на оплату (5.6–5.10). `GET` — лише сторінка.
- **`{% csrf_token %}`** — обов'язковий у кожній формі `POST` на наш сайт
  (інакше `403`), на відміну від webhook (`@csrf_exempt`).
- **Кнопка:** `btn btn-success` (зелена) `btn-lg` (велика) `w-100` (на всю
  ширину) `mt-3` (відступ зверху).
- **Рядок `<a><9`** — набирається посилання (імовірно «Скасувати»/«Назад»),
  у практику не переносив.

**Помилка в шаблоні викладача:** `{{ order.get_total_cost }}`, а в моделі
метод називається `get_global_cost()` (урок 20, 13.4). Django-шаблон
**не падає**, коли метод не знайдено, а мовчки підставляє порожній рядок —
на сторінці вийде «Сума до сплати: грн». Виправлення — або
`{{ order.get_global_cost }}`, або метод-псевдонім у моделі. У практиці
шаблон поки **точно як у викладача** (з `get_total_cost`), сума порожня.

**У практиці:** `process.html` відтворено до кнопки; тест перевіряє, що на
сторінці є «Сплатити через Stripe». **37 тестів, `OK`.**

### 6.7. `process.html`: посилання «Скасувати»

Скриншот 21:05 (зверху видно назву заняття: «Інтеграція платежів та
транзакційність», Python Pro with AI) — дописано рядок 20:

```html
<a href="{% url 'orders:payment_canceled' order.id %}" class="btn btn-link text-danger mt-3">Ска...</a>
```

- **`{% url 'orders:payment_canceled' order.id %}`** — адреса сторінки
  скасування (урок 21, 5.19) з номером замовлення; ім'я простору імен
  `orders:` бере з `app_name`.
- **`btn btn-link`** — посилання, оформлене як кнопка без фону;
  **`text-danger`** — червоний текст; **`mt-3`** — відступ зверху.
- Текст посилання на екрані обрізаний (`Ска…`), імовірно **«Скасувати»**
  (наше припущення; перенесено так).
- Це **окрема** адреса від `cancel_url` у сесії Stripe: сюди клієнт
  потрапляє, **не доходячи** до сторінки Stripe (передумав ще до оплати), а
  `cancel_url` Stripe використовує, коли клієнт повертається **зі своєї**
  сторінки. Обидві ведуть на `payment_canceled`.

**У практиці:** посилання додано, тест перевіряє його адресу. **37 тестів,
`OK`.** Сторінка оплати `process.html` у викладача готова; лишились
`completed.html` і `canceled.html`.

### 6.8. `completed.html`: початок

Скриншот 21:07 — викладач переходить до сторінки після оплати
(`success_url`):

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Дякуємо за замовлення!</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
</head>
<body class="bg-light">
    <div class="container mt-5 text-center">

    </div>
</body>
</html>
```

- Шапка та Bootstrap — **така ж, як у `process.html`** (6.3): копіюється
  і змінюється лише `<title>`.
- **`container mt-5 text-center`** — на відміну від `process.html`, де
  вирівнювання було на внутрішній картці (`card-body text-center`), тут
  `text-center` поставлено **одразу на контейнер**: весь вміст по центру.
- Тіло поки порожнє (курсор на рядку 10). Очікуємо повідомлення на кшталт
  «Дякуємо!» і посилання на головну; змінну `order` view передає
  (`{'order': order}`), номер замовлення можна вивести `{{ order.id }}`.
- Нагадування (2.3): ця сторінка лише **показує** подяку. Статус `paid`
  ставить webhook; тому тут краще не обіцяти «оплачено», а писати
  нейтрально.

**У практиці:** `completed.html` відтворено цією розміткою (поки порожнє
тіло). **37 тестів, `OK`.**

### 6.9. `canceled.html`: початок

Скриншот 21:11 — така сама заготовка для сторінки скасування (`cancel_url`):

```html
<head>
    <meta charset="UTF-8">
    <title>Оплату скасовано</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
</head>
<body class="bg-light">
    <div class="container mt-5 text-ce...">    <!-- набирається, імовірно text-center -->

</body>
```

- Як і `completed.html` (6.8): копія шапки з Bootstrap, змінено `<title>`
  («Оплату скасовано») і та сама розмітка `container mt-5 text-center`.
- Тіло порожнє; закриваючий `</div>` ще не додано (IDE підкреслює
  помилку). Очікуємо текст про скасування і посилання «Повернутись до
  оплати» → `{% url 'orders:payment_process' order.id %}`.

**У практиці:** `canceled.html` відтворено (з закритим `div`, клас —
`text-center`, як у `completed.html`). **37 тестів, `OK`.**

### 6.10. `canceled.html`: картка і заголовок

Скриншот 21:13:

```html
<body class="bg-light">
    <div class="container mt-5 text-center">
        <div class="card shadow-sm p-5">
            <h1 class="text-warning mb-3">Оплату бу...</h1>

        </div>
    </div>
</body>
```

- **`text-center`** на контейнері — припущення з 6.9 підтвердилось.
- **`card shadow-sm p-5`** — картка з легкою тінню і **великими внутрішніми
  відступами** (`p-5` = padding 3 rem з усіх боків); у `process.html`
  відступи давав `card-body`, тут їх задає сама картка.
- **`<h1 class="text-warning mb-3">`** — великий заголовок **жовтогарячого**
  кольору (`text-warning` — попереджувальний; для скасування це м'якше, ніж
  червоний `text-danger`) з відступом знизу.
- Текст заголовка на екрані обірваний на «Оплату бу…» (клавіатура ще на
  іншій розкладці); імовірно «Оплату було скасовано» — це наше
  припущення.
- Далі очікуємо абзац-пояснення і кнопку «Повернутись до оплати».

**У практиці:** розмітка перенесена. **37 тестів, `OK`.**

### 6.11. `canceled.html` готовий

Скриншот 21:16:

```html
<div class="container mt-5 text-center">
    <div class="card shadow-sm p-5">
        <h1 class="text-warning mb-3">Оплату було скасовано</h1>
        <p class="lead">Ви скасували платіж для замовлення №{{ order.id }}. Ви можете спробувати ще раз.</p>
        <a href="{% url 'orders:payment_process' order.id %}" class="btn btn-primary mt-3">Спробувати знову</a>
    </div>
</div>
```

- Припущення про текст заголовка підтвердилось: «Оплату було скасовано».
- **`<p class="lead">`** — абзац, виділений більшим розміром шрифту
  (стиль «вступного» тексту Bootstrap); у ньому `{{ order.id }}` —
  змінна з контексту view `payment_canceled` (`{'order': order}`).
- **Кнопка «Спробувати знову»** (`btn btn-primary`, синя) веде на
  `payment_process` — сторінку з кнопкою «Сплатити через Stripe» (6.6).
  Це посилання (GET), а не форма: сесію Stripe створює лише POST, тому
  клієнт попадає на сторінку оплати і сам натискає «Сплатити».
- **Шлях користувача:** оформлення → `process` → Stripe → (скасував) →
  `canceled` → «Спробувати знову» → `process`. Замовлення при цьому
  **залишається** з порожнім `paid`; дані не втрачаються.
- Зверніть увагу: у `process.html` скасування — теж `payment_canceled`
  (6.7), але без перед тим натиснутої оплати.

**У практиці:** `canceled.html` готовий. Додано тести двох сторінок
результату (`payment_canceled`: шаблон, текст з номером замовлення,
посилання на оплату; `payment_completed`: шаблон). **39 тестів, `OK`.**
Лишається наповнити `completed.html`.

### 6.12. `settings.py`: де Django бере шаблони

Скриншот 21:17 — викладач відкрив блок `TEMPLATES` у `settings.py`:

```python
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates']
        ,
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cart.context_processors.cart',
            ],
        },
    },
]
```

Навіщо він сюди зайшов — **пояснити, чому шаблони з `templates/orders/`
знаходяться** (6.1):

- **`'DIRS': [BASE_DIR / 'templates']`** — кореневу папку `templates` Django
  переглядає **першою**. Саме тому `render(request, 'orders/process.html')`
  знаходить файл у `templates/orders/process.html`, хоча жоден додаток
  цієї папки не має. (Кома на окремому рядку на екрані — просто перенесена
  після редагування, на роботу не впливає.)
- **`'APP_DIRS': True`** — потім перебираються папки `templates` у
  додатках (`orders/templates/...`).
- **`context_processors`** — функції, які додають змінні в **кожен**
  шаблон: `request`, `user` (`auth`), `messages` та наш
  **`cart.context_processors.cart`** (урок 20, розділ 12) — тому змінна
  `cart` доступна на всіх сторінках, а не лише там, де її передали view.
  Підказка PyCharm показує сигнатуру: `cart(request) -> dict[str, Cart]`.

**У практиці** налаштування вже таке саме (від уроку 20) — нічого міняти
не довелося.

### 5.20. `payment_webhook` готовий (скриншоти 21:19)

Повна версія викладача:

```python
@csrf_exempt
def payment_webhook(request):
    """Safety handler for webhook..."""
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    event = None

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        return HttpResponse(status=400)

    if event["type"] == 'checkout.session.completed':
        session = event['data']['object']
        if session.mode == 'payment' and session.payment_status == 'paid':
            order_id = session.get('client_reference_id')
            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                    order.paid = True
                    order.status = 'paid'
                    order.save(update_fields=['paid', 'status'])
                except Order.DoesNotExist:
                    return HttpResponse(status=404)
    return JsonResponse({"status": "success"})
```

Те, що додалось порівняно з 5.16:

- **`if order_id:`** — якщо Stripe не передав `client_reference_id`
  (платіж не з нашого сайту), просто нічого не робимо.
- **`Order.objects.get(id=order_id)` + `except Order.DoesNotExist` → `404`** —
  замовлення з таким номером нема; Stripe отримає `404` і зробить повторну
  спробу пізніше.
- **`order.paid = True`, `order.status = 'paid'`,
  `save(update_fields=['paid', 'status'])`** — зберігаються тільки ці два
  поля.
- **`return JsonResponse({"status": "success"})`** — відповідь `200` з JSON
  (на інші події теж) — Stripe вважає webhook доставленим.

**Різниця з нашою попередньою версією (5.15):** викладач **не** використовує
`transaction.atomic` + `select_for_update` і не перевіряє `if not order.paid`.
Наслідки:

- повторний webhook **безпечний за змістом** (знову виставить `paid` і
  `status='paid'` — результат той самий; це природна ідемпотентність
  «встановити значення», розділ 3);
- але він **перезапише** статус: якщо замовлення вже `shipped` або
  `completed`, повторна подія поверне його в `paid`;
- два одночасних webhook обробляться обидва (різниці в результаті нема).

**У практиці** `payment_webhook` тепер **точно як у викладача** (замість
нашої версії з блокуванням). Додані тести: невідоме замовлення → `404`,
відповідь `{'status': 'success'}`. **41 тест, `OK`.**
