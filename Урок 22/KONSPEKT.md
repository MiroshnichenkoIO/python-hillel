# Урок 22 — Емейли, файлові операції та інтернаціоналізація

Конспект розібраного. Поповнюється по ходу заняття.

Практика — `Урок 22/практика/` (продовження `ecommerce_shop` з уроку 21).

---

## 0. Повторення уроку 21 — оплата Stripe і транзакції

### 0.1. Що додали в `ecommerce_shop`

```
кошик → order_create (@transaction.atomic) → Order(status=created)
      → payment_process → сесія Stripe → сторінка оплати Stripe
            ├─ success_url → payment_completed  (лише «дякуємо»)
            ├─ cancel_url  → payment_canceled
            └─ webhook     → payment_webhook    (тут замовлення стає paid)
```

- `Order.stripe_id` — номер платежу у Stripe (окрема міграція);
- ключі `STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY`,
  `STRIPE_WEBHOOK_SECRET` — у `settings.py` **з оточення**, не в коді;
- шаблони `templates/orders/process.html`, `completed.html`,
  `canceled.html` (Bootstrap-картка по центру).

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Транзакція | `transaction.atomic` — або все, або нічого (ACID) |
| Гонка покупців | `select_for_update()` блокує рядок до кінця транзакції |
| Побічні дії | лист, черга, зовнішній API — у `transaction.on_commit` |
| Після POST | Post/Redirect/Get — F5 не створить друге замовлення |
| Редірект на success | **не доводить** оплату — вірити лише webhook |
| Webhook | `@csrf_exempt`, перевірка підпису `construct_event`, відповідь `200` |
| Ідемпотентність | повторний webhook не має «оплатити двічі» |

### 0.3. Webhook викладача

`checkout.session.completed` → `client_reference_id` → `Order` →
`paid=True`, `status='paid'`, `save(update_fields=[...])`. Невідоме
замовлення → `404` (Stripe повторить). Без `atomic` і без перевірки
`if not order.paid` — повтор безпечний за змістом, але перезапише
`shipped` назад у `paid`.

### 0.4. Перевірка тестами

41 тест `OK`: справжній Stripe не викликається — `unittest.mock`
підміняє `stripe.checkout.Session.create` і `stripe.Webhook.construct_event`.

### 0.5. Питання для самоперевірки

1. Чому покупця, який повернувся на `success_url`, не можна вважати таким,
   що заплатив?
2. Що станеться, якщо лист «замовлення оплачено» відправити всередині
   `atomic`, а транзакція потім відкотиться? Як це виправляє `on_commit`?
3. Навіщо webhook-у `@csrf_exempt` і чим його замінює перевірка підпису?
4. Що робить `select_for_update()` і чому без транзакції він не має сенсу?
5. Чим `save(update_fields=['paid', 'status'])` кращий за простий `save()`?
6. Що таке ідемпотентність і чому «встановити `paid=True`» ідемпотентне,
   а «відняти залишок» — ні?

### 0.6. Місток до уроку 22 — замовлення оплачене, а далі?

Гроші прийшли, але покупець про це **нічого не знає**, у товарів немає
нормальної роботи з файлами, а сайт говорить однією мовою. Урок 22:

- **емейли** — `send_mail`, `EmailMessage` / `EmailMultiAlternatives`
  (HTML-лист), налаштування `EMAIL_BACKEND`, SMTP, консольний бекенд для
  розробки; лист «замовлення оплачено» — саме те, що з уроку 21 має йти
  через `on_commit`;
- **файлові операції** — `FileField` / `ImageField`, `MEDIA_ROOT` /
  `MEDIA_URL`, завантаження через форму (`request.FILES`), віддача файлу
  (`FileResponse`), CSV/PDF-рахунок, прикріплення файлу до листа;
- **інтернаціоналізація (i18n)** — `gettext` / `gettext_lazy`, `{% trans %}`,
  `makemessages` / `compilemessages`, `LocaleMiddleware`, перемикач мов,
  локалізація дат і чисел (l10n).

Як у 1С: лист — `ИнтернетПочтовоеСообщение` + `ИнтернетПочта`; файл у
моделі — реквізит типу `ХранилищеЗначения` / присоединённые файлы, тільки
в Django в базі лежить **шлях**, а сам файл — на диску в `MEDIA_ROOT`;
i18n — як `НСтр("ru = '...'; uk = '...'")`, але переклади винесені в окремі
файли `.po` / `.mo`, а не живуть у рядку коду.

---

## 1. `settings.py` проєкту — що в ньому

Файл `ecommerce_shop/ecommerce_shop/settings.py` (практика уроку 21,
Django **6.1.1**). Згори вниз:

| Блок | Що задає | Для уроку 22 |
|---|---|---|
| `BASE_DIR` | корінь проєкту (`Path`), від нього рахуються всі шляхи | шляхи до `media`, `locale` |
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` | підпис сесій/CSRF, режим розробки, дозволені хости | — |
| `INSTALLED_APPS` | вбудовані `django.contrib.*` + наші `catalog`, `cart`, `orders` | — |
| `MIDDLEWARE` | ланцюжок обробки запиту (сесії, CSRF, auth, messages…) | сюди додамо `LocaleMiddleware` |
| `TEMPLATES` | `DIRS` = `templates/`, `APP_DIRS`, контекст-процесори (є `cart`) | шаблони листів |
| `DATABASES` | SQLite `db.sqlite3` | — |
| `AUTH_PASSWORD_VALIDATORS` | правила паролів | — |
| `LANGUAGE_CODE='en-us'`, `TIME_ZONE='UTC'`, `USE_I18N`, `USE_TZ` | мова й часовий пояс | **i18n**: тут `uk`, `LANGUAGES`, `LOCALE_PATHS` |
| `STATIC_URL` | адреса статики (CSS/JS) | — |
| `CART_SESSION_ID='cart'` | ключ кошика в сесії (урок 20) | — |
| `MEDIA_URL='/media/'`, `MEDIA_ROOT=BASE_DIR/'media'` | куди кладуться й звідки віддаються **завантажені** файли | **файли** |
| `MAILERS` | поштові бекенди | **емейли** |
| `PAYMENT_SECRET`, `STRIPE_*` | ключі оплати, беруться з оточення (урок 21) | — |

### 1.1. `MAILERS` — нове в Django 6.1

```python
MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}
```

- Так згенерував `startproject` у Django 6.1 (шаблон
  `project_template/settings.py-tpl`). Це **новий** спосіб налаштування
  пошти: словник «псевдонім → бекенд + `OPTIONS`», як `DATABASES`.
- `console.EmailBackend` — лист **не відправляється**, а друкується в
  консоль `runserver`. Для розробки й навчання — саме те.
- Старі налаштування `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`,
  `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`/`SSL`,
  `EMAIL_FILE_PATH`, `EMAIL_TIMEOUT` **застаріли** (видалять у Django 7.0).

**Пастка:** у більшості підручників (і, ймовірно, у викладача) пишуть
`EMAIL_BACKEND = ...`, `EMAIL_HOST = ...`. Якщо в тому ж `settings.py` є
`MAILERS` — Django **не запуститься**:

```
ImproperlyConfigured: Deprecated email settings are not allowed when
MAILERS is defined: EMAIL_BACKEND, EMAIL_HOST.
```

Тобто треба обрати **одне**: або `MAILERS` (новий стиль), або прибрати
`MAILERS` і писати `EMAIL_*` (старий стиль, буде попередження про
застарілість). Логін і пароль SMTP у новому стилі — в `OPTIONS`
(`username`, `password`), і, як і ключі Stripe, — **з оточення**, не текстом.

### 1.2. `MEDIA_*` — для файлів

- `MEDIA_ROOT` — **папка на диску**, куди `FileField`/`ImageField`
  збережуть файл (у базі лежить лише відносний шлях, напр.
  `products/2026/10/photo.jpg`).
- `MEDIA_URL` — **адреса**, за якою браузер його отримає
  (`/media/products/...`). У розробці роздачу вмикають у `urls.py`
  через `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`.

Як у 1С: `MEDIA_ROOT` — це «том» для присоединённых файлов, у базі
тільки посилання на файл.

### 1.3. i18n — що вже є і чого бракує

`USE_I18N = True` вже ввімкнено, але мова — `en-us`, перекладів нема.
Для багатомовності додамо: `LANGUAGE_CODE = 'uk'`, список `LANGUAGES`,
`LOCALE_PATHS = [BASE_DIR / 'locale']` і `LocaleMiddleware` у `MIDDLEWARE`
(після `SessionMiddleware`, перед `CommonMiddleware`).

### 1.4. Поштові бекенди — куди «йде» лист

**Бекенд** — клас, який вирішує, що зробити з листом. Код відправки
(`send_mail(...)`) однаковий, міняється лише налаштування. У Django 6.1 —
п'ять вбудованих (`django/core/mail/backends/`):

| Бекенд | Що робить | Коли |
|---|---|---|
| `console.EmailBackend` | друкує лист у консоль `runserver` | розробка (зараз у нас) |
| `filebased.EmailBackend` | пише кожен лист у файл `.log` у папці | розробка, щоб переглянути пізніше |
| `locmem.EmailBackend` | складає листи в список `mail.outbox` | **тести** (Django вмикає сам у `TestCase`) |
| `dummy.EmailBackend` | нічого не робить | вимкнути пошту |
| `smtp.EmailBackend` | **справді відправляє** через SMTP-сервер | продакшн |

**Новий стиль (`MAILERS`, Django 6.1)** — параметри в `OPTIONS`:

```python
MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {
            'host': 'smtp.gmail.com',
            'port': 587,
            'use_tls': True,
            'username': os.environ.get('EMAIL_USER', ''),
            'password': os.environ.get('EMAIL_PASSWORD', ''),
            'timeout': 10,
        },
    },
    'file': {
        'BACKEND': 'django.core.mail.backends.filebased.EmailBackend',
        'OPTIONS': {'file_path': BASE_DIR / 'sent_emails'},
    },
}

DEFAULT_FROM_EMAIL = 'shop@example.com'
```

- `host` для SMTP **обов'язковий** — без нього `InvalidMailer: OPTIONS
  must define 'host'`.
- `use_tls` (порт **587**, STARTTLS) і `use_ssl` (порт **465**) —
  взаємовиключні; обидва `True` → помилка.
- Кілька псевдонімів — як кілька баз у `DATABASES`: `'default'`
  використовується завжди, інший — `send_mail(..., using='file')`.
- `DEFAULT_FROM_EMAIL` **не** застарів — це адреса «Від кого», якщо в
  `send_mail` не вказано `from_email`. `SERVER_EMAIL` — від кого листи
  з помилками адмінам (`ADMINS`).

**Старий стиль (до 6.1, у більшості підручників)** — без `MAILERS`:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_PASSWORD', '')
```

Працює в 6.1 з попередженням `RemovedInDjango70Warning`, але **разом із
`MAILERS` не можна** (розділ 1.1).

**Gmail:** звичайний пароль акаунта не підійде — потрібен **пароль
застосунку** (App Password, при ввімкненій двоетапній перевірці). Логін і
пароль — тільки з оточення, як ключі Stripe.

Як у 1С: `MAILERS` ≈ налаштування `ИнтернетПочтовыйПрофиль`
(`АдресСервераSMTP`, `ПортSMTP`, `ПользовательSMTP`, `ИспользоватьSSLSMTP`),
а `console`/`locmem` — те, чого в 1С нема: «відправка» без справжнього
сервера для налагодження й тестів.

---

## 2. За викладачем: лист «замовлення оформлено»

### 2.1. Виклик у `payment_webhook` (скриншот 20:14)

Після збереження оплаченого замовлення викладач додав один рядок:

```python
                try:
                    order = Order.objects.get(id=order_id)
                    order.paid = True
                    order.status = 'paid'
                    order.save(update_fields=['paid', 'status'])
                    send_order_confirmation_email(order)
                except Order.DoesNotExist:
                    return HttpResponse(status=404)
```

- лист іде **з webhook**, а не з `payment_completed`: лише webhook доводить
  оплату (урок 21, 2.3);
- транзакції тут нема (autocommit), тож `save()` уже зафіксовано до
  відправки — `on_commit` не потрібен. Якби код був в `atomic`, лист
  треба було б обгорнути в `transaction.on_commit(...)` (урок 21, 1.4);
- у views.py зверху — імпорт `from .utils import send_order_confirmation_email`.

### 2.2. `orders/utils.py` (скриншот 20:15)

```python
from django.contrib.messages.context_processors import messages
from django.core.mail import send_mail
from django.conf import settings


def send_order_confirmation_email(order):
    subject = f'Замовлення №{order.id} успішно оформлено'
    message = (
        f"Вітаю, {order.first_name} {order.last_name}!\n\n"
        f"Дякуємо за ваше замовлення №{order.id}.\n"
        f"Загальна вартість: {order.get_total_cost()} грн.\n"
        f"Адреса доставки: {order.city}, {order.address} \n\n"
        f"Ми зв'яжемося з Вами найближчим часом!"
    )
    recipient_list = [order.email]

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_list,
            fail_silently=False,
        )
        return True
    except Exception as ex:
        print(f"Помилка відправки емейла: {ex}")
        return False
```

Розбір:

- **`send_mail(subject, message, from_email, recipient_list)`** — найпростіший
  спосіб: один текстовий лист кільком отримувачам. Куди він «піде» —
  вирішує бекенд з `MAILERS` (у нас `console` → друк у консоль `runserver`).
- **`message = (f"..." f"...")`** — сусідні рядки в дужках Python склеює в
  один (неявна конкатенація), `\n` — перенос рядка в тексті листа.
- **`from_email=settings.DEFAULT_FROM_EMAIL`** — «від кого». У нашому
  `settings.py` його нема, тож береться стандартне `webmaster@localhost`.
- **`fail_silently=False`** — при збої `send_mail` кидає виняток (його ловить
  `except`). У Django 6.1 параметр `fail_silently` **застарів** (буде
  попередження) — замість нього радять власний `try/except`, який тут і так є.
- **`return True / False`** — результат «відправилось / ні»; у webhook його не
  перевіряють.
- **`except Exception` + `print`** — помилка SMTP не валить webhook; але
  `print` у продакшні ніхто не побачить — краще `logging`.

### 2.3. Помилки в коді викладача

1. **`order.get_total_cost()` — такого методу нема.** У моделі він
   `get_global_cost()` (урок 20, 13.4; та сама помилка була в шаблоні
   `process.html`, урок 21, 6.6). Наслідок гірший, ніж здається:
   `get_total_cost()` викликається під час **складання тексту листа — до
   `try`**, тому `except Exception` її **не ловить**:

   ```
   AttributeError: 'Order' object has no attribute 'get_total_cost'.
   Did you mean: 'get_global_cost'?
   ```

   Виняток вилітає з `payment_webhook` → Stripe отримує **500** і повторює
   webhook знову й знову. Замовлення при цьому вже `paid` (бо `save()` був
   раніше), а лист не надходить ніколи.
   Виправлення — одне з двох: у `utils.py` писати `order.get_global_cost()`,
   або додати в модель псевдонім `get_total_cost`.
2. **`from django.contrib.messages.context_processors import messages`** —
   зайвий імпорт (PyCharm додав автоматично), ніде не використовується:
   жовте попередження «1» у правому верхньому куті.
3. Підказка «2 usages» біля функції — її викликають у двох місцях; друге
   місце на скриншотах поки не видно.

**У практиці** `utils.py` і виклик у webhook — **точно як у викладача**.
Новий файл `orders/test_utils.py`: тест фіксує `AttributeError`, другий тест
(з тимчасовим `get_total_cost` через `patch.object`) показує, що інакше лист
доходить у `mail.outbox`. Два старі тести webhook (`test_payments.py`)
**падають** через помилку 1 — **43 тести, 2 errors**, поки помилку не
виправлено.

### 2.4. Виправлення помилки 1

У `orders/utils.py` один рядок:

```python
        f"Загальна вартість: {order.get_global_cost()} грн.\n"
```

Чому саме так: метод у моделі `Order` називається `get_global_cost()`
(урок 20, 13.4), а `get_total_cost` — назва «за звичкою» з підручників.
Python шукає атрибут на об'єкті під час виконання → не знаходить →
`AttributeError`. Підказка Python 3.12 сама каже: `Did you mean:
'get_global_cost'?`

Урок на майбутнє: **усе, що може впасти, — всередину `try`**. У викладача
`try` охоплює лише `send_mail`, а текст листа складається вище, тому
помилка в тексті валить увесь webhook.

`test_utils.py` тепер перевіряє, що лист потрапляє в `mail.outbox`
(тема, отримувач, сума, адреса). **42 тести, `OK`.** Зайвий імпорт
`messages` і `fail_silently` лишились як у викладача.

---

## 3. Файли: аватар покупця

Викладач додає покупцю (`Customer`) фото-аватар. Що для цього потрібно
(код викладача — за скриншотами нижче):

### 3.1. Поле в моделі — `ImageField`

```python
avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
```

- **`ImageField`** = `FileField` + перевірка, що це справді картинка
  (відкриває її через **Pillow**; без `pip install Pillow` —
  помилка `fields.E210` при `makemigrations`). У нас Pillow 12.3.0 вже є
  (з уроку 20, фото товарів).
- **`upload_to='avatars/'`** — підпапка всередині `MEDIA_ROOT`: файл ляже в
  `media/avatars/photo.jpg`. Можна з датою: `'avatars/%Y/%m/'`, або функцію
  `upload_to(instance, filename)`.
- **У базі лежить лише рядок-шлях** `avatars/photo.jpg` (колонка
  `varchar(100)`), сам файл — на диску. Тому потрібна **міграція**.
- `blank=True, null=True` — аватар необов'язковий, старі покупці без нього.
- Однакові імена: Django сам додасть суфікс (`photo_aB3dE9f.jpg`), файл
  не перезапишеться.

### 3.2. Що вміє `customer.avatar` (об'єкт `FieldFile`)

| Вираз | Що дає |
|---|---|
| `customer.avatar.name` | `avatars/photo.jpg` (те, що в базі) |
| `customer.avatar.url` | `/media/avatars/photo.jpg` — для `<img src>` |
| `customer.avatar.path` | повний шлях на диску |
| `customer.avatar.delete()` | видалити файл |
| `{% if customer.avatar %}` | чи є файл (без нього `.url` кидає `ValueError`) |

### 3.3. Ланцюжок завантаження

1. **`settings.py`** — `MEDIA_ROOT` / `MEDIA_URL` (розділ 1.2, вже є).
2. **`urls.py`** — роздача в розробці:
   `urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`
   (у нас вже є, з уроку 20).
3. **Форма в шаблоні** — обов'язково `enctype="multipart/form-data"`, інакше
   браузер пошле лише **ім'я** файлу, а не вміст:
   ```html
   <form method="post" enctype="multipart/form-data">
   ```
4. **View** — файли приходять **окремо** від `request.POST`:
   `form = CustomerForm(request.POST, request.FILES)`.
5. **Шаблон** — показ: `<img src="{{ customer.avatar.url }}">`.

Найчастіші помилки: забули `enctype` або `request.FILES` → форма
«валідна», а аватар порожній; забули `static(...)` в `urls.py` → картинка
404.

Як у 1С: `ImageField` ≈ присоединённый файл, що зберігається **в томі на
диску**, а в довіднику — лише посилання на нього; `upload_to` — підпапка
тому.

### 3.4. За викладачем: поле `avatar` у `Customer` (скриншот 20:33)

```python
class Customer(models.Model):
    ...
    city = models.CharField(verbose_name="City", max_length=50)
    avatar = models.ImageField(verbose_name="Avatar", upload_to="customers/avatars/%Y", null=True, blank=True)
    created_at = models.DateTimeField(verbose_name="Created at", auto_now_add=True)
```

- **`upload_to="customers/avatars/%Y"`** — `%Y` Django замінює на рік
  завантаження (як у `strftime`): файл ляже в
  `media/customers/avatars/2026/photo.jpg`. Навіщо рік — щоб у одній папці
  не накопичувались тисячі файлів.
- **`null=True, blank=True`** — аватар необов'язковий. Для файлового поля
  `null=True` зайве: Django зберігає «нема файлу» як порожній рядок `''`,
  тож вистачає `blank=True` (як для `CharField`). Працює й так.
- Поле додане **в модель покупця** (`Customer`), не в `Order`: аватар —
  властивість людини, а не замовлення.

Міграція: `python manage.py makemigrations orders` →
`orders/migrations/0009_customer_avatar.py` (`+ Add field avatar to
customer`), `migrate` — `OK`. **42 тести, `OK`.**

### 3.5. За викладачем: `CustomerProfileForm` (скриншот 20:34)

```python
from django import forms
from .models import Order, Customer


class OrderCreateForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['first_name', 'last_name', 'email', 'phone', 'address', 'city']


class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone', 'address', 'city']
```

- **`CustomerProfileForm`** — форма редагування профілю покупця, `ModelForm`
  на модель `Customer`: поля й валідацію бере з моделі.
- **`email` у списку нема** — його не дають міняти в профілі (email
  прив'язаний до користувача / використовується для листів).
- **`avatar` у списку поки нема** — курсор викладача стоїть після
  `'last_name',`, ймовірно, зараз допише. Без `'avatar'` у `fields` поле
  у формі не з'явиться, і файл не збережеться, навіть якщо передати
  `request.FILES`.
- Нагадування (3.3): для форми з файлом у view —
  `CustomerProfileForm(request.POST, request.FILES, instance=customer)`,
  у шаблоні — `enctype="multipart/form-data"`.

**У практиці** — форма точно як у викладача.

### 3.6. За викладачем: `avatar` у формі + `clean_avatar` (скриншот 20:39)

```python
class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone', 'address', 'city', 'avatar']

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar:
            if avatar.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Розмір файлу не повинен перевищувати 2Мб")
            valid_extensions = ['.jpg', '.jpeg', 'png', 'webp']
            if not any(avatar.name.lower().endswith(ext) for ext in valid_extensions):
                raise forms.ValidationError("Дозволені лише формати зображень: JPG, PNG, WEBP")
        return avatar
```

- **`clean_<поле>()`** — власна перевірка одного поля (урок 10). Django
  викликає її **після** вбудованої перевірки поля і кладе результат у
  `cleaned_data['avatar']`. Помилка `ValidationError` прив'язується саме до
  поля `avatar` (`form.errors['avatar']`). **Обов'язково `return avatar`** —
  інакше в `cleaned_data` опиниться `None` і файл загубиться.
- **`if avatar:`** — поле необов'язкове; без файлу перевірки пропускаються.
- **`avatar.size`** — розмір у **байтах**; `2 * 1024 * 1024` = 2 МБ.
- **`avatar.name.lower().endswith(ext)`** — перевірка розширення за **іменем**
  файлу; `.lower()` — щоб пройшло `photo.JPG`.
- **`any(... for ext in ...)`** — генератор: `True`, якщо хоч одне розширення
  підійшло (зупиняється на першому збігу).

Хто що перевіряє:

| Перевірка | Хто | Помилка |
|---|---|---|
| файл узагалі картинка (`virus.png` з текстом) | вбудований `forms.ImageField` (Pillow) | «Завантажте правильне зображення…» |
| розмір > 2 МБ | `clean_avatar` | «Розмір файлу не повинен перевищувати 2Мб» |
| розширення не jpg/png/webp (напр. `.gif`) | `clean_avatar` | «Дозволені лише формати…» |

**Неточність у викладача:** `'png'` і `'webp'` **без крапки**, а `'.jpg'`,
`'.jpeg'` — з крапкою. Працює (`me.png` закінчується на `png`), але
пропустить і `mepng` без розширення. Правильніше — однаково з крапкою.
Готовий вбудований варіант тієї ж перевірки:
`validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])]`.

**Міграція.** Викладач запускає `makemigrations` — потрібна вона через
**поле моделі** `avatar` (3.4), а не через форму: форми в базі не
зберігаються. У нас міграція `0009_customer_avatar` вже є, повторний
`makemigrations` → `No changes detected`.

**У практиці** — точно як у викладача. Новий `orders/test_forms.py`
(картинки генерує Pillow): без аватара — ок, PNG — ок, GIF — помилка
розширення, PNG > 2 МБ — помилка розміру, текст під іменем `.png` —
помилка вбудованої перевірки. **47 тестів, `OK`.**

---

## 4. Інтернаціоналізація (i18n)

### 4.1. За викладачем: імпорт `gettext` у `settings.py` (скриншот 20:42)

```python
from pathlib import Path
import os
from django.utils.translation import gettext
```

- Видно шапку файлу викладача: **`Generated by 'django-admin startproject'
  using Django 5.2.18`**. У викладача **Django 5.2**, у нас **6.1.1**. Тому
  в нього пошта налаштовується старим `EMAIL_*` (без `MAILERS`, розділ 1.1)
  — переносячи його налаштування пошти, пам'ятати про конфлікт.
- `gettext` знадобиться для назв мов у `LANGUAGES`:
  `('uk', ...('Ukrainian'))`, щоб назву мови теж можна було перекласти.

**Пастка — `gettext` vs `gettext_lazy`:**

| Функція | Коли перекладає | Де вживати |
|---|---|---|
| `gettext('Text')` | **одразу**, в момент виклику | у view, у функціях — коли вже відома мова запиту |
| `gettext_lazy('Text')` | **пізніше**, коли рядок реально покажуть | `settings.py`, моделі (`verbose_name`), форми — усе, що виконується при **імпорті** |

Перевірено: якщо в `settings.py` написати
`LANGUAGES = [('uk', gettext('Ukrainian')), ...]`, Django **не стартує**:

```
django.core.exceptions.AppRegistryNotReady: The translation infrastructure
cannot be initialized before the apps registry is ready. Check that you
don't make non-lazy gettext calls at import time.
```

`settings.py` читається **першим**, переклади ще не завантажені. Правильно
(так і в документації Django):

```python
from django.utils.translation import gettext_lazy as _

LANGUAGES = [
    ('uk', _('Ukrainian')),
    ('en', _('English')),
]
```

`_` — загальноприйняте коротке ім'я для функції перекладу (звідси й
`makemessages` шукає рядки в `_('...')`).

Як у 1С: `gettext` ≈ `НСтр()` — повертає рядок мовою поточного сеансу;
`gettext_lazy` — те саме, але «відкладений виклик».

**У практиці** — імпорт додано точно як у викладача; поки він не
використовується, тому нічого не ламає.

### 4.2. За викладачем: `gettext_lazy as _` у `forms.py` (скриншот 20:50)

```python
from django import forms
from .models import Order, Customer
from django.utils.translation import gettext_lazy as _
```

- У формах — саме **`gettext_lazy`**: клас форми (і її повідомлення,
  `labels`, `help_texts`) створюється **при імпорті модуля**, коли мова
  запиту ще невідома. Лінивий рядок перекладеться пізніше — коли форму
  покажуть конкретному користувачу його мовою (4.1).
- **`as _`** — коротке ім'я; далі рядки обгортаються так:
  `_("Розмір файлу не повинен перевищувати 2Мб")`. Саме виклики `_()`
  знаходить команда `makemessages` і виносить у файл перекладів `.po`.
- Поки `_` ніде не викликається — PyCharm сірить імпорт (unused).
- Порядок імпортів у викладача не за PEP 8 (стороння `django` після
  локального `.models`) — на роботу не впливає.

**У практиці** — імпорт додано точно як у викладача.

### 4.3. За викладачем: `labels` у `CustomerProfileForm` (скриншот 20:52)

```python
class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone', 'address', 'city', 'avatar']
        labels = {
            'first_name': _("Ім'я"),
            'last_name': _("Прізвище"),
            'phone': _("Телефон"),
            'address': _("Адреса доставки"),
            'city': _("Місто"),
        }
```

- **`Meta.labels`** — підписи полів у формі (`<label>`). Без них `ModelForm`
  бере `verbose_name` з моделі: `First Name`, `City`…
- Кожен підпис обгорнуто в **`_()`** (`gettext_lazy`) — це рядки для
  перекладу. Поки файлів перекладу нема, показується сам рядок як є.
- **`avatar` у `labels` нема** — підпис лишиться з моделі: `Avatar`.
- **`Ім'я` у подвійних лапках** — бо всередині апостроф.

**Нюанс:** вихідні рядки викладач пише **українською**. Зазвичай у
`_()` пишуть мовою за замовчуванням проєкту (часто англійською), а
`.po`-файли дають переклади на інші мови. Тут вихідна мова — українська,
тож перекладати доведеться на англійську (`locale/en/...`).

**У практиці** — точно як у викладача; тест `test_labels`: `address` →
«Адреса доставки», `avatar` → «Avatar». **48 тестів, `OK`.**

### 4.4. За викладачем: переклад у шаблоні `process.html` (скриншот)

```html
{% load i18n %}
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{% trans "Оплата замовлення" %} №{{ order.id }}</title>
    ...
                        <h2 class="card-title mb-4">{% trans "Оплата замовлення" %} №{{ order.id }}</h2>
```

- **`{% load i18n %}`** — підключає бібліотеку тегів перекладу. Без неї
  `{% trans %}` дає `TemplateSyntaxError: Invalid block tag 'trans'`.
  Підключається **в кожному шаблоні окремо** (навіть якщо є в `base.html`
  — не успадковується). Ставлять першим рядком.
- **`{% trans "Текст" %}`** — шаблонний аналог `gettext()`: виводить переклад
  рядка мовою поточного запиту. У Django 3.1+ є ще нова назва
  **`{% translate %}`** — те саме, `trans` лишився як синонім.
- **`№{{ order.id }}` — поза `trans`**: у `{% trans %}` не можна вставляти
  змінні. Для речення зі змінною є `{% blocktrans %}` / `{% blocktranslate %}`:
  `{% blocktranslate with id=order.id %}Оплата замовлення №{{ id }}{% endblocktranslate %}`
  — це краще для перекладачів (в інших мовах номер може стояти в іншому місці).
- Рядок 16 («Сума до сплати…») викладач ще набирає — перенесу з наступного
  скриншота. Там досі `{{ order.get_total_cost }}` — помилка з уроку 21
  (6.6): метод у моделі `get_global_cost`, сума виводиться порожньою.
- `<html lang="en">` — лишився `en`, хоча текст українською; при
  багатомовності правильно `lang="{{ LANGUAGE_CODE }}"` (контекст-процесор
  `i18n`).

**У практиці** — рядки 1, title і h2 точно як у викладача.

### 4.5. Мова та часовий пояс у `settings.py`

Викладач виставив локалізацію й часовий пояс (скриншота ще нема —
код перенесу точно, коли буде). Що там зазвичай:

```python
LANGUAGE_CODE = 'uk'          # мова за замовчуванням (було 'en-us')
TIME_ZONE = 'Europe/Kyiv'     # часовий пояс (було 'UTC')
USE_I18N = True               # переклади (i18n)
USE_TZ = True                 # дати в базі — в UTC, показ — у TIME_ZONE
```

- **`LANGUAGE_CODE`** — мова, якою сайт говорить, якщо не визначено іншу
  (з браузера, сесії чи URL через `LocaleMiddleware`). Код мови —
  **`uk`**, не `ua` (`ua` — код країни). Від нього залежать і вбудовані
  переклади Django: адмінка, повідомлення валідації («Це поле
  обов'язкове»), назви місяців.
- **`TIME_ZONE`** — назва з бази IANA. Сучасна назва — **`Europe/Kyiv`**
  (стара `Europe/Kiev` теж працює). На Windows базу часових поясів дає
  пакет **`tzdata`** (у нас 2026.3 — є).
- **`USE_TZ = True`** — у базі час зберігається **в UTC**, а в шаблонах і
  формах перетворюється в `TIME_ZONE`. Тому `created_at` у SQLite «на 2–3
  години менше», ніж на сторінці, — це нормально.
- **i18n vs l10n:** i18n (internationalization) — *підготувати* сайт до
  кількох мов (`_()`, `{% trans %}`); l10n (localization) — *показати*
  дати, числа, валюту за правилами мови: з `uk` дата — `27 жовтня 2026 р.`,
  дробові — з комою `19,99`. Окремого `USE_L10N` з Django 5.0 нема — завжди
  ввімкнено.

Як у 1С: `LANGUAGE_CODE` ≈ мова інтерфейсу / `ТекущийКодЛокализации()`;
`USE_TZ` ≈ `МестноеВремя()` / `УниверсальноеВремя()` — зберігаємо в
універсальному, показуємо в місцевому.

### 4.6. За викладачем: `LANGUAGE_CODE`, `LANGUAGES`, `LOCALE_PATHS` (скриншот)

Кінець `settings.py` викладача:

```python
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'noreply@ecommerce.local'

LANGUAGE_CODE = 'uk'
LANGUAGES = [
    ('uk', _('Українська')),
    ('en', _('English')),
]
LOCALE_PATHS = [
    os.path.join(BASE_DIR, 'locale')
]
```

- **`EMAIL_BACKEND`** — старий (Django 5.2) спосіб із розділу 1.4; у нас
  замість нього `MAILERS`, тому цей рядок **не переносимо** (разом
  із `MAILERS` Django не стартує). **`DEFAULT_FROM_EMAIL`** — «від кого»
  для листа з розділу 2 — переносимо.
- **`LANGUAGE_CODE = 'uk'`** — **другий раз** у файлі: вище, в блоці
  `# Internationalization`, лишилось `'en-us'`. Python просто перезапише
  змінну — діє останнє присвоєння, тому `uk`. PyCharm підкреслює
  дублікат. Охайніше — змінити значення в старому місці, а не дописувати.
- **`LANGUAGES`** — список мов, між якими сайт може перемикатись:
  `(код, назва)`. Без нього Django вважає доступними всі ~100 мов.
  Назви — через `_()`, щоб у перемикачі «English» по-українськи
  показалось як «Англійська».
- **`LOCALE_PATHS`** — де шукати наші файли перекладів:
  `locale/<мова>/LC_MESSAGES/django.po` (`.mo`). `os.path.join(BASE_DIR,
  'locale')` = `BASE_DIR / 'locale'` (старий і новий стиль шляхів).
- Часового поясу на скриншоті не видно — `TIME_ZONE` лишається `'UTC'`
  (у нас), поки не буде скриншота.

**Помилка викладача:** у `settings.py` імпортовано
`from django.utils.translation import gettext` (4.1), а вжито **`_`**. Такого
імені нема:

```
NameError: name '_' is not defined
```

Перевірено: `manage.py check` падає, сайт не запускається. Навіть якщо
дописати `import gettext as _` — буде `AppRegistryNotReady` (4.1, звичайний
`gettext` при імпорті). Правильно — один рядок:

```python
from django.utils.translation import gettext_lazy as _
```

**У практиці** — точно як у викладача (без `EMAIL_BACKEND`), тому проєкт
зараз **не стартує** — `NameError`.

### 4.7. За викладачем: папка `locale` (скриншот)

У терміналі PyCharm (PowerShell), у корені проєкту (там, де `manage.py`):

```powershell
mkdir locale -ErrorAction SilentlyContinue
```

- **`mkdir locale`** — створює папку з `LOCALE_PATHS` (4.6). Сюди
  `makemessages` покладе `locale/en/LC_MESSAGES/django.po`.
- **`-ErrorAction SilentlyContinue`** — параметр PowerShell: якщо папка вже є,
  не показувати червону помилку (аналог `mkdir -p` у Linux).
- **Порожню папку git не зберігає** — з'явиться в коміті, коли в ній
  будуть `.po`-файли.

**Пастка наступного кроку — Windows.** `makemessages` і `compilemessages`
самі не перекладають, а викликають програми **GNU gettext**: `xgettext`
(знайти рядки `_()`/`{% trans %}`), `msgfmt` (зібрати `.po` → `.mo`). На
Linux/macOS вони зазвичай є, на Windows — **ні**, і буде:

```
CommandError: Can't find xgettext. Make sure you have GNU gettext tools 0.19 or newer installed.
```

Перевірено: у нас `xgettext`/`msgfmt` не встановлені. Встановлення на
Windows (збірка mlocati, офіційно рекомендована в документації Django):

```powershell
winget install mlocati.GetText
```

після чого **перезапустити** термінал/PyCharm, щоб оновився `PATH`.

**У практиці** — папку `locale` створено.

### 4.8. За викладачем: `makemessages -l uk` (скриншот 20:58)

```powershell
python manage.py makemessages -l uk
```

- **`makemessages`** проходить усі `.py` і шаблони проєкту, збирає рядки з
  `_()`, `gettext_lazy()`, `{% trans %}`, `{% blocktranslate %}` і пише їх у
  **`locale/uk/LC_MESSAGES/django.po`**:

  ```po
  #: orders/forms.py:20
  msgid "Адреса доставки"
  msgstr ""
  ```

  `msgid` — вихідний рядок (як у коді), `msgstr` — переклад, який
  заповнюємо руками. Коментар `#:` — де рядок знайдено.
- **`-l uk`** (`--locale`) — для якої мови створити файл. Для кількох:
  `-l uk -l en`; для всіх, що вже є в `locale/`: `-a`.
- Повторний запуск **не затирає** вже перекладене — лише додає нові рядки
  й позначає змінені як `#, fuzzy` (такі `compilemessages` пропускає, поки
  не прибрати мітку).
- Далі: заповнити `msgstr` → `python manage.py compilemessages` → поруч
  з'явиться **`django.mo`** (двійковий, його й читає Django). Без `.mo`
  переклад не працює.

**Нюанс:** вихідні рядки в нас **українські** (4.3), тож у
`locale/uk/...django.po` переклад вийде «українська → українська»
(`msgstr` = `msgid`), сенсу мало. Справді потрібен файл для **англійської**:
`makemessages -l en` → `msgid "Адреса доставки"` / `msgstr "Delivery address"`.

**Що з `NameError` (4.6):** з `_` без імпорту `makemessages` теж упаде
(Django читає `settings.py` першим). Схоже, викладач імпорт уже правив: у
рядку статусу PyCharm `15:50 (12 chars)` — виділено 12 символів у рядку 15
(рядок імпорту), найімовірніше `gettext_lazy`. Чи запустилась команда і
точний вигляд імпорту — з наступного скриншота.

### 4.9. Виправлення: `_` у `settings.py`, gettext, перший `.po`

**1. Імпорт у `settings.py`** (помилка з 4.6):

```python
from django.utils.translation import gettext_lazy as _
```

`manage.py check` → `System check identified no issues`. **48 тестів, `OK`.**

**2. GNU gettext на Windows** (4.7):

```powershell
winget install --id mlocati.GetText -e
```

Встановилось у `%LOCALAPPDATA%\Programs\gettext-iconv\bin` (`xgettext`
1.0), шлях додано в `PATH` користувача. **Термінал/PyCharm, відкриті до
встановлення, `xgettext` не бачать** — їх треба перезапустити.

**3. `makemessages -l uk`** — створено `locale/uk/LC_MESSAGES/django.po`,
8 рядків:

| Рядок | Звідки |
|---|---|
| `Українська`, `English` | `settings.py` — `LANGUAGES` |
| `Ім'я`, `Прізвище`, `Телефон`, `Адреса доставки`, `Місто` | `orders/forms.py` — `labels` |
| `Оплата замовлення` | `templates/orders/process.html:6` і `:15` — **один** запис на два місця |

Шапка файлу: `#, fuzzy` (поки не заповнено), `Plural-Forms` — правило
множини для української (3 форми: 1 товар / 2 товари / 5 товарів; Django
підставив сам).

Попередження `vc-mtime: git diff returned an unexpected file name: РЈСЂРѕРє 22/...`
— gettext 1.0 пробує взяти дату файлу з git і не розуміє кирилицю в
шляху (`Урок 22`). На результат не впливає.

### 4.10. Викладач теж ставить gettext (скриншот 21:01)

`makemessages` у викладача впав на `Can't find xgettext` (4.7) — і він
поставив **той самий пакет** через `winget` (у терміналі той самий файл
`gettext1.0-iconv1.19-shared-64.exe` з `github.com/mlocati/gettext-iconv-windows`):

```
Вы согласны с условиями? [Y] Да [N] Нет: y
Скачивание https://github.com/mlocati/gettext-iconv-windows/releases/download/v1.0-v1.19/gettext1.0-iconv1.19-shared-64.exe
Хэш установщика успешно проверен
Установщик запросит запуск от имени администратора. Ожидайте запроса.
Успешно установлено
```

- `winget` — менеджер пакетів Windows (як `apt` у Linux): качає
  інсталятор, **перевіряє хеш** (що файл не підмінено), ставить.
- Згода з умовами — `y` (у скрипті — `--accept-package-agreements`).
- Після встановлення — **перезапустити термінал PyCharm**, інакше `PATH`
  старий і `xgettext` не знайдеться (у викладача, найімовірніше, так і
  буде на наступному запуску).

У нас уже встановлено (4.9) — нічого не робимо.

### 4.11. У викладача: імпорт виправлено, `makemessages` пройшов (скриншот)

```python
from django.utils.translation import gettext_lazy as _
```

```
(.venv) PS ...\ecommerce_shop> python manage.py makemessages -l uk
processing locale uk
```

- Рядок 15 `settings.py` у викладача тепер **точно такий, як наше
  виправлення в 4.9** — `NameError` (4.6) він прибрав так само.
- Термінал PyCharm перезапущено (новий заголовок `Windows PowerShell`) —
  тому `xgettext` знайшовся (4.10).
- `processing locale uk` — створено `locale/uk/LC_MESSAGES/django.po` (у дереві
  проєкту зліва), як і в нас.
- Попередження `vc-mtime` у викладача нема — у його шляху
  (`C:\Users\User\PycharmProjects\ecommerce_shop`) немає кирилиці.

**У практиці** — збігається з викладачем, нічого міняти не треба.

### 4.12. За викладачем: `compilemessages` (скриншот 21:04)

```powershell
python manage.py compilemessages
```

- Збирає кожен `django.po` → **`django.mo`** (двійковий, швидкий для
  читання). У дереві викладача поруч з'явився `locale/uk/LC_MESSAGES/django.mo`.
  Django читає **тільки `.mo`**: змінив `.po` — знову `compilemessages` і
  перезапуск `runserver`.
- Порожні `msgstr ""` у `.mo` не потрапляють — для них показується
  `msgid` як є.

**Пастка у викладача — `.venv` всередині проєкту.** Без `-l` команда
обходить **усі** папки від поточної — і в нього перекомпілювала сотні
файлів самого Django:

```
processing file django.po in C:\Users\User\PycharmProjects\ecommerce_shop\.venv\Lib\site-packages\django\contrib\auth\locale\lv\LC_MESSAGES
processing file django.po in ...\.venv\...\auth\locale\es\LC_MESSAGES
...
processing file django.po in C:\Users\User\PycharmProjects\ecommerce_shop\locale\uk\LC_MESSAGES
```

Довго і даремно (лізе в чужі пакети). Правильно — обмежити:

```powershell
python manage.py compilemessages -l uk                 # лише одна мова
python manage.py compilemessages --ignore=.venv        # пропустити папку
```

(`makemessages` `.venv` пропускає сам, а `compilemessages` — ні.) У нас
`.venv` лежить у `D:\PY`, поза проєктом, тому оброблено лише наш файл.

**Нові рядки в `.po` викладача.** Внизу файлу видно рядки, яких у нас ще
нема, — отже він обгорнув у `{% trans %}` ще частину `process.html`:

```po
#: .\templates\orders\process.html:16
msgid "грн"

#: .\templates\orders\process.html:19
msgid "Сплатити через"

#: .\templates\orders\process.html:21
msgid "Скасувати та повернутися"
```

- `грн` — окремий `trans` для валюти (рядок 16, «Сума до сплати…»);
- `Сплатити через` — без `Stripe`: назву сервісу не перекладають, вона
  поза `trans`;
- `Скасувати та повернутися` — **новий текст** посилання (було
  «Скасувати»).

Сам `process.html` після цих змін на скриншотах ще не видно — перенесу з
наступного.

**У практиці:** `compilemessages` → `django.mo` (602 байти).

### 4.13. `process.html` — відновлено за `.po` викладача

Самого шаблону викладач не показав; відновлено за рядками з його
`django.po` (4.12) — номери рядків 16, 19, 21 збігаються з нашим файлом:

```html
{% load i18n %}
...
    <title>{% trans "Оплата замовлення" %} №{{ order.id }}</title>
...
                        <h2 class="card-title mb-4">{% trans "Оплата замовлення" %} №{{ order.id }}</h2>
                        <p class="text-muted">{% trans "Сума до сплати" %}: <strong>{{ order.get_total_cost }} {% trans "грн" %}</strong></p>
                        <form action="{% url 'orders:payment_process' order.id %}" method="post">
                            {% csrf_token %}
                            <button type="submit" class="btn btn-success btn-lg w-100 mt-3">{% trans "Сплатити через" %} Stripe</button>
                        </form>
                        <a href="{% url 'orders:payment_canceled' order.id %}" class="btn btn-link text-danger mt-3">{% trans "Скасувати та повернутися" %}</a>
```

- **Що в `trans`, а що ні:** перекладається лише текст. Поза `trans` —
  змінні (`{{ order.id }}`, сума), розділові знаки (`:`, `№`) і назва
  сервісу `Stripe`.
- **Два `trans` в одному рядку** (16) — у `.po` це два окремі записи з
  однаковою позицією `process.html:16`.
- Розрізаний текст («Сума до сплати» + «:» + сума + «грн») перекладачу
  незручний: порядок слів в іншій мові не змінити. Цілим реченням —
  `{% blocktranslate with total=order.get_total_cost %}Сума до сплати:
  {{ total }} грн{% endblocktranslate %}`.
- `{{ order.get_total_cost }}` — як і раніше, помилка з уроку 21 (6.6):
  методу нема, сума порожня.

`makemessages -l uk` → у `.po` 13 рядків, ті самі, що в викладача
(`Сума до сплати`, `грн`, `Сплатити через`, `Скасувати та повернутися`
додались), `compilemessages -l uk` → новий `.mo`. **48 тестів, `OK`.**

### 4.14. За викладачем: `runserver` після перекладів (скриншот 21:06)

```
Django version 5.2.18, using settings 'ecommerce_shop.settings'
Starting development server at http://127.0.0.1:8000/
Not Found: /
[27/Oct/2026 21:05:58] "GET / HTTP/1.1" 404 2632
Not Found: /favicon.ico
[27/Oct/2026 21:06:01] "GET /favicon.ico HTTP/1.1" 404 2683
```

- Сервер стартує — отже `settings.py` з `gettext_lazy as _`, `LANGUAGES`,
  `LOCALE_PATHS` і `.mo` підхопились без помилок.
- **`GET /` → 404** — у викладача на корінь сайту **немає маршруту**
  (каталог підключено не на `''`). При `DEBUG = True` Django показує
  жовту сторінку 404 зі списком усіх URL-шаблонів — з неї видно, куди
  йти (`orders/...`, `admin/`). У нас корінь `''` → `catalog.urls`
  (урок 20), тож `/` відкриває каталог.
- **`/favicon.ico` → 404** — браузер сам просить іконку вкладки; її в
  проєкті нема. Нешкідливо.
- Після `compilemessages` перезапускати `runserver` **не треба**: його
  автоперезавантаження стежить і за `*.mo` у `locale/`
  (`django/utils/translation/reloader.py`) і скидає кеш перекладів.
  Достатньо оновити сторінку. Змінений `.po` без `compilemessages` — не
  подіє.

### 4.15. Виправлено суму в `process.html`

```html
<p class="text-muted">{% trans "Сума до сплати" %}: <strong>{{ order.get_global_cost }} {% trans "грн" %}</strong></p>
```

- Було `{{ order.get_total_cost }}` (помилка викладача з уроку 21, 6.6) —
  у шаблоні **неіснуючий** метод не дає помилки, Django тихо підставляє
  порожній рядок, тому було «Сума до сплати: **грн**». У Python (розділ 2.3)
  та сама помилка валила webhook — шаблони «пробачають», код — ні.
- Тепер на сторінці замовлення №1: **`10500,00 грн`** — з **комою**: це вже
  l10n (4.5) — з `LANGUAGE_CODE = 'uk'` Django форматує `Decimal` за
  українськими правилами. З `en-us` було б `10500.00`.
- Шаблон перезапускати не треба — при `DEBUG = True` шаблони читаються
  з диска на кожен запит.

Тест `orders/test_templates.py`: замовлення з 2 × 10500.00 → на сторінці
`<strong>21000,00 грн</strong>`. **49 тестів, `OK`.**

### 4.16. У викладача: `/cart/` → 500 `TemplateDoesNotExist` (скриншот 21:22)

```
  File ".../django/template/loader.py", line 19, in get_template
    raise TemplateDoesNotExist(template_name, chain=chain)
django.template.exceptions.TemplateDoesNotExist: cart/detail.html
[27/Oct/2026 21:22:13] "GET /cart/ HTTP/1.1" 500 76045
```

`cart/urls.py` у викладача:

```python
from django.urls import path
from . import views

app_name = 'cart'

urlpatterns = [
    path('', views.cart_detail, name='cart_detail'),
    path('add/<int:product_id>', views.cart_add, name='cart_add'),
    path('remove/<int:product_id>', views.cart_remove, name='cart_remove'),
]
```

- Маршрут є (`''` → `cart_detail`), view виконалась, але
  `render(request, 'cart/detail.html', ...)` **не знайшла шаблон**: такого
  файлу нема ні в `templates/cart/`, ні в `cart/templates/cart/`. Шаблон
  кошика у викладача нема.
- **`TemplateDoesNotExist` → 500**, а не 404: адреса правильна, зламався
  сервер. На жовтій сторінці DEBUG є блок **Template-loader postmortem** —
  список усіх папок, де Django шукав файл (`DIRS`, потім `APP_DIRS`), з
  позначкою `Source does not exist`. Перше, куди дивитись при цій помилці.
- Виправлення — створити файл з **тим самим ім'ям**, що в `render`, або
  змінити ім'я в `render`.
- Дрібниця: `'add/<int:product_id>'` **без `/` у кінці** — працює, але
  решта адрес проєкту зі слешем; `APPEND_SLASH` тут не допоможе (він
  додає слеш, а не прибирає).

**У нас** `/cart/` → **200**: view рендерить `cart/cart.html`, файл є
(`cart/templates/cart/cart.html`, урок 20).

### 4.17. За викладачем: шаблон кошика `templates/cart/detail.html` — початок (скриншот 21:28)

Викладач створив файл **`templates/cart/detail.html`** (коренева папка
`templates`, як і `orders/process.html`) — ім'я збігається з `render` у
`cart_detail` (4.16). У терміналі після цього `GET /cart/` → **200**
(спершу 123 байти — порожній файл, потім 127).

Що вже написано:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Кошик товарів</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
</head>
<body class="bg-light">
    <div class="container mt-5">
        <h1 class="mb-4">Ваш кошик товарів</h1>

        {% if cart %}
            <div class="table-responsive bg-white p-4 rounded shadow-sm">
                <table class="table align-middle">
                    <thead>
                        <tr>
                    </thead>
                </table>
            </div>
            ...
```

- Каркас той самий, що в `process.html`: Bootstrap 5.3 з CDN, `bg-light`,
  `container mt-5` (урок 21, 6.3).
- **`{% if cart %}`** — чи є щось у кошику. Об'єкт `Cart` (урок 20) має
  `__len__` → порожній кошик у `if` = `False`. Далі, найімовірніше,
  `{% else %}` «Кошик порожній».
- **`table-responsive`** — обгортка, щоб широка таблиця на телефоні
  прокручувалась вбік, а не ламала сторінку; `bg-white p-4 rounded
  shadow-sm` — біла картка з відступом, заокругленням і тінню;
  **`table align-middle`** — таблиця Bootstrap, вміст комірок по центру
  по вертикалі (картинка товару й текст на одному рівні).
- **`<thead>` / `<tr>`** — шапка таблиці, рядок; далі будуть `<th>` —
  заголовки колонок.
- `{% load i18n %}` і `{% trans %}` тут поки нема — текст звичайний.

**У нас** кошик — `cart/templates/cart/cart.html` (урок 20, короткий, на
`base.html`), view рендерить `cart/cart.html`. Шаблон викладача
перенесу, коли буде дописаний.

### 4.18. `detail.html` — кінець таблиці (скриншот 21:40)

Видно рядки 43–56 (середина 15–42 прокручена):

```html
                            <td>{{ item.total_price }} грн</td>
                            <td>
                                <form action="{% url 'cart:cart_remove' product.id %}" method="post">
                                    {% csrf_token %}
                                    <button type="submit" class="btn btn-sm btn-danger">Видалити</button>
                                </form>
                            </td>
                        </tr>
                        {% endwith %}
                    {% endfor %}
                    <tr class="fw-bold">
                        <td colspan="3" class="text-end">Разом до </td>
                    </tr>
                </tr>
```

- **`{% for item in cart %}` … `{% endfor %}`** — рядок таблиці на кожну
  позицію кошика. `Cart.__iter__` (урок 20) віддає словники з `product`,
  `quantity`, `price`, **`total_price`** — звідси `item.total_price`.
- **`{% with product=item.product %}` … `{% endwith %}`** — коротке ім'я
  всередині блоку: далі `product.id` замість `item.product.id`. Діє лише до
  `endwith`.
- **Видалення — `form method="post"` + `{% csrf_token %}`**, не посилання:
  дія змінює дані (кошик у сесії) → тільки POST (урок 20; GET-посиланням
  товар міг би «видалитись» від префетчу браузера чи пошукового бота).
  `btn-sm btn-danger` — маленька червона кнопка.
- **Рядок «Разом»:** `fw-bold` — жирний шрифт; **`colspan="3"`** — комірка
  на 3 колонки (Товар, Ціна, Кількість) → `text-end` притискає напис
  праворуч, під колонку суми. Текст «Разом до …» ще набирається.
- **Червоний маркер `1` у PyCharm** (вгорі праворуч) — помилка розмітки:
  рядок 56 `</tr>` зайвий — після `<tr class="fw-bold">…</tr>` (53–55)
  відкритого `<tr>` нема. Найімовірніше, лишився від автодоповнення
  `<tr>` у `<thead>` (4.17). Браузер його проігнорує, але краще прибрати.

### 4.19. Кошик викладача у браузері + наш `detail.html` (скриншот 21:49)

Викладач відкрив шаблон **як файл**: `file:///C:/Users/User/PycharmProjects/ecommerce_shop/templates/cart/detail.html`.
Браузер показав «сирий» HTML: теги Django — **текстом** (`{% if cart %}`,
`{% else %}`, `{% endif %}`), обидві гілки одночасно, таблиці не видно.

- Шаблон — це **не сторінка**, а заготовка: `{% %}` і `{{ }}` виконує
  **Django** на сервері (`render`). Браузер про них нічого не знає.
- Дивитись треба через сервер: `runserver` → `http://127.0.0.1:8000/cart/`.
- Таблиці не видно, бо `{% for %}`/`{% with %}` між `<tr>` браузер вважає
  сміттям у таблиці й викидає її вміст нагору (над карткою).

Зате видно дизайн решти сторінки:

- кошик **не порожній** → біла картка з двома кнопками: ліворуч
  «Продовжити покупки» (`btn-outline-primary` — рамка без заливки),
  праворуч «Оформити замовлення» (`btn-success btn-lg` — велика зелена);
  кнопки розведені по краях — `d-flex justify-content-between`;
- **порожній** (`{% else %}`) → блакитний `alert alert-info` по центру:
  «Ваш кошик наразі порожній» + синя `btn-primary` «Перейти до каталогу».

**У практиці** — `templates/cart/detail.html` зібрано за скриншотами 4.17,
4.18 і цим; середину таблиці (рядки 15–42) викладач не показав —
відновлено: `<th>` Товар / Ціна / Кількість / Сума / (порожня для кнопки),
у рядку — назва-посилання (`product.get_absolute_url`), `item.price`,
`item.quantity`, `item.total_price`. Рядок «Разом до сплати:» —
`{{ cart.get_total_price }} грн`. Зайвий `</tr>` з 4.18 не перенесено.

`cart_detail` тепер рендерить **`cart/detail.html`** (як у викладача);
старий `cart/templates/cart/cart.html` з уроку 20 лишився, але не
використовується. `cart` у шаблоні — з контекст-процесора (урок 20), у
view його не передаємо.

Тести `cart/tests.py`: порожній кошик → «Ваш кошик наразі порожній»,
без «Оформити»; 2 × 100.00 → назва, «Оформити замовлення», `200,00 грн`.
**51 тест, `OK`.**

### 4.20. `order_create` у викладача — нагадування (скриншот 21:50)

Викладач показав гілку `else` (GET) свого `order_create`:

```python
            cart.clear()
            # return render(request, 'orders/created.html', {'order': order})
            return redirect("orders:payment_process", order_id=order.id)
    else:
        initial_data = {}
        if request.user.is_authenticated and hasattr(request.user, 'customer_profile'):
            c = request.user.customer_profile
            initial_data = {
                'first_name': c.first_name,
                'last_name': c.last_name,
                'email': c.email,
                'phone': c.phone,
                'address': c.address,
                'city': c.city
            }
```

- **Автозаповнення форми замовлення** з профілю покупця: якщо користувач
  увійшов і в нього є `Customer` (`related_name='customer_profile'`),
  поля форми одразу заповнені — `OrderCreateForm(initial=initial_data)`.
- **`hasattr(request.user, 'customer_profile')`** — для `OneToOneField`
  звернення до неіснуючого профілю кидає `RelatedObjectDoesNotExist`;
  `hasattr` ловить цей виняток і повертає `False`.
- `initial` — лише **початкові значення** для показу (GET); при POST
  форма бере дані з `request.POST`.
- Закоментований `render(... 'orders/created.html' ...)` — стара версія до
  оплати (урок 20); тепер після замовлення — редірект на оплату (урок 21).

**У нас** — `order_create` уже такий самий (урок 21), нічого не міняли.
Аватар (розділ 3) сюди не потрапляє — в `Order` поля `avatar` нема.
