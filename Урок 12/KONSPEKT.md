# Урок 12 — Адміністративна панель та форми в Django

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 11

### Що потрібно пам'ятати

**Головна думка уроку 11.** `Model` — це не «клас з полями», а **опис
таблиці, з якого Django сам робить SQL**. Тип поля відповідає одразу за
три речі: колонку в базі, віджет у формі й перевірку при `full_clean()`.
Третє — саме те, на чому стоїть сьогоднішній урок: форми й адмінка не
вигадують нічого нового, вони **читають модель**.

**Поля й `Meta`.** `CharField(max_length=...)`, `TextField`,
`DecimalField(max_digits, decimal_places)` — для грошей тільки так,
`PositiveIntegerField` (безкоштовний `CHECK`), `SlugField`,
`DateTimeField(auto_now_add=)` проти `auto_now=`, `choices` (у базі код,
на екрані підпис). Опції: `null` (база) ≠ `blank` (форма), `default`,
`unique`, `db_index`, `validators`, `verbose_name`, `help_text` — два
останні видно саме у формах і в адмінці. `Meta`: `ordering`,
`verbose_name`/`verbose_name_plural`, `indexes`, `constraints`,
`db_table`.

**QuerySet лінивий.** `Book.objects.filter(...)` — ще не запит, а опис.
SQL летить при ітерації, `list()`, `len()`, `.count()`, `.first()`,
`.get()`, зрізі з кроком. Ланцюжок `.filter().exclude().order_by()[:10]`
— **один** SQL; кеш живе в самому об'єкті QuerySet, тому другий прохід
циклом — 0 запитів, а `Book.objects.filter(...)` заново — знову запит.

**Lookups.** `__gte`, `__in`, `__icontains`, `__date`, `__isnull`,
перехід по зв'язку через `__` (`book__publisher__name`). `Q` — АБО/НЕ,
`F` — «рахує база» (`F("price") * 2`), `values`/`values_list` — словники
й кортежі замість об'єктів. Пастки: `icontains` у SQLite не бачить
кирилицю; `distinct()` ламається об `Meta.ordering`; два `filter()` на
«багатьох» — це не те саме, що один з двома умовами.

**Зв'язки.** `ForeignKey` (1:N, `on_delete`, `related_name`),
`ManyToManyField` (+ `through` з власними полями), `OneToOneField`.
Зворотний бік — менеджер (`publisher.books.all()`).

**Агрегати.** `aggregate` — одне число на вибірку, `annotate` — число до
кожного рядка. `filter` **до** `annotate` = `WHERE`, **після** =
`HAVING` — сенс різний. `Count(..., distinct=True)` на двох зв'язках.
Порожня вибірка дає `None`, а не нуль.

**N+1.** `select_related` — FK/1:1, JOIN у той самий запит;
`prefetch_related` — M:N і зворотний 1:N, другий запит;
`Prefetch(queryset=...)` — щоб фільтр жив усередині, інакше
`.filter()` на зв'язку скидає кеш.

**Запис.** `save()` переписує **всі** колонки, `QuerySet.update()` —
один UPDATE без `save()` і без сигналів, `bulk_create`,
`get_or_create` / `update_or_create`, `transaction.atomic()`.

**Менеджери.** `objects` — звичайний атрибут класу, а не магія. Свій
`QuerySet` + `.as_manager()` дає ланцюжкові методи
(`Book.objects.in_stock().cheap()`).

**Безпека.** ORM параметризує все сам; діра лишається там, де підставляєш
**імена** (поле для `order_by`, таблицю) — їх треба звіряти з білим
списком. `raw()` і `cursor.execute()` — тільки з `%s`-параметрами.

### Питання для самоперевірки

1. Чому `blank=True` не додає нічого в базу, а `null=True` — додає? Для
   якого типу поля ставлять обидва?
2. Скільки SQL-запитів зробить `qs = Book.objects.filter(year=2024)`,
   якщо після нього нічого не робити?
3. `Book.objects.filter(price__gt=100).annotate(n=Count("authors"))` і
   те саме у зворотному порядку — де `WHERE`, а де `HAVING`?
4. `choices` — що реально лежить у колонці і як дістати підпис?
5. Чим `verbose_name` і `help_text` відрізняються від коментаря в коді
   і хто їх показує?
6. Коли `select_related` не допоможе взагалі?
7. Чому `obj.save()` після `obj.title = "..."` небезпечний, якщо той
   самий об'єкт хтось редагує паралельно, і що замість нього?

### Місток до уроку 12

На уроці 11 ми навчилися **описувати й діставати** дані. Але все, що ми
робили, — це скрипти `step_*.py` і `seed.py`: дані в базу клав
програміст. Сьогодні дані кладе **користувач**, а це зовсім інша задача
— його введенню не можна вірити.

Django дає для цього два рівні, і обидва ростуть з тієї самої моделі:

| Рівень | Для кого | Що пишемо |
|---|---|---|
| **Адмінка** (`admin.py`) | для себе, контент-менеджера, бухгалтера | десяток рядків налаштувань — CRUD готовий |
| **Форми** (`forms.py`) | для відвідувача сайту | свій шаблон, своя валідація, свій вигляд |

Для тебе це майже дослівно 1С: **адмінка — це «типова» форма списку й
форма елемента, які платформа малює сама з реквізитів довідника**;
`ModelForm` — та сама форма, але винесена на сайт і намальована руками.
Різниця в одному: у 1С форму елемента бачить користувач, а в Django
адмінка — **службовий вхід тільки для персоналу** (`is_staff`), і
відвідувача туди не пускають ніколи.

Що саме розберемо:

| Що | Що знаємо з уроків 10–11 | Що додасться |
|---|---|---|
| Адмінка | `admin.site.register(Post)` | `@admin.register`, `list_display`, `list_filter`, `search_fields`, `list_editable`, `readonly_fields`, `fieldsets`, інлайни, `actions`, свої колонки |
| Права | `createsuperuser` | `is_staff` / `is_superuser`, групи, права на модель |
| Форми | — | `Form` проти `ModelForm`, поля й віджети, `label`/`help_text` |
| Валідація | `full_clean()` у скрипті | `is_valid()`, `cleaned_data`, `clean_<field>()`, `clean()`, `ValidationError` |
| Шаблон форми | `{{ }}`, `{% for %}` | `{% csrf_token %}`, `form.as_p`, ручний рендер, `form.errors` |
| View | функція `request → HttpResponse` | патерн GET/POST, `redirect` після POST, `messages` |
| CBV | — | `ListView`, `DetailView`, `CreateView`, `UpdateView`, `DeleteView` |
| Файли | — | `FileField`/`ImageField`, `request.FILES`, `MEDIA_URL` |

Ключ до всього уроку — **POST/Redirect/GET**: форму показуємо на `GET`,
приймаємо на `POST`, і після успішного збереження **обов'язково**
`redirect`, а не `render`. Інакше F5 у браузері повторить POST і створить
дубль. У 1С про це не думаєш — там немає «оновити сторінку».

---

## 1. Де лежить практика

Заняття продовжує проєкт викладача з уроку 11 —
`Урок 11/практика/DjangoProject2` (моделі `Warehouse`, `Product`,
`WarehouseStock`, `Order`, `OrderItem`). Нові файли цього уроку:

| Файл | Про що |
|---|---|
| `my_app/management/commands/seed_data.py` | своя команда `manage.py` замість скрипта `seed.py` |
| `my_app/forms.py` | `ProductForm` — `ModelForm` і три рівні валідації |
| `my_app/views.py` | `product_list_view`, `product_create_view` — патерн GET/POST |
| `templates/my_app/product_form.html` | ручний рендер полів, `{% csrf_token %}` |
| `templates/my_app/product_list.html` | список + `messages` |

```powershell
cd "d:\PY\Урок 11\практика\DjangoProject2"
python manage.py seed_data
python manage.py runserver 8013   # /products/ і /products/add/
```

---

## 2. Своя команда `manage.py`

### 2.1. Навіщо, якщо є `seed.py`

`makemigrations`, `migrate`, `runserver`, `createsuperuser` — не «вбудовані
слова», а звичайні класи. Свій клас стає в той самий ряд.

Порівняння початку файлів. Було в `seed.py`:

```python
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject2.settings")
django.setup()

from my_app.models import Product  # noqa: E402
```

Стало в команді:

```python
from my_app.models import Product
```

Уся возня з `django.setup()` зникає: коли команду запускає `manage.py`,
Django до виклику `handle()` вже піднятий — налаштування прочитані,
застосунки завантажені, база підключена. Разом із цим зникає й
`# noqa: E402` — імпорти знову вгорі, як вимагає PEP 8.

### 2.2. Шлях до файла — єдина умова

Django шукає команди **строго** за цим шляхом:

```
my_app/
    management/
        __init__.py
        commands/
            __init__.py
            seed_data.py      ← ім'я файла = ім'я команди
```

Обидва `__init__.py` обов'язкові, інакше це не пакети і Django нічого не
знайде. Ім'я команди береться з **імені файла**: `seed_data.py` →
`manage.py seed_data`.

### 2.3. Скелет

```python
class Command(BaseCommand):
    """Сідер."""

    help = "Заповнює базу тестовими даними (ідемпотентно)"

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--clear", action="store_true", help="видалити замовлення перед заповненням"
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if options["clear"]:
            deleted, _ = Order.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"видалено об'єктів: {deleted}"))
        ...
        self.stdout.write(self.style.SUCCESS(f"складів: {Warehouse.objects.count()} ..."))
```

Клас **зобов'язаний** називатися `Command` — Django імпортує файл і бере
з нього це ім'я. `handle()` — те, що виконується. `help` — те, що
покаже `manage.py help seed_data`.

Три речі, яких не було в скрипті:

- **аргументи** — `add_arguments` це звичайний `argparse`, Django нічого
  не вигадує;
- **`self.stdout.write` замість `print`** — поважає `--verbosity 0` і
  `--no-color`, перехоплюється в тестах через
  `call_command(..., stdout=buf)`; стилі `self.style.SUCCESS` /
  `WARNING` / `ERROR`;
- **`@transaction.atomic` над `handle()`** — якщо впаде на середині,
  база лишиться як була, а не наполовину заповненою.

### 2.4. Прогін

```powershell
python manage.py seed_data            # ідемпотентно
python manage.py seed_data --clear    # знести замовлення й створити заново
python manage.py help seed_data       # своя довідка
```

```
> python manage.py help | findstr seed_data
[my_app]
    seed_data

> python manage.py seed_data
складів: 4 | товарів: 7 | залишків: 8 | замовлень: 4

> python manage.py seed_data --clear
видалено об'єктів: 10
складів: 4 | товарів: 7 | залишків: 8 | замовлень: 4
```

### 2.5. Навіщо це в житті

Аналог у 1С — **обробка всередині конфігурації**, а не зовнішній `.epf`,
який треба щоразу відкривати руками: живе в застосунку, лежить у git,
запускається за іменем.

Практичний сенс: команду можна поставити в `cron`, викликати з
`Dockerfile` при старті контейнера або з CI. А скрипт із `django.setup()`
доведеться запускати з правильної директорії з правильним `PYTHONPATH`.

---

## 3. `Form` і `ModelForm`

### 3.1. Два класи

| | `Form` | `ModelForm` |
|---|---|---|
| Поля | перелічуєш руками | бере з моделі |
| Збереження | сам вирішуєш, що робити | `form.save()` — готовий об'єкт |
| Коли | пошук, фільтр, зворотний зв'язок, логін | CRUD над моделлю |

### 3.2. `ModelForm` — форма з моделі

```python
class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["sku", "title", "base_price", "is_active"]
        labels = {"sku": "Артикул", "title": "Назва", "base_price": "Ціна"}
        help_texts = {"sku": "Формат: SKU-001"}
        widgets = {"sku": forms.TextInput(attrs={"placeholder": "SKU-001"})}
```

І все. Django дивиться в модель і робить поля сам:
`CharField(max_length=50)` → `<input maxlength="50">`, `DecimalField` →
числове поле з перевіркою розрядів, `BooleanField` → галочка.
**Це третя сторона правила з уроку 11 «тип поля = три речі»:** колонка,
віджет, перевірка.

Те саме, що платформа 1С робить із реквізитами довідника. Різниця:
тут ти вирішуєш, **які** реквізити потраплять на форму і як вони
підписані.

### 3.3. ⚠️ `fields` перелічувати явно

`fields = "__all__"` виглядає зручно рівно до дня, коли в модель додадуть
`is_deleted` або `internal_note` — і поле мовчки вилізе у форму
відвідувача. Є ще `exclude`, але він працює «від протилежного» і має ту
саму ваду. Білий список, не чорний.

---

## 4. Валідація: три рівні

Django перевіряє ланцюжком, кожен наступний крок бачить результат
попереднього.

### 4.1. Рівень 1 — з моделі, безкоштовно

Порожнє обов'язкове поле, довжина, тип, `unique`:

```
'Це поле обов'язкове.'
'Product з таким Sku вже існує.'    ← unique=True з моделі, руками не писав
```

### 4.2. Рівень 2 — `clean_<поле>()`

Метод називається строго `clean_` + ім'я поля, Django знаходить його за
іменем:

```python
def clean_sku(self) -> str:
    sku = self.cleaned_data["sku"].strip().upper()
    if not sku.startswith("SKU-"):
        raise forms.ValidationError("Артикул має починатися з SKU-")
    return sku
```

**⚠️ `return` обов'язковий.** Забудеш — у `cleaned_data` ляже `None`.
Це класична помилка початківця.

Метод не тільки перевіряє, а й **виправляє**: у прогоні відправлено
`sku-099` малими — у базу лягло `SKU-099`.

### 4.3. Рівень 3 — `clean()` на всю форму

Коли правило зв'язує два поля:

```python
def clean(self) -> dict:
    cleaned = super().clean()
    price = cleaned.get("base_price")
    is_active = cleaned.get("is_active")
    if is_active and price and price > Decimal("100000"):
        raise forms.ValidationError(
            "Товар дорожчий за 100000 не можна одразу робити активним"
        )
    return cleaned
```

Така помилка не прив'язана до поля — вона потрапляє в
`form.non_field_errors` і виводиться окремим блоком згори.

**⚠️ Усередині `clean()` поля беруть через `cleaned_data.get(...)`, а не
`[...]`:** якщо поле не пройшло рівень 2, його там просто немає, і `[]`
дасть `KeyError`.

---

## 5. View: патерн POST/Redirect/GET

```python
def product_create_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"Додано товар {product.sku}")
            return redirect(reverse("product_list_view"))
    else:
        form = ProductForm()
    return render(request, "my_app/product_form.html", {"form": form})
```

Один view, два режими. По рядках:

- `ProductForm(request.POST)` — **зв'язана** (bound) форма. `ProductForm()`
  без аргументу — порожня, помилок у неї немає й бути не може.
- `is_valid()` — запускає весь ланцюжок перевірок і наповнює
  `cleaned_data`. **До** його виклику чіпати `cleaned_data` не можна.
- `form.save()` — у `ModelForm` сам робить об'єкт і зберігає. Треба
  спершу щось дописати — `obj = form.save(commit=False)`, правиш, потім
  `obj.save()`.
- **`redirect`, а не `render`** — головне правило. Успішний POST віддає
  `302 → /products/`. F5 на сторінці списку перезавантажить список, а не
  повторить відправку.
- Помилки — просто падаємо в `render` з тією самою формою. Вона вже
  містить і введені значення, і помилки, тому користувач бачить свої
  дані, а не порожні поля.

`messages.success(...)` — повідомлення живе до наступного запиту (у
сесії), тому переживає `redirect` і показується вже на сторінці списку.

---

## 6. Шаблон форми

```html
<form method="post" novalidate>
    {% csrf_token %}
    {% for field in form %}
        <p>
            {{ field.label_tag }}<br>
            {{ field }}
            {% if field.help_text %}<br><small>{{ field.help_text }}</small>{% endif %}
            {% for error in field.errors %}<br><strong>{{ error }}</strong>{% endfor %}
        </p>
    {% endfor %}
    <button type="submit">Зберегти</button>
</form>
```

**⚠️ `{% csrf_token %}` обов'язковий у кожній формі з `method="post"`.**
Без нього Django відповість `403 Forbidden` — не попередженням, а
відмовою. Це захист від того, що чужий сайт непомітно відправить POST на
твій від імені залогіненого користувача. У 1С такого класу загроз немає
взагалі — там немає «чужої сторінки в сусідній вкладці».

`novalidate` поставлено навмисно: вимикає перевірку браузером, щоб було
видно, як працює серверна. У бою прибирають.

Коротший варіант — `{{ form.as_p }}` одним рядком, але тоді не керуєш
розміткою. Ручний рендер показує, з чого форма складається:
`field.label_tag`, сам `{{ field }}` (це віджет), `field.help_text`,
`field.errors`. Помилки всієї форми — окремо, через
`form.non_field_errors`.

---

## 7. Перевірено прогоном

```
GET  /products/add/          -> 200, csrf у формі: True
POST коректний               -> 302 -> /products/ , у базі ('SKU-099', 'Лампа')
POST sku=X-1, title порожній, price=-5
    -> 200 + ['Артикул має починатися з SKU-',
              'Це поле обов'язкове.',
              'Ціна має бути більшою за нуль']
POST ціна 150001 + активний  -> 200 + ['Товар дорожчий за 100000...']      (clean())
POST sku=SKU-001 (дубль)     -> 200 + ['Product з таким Sku вже існує.']   (unique)
```

Головне спостереження уроку: **одна модель обслуговує три входи** —
команда кладе дані пачкою для розробника, адмінка дає CRUD для персоналу,
форма — вхід для відвідувача. Модель пишеться один раз, і `unique=True`
в ній працює в усіх трьох місцях.

---

## 8. Нові моделі уроку: `Student`, `Course`, `Lesson`, `Category`

Проєкт викладача на цьому уроці переїхав на домен «курси». Ми повторили
його моделі поверх свого `DjangoProject2`:

```python
class Category(models.Model):
    name = models.CharField("назва", max_length=50, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категорія"
        verbose_name_plural = "категорії"

    def __str__(self) -> str:
        return self.name


class Course(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "BEGINNER", "Початковий"
        MIDDLE = "MIDDLE", "Середній"
        ADVANCED = "ADVANCED", "Просунутий"

    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, related_name="courses",
        verbose_name="категорія", null=True, blank=True,
    )
    title = models.CharField("назва", max_length=200)
    slug = models.SlugField("адреса", max_length=200, unique=True,
                            help_text="Частина URL: django-bazovyi")
    description = models.TextField("опис", blank=True)
    price = models.DecimalField("ціна", max_digits=10, decimal_places=2)
    level = models.CharField("рівень", max_length=20,
                             choices=Level.choices, default=Level.BEGINNER)
    is_published = models.BooleanField("опубліковано", default=False,
                                       help_text="Показувати курс на сайті")


class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE,
                               related_name="lessons", verbose_name="курс")
    title = models.CharField("назва", max_length=200)
    order = models.PositiveIntegerField("порядок", default=1)
    duration_minutes = models.PositiveIntegerField("тривалість, хв", default=60)
    is_free = models.BooleanField("безкоштовний", default=False)

    class Meta:
        ordering = ["course", "order"]
        unique_together = ["course", "order"]
```

### 8.1. Три різні `on_delete` в одному проєкті

| Зв'язок | `on_delete` | Чому |
|---|---|---|
| `Lesson.course` | `CASCADE` | урок без курсу не існує |
| `Course.category` | `SET_NULL` | курс лишається, просто без категорії |
| `Order.warehouse` (урок 11) | `PROTECT` | склад із замовленнями видаляти не можна |

`SET_NULL` **вимагає** `null=True`, інакше Django не стартує. Перевірено:
видалив категорію — курс лишився, `course.category is None`.

Для FK, який може бути порожнім, потрібні **обидва**: `null=True` (база) і
`blank=True` (форма).

### 8.2. `TextChoices` проти списку кортежів

Викладач пише старим стилем:

```python
LEVEL_CHOICES = [("beginner", "beginner"), ("middle", "Середній")]
level = models.CharField(max_length=20, choices=LEVEL_CHOICES)
```

Ми — новим:

```python
class Level(models.TextChoices):
    BEGINNER = "BEGINNER", "Початковий"
```

Прогін показав, що це **те саме**:

```
Course.Level.choices : [('BEGINNER', 'Початковий'), ('MIDDLE', 'Середній'), ...]
однакові зі списком кортежів: True
```

`TextChoices` — лише генератор того самого списку. Що дає понад список:

- `Course.Level.MIDDLE` замість рядка `"middle"` — **опечатку впіймає IDE**,
  а `filter(level="midle")` мовчки поверне нуль записів;
- `.values`, `.labels`, `.names` — готові списки;
- `Course.Level.MIDDLE == "MIDDLE"` → `True`, це все ще рядок;
- `.label` → `Середній`.

`get_level_display()` працює в обох варіантах — Django створює цей метод
для будь-якого поля з `choices`. У шаблоні без дужок:
`{{ course.get_level_display }}`.

Django 5+ дозволяє `choices=Course.Level` без `.choices`.

### 8.3. `verbose_name` і `help_text` — модельний бік форми

```python
title = models.CharField("назва", max_length=200)
```

Перший позиційний аргумент — це `verbose_name`. **Виняток — поля зв'язку:**
у `ForeignKey` перше місце зайняте моделлю, тому там тільки
`verbose_name="категорія"`.

Головне спостереження прогону: у `CourseForm` **жодного `labels` не
задано**, а підписи українські:

```
title  label='Назва'   slug  label='Адреса'  price  label='Ціна'
```

Форма взяла їх із моделі. `назва` → `Назва` — Django сам робить першу
літеру великою, тому `verbose_name` пишуть **малими**.

Звідси правило: **підписи живуть у моделі, а не у формі**. Одна форма —
можна і у формі; три форми плюс адмінка — тільки в моделі.

`Meta.verbose_name_plural` задають завжди: без нього Django приліплює `s`
(«Categorys»), що для української не працює ніколи.

### 8.4. ⚠️ Міграція є, а базу вона не чіпає

`makemigrations` після правки підписів згенерував 13 операцій
(`Alter field` на кожне поле), але колонок у таблиці як було 7, так і
лишилось. `verbose_name`, `help_text`, `verbose_name_plural` — це
**стан проєкту, а не схема**: Django зберігає зліпок моделей у файлах
міграцій, щоб наступний `makemigrations` знав, від чого рахувати різницю.

Побачив міграцію з самих `Alter field` — подивись `sqlmigrate`, там буде
порожньо. А от `Meta.ordering` — уже не косметика: він міняє `ORDER BY`
в усіх запитах по моделі.

### 8.5. `@property` — рахує Python, база не знає

```python
@property
def total_minutes(self) -> int:
    return sum(lesson.duration_minutes for lesson in self.lessons.all())
```

Працює в Python, у шаблоні, в `list_display`. Але:

```
Course.objects.filter(total_minutes__gt=100)  ->  FieldError
```

**По `property` не можна ні фільтрувати, ні сортувати.** Потрібно в
запиті — тільки `annotate(Sum(...))`. Та сама межа, що `available` у
`WarehouseStock` з уроку 11.

---

## 9. Адміністративна панель

### 9.1. `@admin.register` замість `admin.site.register`

Було:

```python
admin.site.register(Product)
```

Стало:

```python
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    ...
```

Декоратор робить те саме, що `admin.site.register(Course, CourseAdmin)`,
просто не треба повторювати імена. `ModelAdmin` — **налаштування показу
моделі**, сама модель не змінюється.

У 1С: модель — реквізити довідника, `ModelAdmin` — налаштування форми
списку й форми елемента. Тільки не мишкою, а списками в коді.

### 9.2. Список об'єктів

```python
list_display = ["title", "category", "level", "price", "is_published",
                "total_duration", "price_tag"]
list_display_links = ["title"]
list_editable = ["price", "is_published"]
list_filter = ["category", "level", "is_published"]
list_select_related = ["category"]
search_fields = ["title", "slug", "description", "category__name"]
prepopulated_fields = {"slug": ["title"]}
list_per_page = 20
ordering = ["title"]
```

| Опція | Що дає |
|---|---|
| `list_display` | колонки таблиці (без неї — одна колонка з `__str__`) |
| `list_display_links` | яка колонка — посилання на картку |
| `list_editable` | правка **прямо в списку**, без заходу в об'єкт |
| `list_filter` | панель фільтрів справа |
| `search_fields` | рядок пошуку зверху |
| `list_select_related` | `JOIN` замість запиту на рядок |
| `prepopulated_fields` | слаг заповнюється з назви на JS |
| `list_per_page` | пагінація |
| `ordering` | сортування за замовчуванням |

**⚠️ `list_editable` конфліктує з `list_display_links`.** Поле не може
бути одночасно посиланням і редагованим. Якщо перша колонка в
`list_display` є в `list_editable`, Django відмовиться стартувати з
`admin.E124`. Тому `list_display_links = ["title"]` обов'язковий.

**⚠️ `search_fields` шукає через `icontains`** — у SQLite кирилицю не
знайде (пастка уроку 11). Префікси: `"^title"` — починається з,
`"=title"` — точний збіг. `"category__name"` — пошук по зв'язку.

### 9.3. Що можна класти в `list_display`

Чотири види елементів:

1. **поле моделі** — `"title"`;
2. **поле зв'язаної моделі через `__`** — `"product__title"` (з Django 5.0,
  перевірено: працює);
3. **метод `ModelAdmin`** — приймає `self` і об'єкт;
4. **метод моделі** — приймає тільки `self`.

Чого **не можна** (перевірено, Django не стартує):

```
admin.E109 - The value of 'list_display[1]' must not be a many-to-many field
             or a reverse foreign key.
```

Ні `ManyToManyField`, ні зворотний зв'язок: така колонка означала б
окремий запит на кожен рядок.

### 9.4. Своя колонка: `@admin.display`

```python
@admin.display(description="Цінник", ordering="price")
def price_tag(self, obj: Course) -> str:
    color = "green" if obj.price < 5000 else "crimson"
    return format_html('<b style="color: {}">{} грн</b>', color, obj.price)
```

- **`description`** — заголовок колонки (без нього буде ім'я методу);
- **`ordering="price"`** — по обчислюваній колонці база сортувати не вміє;
  параметр каже, по якій реальній колонці сортувати при кліку. Без нього
  заголовок не клікається;
- **`boolean=True`** — зелена галочка / червоний хрестик замість
  «True/False» (для справжнього `BooleanField` значок з'являється сам);
- **`format_html`, а не f-рядок**: звичайний рядок із тегами приїде на
  екран як текст, бо Django екранує вивід. `format_html` помічає
  результат безпечним **і екранує підставлені значення** — захист від XSS.

### 9.5. Обчислювальне поле через `annotate` (завдання 3)

```python
def get_queryset(self, request: HttpRequest) -> QuerySet:
    return (
        super().get_queryset(request)
        .annotate(lessons_minutes=Sum("lessons__duration_minutes"))
    )

@admin.display(description="Тривалість, хв", ordering="lessons_minutes")
def total_duration(self, obj: Course) -> int:
    return obj.lessons_minutes or 0
```

Три речі в трьох рядках:

- рахує **база**, а не Python — тому колонку можна сортувати;
- `ordering="lessons_minutes"` посилається на ім'я анотації;
- **`or 0`** — бо для курсу без уроків `Sum` повертає `None`, а не нуль
  (пастка 9.6b уроку 11).

Прогін:

```
Django базовий            225 хв
Python з нуля               0 хв
Архітектура застосунків     0 хв
```

### 9.6. `fieldsets` — групи полів у картці

```python
fieldsets = [
    ("Основне", {"fields": ["title", "slug", "category", "level"]}),
    ("Опис", {"fields": ["description"], "classes": ["collapse"]}),
    ("Продаж", {"fields": ["price", "is_published"]}),
]
```

`"classes": ["collapse"]` — блок згорнутий. Прямий аналог груп на формі
елемента 1С.

### 9.7. Дії над пачкою: `actions`

```python
@admin.action(description="Опублікувати обрані курси")
def publish(self, request: HttpRequest, queryset: QuerySet) -> None:
    updated = queryset.update(is_published=True)
    self.message_user(request, f"Опубліковано курсів: {updated}")
```

Відмічаєш галочками рядки, обираєш дію — застосовується до всіх одразу.
У `queryset` приходять **вибрані** об'єкти.

`queryset.update(...)` — **один UPDATE**, не цикл із `save()`. Зворотний
бік: не викликає `save()` моделі й не шле сигнали. Логіка живе в
`save()` — тоді циклом.

`self.message_user(...)` — зелена плашка, той самий механізм `messages`.
Дія «видалити вибрані» є завжди.

### 9.8. Інлайни — табличні частини

```python
class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    fields = ["title", "order", "duration_minutes", "is_free"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    inlines = [LessonInline]
```

- **`model`** — яку модель показувати; зв'язок Django знаходить сам за FK.
  Якщо FK на курс **два**, потрібен `fk_name`;
- **`extra`** — скільки порожніх рядків (за замовчуванням **3**);
- **`fields`** — які колонки й у якому порядку.

`TabularInline` — рядки таблиці, `StackedInline` — кожен запис окремим
блоком. Для 3–5 коротких полів — таблиця.

Корисне: `ordering`, `max_num`, `min_num`, `can_delete`,
`show_change_link = True` (посилання на повну картку уроку),
`autocomplete_fields` (пошук замість `<select>` — **вимагає
`search_fields` у цільовій `ModelAdmin`**).

**Що всередині** (перевірено по HTML): у кожного рядка приховане поле
`id` (порожній = новий запис) і management form
(`lessons-TOTAL_FORMS`, `INITIAL_FORMS`, …). Це вже не одна форма, а
**formset**. Знадобиться, коли робитимеш таку табличну частину **на
своєму сайті**: `inlineformset_factory` + `{{ formset.management_form }}`
у шаблоні. Забудеш — `ValidationError: ManagementForm data is missing`.

У 1С це **табличка частина документа**: курс — шапка, уроки — рядки.
Відмінність: `Lesson` — самостійна модель зі своєю таблицею, інлайн —
лише спосіб **показу**.

### 9.9. N+1 в адмінці

Адмінка робить звичайні ORM-запити, отже ловить ті самі хвороби:

```python
list_select_related = ["warehouse"]            # FK у колонці — JOIN

def get_queryset(self, request):
    return super().get_queryset(request).prefetch_related("items")

@admin.display(description="Позицій")
def items_count(self, obj: Order) -> int:
    return len(obj.items.all())     # не .count()!
```

`len(obj.items.all())` бере з кешу `prefetch_related`, а `.count()` полів
би в базу на кожен рядок — уся оптимізація намарно.

Заміряно: `/admin/my_app/order/` — **9 запитів** разом із сесією,
користувачем і підрахунком пагінації.

Кожна колонка виконується **для кожного рядка**: при `list_per_page = 20`
метод викличеться 20 разів. Усе важке — в `get_queryset`, метод тільки
дістає готове.

### 9.10. Дрібниці

```python
readonly_fields = ["enrolled_at"]      # показано, але не правиться
date_hierarchy = "enrolled_at"         # навігація по роках/місяцях
empty_value_display = "—"              # замість порожнечі

admin.site.site_header = "DjangoProject2 — адміністрування"
admin.site.site_title = "DjangoProject2"
admin.site.index_title = "Розділи"
```

### 9.11. Журнал дій — `LogEntry`

Адмінка автоматично пише кожну дію в `django_admin_log`: хто, коли, який
об'єкт, які поля. Видно за посиланням **«Історія»** в картці об'єкта.

```python
from django.contrib.admin.models import LogEntry

for entry in LogEntry.objects.select_related("user")[:10]:
    print(entry.action_time, entry.user, entry.object_repr)
```

**⚠️ Пишеться тільки те, що зроблено через адмінку.** Команда
`seed_data`, форма `/courses/add/` і будь-який `obj.save()` у коді туди
не потрапляють. Потрібен наскрізний аудит — сигнали або
`django-simple-history`.

Це найближчий родич журналу реєстрації 1С, але вужчий.

---

## 10. Журнал помилок: де що шукати

| Проблема | Де дивитись |
|---|---|
| помилка при розробці | сторінка з трасуванням, `DEBUG = True` |
| що відбувається на сервері | файл із `LOGGING` |
| впало на проді, `DEBUG = False` | той самий файл + лист адмінам / Sentry |
| хто змінив через адмінку | «Історія», `LogEntry` |
| які SQL летять | логер `django.db.backends` на рівні `DEBUG` |

Мінімальний `LOGGING` для проєкту:

```python
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": BASE_DIR / "logs" / "django.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "encoding": "utf-8",
        },
    },
    "loggers": {
        "django.request": {"handlers": ["file"], "level": "ERROR", "propagate": False},
        "my_app": {"handlers": ["file"], "level": "INFO", "propagate": False},
    },
}
```

Папку `logs/` створити руками й додати в `.gitignore`; `encoding: utf-8`
на Windows обов'язковий.

У коді:

```python
logger = logging.getLogger(__name__)
logger.info("Створено товар %s", product.sku)     # аргументи, не f-рядок
logger.exception("Не вдалося зберегти")           # сам додасть трасування
```

Аргументи через кому, а не f-рядок: якщо рівень вимкнено, форматування
взагалі не виконається.

**⚠️ Django 6:** стара настройка `EMAIL_BACKEND` більше не працює разом
із новою `MAILERS` — буде `ImproperlyConfigured`. У свіжому
`startproject` уже є:

```python
MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.console.EmailBackend'}}
```

Підручники ще довго писатимуть `EMAIL_BACKEND` — май на увазі.

---

## 11. Домашнє завдання уроку

### 11.1. Завдання 1 — `CourseForm` (`courses/forms.py`)

Вимоги: `ModelForm` на основі `Course`; усім полям класи Bootstrap 5
(`form-control`, `form-select`, `form-check-input`); `clean_title()` —
не менше 5 символів і без слів «test»/«тест»; `clean()` — курс рівня
`advanced` не дешевший за 500.00.

```python
def clean_title(self) -> str:
    """Назва."""
    title = self.cleaned_data["title"].strip()
    if len(title) < 5:
        raise forms.ValidationError("Назва має бути не менше 5 символів")
    lowered = title.lower()
    if "test" in lowered or "тест" in lowered:
        raise forms.ValidationError("Назва не повинна містити слів «test» або «тест»")
    return title


def clean(self) -> dict:
    """Перевірка."""
    cleaned = super().clean()
    level = cleaned.get("level")
    price = cleaned.get("price")
    if level == Course.Level.ADVANCED and price is not None:
        if price < Decimal("500.00"):
            raise forms.ValidationError(
                "Курс рівня «Просунутий» не може коштувати менше 500.00"
            )
    return cleaned
```

Чому саме так:

- **`.strip()`** — інакше `"   Курс   "` пройде як 9 символів;
- **`.lower()` + пошук підрядка** — ловить `Test`, `TEST`, `Тестовий`;
- **`Decimal("500.00")` з рядка**, а не `500.00`: ціна — `Decimal`,
  порівняння з `float` дає похибки округлення;
- **`.get()` у `clean()`**, бо поле, що не пройшло рівень 2, у
  `cleaned_data` відсутнє.

Прогін:

```
'Курс' (4)                → Назва має бути не менше 5 символів
'Курси' (5)               → OK
'Тестовий курс'           → не повинна містити «test» або «тест»
'Test Driven Development' → не повинна містити «test» або «тест»
ADVANCED 499.99           → не може коштувати менше 500.00
ADVANCED 500.00           → OK   (межа входить)
BEGINNER 100.00           → OK   (правило лише для advanced)
```

Дві помилки одночасно лягають у різні місця:

```
title    ['Назва має бути не менше 5 символів']      ← під полем
__all__  ['Курс рівня ... менше 500.00']             ← non_field_errors, зверху
```

Треба, щоб помилка `clean()` була **під ціною** — замість `raise`:
`self.add_error("price", "...")`.

### 11.2. Завдання 2 — view і шаблон

View — канонічний патерн із розділу 5. Шаблон — **явний рендеринг**
кожного поля замість циклу:

```html
<div class="mb-3">
    <label for="{{ form.title.id_for_label }}" class="form-label">
        {{ form.title.label }}
    </label>
    {{ form.title }}
    {% for error in form.title.errors %}
        <div class="text-danger small">{{ error }}</div>
    {% endfor %}
</div>
```

Галочка верстається інакше — у Bootstrap віджет іде **перед** підписом:

```html
<div class="mb-3 form-check">
    {{ form.is_published }}
    <label for="{{ form.is_published.id_for_label }}" class="form-check-label">
        {{ form.is_published.label }}
    </label>
</div>
```

`id_for_label` — той самий `id_title`, що Django згенерував віджету;
через нього `<label>` знає, до якого поля належить (клік по підпису
ставить курсор у поле).

Прогін:

```
GET  /courses/add/   -> 200, csrf у формі є, усі поля відрендерені
POST невалідний      -> 200, блок form.errors зверху + помилки під полями
POST валідний        -> 302 /courses/
```

### 11.3. Завдання 3 — адмінка

Усе з розділу 9: `@admin.register`, `list_display` з обчислювальним
полем тривалості, `list_editable` для `is_published`, `LessonInline`,
дія «Опублікувати обрані курси».

Перевірено:

```
/admin/my_app/course/  -> 200
колонки: назва, категорія, рівень, ціна, опубліковано, тривалість — усі є
list_editable          -> is_published правиться зі списку
LessonInline           -> уроки в картці курсу
admin action           -> «Опублікувати вибрані курси»
```

---

## 12. Часті помилки уроку

| Симптом | Причина |
|---|---|
| `403 Forbidden` на відправку форми | немає `{% csrf_token %}` |
| `admin.E124` | `list_editable` без `list_display_links` |
| `admin.E109` | M2M або зворотний зв'язок у `list_display` |
| `ValidationError: ManagementForm data is missing` | формсет без `{{ formset.management_form }}` |
| у `cleaned_data` `None` замість значення | у `clean_<поле>()` забули `return` |
| `KeyError` в `clean()` | `cleaned_data["x"]` замість `.get("x")` |
| галочка злітає при редагуванні | браузер не шле невідмічений checkbox |
| дубль запису після F5 | після POST зробили `render`, а не `redirect` |
| `ImproperlyConfigured: ... MAILERS` | Django 6: `EMAIL_BACKEND` разом із `MAILERS` |
| теги видно як текст | f-рядок замість `format_html` |
| колонка не сортується | у `@admin.display` немає `ordering=` |
| `None` замість нуля в сумі | `Sum` на порожній вибірці — потрібен `or 0` |
| пошук не знаходить кирилицю | `icontains` у SQLite |
| N+1 у списку адмінки | немає `list_select_related` / `prefetch_related` |

---

## 13. Шпаргалка

**Форма**

```python
class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["title", "price"]          # білий список, не "__all__"
        labels = {...}                       # краще verbose_name у моделі
        widgets = {"title": forms.TextInput(attrs={"class": "form-control"})}

    def clean_title(self): ...               # одне поле, обов'язковий return
    def clean(self): ...                     # кілька полів, cleaned_data.get()
```

**View**

```python
form = CourseForm(request.POST or None, instance=course)   # instance → UPDATE
if request.method == "POST" and form.is_valid():
    form.save()
    return redirect("course_list_view")      # redirect, не render!
```

**Шаблон**

```html
<form method="post" novalidate>
    {% csrf_token %}
    {{ form.title.label_tag }} {{ form.title }} {{ form.title.errors }}
</form>
```

**Адмінка**

```python
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = [...]                     # + методи з @admin.display
    list_display_links = ["title"]           # обов'язково з list_editable
    list_editable = ["is_published"]
    list_filter = [...]
    search_fields = [...]
    list_select_related = [...]              # проти N+1
    prepopulated_fields = {"slug": ["title"]}
    fieldsets = [...]
    inlines = [LessonInline]
    actions = ["publish"]
```

**Класи Bootstrap 5**

| Віджет | Клас |
|---|---|
| текст, число, `Textarea` | `form-control` |
| `Select` | `form-select` |
| `CheckboxInput` | `form-check-input` |

**Команда**

```
my_app/management/commands/seed_data.py  →  python manage.py seed_data
class Command(BaseCommand): help / add_arguments / handle
```

---

## 14. Словник: 1С → Django

| 1С | Django |
|---|---|
| форма списку довідника | `ModelAdmin.list_display` + фільтри |
| форма елемента | `ModelAdmin.fieldsets` / `ModelForm` |
| таблична частина документа | `TabularInline` / formset |
| вид елемента форми | віджет (`TextInput`, `Select`, …) |
| синонім реквізиту | `verbose_name` |
| підказка реквізиту | `help_text` |
| перелічення | `TextChoices` |
| `Отказ = Истина` у `ПередЗаписью` | `raise ValidationError` |
| обробка в конфігурації | своя команда `manage.py` |
| журнал реєстрації | `LogEntry` (тільки дії адмінки) + `LOGGING` |
| перевірка посилальної цілісності | `on_delete=PROTECT` |

---

## 15. Місток до уроку 13

Форми й адмінка закривають «як прийняти дані». Далі — **хто їх
приймає**: `django.contrib.auth`, вхід/вихід, `@login_required`, права
на модель, групи, `request.user` у view й шаблоні. Звідти вже близько
до class-based views (`ListView`, `CreateView`, `UpdateView`), які
згортають наші функції у чотири рядки, і до пагінації над QuerySet.

Ще одна велика тема попереду — **переїзд на PostgreSQL**, де `icontains`
нарешті працюватиме з кирилицею, а пошук можна буде робити повнотекстовим.
