# Урок 13 — Views у Django (частина 1: FBV та CBV basics)

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 12

### Що потрібно пам'ятати

**Головна думка уроку 12.** Досі дані в базу клав програміст
(`seed.py`), тепер їх кладе **користувач** — а його введенню вірити не
можна. Для цього два входи, і обидва ростуть з моделі:

| Вхід | Для кого | Файл |
|---|---|---|
| **Адмінка** | персонал (`is_staff`) | `admin.py` |
| **Форма** | відвідувач сайту | `forms.py` + view + шаблон |

**Своя команда `manage.py`.** Файл строго за шляхом
`my_app/management/commands/seed_data.py`, клас обов'язково `Command`
(`BaseCommand`), логіка в `handle()`. `django.setup()` не потрібен.

**`Form` проти `ModelForm`.** `Form` — поля описуєш сам, `save()` немає.
`ModelForm` — поля бере з моделі, `form.save()` робить INSERT, а з
`instance=obj` — UPDATE. `fields` перелічувати явно, не `"__all__"`.

**Валідація — три рівні.** Модель (типи, `max_length`, `unique`) →
`clean_<поле>()` (одне поле, обов'язковий `return`) → `clean()` (кілька
полів, `cleaned_data.get()`). Помилка — це `raise ValidationError`,
її ловить `is_valid()`.

**Віджети.** `attrs={"class": "form-control"}`; для дати —
`attrs={"type": "date"}`, інакше звичайне текстове поле. Для всіх полів
разом — міксин із циклом у `__init__`.

**View з формою — POST/Redirect/GET.**

```python
form = CourseForm(request.POST or None, instance=course)
if request.method == "POST" and form.is_valid():
    form.save()
    return redirect("course_list_view")      # redirect, не render!
return render(request, "my_app/course_form.html", {"form": form})
```

Після успішного POST — тільки `redirect`, інакше F5 створить дубль.
Видалення — тільки POST-ом. У шаблоні — `{% csrf_token %}`, інакше 403.

**Адмінка.** `@admin.register`, `list_display` (+ методи з
`@admin.display`), `list_filter`, `search_fields`, `list_editable` лише
разом з `list_display_links`, `prepopulated_fields`, `fieldsets`,
`actions`, `TabularInline`, `list_select_related` проти N+1.

### «Контролер» — де він живе в коді

У «простими словами» контролером названо **валідацію**. Три голоси —
три місця в коді:

| Голос | Де прописуємо | Приклад у `DjangoProject2` |
|---|---|---|
| полиця | `models.py`: тип поля, `max_length`, `unique`, `validators=` | `slug = SlugField(unique=True)` |
| контролер графи | `forms.py`: `def clean_<поле>(self)` | `CourseForm.clean_title()` — ≥ 5 символів, без «test» |
| старший контролер | `forms.py`: `def clean(self)` | `CourseForm.clean()` — «Просунутий» не дешевше 500.00 |

Запускає всіх **`form.is_valid()`** у view: модель → `clean_<поле>()`
для кожного поля → `clean()`. Помилка — `raise ValidationError(...)`,
чисті значення — у `form.cleaned_data`.

**Важно:** це не «Controller» з MVC. У Django роль MVC-контролера
виконує **view** (патерн MTV) — і саме view — тема уроку 13.

### Патерн MVC і його версія в Django — MTV

**MVC** (Model–View–Controller) — поділ програми на три ролі:

| Роль | Що робить |
|---|---|
| **Model** | дані й правила над ними |
| **View** | показ даних користувачу |
| **Controller** | приймає запит, смикає модель, вибирає, що показати |

Django називає те саме **MTV**, і назви «з'їхали»:

| MVC | Django (MTV) | Файл |
|---|---|---|
| Model | **Model** | `models.py` |
| View (показ) | **Template** | `templates/*.html` |
| Controller | **View** | `views.py` |
| (фронт-контролер) | URL-диспетчер | `urls.py` |

**Важно:** Django-шна `view` — це **не** «вигляд», а **контролер**:
приймає `request`, звертається до моделі, віддає дані в шаблон.
Вигляд — це шаблон.

Шлях запиту: `urls.py` (яка view?) → `views.py` (що робити?) →
`models.py` (дані) → `templates/` (як показати) → `HttpResponse`.

У 1С: модель — довідник/документ з реквізитами й модулем об'єкта,
шаблон — форма, view — модуль форми з обробниками команд. Відмінність:
у 1С форма й модуль форми — одне ціле, а в Django шаблон і view —
окремі файли, і шаблон **нічого не рахує** — тільки показує готове.

### `urlpatterns` — таблиця маршрутів

`urlpatterns` — звичайний **список** у `urls.py`; ім'я фіксоване, Django
шукає саме його. Кожен елемент — `path(маршрут, view, name=...)`:

```python
urlpatterns = [
    path("courses/", course_list_view, name="course_list_view"),
    path("courses/<int:pk>/edit/", course_edit_view, name="course_edit_view"),
]
```

| Частина | Що це |
|---|---|
| `"courses/<int:pk>/edit/"` | шаблон адреси, без домену і без `/` на початку |
| `<int:pk>` | конвертер: вирізає шматок, робить `int`, передає у view як `pk=` |
| `course_edit_view` | **сама функція, без дужок** — викличе Django |
| `name=` | ім'я маршруту для `redirect("...")` і `{% url '...' %}` |

Конвертери: `str` (за замовчуванням, без `/`), `int`, `slug`, `uuid`,
`path` (з `/`). `/courses/abc/edit/` під `<int:pk>` — одразу 404,
до view не дійде.

**Два рівні.** Проєктний `DjangoProject2/urls.py` —
`path("", include("my_app.urls"))` — віддає все додатку; префікс
склеюється (`include("my_app.urls")` під `"shop/"` дав би `/shop/courses/`).

**Як шукається.** Список перебирається **зверху вниз**, перший збіг
виграє. Нічого не збіглося — 404 (при `DEBUG=True` сторінка зі списком
усіх маршрутів).

**Навіщо `name`.** Адреси в коді не пишуться рядками: `redirect(
"course_list_view")`, `reverse("course_edit_view", args=[pk])`,
`{% url 'course_edit_view' course.pk %}`. Змінив адресу в `path()` —
посилання оновились самі.

**Для CBV** замість функції — `CourseListView.as_view()`: `as_view()`
**з дужками**, бо вона й повертає функцію.

У 1С найближче — HTTP-сервіс: шаблон URL `/courses/{pk}/edit` + метод-
обробник. Відмінність: у 1С параметр приходить рядком, а тут конвертер
уже зробив `int` і відсіяв сміття.

### Питання для самоперевірки

1. Чим `Form` відрізняється від `ModelForm` і в кого є `save()`?
2. Де перевіряти одне поле, а де — зв'язок двох полів? Що буде, якщо в
   `clean_title()` забути `return`?
3. Навіщо після успішного POST робити `redirect`, а не `render`?
4. Як одна й та сама `CourseForm` робить і створення, і редагування?
5. Чому в нашому `views.py` кожна view починається з
   `if request.method == "POST"`?

### Місток до уроку 13

Подивись на наш `views.py`: `course_create_view` і `course_edit_view`
майже однакові — форма, `is_valid()`, `save()`, `redirect`, `render`.
Різниця — один рядок `instance=course`. А `course_list_view` —
«дістань усі й віддай у шаблон» — пишеться в кожному проєкті знову.

Сьогодні два способи писати view:

| | **FBV** (function-based) | **CBV** (class-based) |
|---|---|---|
| Що це | функція `request → HttpResponse` | клас, `as_view()` робить з нього функцію |
| GET/POST | `if request.method == "POST"` | окремі методи `get()` і `post()` |
| Повтор коду | копіюємо | успадковуємо (`ListView`, `DetailView`, …) |
| Коли краще | нестандартна логіка, все видно | типовий CRUD — кілька рядків |

У термінах 1С: FBV — це **обробник, написаний з нуля**, а CBV — **типова
форма з платформи**, де ти лише перевизначаєш потрібні події. Відмінність:
у 1С подія й форма — різні речі, а в CBV «подія» — це просто метод класу,
який ти перекриваєш у нащадку.

---

## 1. FBV проти CBV — усі наші views двома способами

### 1.1. Де лежить

Урок знову йде в `Урок 11/практика/DjangoProject2`. Старі функції не
чіпали — поруч додано класові версії **всіх** views:

| Файл | Що |
|---|---|
| `my_app/views.py` | FBV, як було |
| `my_app/views_cbv.py` | CBV — ті самі 13 views класами |
| `my_app/urls_cbv.py` | маршрути з `.as_view()`, імена з префіксом `cbv_` |
| `DjangoProject2/urls.py` | `path('cbv/', include('my_app.urls_cbv'))` |

Відкрий `/courses/` і `/cbv/courses/` — сторінки однакові. Шаблони
спільні, тому посилання «Змінити»/«Видалити» в шаблоні ведуть на
FBV-адреси; CBV-версії їх теж приймають (`/cbv/courses/4/edit/`) і
після збереження редиректять на `/cbv/courses/`.

### 1.2. Що таке CBV

FBV — функція `request → HttpResponse`. CBV — клас, з якого
`as_view()` робить таку саму функцію (перевірено:
`type(CourseListView.as_view())` → `function`, а в `.view_class`
лежить сам клас). На кожен запит Django створює **новий об'єкт класу**
і викликає `dispatch()`, який дивиться на `request.method` і кличе
метод з тим самим ім'ям: `get()`, `post()`, `delete()`… Немає методу —
**405 Method Not Allowed**.

```text
urls.py: CourseListView.as_view()
   └─ запит → новий CourseListView() → dispatch() → get() → render
```

Тому в методах CBV `request` лежить у `self.request`, а `pk` з URL —
у `self.kwargs["pk"]`.

### 1.2a. Що всередині `as_view()` (код Django 6.1, скорочено)

```python
@classonlymethod                       # тільки на класі, не на об'єкті
def as_view(cls, **initkwargs):
    # перевірка initkwargs (див. нижче)
    def view(request, *args, **kwargs):          # ← це й потрапляє в path()
        self = cls(**initkwargs)                 # новий об'єкт на КОЖЕН запит
        self.setup(request, *args, **kwargs)     # self.request, self.args, self.kwargs
        return self.dispatch(request, *args, **kwargs)
    view.view_class = cls
    return view


def dispatch(self, request, *args, **kwargs):
    method = request.method.lower()              # "GET" → "get"
    handler = getattr(self, method, self.http_method_not_allowed)   # немає → 405
    return handler(request, *args, **kwargs)
```

Отже `as_view()` — **фабрика функцій**: викликається один раз при
завантаженні `urls.py` і повертає замикання `view`, яке пам'ятає `cls`
та `initkwargs`. Об'єкт класу живе рівно один запит — тому зберігати
щось у `self` між запитами безпечно й марно водночас.

**Параметри в `as_view(...)`** перекривають атрибути класу для
конкретного маршруту — один клас, два шаблони:

```python
path("courses/", CourseListView.as_view(), ...),
path("courses/table/", CourseListView.as_view(template_name="my_app/course_table.html"), ...),
```

Перевірено прогоном:

| Виклик | Результат |
|---|---|
| `C.as_view()` | функція з `__name__ == "view"`, `.view_class` → `CourseListView` |
| `C.as_view() is C.as_view()` | `False` — щоразу нова функція |
| `C.as_view(template_name="x.html")` | ok |
| `C.as_view(titl=1)` | `TypeError: ... received an invalid keyword 'titl'. as_view only accepts arguments that are already attributes of the class.` — захист від описок |
| `C.as_view(get=1)` | `TypeError: The method name get is not accepted as a keyword argument` |
| `C().as_view()` | `AttributeError: This method is available only on the class, not on instances.` |

У 1С аналога «функції, що створює функцію» немає; найближче — **ти
не відкриваєш форму сам, а кажеш платформі, яку форму відкривати**
(`ПолучитьФорму`), і на кожне відкриття вона створює новий екземпляр
форми зі своїми реквізитами.

### 1.2b. CBV очима 1С

Найближче в 1С — **HTTP-сервіс**: у конфігураторі задаєш шаблон URL
(`/courses/{pk}/edit`), під ним — методи `GET`, `POST`, у кожного своя
функція-обробник. Непризначений метод — клієнт отримує помилку.

| 1С | Django CBV |
|---|---|
| шаблон URL HTTP-сервісу | `path("courses/<int:pk>/edit/", ...)` |
| методи шаблону `GET`/`POST` з обробниками | методи класу `get()`/`post()` |
| платформа вибирає обробник за методом запиту | `dispatch()` |
| прив'язка шаблону до обробників у метаданих | `.as_view()` |
| `Запрос.ПараметрыURL["pk"]` | `self.kwargs["pk"]` |
| `ОткрытьФорму(..., Параметры)` — кожен раз новий екземпляр | новий об'єкт класу на кожен запит; `as_view(template_name=...)` ≈ параметри |
| **розширення**: `&Перед`, `&После`, `&Вместо` + `ПродолжитьВызов()` | перевизначення методу + `super()` |

Останній рядок — головний ключ до CBV. Батьківський `CreateView` — це
«типова конфігурація», твій клас — «розширення»:

| Розширення 1С | CBV |
|---|---|
| `&После("ПриСозданииНаСервере")` | `context = super().get_context_data(**kw)`, потім своє |
| `&Перед("ПриЗаписи")` | своє, потім `return super().form_valid(form)` |
| `&Вместо` без `ПродолжитьВызов()` | метод без `super()` — типова логіка не виконається |
| `&Вместо` з `ПродолжитьВызов()` | `super()` посередині методу |

**Відмінності.** 1) У 1С розширення одне поверх конфігурації, а тут
шарів багато (MRO з 13 класів у `UpdateView`), і порядок у
`class X(A, B)` важить. 2) Форма 1С живе, поки користувач сидить у ній;
об'єкт CBV — один HTTP-запит, мілісекунди. Стан між запитами — тільки в
базі, сесії або URL.

### 1.2c. Принципи ООП (урок 4) — усі чотири живуть у CBV

| Принцип | Що це (урок 4) | Де в нашому `views_cbv.py` |
|---|---|---|
| **Інкапсуляція** | дані й методи разом в об'єкті; стан — в атрибутах `self` | `self.request`, `self.kwargs`, `self.object` — усе про поточний запит у самому об'єкті, а не в параметрах кожної функції |
| **Спадкування** | нащадок отримує все від батька й дописує своє | `CourseListView(ListView)` — 3 рядки налаштувань, решту робить батько; `WatchView(TextView)` |
| **Поліморфізм** | однаковий виклик — різна поведінка залежно від класу | `TextView.get()` викликає `self.get_lines()`, а що саме поверне — вирішує `WatchView`, `StocksView`, `OrdersReportView`; `dispatch()` кличе `self.get()` для будь-якої view |
| **Абстракція** | показати «що робить», сховати «як» | `ListView`: ти кажеш *що* (модель, шаблон), а *як* (запит, контекст, `render`, пагінація) сховано; `TextView.get_lines()` з `raise NotImplementedError` — абстрактний метод |

Плюс те, чого на уроці 4 було мало, а тут воно головне:

**Множинне спадкування й міксини.** `class CourseCreateView(
SuccessMessageMixin, CreateView)` — два батьки. Міксин — клас, який
сам по собі не view, а додає одну здатність (повідомлення, перевірку
логіна). Python вибудовує батьків у лінію — **MRO** — і `super()`
означає «наступний у цій лінії», а не «мій безпосередній батько».
Тому `SuccessMessageMixin.form_valid()` через `super()` потрапляє в
`CreateView.form_valid()`, хоча `SuccessMessageMixin` про `CreateView`
нічого не знає.

**SOLID на CBV:**

- **S** — кожен міксин одна відповідальність: `SingleObjectMixin` —
  знайти об'єкт, `FormMixin` — форма, `TemplateResponseMixin` — рендер.
- **O** — Django `ListView` не правимо, а розширюємо нащадком
  (відкритий для розширення, закритий для змін).
- **L** — `CourseListView` можна підставити всюди, де чекають `View`:
  `path()` і `dispatch()` працюють з ним однаково.

**Шаблонний метод** (з 1.3) — це поліморфізм + спадкування разом:
каркас алгоритму в батька (`TextView.get`, `ProcessFormView.post`), а
кроки (`get_lines`, `form_valid`, `get_success_url`) перевизначає
нащадок.

Нагадування з уроку 4 «спадкування переоцінене» тут не суперечить:
Django сам вибудував ієрархію, ми лише **робимо один крок униз** від
готового класу. Свою глибоку ієрархію view будувати не треба.

### 1.2d. Міксин — що це

**Міксин** (mixin, «домішка») — маленький клас, який додає **одну
здатність** і сам по собі не живе: його завжди «підмішують» до
основного класу через множинне спадкування.

Ознаки міксина:

1. Одна справа (логувати, додати повідомлення, перевірити логін,
   розфарбувати поля).
2. Окремо не використовується — об'єкт міксина сам нічого не вміє.
3. Свій метод робить «обгорткою»: трохи до, `super()`, трохи після.
4. Ім'я закінчується на `Mixin`, пишеться **лівіше** основного класу.

**Перевірено прогоном:**

```python
class LogMixin:
    def save(self):
        print("LogMixin: до")
        result = super().save()        # «наступний у MRO», не object!
        print("LogMixin: після")
        return result


class Document:
    def save(self):
        print("Document: записую")
        return "ok"


class Invoice(LogMixin, Document):     # міксин лівіше
    pass


class Wrong(Document, LogMixin):       # міксин правіше
    pass
```

| Що | Вивід |
|---|---|
| `Invoice.__mro__` | `Invoice → LogMixin → Document → object` |
| `Invoice().save()` | `LogMixin: до` → `Document: записую` → `LogMixin: після` → `ok` |
| `Wrong.__mro__` | `Wrong → Document → LogMixin → object` |
| `Wrong().save()` | тільки `Document: записую` — міксин **мовчки** не спрацював |
| `LogMixin().save()` | `LogMixin: до`, потім `AttributeError: 'super' object has no attribute 'save'` — сам по собі не живе |

Головне: `super()` у міксині вказує **не на його батька** (у `LogMixin`
батька немає), а на наступний клас у MRO того об'єкта, до якого
підмішали. Тому один `LogMixin` можна підмішати і до `Document`, і до
`Catalog` — він обгорне будь-який `save()`.

**Міксини, які ми вже маємо:**

| Міксин | Де | Що додає |
|---|---|---|
| `BootstrapFormMixin` (урок 12, `my_app/widgets.py`) | `ProductForm(BootstrapFormMixin, forms.ModelForm)` | у `__init__`: `super().__init__()`, потім клас Bootstrap усім полям |
| `SuccessMessageMixin` (Django) | `CourseCreateView` і ін. | у `form_valid`: `super()`, потім `messages.success` |
| `LoginRequiredMixin` (Django, попереду) | будь-яка CBV | у `dispatch`: не залогінений → redirect на логін |

Міксини всередині самих generic views — `SingleObjectMixin`,
`FormMixin`, `TemplateResponseMixin` — з них Django і збирає
`UpdateView` (див. MRO в 1.5).

**Міксин проти звичайного спадкування.** Спадкування — «**є**» (
`CourseListView` є `ListView`). Міксин — «**вміє**» (`CourseCreateView`
вміє показувати повідомлення). Спадкуєшся від одного основного класу,
а міксинів підмішуєш скільки треба.

У 1С найближче — **розширення конфігурації з `&Перед`/`&После`** і
**загальний модуль**: розширення обгортає чужу процедуру, як міксин
обгортає `super()`. Відмінність: розширення прив'язане до одного
конкретного об'єкта метаданих, а міксин — до **будь-якого** класу, в
якому є метод з тим самим ім'ям.

### 1.2e. Дженерики — generic views

**Generic views** («узагальнені в'юхи») — готові CBV з
`django.views.generic` під типові задачі веб-сайту. «Generic» — бо не
знають твоєї моделі заздалегідь: ти підставляєш `model`, і той самий
код працює для `Course`, `Product`, будь-чого.

**Не плутати** з «дженериками» в типізації Python (`list[int]`,
`dict[str, Book]`, `TypeVar`) — це зовсім інше, однакове лише слово.

Повний список у Django 6.1 (`django.views.generic.__all__`):

| Група | Класи | Для чого |
|---|---|---|
| базові | `View`, `TemplateView`, `RedirectView` | порожній каркас / просто шаблон / просто redirect |
| показ | `ListView`, `DetailView` | список / одна картка |
| редагування | `FormView`, `CreateView`, `UpdateView`, `DeleteView` | форма без моделі / INSERT / UPDATE / DELETE |
| дати | `ArchiveIndexView`, `YearArchiveView`, `MonthArchiveView`, `WeekArchiveView`, `DayArchiveView`, `TodayArchiveView`, `DateDetailView` | архіви «за рік / місяць / день» (блоги, новини) |

**Як подивитися всі дженерики самому:**

1. **Список у Python:**

   ```powershell
   python -c "import django.views.generic as g; print(g.__all__)"
   ```

2. **Код у PyCharm.** `Ctrl+клік` по `ListView` в імпорті — відкриється
   файл Django. Усі дженерики лежать у
   `.venv\Lib\site-packages\django\views\generic\`, по файлу на групу:

   | Файл | Класи |
   |---|---|
   | `base.py` | `View`, `TemplateView`, `RedirectView` |
   | `list.py` | `ListView` |
   | `detail.py` | `DetailView` |
   | `edit.py` | `FormView`, `CreateView`, `UpdateView`, `DeleteView` |
   | `dates.py` | 7 архівних |

   `Ctrl+F12` у відкритому файлі — структура (методи й атрибути класу),
   `Ctrl+H` на імені класу — ієрархія батьків і нащадків.

3. **Батьки й методи класу:** `print(UpdateView.__mro__)`,
   `help(UpdateView)` у `python manage.py shell`.
4. **Сайт [ccbv.co.uk](https://ccbv.co.uk/)** (Classy Class-Based
   Views) — для кожного дженерика всі атрибути й методи з усіх батьків
   на одній сторінці, з кодом і з позначкою, звідки кожен прийшов.
   Найзручніше, коли шукаєш «який хук перевизначити».
5. **Документація:** docs.djangoproject.com → «Built-in class-based
   views API».

**Що дженерик робить за угодою**, якщо дати тільки `model = Course`
(перевірено прогоном):

| Клас | Шаблон за замовчуванням | Змінні в контексті |
|---|---|---|
| `ListView` | `my_app/course_list.html` | `object_list`, `course_list`, `paginator`, `page_obj`, `is_paginated` |
| `DetailView` | `my_app/course_detail.html` | `object`, `course` |
| `CreateView` | `my_app/course_form.html` | `form` |
| `UpdateView` | `my_app/course_form.html` | `object`, `course`, `form` |
| `DeleteView` | `my_app/course_confirm_delete.html` | `object`, `course`, `form` |

Правило імені: `<app_label>/<model>_<суфікс>.html`, змінна —
`<model>` або `<model>_list`. `CreateView` і `UpdateView` ділять один
шаблон `_form` — рівно як наші FBV ділили `course_form.html`. Наші
шаблони з уроку 12 **випадково вже названі за угодою**, тому
`template_name` у `CourseListView` можна було б не писати.

**Головні налаштування:**

| Атрибут / хук | Що дає |
|---|---|
| `model` / `queryset` / `get_queryset()` | звідки дані (`queryset` — з фільтром/сортуванням) |
| `template_name` | свій шаблон замість угоди |
| `context_object_name` | своє ім'я змінної |
| `fields` або `form_class` | форма для Create/Update (щось одне обов'язкове) |
| `success_url` / `get_success_url()` | куди після POST |
| `paginate_by` | `ListView`: скільки на сторінку |
| `extra_context` / `get_context_data()` | додаткові змінні в шаблон |

У 1С: дженерики — це **типові форми платформи** (форма списку, форма
елемента, форма вибору), які з'являються самі, щойно є довідник. Ти
лише задаєш «основна форма = своя» або міняєш кілька властивостей.
Відмінність: у 1С типова форма є завжди, а тут її треба явно оголосити
класом і прописати в `urls.py`; зате одна й та сама `ListView`
підходить до будь-якої моделі.

### 1.2f. Пагінація

**Пагінація** — поділ довгого списку на сторінки: не 10 000 товарів
одним HTML, а по 20, з посиланнями «1 2 3 … наступна». Номер сторінки
їде в URL: `/products/?page=2`.

Це той самий `LIMIT / OFFSET` з уроку 8, тільки Django пише його сам.

**Руками — `Paginator`** (перевірено на 7 товарах, по 2 на сторінку):

```python
from django.core.paginator import Paginator

paginator = Paginator(Product.objects.order_by("sku"), 2)
page = paginator.page(2)
```

| Що | Результат |
|---|---|
| `paginator.count` / `num_pages` / `page_range` | `7` / `4` / `[1, 2, 3, 4]` |
| `list(page)` | `SKU-003`, `SKU-004` |
| `page.has_previous()` / `has_next()` | `True` / `True` |
| `page.start_index()` / `end_index()` | `3` / `4` — «показано 3–4 з 7» |
| SQL | `SELECT COUNT(*) ...` + `... ORDER BY sku LIMIT 2 OFFSET 2` — **два запити** |
| `paginator.page(999)` | `EmptyPage: Сторінка не містить результатів` |
| `paginator.get_page(999)` / `get_page("abc")` | `4` / `1` — «поблажливий» варіант, не падає |

**У CBV — один рядок** `paginate_by`:

```python
class ProductListView(ListView):
    queryset = Product.objects.order_by("sku")
    paginate_by = 2
```

| Запит | Результат |
|---|---|
| без `?page` | 200, сторінка 1: `SKU-001`, `SKU-002` |
| `?page=2` | 200, `SKU-003`, `SKU-004` |
| `?page=last` | 200, сторінка 4: `SKU-007` |
| `?page=999` | **404** «Невірна сторінка (999)» |
| `?page=abc` | **404** |

`ListView` сам читає `?page`, ріже queryset і кладе в шаблон
`page_obj`, `paginator`, `is_paginated`; у `products`/`object_list` —
вже тільки поточна сторінка.

**Шаблон — посилання по сторінках:**

```html
{% if is_paginated %}
    {% if page_obj.has_previous %}
        <a href="?page={{ page_obj.previous_page_number }}">← назад</a>
    {% endif %}
    Сторінка {{ page_obj.number }} з {{ paginator.num_pages }}
    {% if page_obj.has_next %}
        <a href="?page={{ page_obj.next_page_number }}">далі →</a>
    {% endif %}
{% endif %}
```

**Важно.**

1. **Без сортування** Django попереджає: `UnorderedObjectListWarning:
   Pagination may yield inconsistent results with an unordered
   object_list` (перевірено на `Product.objects.all()`). Без
   `ORDER BY` база не обіцяє порядок — запис може потрапити на дві
   сторінки або на жодну. Лікується `order_by()` або `Meta.ordering`.
2. `OFFSET` на далеких сторінках повільний — база все одно перебирає
   пропущені рядки (урок 8, keyset-пагінація як альтернатива).
3. У FBV — `paginator.get_page(request.GET.get("page"))`: вона не дає
   404, а тихо показує першу/останню сторінку.

У 1С: це **динамічний список**, який підвантажує рядки порціями під час
прокрутки. Відмінність: у 1С порції невидимі й керує ними платформа, а
на сайті сторінки явні — номер у URL, посилання в шаблоні малюєш сам, і
кожна сторінка — окремий HTTP-запит із двома SQL (`COUNT` + `LIMIT`).

### 1.2g. Код викладача на екрані

У `my_app/views.py` викладача FBV і CBV лежать **в одному файлі** поруч:

| Рядки | Що |
|---|---|
| 12 | `test_view(request)` → `HttpResponse("Hello, world. You're at the polls page.")`, URL `/` |
| 16–42 | `test_view_2` … `test_view_5` — згорнуті, URL `/view2/` і далі |
| 44 | `course_create(request)` — FBV-форма, як наша `course_create_view` |
| 57 | `class CourseCreateView(CreateView)` — те саме класом |
| 64 | FBV: `articles = Article.objects.all()` → `render(request, "blog/home.html", context={"articles": articles})` |
| 69 | `class ArticleListView(ListView)`, URL `/articles/` — те саме класом |

Тобто викладач показує ту саму пару «функція → клас», що й у нашому
розділі 1.3, на моделі `Article` (у нас її немає).

**Важно — підказки PyCharm.** Сірі `template_name:` у виклику
`render(request, template_name: "blog/home.html", ...)` — це **inlay
hint** IDE (ім'я позиційного параметра), його не набирають. Двокрапка
всередині виклику — `SyntaxError`. Набирається або просто
`"blog/home.html"`, або `template_name="blog/home.html"` зі знаком `=`.
Сірий «2 usages» над функцією — теж підказка IDE: функцію використано
у двох місцях (`urls.py`).

### 1.2h. За викладачем: `Book` — FBV і CBV

Повторено в `DjangoProject2` (у викладача модель `Book` вже була; у нас
додано мінімальну: `title`, `author`, `published_year` — міграція
`0007_book`, 7 українських книжок, `BookAdmin`).

```python
def book_list_fbv(request):
    books = Book.objects.all().order_by("-published_year")
    return render(request, "my_app/book_list.html", {"books": books})


def book_detail_fbv(request, pk):
    book = get_object_or_404(Book, pk=pk)
    return render(request, "my_app/book_detail.html", {"book": book})


class BookListView(ListView):
    model = Book
    template_name = "my_app/book_list.html"
    context_object_name = "books"
    paginate_by = 5

    def get_queryset(self):
        return Book.objects.all().order_by("title")


class BookDetailView(DetailView):
    model = Book
    template_name = "my_app/book_detail.html"
    context_object_name = "book"
```

Маршрути: `fbv/books/`, `fbv/books/<int:pk>/`, `books/`,
`books/<int:pk>/`. Шаблони спільні для обох версій.

Прогін:

| Адреса | Результат |
|---|---|
| `/fbv/books/` | 200, усі 7, нові спочатку (Місто 1928 … Енеїда 1798) |
| `/books/` | 200, 5 книг за абеткою (Intermezzo … Місто) |
| `/books/?page=2` | 200, решта 2 |
| `/books/?page=3` | 404 |
| `/fbv/books/1/`, `/books/1/` | 200 |
| `/fbv/books/999/`, `/books/999/` | 404 — `DetailView` сам робить `get_object_or_404` |

**Що помітити.**

1. `get_queryset()` **перекриває** `model`: дані беруться з методу.
   `model = Book` при цьому не зайвий повністю — з нього Django бере
   ім'я шаблону й змінної за угодою, але тут обидва задані явно.
2. У FBV сортування `-published_year`, у CBV — `title`: сторінки
   **різні** не через FBV/CBV, а через різний `order_by`.
3. `DetailView` бере `pk` з URL сам — тому в маршруті ім'я саме
   `<int:pk>` (або `<slug:slug>`). Інша назва (перевірено з `book_id`) —
   `AttributeError: Generic detail view BookDetailView must be called
   with either an object pk or a slug in the URLconf.`
4. `get_queryset` без `super()` — нормально: тут ми не доповнюємо
   батька, а замінюємо його повністю.

### 1.2i. Шаблони книг за викладачем — і три помилки на екрані

Викладач додав у `Book` поля `price` і `description` (видно з
`book_detail.html`) — у нас міграція `0008`. Імена маршрутів у нього
через дефіс: `book-list-fbv`, `book-detail-fbv`, `book-list-cbv`,
`book-detail-cbv` — перейменовано так само.

На екрані `book_list.html` (перевірено прогоном):

| У викладача | Що буде | Як правильно |
|---|---|---|
| `[{{ book.title }}]({% url 'book-detail-cbv' book.pk %})` **без** `{% for %}` | `NoReverseMatch: Reverse for 'book-detail-cbv' with arguments '('',)' not found` — змінної `book` немає, `pk` порожній | `{% for book in books %} ... {% endfor %}` |
| `[текст](адреса)` | це синтаксис **Markdown**, а не HTML — браузер покаже дужки текстом: `[Кобзар](/books/1/)` | `<a href="...">текст</a>` |
| `?page_obj={{ page_obj.previous_page_number }}` | `ListView` читає тільки `?page`; `?page_obj=2` мовчки дає **сторінку 1** | `?page=...` |

Можливо, викладач допише — але якщо ні, це те, що зламається.

Виправлений шаблон — `templates/my_app/book_list.html`: `/books/` —
5 посилань + «Сторінка 1 з 2 · Наступна», `/books/?page=2` — 2 книги +
«Попередня».

### 1.3. Пара за парою

| FBV (`views.py`) | CBV (`views_cbv.py`) | Батьківський клас |
|---|---|---|
| `course_list_view` | `CourseListView` | `ListView` |
| `course_create_view` | `CourseCreateView` | `CreateView` + `SuccessMessageMixin` |
| `course_edit_view` | `CourseUpdateView` | `UpdateView` + `SuccessMessageMixin` |
| `course_delete_view` | `CourseDeleteView` | `DeleteView` |
| `feedback_view` | `FeedbackView` | `FormView` + `SuccessMessageMixin` |
| `product_list_view` | `ProductListView` | `ListView` |
| `product_create_view` | `ProductCreateView` | `CreateView` + `SuccessMessageMixin` |
| `info_view` | `InfoView` | `TemplateView` |
| `index_view`, `watch_view`, `stocks_view`, `reserve_view`, `orders_report_view` | `IndexView`, `WatchView`, `StocksView`, `ReserveView`, `OrdersReportView` | свій `TextView(View)` |

**Список.** FBV — три дії руками. CBV — три **налаштування**:

```python
# FBV
def course_list_view(request):
    courses = Course.objects.all()
    return render(request, "my_app/course_list.html", {"courses": courses})


# CBV
class CourseListView(ListView):
    model = Course
    template_name = "my_app/course_list.html"
    context_object_name = "courses"      # інакше object_list і course_list
```

**Створення.** Увесь блок «`if POST and is_valid` → `save` →
`messages` → `redirect`, інакше `render`» уже написаний у
`CreateView`. Ми лише кажемо, *яку* форму, *який* шаблон і *куди* після
успіху:

```python
class CourseCreateView(SuccessMessageMixin, CreateView):
    form_class = CourseForm
    template_name = "my_app/course_form.html"
    success_url = reverse_lazy("cbv_course_list")
    success_message = "Створено курс «%(title)s»"   # %(поле)s з cleaned_data
    extra_context = {"title": "Новий курс"}
```

**Редагування.** Відрізняється від створення рівно тим, чим і в FBV
(`instance=course`): `UpdateView` сам робить «знайди за `pk` або 404» і
передає `instance`. Заголовок залежить від об'єкта, тому
`extra_context` не підходить — перевизначаємо хук:

```python
def get_context_data(self, **kwargs):
    context = super().get_context_data(**kwargs)   # спочатку батьківський
    context["title"] = f"Курс «{self.object.title}»"
    return context
```

**Видалення.** `DeleteView`: GET — сторінка підтвердження, POST —
видалення + redirect. Своє повідомлення — у хук `form_valid()`.

**Форма без моделі.** `FormView`: `send_mail` переїхав у
`form_valid(form)` — метод, який викликається лише для валідної форми.

**Текстові ендпоінти.** Тут видно головну перевагу CBV — **спадкування**.
У FBV є помічник `text(lines)`, який кожна view кличе сама. У CBV
базовий `TextView` сам робить `HttpResponse`, а нащадки лише повертають
рядки:

```python
class TextView(View):
    def get(self, request, *args, **kwargs):
        return HttpResponse("\n".join(self.get_lines()),
                            content_type="text/plain; charset=utf-8")

    def get_lines(self) -> list[str]:
        raise NotImplementedError


class WatchView(TextView):
    def get_lines(self):
        return [...]
```

Це патерн «шаблонний метод»: каркас у батька, змінна частина — у
нащадка.

### 1.4. Перевірено прогоном

Скрипт тест-клієнтом пройшов усі адреси обома способами в транзакції з
відкатом (база не змінилась, курсів як було 3):

| Перевірка | FBV | CBV |
|---|---|---|
| усі 13 GET-адрес | 200 | 200 |
| SQL-запитів на адресу | 0 / 1 / 2 / 6 | ті самі |
| `/courses/999/edit/` | 404 | 404 |
| POST створення / редагування / видалення | 302 → `/courses/` | 302 → `/cbv/courses/` |
| невалідна форма | 200 + помилки `clean_title` і `clean` | те саме |
| `messages` | 3 повідомлення | ті самі 3 |
| **POST на `/watch/`** | **200** — функції байдуже | **405** |
| **PUT на `/courses/`** | **200** | **405** |
| **HTTP DELETE на `/courses/4/delete/`** | **200**, сторінка, нічого не видалено | **302, курс видалено** |

**Важно.**

1. FBV **не перевіряє метод**, якщо ти сам не написав `if` або
   декоратор `@require_GET` / `@require_http_methods(["GET", "POST"])`.
   CBV пускає тільки методи, для яких у класі є функція.
2. `DeleteView` приймає не лише POST, а й HTTP-метод `DELETE`. Від
   чужого сайту захищає CSRF (він перевіряє всі «небезпечні» методи),
   але пам'ятати про це варто.
3. Поведінка й кількість SQL однакові — **CBV не швидший і не
   повільніший**, це той самий код, просто написаний Django заздалегідь.

### 1.5. MRO — звідки береться поведінка

`CourseUpdateView.__mro__` (реальний вивід):

```text
CourseUpdateView → SuccessMessageMixin → UpdateView
→ SingleObjectTemplateResponseMixin → TemplateResponseMixin
→ BaseUpdateView → ModelFormMixin → FormMixin → SingleObjectMixin
→ ContextMixin → ProcessFormView → View → object
```

Кожен шматок робить одну справу: `SingleObjectMixin` — знайти об'єкт
за `pk`, `FormMixin` — форма й `form_valid`, `TemplateResponseMixin` —
рендер, `ProcessFormView` — розвилка GET/POST. Тому **міксини пишуться
лівіше** за основний клас. Перевірено: `class Wrong(CreateView,
SuccessMessageMixin)` — курс створено, а повідомлень `[]`;
`class Right(SuccessMessageMixin, CreateView)` — `['OK Django trap']`.

### 1.6. У чому ж різниця

| | FBV | CBV |
|---|---|---|
| Як читається | зверху вниз, усе видно | логіка розкидана по батьках |
| Скільки коду | більше, повтори | менше для типового CRUD |
| GET/POST | `if request.method` | окремі методи, решта — 405 |
| Повторне використання | функції-помічники, декоратори | спадкування, міксини |
| Змінити шматок | правиш свою функцію | перевизначаєш хук: `get_queryset`, `get_context_data`, `form_valid`, `get_success_url` |
| Доступ лише для залогінених | `@login_required` | `LoginRequiredMixin` |
| Коли брати | нестандартна логіка, як наші текстові звіти | список / картка / форма / видалення |

У 1С: FBV — обробка, написана з нуля; CBV — типова форма, де ти лише
перевизначаєш події (`get_context_data` ≈ `ПриСозданииНаСервере`,
`form_valid` ≈ `ПриЗаписи`). Відмінність: у 1С типову форму не
«успадкуєш» у кілька шарів, а тут кожен міксин — окремий шар поведінки,
і порядок шарів (MRO) має значення.

### 1.7. Пастки (перевірено)

| Симптом | Причина |
|---|---|
| у шаблоні порожньо | CBV кладе список у `object_list` і `course_list`, а шаблон чекає `courses` → `context_object_name` |
| `ImproperlyConfigured: No URL to redirect to` | немає `success_url` і немає `get_absolute_url()` у моделі |
| `TypeError: View.__init__() takes 1 positional argument but 2 were given` | у `urls.py` клас без `.as_view()` — `path()` це пропускає, падає лише на запиті |
| `TypeError: view must be a callable, pass Ctx.as_view(), not Ctx()` | у `urls.py` написали `Ctx()` — тут Django підказує одразу |
| зникли дані з контексту | у `get_context_data` забули `super()` |
| повідомлення не з'явилось | `SuccessMessageMixin` правіше за `CreateView` |
| адреса в атрибуті класу | `reverse_lazy()`, а не `reverse()`: атрибут рахується при імпорті модуля, коли URL-и ще не завантажені |

**Бонус.** `template_name` можна не писати, якщо шаблон лежить за
угодою `<app>/<model>_list.html` (`_detail`, `_form`,
`_confirm_delete`). Перевірено: `ListView` з одним `model = Course`
віддав 200, бо наш шаблон уже називається `my_app/course_list.html`.
