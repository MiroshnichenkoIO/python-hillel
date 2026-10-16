# Урок 14 — Views у Django (частина 2: Mixins та обробка помилок)

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 13

### Що потрібно пам'ятати

**Головна думка уроку 13.** View — це **контролер** з MVC (у Django —
MTV): приймає `request`, смикає модель, віддає `HttpResponse`. Писати
її можна двома способами, і результат однаковий — той самий HTML, ті
самі SQL-запити.

| | **FBV** | **CBV** |
|---|---|---|
| Що це | функція `request → HttpResponse` | клас; `as_view()` робить з нього функцію |
| GET/POST | `if request.method == "POST"` | окремі методи `get()`, `post()` |
| Чужий метод | пропускає (200), якщо сам не перевірив | **405** — немає методу, немає входу |
| Повтор коду | копіюємо, функції-помічники | спадкування, міксини |
| Коли брати | нестандартна логіка | типовий CRUD |

**Як живе CBV.** `as_view()` викликається **один раз** при завантаженні
`urls.py` і повертає функцію `view`. На **кожен** запит вона створює
новий об'єкт класу → `setup()` (кладе `self.request`, `self.args`,
`self.kwargs`) → `dispatch()` (дивиться на `request.method` і кличе
`get()`/`post()`/…; немає — 405).

```text
path("books/", BookListView.as_view())
   └─ запит → BookListView() → setup() → dispatch() → get() → render
```

**Generic views** — готові CBV з `django.views.generic`:

| Клас | Шаблон за угодою | Контекст |
|---|---|---|
| `ListView` | `<app>/<model>_list.html` | `object_list`, `<model>_list`, `page_obj`, `paginator`, `is_paginated` |
| `DetailView` | `<app>/<model>_detail.html` | `object`, `<model>` |
| `CreateView` / `UpdateView` | `<app>/<model>_form.html` | `form` (+ `object` в Update) |
| `DeleteView` | `<app>/<model>_confirm_delete.html` | `object` |
| `FormView`, `TemplateView`, `RedirectView` | свій `template_name` | `form` / `extra_context` |

**Головні налаштування та хуки:** `model` / `queryset` /
`get_queryset()`, `template_name`, `context_object_name`, `fields` або
`form_class`, `success_url` (через `reverse_lazy`!) /
`get_success_url()`, `paginate_by`, `extra_context` /
`get_context_data()` (з `super()`!), `form_valid()`.

**Міксин** — маленький клас з **однією** здатністю, сам не живе,
обгортає метод через `super()`. Пишеться **лівіше** основного класу:

```python
class CourseCreateView(SuccessMessageMixin, CreateView):
    ...
```

`super()` у міксині — це **наступний клас у MRO** об'єкта, а не батько
міксина. Міксин правіше — мовчки не спрацює (перевірено: курс створено,
повідомлень `[]`).

**Пагінація.** `paginate_by = 5` у `ListView`; сторінка — `?page=N`
(не `?page_obj=`). `?page=999` → **404**, без `order_by` →
`UnorderedObjectListWarning`. Руками: `Paginator.page()` кидає
`EmptyPage`, `get_page()` прощає.

**`DetailView`** бере з URL тільки `<int:pk>` або `<slug:slug>`; інше
ім'я (`book_id`) — `AttributeError`. Сам робить `get_object_or_404`.

**За викладачем** у `DjangoProject2`: модель `Book` (`title`, `author`,
`published_year`, `price`, `description`), `book_list_fbv` /
`book_detail_fbv` + `BookListView` / `BookDetailView`, маршрути
`book-list-fbv`, `book-detail-fbv`, `book-list-cbv`, `book-detail-cbv`.

### Як ми створювали клас-контролер (CBV) — 4 кроки

На прикладі `Book` у `DjangoProject2/my_app/views.py`:

**1. Імпорт готового батька:**

```python
from django.views.generic import DetailView, ListView
```

**2. Клас-нащадок — лише налаштування, без логіки:**

```python
class BookListView(ListView):
    model = Book                              # звідки дані
    template_name = "my_app/book_list.html"   # який шаблон
    context_object_name = "books"             # як звати змінну в шаблоні
    paginate_by = 5                           # по скільки на сторінку

    def get_queryset(self):                   # хук: свій запит замість model
        return Book.objects.all().order_by("title")


class BookDetailView(DetailView):
    model = Book
    template_name = "my_app/book_detail.html"
    context_object_name = "book"
```

**3. Маршрут — клас через `.as_view()` з дужками:**

```python
path("books/", BookListView.as_view(), name="book-list-cbv"),
path("books/<int:pk>/", BookDetailView.as_view(), name="book-detail-cbv"),
```

**4. Шаблон** читає `books` / `book` (а для пагінації — `page_obj`).

**Чому саме так.**

- `get()`, `render`, пошук за `pk`, 404 уже написані в батьку — ми
  перекриваємо лише **атрибути** (що) і **хуки** (`get_queryset`,
  `get_context_data`, `form_valid`) — як це робити.
- `as_view()` потрібна, бо `path()` чекає **функцію**, а не клас.
- `<int:pk>` — саме так, бо `DetailView` шукає в `self.kwargs` ключ
  `pk` (або `slug`).
- Потрібна здатність «збоку» (повідомлення, логін) — міксин **лівіше**:
  `class X(SuccessMessageMixin, CreateView)`.

Для нестандартної логіки — порожній каркас `View` і свій метод:

```python
class TextView(View):
    def get(self, request, *args, **kwargs):
        return HttpResponse("\n".join(self.get_lines()),
                            content_type="text/plain; charset=utf-8")
```

### Як ми створювали міксини — рецепт

Міксинів у нас три, і всі зроблені за одним рецептом:

| Міксин | Звідки | Що обгортає | Куди підмішали |
|---|---|---|---|
| `LogMixin` | урок 13, навчальний | `save()` | `Invoice(LogMixin, Document)` |
| `BootstrapFormMixin` | урок 12, `my_app/widgets.py` | `__init__()` форми | `ProductForm(BootstrapFormMixin, forms.ModelForm)` |
| `SuccessMessageMixin` | готовий, Django | `form_valid()` | `CourseCreateView(SuccessMessageMixin, CreateView)` і ще 3 |

**Рецепт свого міксина:**

1. Звичайний клас **без батька** (тобто від `object`), ім'я на `Mixin`.
2. Один метод з тим самим ім'ям, що й у «господаря» (`save`,
   `__init__`, `form_valid`, `dispatch`…).
3. Усередині: своє «до» → `super().метод(...)` → своє «після» → `return`.
4. Підмішати **лівіше** основного класу.

```python
class BootstrapFormMixin:
    css_class = "form-control"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)          # спочатку форма будується як завжди
        for field in self.fields.values():         # потім — наша добавка
            field.widget.attrs["class"] = self.css_class


class ProductForm(BootstrapFormMixin, forms.ModelForm):
    ...
```

**Чому саме так.**

- **Без батька** — бо міксин не знає, до кого його підмішають.
  `super()` у ньому визначається **MRO об'єкта-господаря**: у
  `ProductForm` це `ModelForm.__init__`, в `Invoice` — `Document.save`.
- **`super()` обов'язковий** — без нього міксин **замінить** метод
  господаря, а не обгорне: форма не збудується, запис не збережеться.
- **Лівіше** — MRO читається зліва направо: `ProductForm →
  BootstrapFormMixin → ModelForm → …`. Правіше — першим спрацює
  `ModelForm.__init__`, і до міксина черга не дійде (перевірено на
  `Wrong(Document, LogMixin)`: мовчки нічого).
- **Атрибути-налаштування** (`css_class`, `success_message`) — щоб
  нащадок міг перекрити їх без переписування методу.
- `LogMixin().save()` окремо → `AttributeError: 'super' object has no
  attribute 'save'` — сам по собі міксин не живе.

**Для view** той самий рецепт, тільки обгортаємо метод view:
`dispatch()` (перевірка доступу — саме так зроблені
`LoginRequiredMixin` і `PermissionRequiredMixin`, тема сьогодні),
`get_context_data()` (спільні змінні для шаблонів), `get_queryset()`
(спільний фільтр).

### Уже зустрічались помилки — хто їх показав

Не помічаючи, ми весь урок 13 бачили **обробку помилок Django**:

| Що сталося | Хто відповів | Код |
|---|---|---|
| `/books/999/` | `DetailView` → `get_object_or_404` → `raise Http404` | **404** |
| `/books/?page=999` | `ListView` → `EmptyPage` → `Http404` | **404** |
| POST на `ListView` | `dispatch()` → `http_method_not_allowed` | **405** |
| форма без `{% csrf_token %}` | `CsrfViewMiddleware` | **403** |
| `NoReverseMatch`, `AttributeError` у view | ніхто не зловив | **500** (при `DEBUG=True` — жовта сторінка з трейсом) |

Тобто помилка в Django — це **виняток**, який Django ловить і
перетворює на HTTP-відповідь з кодом. Сьогодні вчимося робити це
навмисно і гарно.

### Питання для самоперевірки

1. Що повертає `BookListView.as_view()` і скільки разів вона
   викликається? А скільки разів створюється об'єкт `BookListView`?
2. Чому POST на `/watch/` у FBV дав 200, а в CBV — 405?
3. Чому `success_url = reverse_lazy(...)`, а не `reverse(...)`?
4. Що станеться, якщо в `get_context_data` забути `super()`?
5. Чому `SuccessMessageMixin` пишуть **лівіше** `CreateView`? Що
   покаже `__mro__`, якщо навпаки?
6. Чим `paginator.page(999)` відрізняється від `get_page(999)`, і що
   на `?page=999` віддає `ListView`?
7. Звідки `DetailView` знає, який запис дістати, і чому `<int:book_id>`
   його ламає?

### Місток до уроку 14

На уроці 13 ми торкнулися двох речей лише краєм — сьогодні вони
головні.

**1. Міксини — вже не свої, а Django-вські для доступу.** Досі будь-хто
міг відкрити `/cbv/courses/4/delete/` і видалити курс. Сьогодні:

| FBV (декоратор) | CBV (міксин) | Що робить |
|---|---|---|
| `@login_required` | `LoginRequiredMixin` | не залогінений → redirect на логін |
| `@permission_required("app.perm")` | `PermissionRequiredMixin` | немає права → 403 |
| `@user_passes_test(func)` | `UserPassesTestMixin` + `test_func()` | своя умова → 403 |

Усі вони вбудовуються в `dispatch()` — **до** `get()`/`post()` — і
тому теж пишуться лівіше. Плюс свої міксини: спільний контекст,
фільтр «тільки мої записи» в `get_queryset()`.

**2. Обробка помилок.** Що робити, коли щось пішло не так:

- `raise Http404` / `get_object_or_404` / `get_list_or_404` —
  «такого немає»;
- `raise PermissionDenied` — «тобі не можна» (403);
- свої сторінки `404.html`, `403.html`, `500.html` і `handler404` /
  `handler500` у `urls.py` — працюють **лише при `DEBUG=False`**
  (і тоді обов'язковий `ALLOWED_HOSTS`);
- `try/except Model.DoesNotExist` у view проти падіння в 500;
- логування помилок (`LOGGING` з уроку 12).

У термінах 1С: міксини доступу — це **ролі й права** (`РольДоступна()`,
«Право на перегляд»), а обробка помилок — `Попытка … Исключение …
КонецПопытки` + `ВызватьИсключение`. Відмінність: у 1С помилку бачить
користувач у вікні повідомлення, а тут вона має перетворитися на
**HTTP-код** — 404, 403, 500 — бо на тому боці браузер, а не форма 1С.

---

## 1. `LoginRequiredMixin` — «мої статті» за викладачем

### 1.1. Код

У викладача модель `Article` вже була; у нас додано мінімальну
(`title`, `content`, `author` → `settings.AUTH_USER_MODEL` з
`related_name="articles"`, `created_at`; міграція `0009_article`,
`ArticleAdmin`).

`my_app/views.py`:

```python
from django.contrib.auth.mixins import LoginRequiredMixin


class UserArticleListView(LoginRequiredMixin, ListView):
    model = Article
    template_name = "my_app/user_article_list.html"
    context_object_name = "articles"

    login_url = "/accounts/login/"

    def get_queryset(self):
        return Article.objects.filter(author=self.request.user)
```

`my_app/urls.py`: `path('my-articles/', UserArticleListView.as_view(),
name='user-article-list')` (адресу на екрані не видно — узято свою).

### 1.2. Перевірено прогоном

Статті створено в транзакції з відкатом: у `admin` дві, у тимчасового
`ivan` одна.

| Хто | Відповідь |
|---|---|
| анонім на `/my-articles/` | **302** → `/accounts/login/?next=/my-articles/` |
| анонім, перехід за redirect | **404** — сторінки логіну в проєкті ще немає |
| `admin` | **200**: «Міксини в Django», «Обробка помилок» |
| `ivan` | **200**: тільки «Стаття Івана» |

### 1.3. Що тут відбувається

Два **різні** захисти в одному класі:

| Рядок | Від чого захищає | Метод |
|---|---|---|
| `LoginRequiredMixin` | чужий **без логіну** не зайде | `dispatch()` |
| `filter(author=self.request.user)` | залогінений не побачить **чужі** статті | `get_queryset()` |

- `LoginRequiredMixin.dispatch()`: `request.user.is_authenticated` —
  `False` → redirect, і до `get()` справа **не доходить**.
- `login_url` — куди відправити. Без нього береться
  `settings.LOGIN_URL` (за замовчуванням той самий `/accounts/login/`),
  тож у викладача рядок фактично дублює значення за замовчуванням.
  У `?next=` — звідки прийшли, щоб після логіну повернути назад.
- `self.request.user` — поточний користувач, його поклав
  `AuthenticationMiddleware`. У `get_queryset()` він гарантовано
  справжній, бо міксин уже відсіяв анонімів.
- Міксин **лівіше** `ListView` — інакше `ListView.dispatch()` спрацює
  першим, і перевірки не буде зовсім.

**Пастки.**

1. **404 після redirect** — не помилка міксина, а відсутній маршрут
   логіну. Лікується `path('accounts/', include('django.contrib.auth.urls'))`
   і шаблон `registration/login.html`.
2. **Без міксина** `filter(author=self.request.user)` для аноніма
   падає: `AnonymousUser` — не запис у базі. Перевірено:
   `TypeError: Field 'id' expected a number but got
   <AnonymousUser ...>` → 500. Тобто міксин ще й захищає
   `get_queryset()`.
3. **Змінна `user` у шаблоні зайнята** поточним користувачем
   (контекст-процесор `auth`) — тому `context_object_name =
   "articles"`, а не `users`/`user`.
4. Для FBV те саме — декоратор `@login_required`.

У 1С: міксин — як **«Право на перегляд»** у ролі, а фільтр по автору —
як **RLS** (обмеження доступу на рівні записів: «бачу лише документи,
де Автор = ТекущийПользователь»). Відмінність: у 1С RLS налаштовується
в ролі й діє скрізь автоматично, а в Django фільтр живе в конкретній
view — забув `get_queryset()` в іншій view, і там видно все.

---

## 2. Свої сторінки помилок — `handler404` / `handler500`

### 2.1. Код

`my_app/views.py` (за викладачем):

```python
def custom_page_not_found_view(request, exception):
    return render(request, "error/404.html", status=404)


def custom_server_error_view(request):
    return render(request, "error/500.html", status=500)
```

`DjangoProject2/urls.py` — **проєктний**, не `my_app/urls.py`:

```python
handler404 = 'my_app.views.custom_page_not_found_view'
handler500 = 'my_app.views.custom_server_error_view'
```

Шаблони — `templates/error/404.html` і `templates/error/500.html`.

### 2.2. Перевірено прогоном

| Умова | Адреса | Відповідь |
|---|---|---|
| `DEBUG=True` | `/nope/` | 404, **стандартна** жовта сторінка зі списком маршрутів — наш handler ігнорується |
| `DEBUG=False` | `/nope/` | 404, **наша** «404 — сторінку не знайдено» |
| `DEBUG=False` | `/books/999/` | 404, наша — `get_object_or_404` теж іде в `handler404` |
| `DEBUG=False` | view з `1 / 0` | 500, **наша** «500 — помилка сервера» |
| `DEBUG=False`, `ALLOWED_HOSTS=[]` | будь-яка | **400 Bad Request** — сайт узагалі не відповідає |

### 2.3. Чому саме так

- **Сигнатури різні**: `handler404(request, exception)` — два
  параметри (у `exception` — той самий `Http404`); `handler500(request)`
  — **один**, бо на момент 500 Django не певен, що з винятком можна
  безпечно працювати. Переплутав — Django скаже при `check`
  (перевірено: `urls.E007 The custom handler500 view ... does not take
  the correct number of arguments (request).`).
- **`status=404` обов'язковий** — без нього `render` поверне 200:
  сторінка «не знайдено» з кодом «все добре», і пошуковик її
  проіндексує.
- **Тільки в проєктному `urls.py`** — Django шукає `handler404` у
  `ROOT_URLCONF`; у `my_app/urls.py` рядок мовчки ігнорується.
- **Рядок, а не функція** — `'my_app.views.custom_page_not_found_view'`
  (можна й саму функцію, але тоді імпорт у `urls.py`).
- **Лише при `DEBUG=False`**: при `True` Django показує розробницьку
  сторінку з трейсом — вона корисніша під час розробки. Щоб побачити
  свої сторінки локально: `DEBUG = False` + `ALLOWED_HOSTS =
  ["127.0.0.1", "localhost"]`, інакше **400** на все.
- **500-шаблон простий**: без запитів до бази й складних тегів — якщо
  впала база, сторінка помилки теж не має падати.
- Хочеш без своїх view — достатньо покласти `templates/404.html` і
  `templates/500.html` у корінь шаблонів: стандартні handler-и Django
  знайдуть їх самі. Своя view потрібна, коли треба щось додати в
  контекст або логувати.

У 1С: це як **обробник `ОбработкаОшибки`/`Попытка…Исключение`** на рівні
всієї програми з «людським» повідомленням замість стеку. Відмінність:
у 1С стек бачить і розробник, і користувач (кнопка «Подробно»), а в
Django при `DEBUG=False` трейс **ніколи** не йде в браузер — лише в лог
(і на пошту адмінам через `ADMINS`).

---

## 3. Як об'єднувати міксини і перевизначати їх

### 3.1. Три свої міксини

```python
class OwnerQuerysetMixin:
    """Тільки свої записи."""

    owner_field = "author"

    def get_queryset(self):
        return super().get_queryset().filter(**{self.owner_field: self.request.user})


class PageTitleMixin:
    """Заголовок сторінки."""

    page_title = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        return context


class StaffRequiredMixin(UserPassesTestMixin):
    """Тільки персонал."""

    def test_func(self):
        return self.request.user.is_staff
```

Кожен обгортає **свій** метод і обов'язково кличе `super()` — тому
вони не заважають один одному: `get_queryset` → фільтр,
`get_context_data` → заголовок, `dispatch` → доступ.

### 3.2. Спосіб 1 — перелічити в дужках

```python
class MyArticlesView(LoginRequiredMixin, OwnerQuerysetMixin, PageTitleMixin, ListView):
    model = Article
    context_object_name = "articles"
    page_title = "Мої статті"
```

**Порядок:** доступ → дані → контекст → **основний клас останнім**.
MRO (реальний вивід): `MyArticlesView → LoginRequiredMixin →
AccessMixin → OwnerQuerysetMixin → PageTitleMixin → ListView → …`

### 3.3. Спосіб 2 — склеїти міксини в один

Якщо та сама зв'язка повторюється в багатьох view:

```python
class OwnerRequiredMixin(LoginRequiredMixin, OwnerQuerysetMixin):
    """Логін і свої записи."""


class MyArticlesView(OwnerRequiredMixin, PageTitleMixin, ListView):
    ...
```

Тіло порожнє (лише docstring) — клас нічого не додає, він просто
**пакує порядок**. Результат той самий: `admin` — `A1, A2`, `ivan` —
`I1`, анонім — 302.

### 3.4. Перевизначення — три рівні

**1. Атрибут** — найпростіше, метод не чіпаємо:

| Атрибут | Де | Що змінює |
|---|---|---|
| `login_url` | `AccessMixin` | куди redirect |
| `redirect_field_name` | `AccessMixin` | ім'я замість `?next=` |
| `raise_exception = True` | `AccessMixin` | аноніму **403** замість redirect |
| `permission_denied_message` | `AccessMixin` | текст у `PermissionDenied` |
| `owner_field`, `page_title` | наші | поле фільтра, заголовок |

**2. Метод-хук з `super()`** — доповнити поведінку міксина:

```python
class LastArticleView(MyArticlesView):
    page_title = "Остання"

    def get_queryset(self):
        return super().get_queryset()[:1]    # фільтр міксина + свій зріз
```

**3. Метод без `super()`** — замінити поведінку повністю:

```python
class StaffArticlesView(LoginRequiredMixin, StaffRequiredMixin, ListView):
    model = Article

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, "Тільки для персоналу")
            return redirect("book-list-cbv")
        return super().handle_no_permission()
```

`handle_no_permission()` — **спільний** метод усіх міксинів доступу
(`AccessMixin`): його кличуть і `LoginRequiredMixin`, і
`UserPassesTestMixin`, і `PermissionRequiredMixin`. За замовчуванням:
анонім → redirect на логін, залогінений → `PermissionDenied` (403).

### 3.5. Перевірено прогоном

| Хто | View | Відповідь |
|---|---|---|
| анонім | `MyArticlesView` / через `OwnerRequiredMixin` | 302 на логін |
| анонім | з `raise_exception = True` | **403** замість redirect |
| `admin` | `MyArticlesView` | 200, «Мої статті», `A1, A2` |
| `ivan` | `MyArticlesView` | 200, `I1` |
| `admin` | `LastArticleView` | 200, «Остання», **одна** стаття |
| `admin` (staff) | `StaffArticlesView` | 200, усі 3 |
| `ivan` (не staff) | `StaffRequiredMixin` без перевизначення | **403** |
| `ivan` (не staff) | з перевизначеним `handle_no_permission` | **302** на `/books/` |
| **анонім** | `class Wrong(ListView, LoginRequiredMixin)` | **200, усі 3 статті** — міксин правіше не спрацював |

### 3.6. Правила

1. Міксини — **лівіше**, основний клас (`ListView`) — **останнім**.
   Останній рядок таблиці — ціна помилки: захист мовчки вимкнувся.
2. Міксин доступу — **першим**: `dispatch()` відсіє гостя до того, як
   інші міксини підуть у базу.
3. У міксині **завжди** `super()` — інакше ланцюжок обривається на
   ньому, і наступні міксини не спрацюють.
4. Два міксини, які перевизначають **той самий** метод, — можна, якщо
   обидва кличуть `super()`: виконаються обидва, у порядку MRO.
5. Налаштування — атрибутами (`owner_field`), а не хардкодом у методі:
   тоді нащадок змінює один рядок.
6. Перевірити, що вийшло: `print(MyArticlesView.__mro__)`.

У 1С: склеєний `OwnerRequiredMixin` — як **загальний модуль**, у який
винесли спільні процедури, а перевизначення атрибута — як **параметр
форми**. Відмінність: у 1С не можна «підмішати» три загальні модулі в
одну форму так, щоб кожен обгорнув одну й ту саму подію — тут це
звичайна справа завдяки MRO і `super()`.

---

## 4. `ArticleCreateView` — створення з автором за викладачем

### 4.1. Код

`my_app/forms.py`:

```python
class ArticleForm(forms.ModelForm):
    """Стаття."""

    class Meta:
        model = Article
        fields = ["title", "content"]          # author — НЕ в формі
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "content": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
```

**Помилка на екрані викладача.** У нього `fields = ['title', 'slug',
'description', 'price', 'level', 'is_published']` — це поля `Course`,
скопійовані з `CourseForm`. Якщо в `Article` їх немає (у нас немає),
перевірено:

```text
FieldError: Unknown field(s) (price, level, is_published, slug, description) specified for Article
```

Падає **при імпорті `forms.py`**, тобто не одна сторінка, а весь
проєкт: `runserver` не стартує. `ModelForm` звіряє `fields` з моделлю
в момент створення класу. У `Article` полів лише `title`, `content`,
`author`, `created_at`; `author` ставить view, `created_at` — база
(`auto_now_add`), тому у формі тільки `title` і `content`.

Кома в `attrs={'class': 'form-control',}` — не помилка: кінцева кома в
словнику дозволена.

`my_app/views.py`:

```python
class ArticleCreateView(LoginRequiredMixin, CreateView):
    model = Article
    form_class = ArticleForm
    template_name = "my_app/article_form.html"
    success_url = reverse_lazy("article_list")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)
```

`my_app/urls.py`: список статей перейменовано на `name='article_list'`
(на нього посилається `reverse_lazy` викладача), створення —
`path('articles/add/', ArticleCreateView.as_view(), name='article_create')`.
Шаблон `article_form.html` — `{{ form.as_div }}` + `{% csrf_token %}`.

### 4.2. Перевірено прогоном

| Хто / що | Відповідь |
|---|---|
| анонім GET `/articles/add/` | 302 на логін |
| анонім POST | 302 на логін, статей **0** — міксин не пустив до `post()` |
| `admin` GET | 200, поля `author` у формі **немає**, класи Bootstrap на місці |
| `admin` POST, у даних підсунуто `author=ivan` | 302 → `/my-articles/`, автор — **admin** |
| POST з порожнім `title` | 200, помилка «Це поле обов'язкове.» |
| `/my-articles/` після створення | нова стаття в списку |

### 4.3. Що тут відбувається

`form_valid()` — хук `CreateView`, який викликається **лише для
валідної форми**. Батьківський робить `self.object = form.save()` і
redirect на `success_url`. Ми вклинюємось **до** нього (як `&Перед` у
1С): дописуємо в ще не збережений об'єкт `form.instance` автора, потім
`super()` зберігає вже з автором.

**Чому автор не в полях форми, а з `request.user`:** якби `author` був
у `fields`, користувач міг би в HTML або через POST підставити
**будь-кого**. Прогін показав: підсунутий `author=ivan` проігноровано —
поля нема у формі, значить і в `cleaned_data`.

Сюди ж працює `LoginRequiredMixin`: без нього в анонімного
`self.request.user` — `AnonymousUser`, і запис автора впаде.

### 4.4. Пастки (перевірено)

| Що зробили | Результат |
|---|---|
| прибрали `form_valid` | `IntegrityError: NOT NULL constraint failed: my_app_article.author_id` → 500 |
| `super().form_valid(form)` **без `return`** | запис у базі **є**, але `ValueError: The view ... didn't return an HttpResponse object. It returned None instead.` → 500 |
| `success_url = reverse("article_list")` | падіння при імпорті — URL ще не завантажені; потрібен `reverse_lazy` |
| `name='article_list'` не існує | `NoReverseMatch` **лише після** успішного POST — стаття вже збережена |

Останній рядок — чому ми перейменували маршрут: `reverse_lazy`
обчислюється в момент redirect, тож помилка в імені спливе не при
запуску, а після збереження (якщо шаблон форми сам не посилається на
`{% url 'article_list' %}` — тоді впаде вже на GET).

У 1С: це `ПередЗаписью` — `Автор = Пользователи.ТекущийПользователь()`
перед записом документа, і реквізит «Автор» на формі не показуємо.
Відмінність: у 1С обробник живе в модулі об'єкта і спрацює при будь-якому
записі, а тут — лише в цій view; створиш статтю через адмінку або
`shell` — автора треба вказати самому.

---

## 5. Свій міксин — практика в `DjangoProject2`

### 5.1. Звідки брати ідею

Міксин народжується з **повтору**. У коді викладача два шматки, які
будуть у кожній view «свої статті»:

- `get_queryset()` → `filter(author=self.request.user)` — у списку,
  а потім і в редагуванні, видаленні, деталях;
- `form_valid()` → `form.instance.author = self.request.user` — у
  створенні.

Виносимо їх в окремий файл `my_app/mixins.py`.

### 5.2. Код

```python
from django.db.models import QuerySet
from django.http import HttpResponse


class OwnerQuerysetMixin:
    """Свої записи."""

    owner_field = "author"

    def get_queryset(self) -> QuerySet:
        return super().get_queryset().filter(**{self.owner_field: self.request.user})


class AuthorFormMixin:
    """Автор."""

    owner_field = "author"

    def form_valid(self, form) -> HttpResponse:
        setattr(form.instance, self.owner_field, self.request.user)
        return super().form_valid(form)


class PageTitleMixin:
    """Заголовок."""

    page_title = ""

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        return context
```

**Розбір по рядках:**

| Що | Навіщо |
|---|---|
| `class ...Mixin:` без батька | не знає, до кого підмішають; `super()` визначить MRO господаря |
| `owner_field = "author"` | налаштування атрибутом: для моделі з полем `owner` нащадок пише один рядок |
| `super().get_queryset()` | бере queryset **господаря** (`model = Article` → `Article.objects.all()`) і лише додає фільтр |
| `**{self.owner_field: ...}` | ім'я поля зі змінної: `filter(**{"author": user})` ≡ `filter(author=user)` |
| `setattr(obj, name, value)` | те саме, що `obj.author = value`, але ім'я поля зі змінної |
| `return super()...` | **обов'язково** `return` — інакше view поверне `None` → 500 (розділ 4.4) |

### 5.3. Було → стало

```python
# було (викладач)
class UserArticleListView(LoginRequiredMixin, ListView):
    model = Article
    ...
    def get_queryset(self):
        return Article.objects.filter(author=self.request.user)


# стало
class UserArticleListView(LoginRequiredMixin, OwnerQuerysetMixin, PageTitleMixin, ListView):
    model = Article
    template_name = "my_app/user_article_list.html"
    context_object_name = "articles"
    page_title = "Мої статті"
    login_url = "/accounts/login/"


class ArticleCreateView(LoginRequiredMixin, AuthorFormMixin, PageTitleMixin, CreateView):
    model = Article
    form_class = ArticleForm
    template_name = "my_app/article_form.html"
    success_url = reverse_lazy("article_list")
    page_title = "Нова стаття"
```

Методів у view не лишилось — **тільки налаштування**. Шаблони читають
`{{ page_title }}` у `<title>` і `<h1>`.

### 5.4. Перевірено прогоном

MRO (реальний вивід):

```text
UserArticleListView → LoginRequiredMixin → AccessMixin → OwnerQuerysetMixin → PageTitleMixin → ListView → …
ArticleCreateView   → LoginRequiredMixin → AccessMixin → AuthorFormMixin    → PageTitleMixin → CreateView → …
```

| Перевірка | Результат |
|---|---|
| `manage.py check` | no issues |
| анонім на список / POST створення | 302, нічого не створено |
| `admin` GET форми | 200, `page_title` = «Нова стаття» |
| `admin` POST з підсунутим `author=ivan` | 302, автор — **admin** |
| `admin` список | «Мої статті», тільки свої |
| `ivan` список | тільки «Стаття Івана» |
| `OwnerQuerysetMixin().get_queryset()` окремо | `AttributeError: 'super' object has no attribute 'get_queryset'` — сам не живе |

### 5.5. Рецепт коротко

1. Знайди **повтор** у кількох view.
2. Визнач, **який метод** він перевизначає (`dispatch`, `get_queryset`,
   `get_context_data`, `form_valid`, `get_success_url`).
3. Клас без батька, ім'я на `Mixin`, той самий метод:
   своє → `super()` → своє → `return`.
4. Змінні частини — **атрибутами класу**.
5. Підмішай **лівіше** основного класу, доступ — першим.
6. Перевір `print(View.__mro__)`.

Де шукати, який метод перевизначати, — [ccbv.co.uk](https://ccbv.co.uk/)
(розділ 1.2e уроку 13).

У 1С `AuthorFormMixin` — це **загальний модуль** з процедурою
`ЗаполнитьАвтора(Объект)`, яку кличуть з `ПередЗаписью` кількох
документів. Відмінність: у 1С виклик пишеш руками в кожному документі, а
міксин підключається **одним словом у дужках класу** — і сам
вклинюється в потрібний метод.

### 5.6. Міксин логування дій користувача

**Задача:** у файл — хто, що, яким методом, куди, з яким результатом
і скільки тривало. Для **будь-якої** view, одним словом у дужках.

Обгортаємо **`dispatch()`** — через нього проходить кожен запит (GET,
POST, 302, 403, виняток), тож це єдине місце, де видно все.

`my_app/mixins.py`:

```python
import logging
import time

logger = logging.getLogger("my_app.actions")


class UserActionLogMixin:
    """Журнал дій."""

    action_name = ""

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        user = request.user.username if request.user.is_authenticated else "anonymous"
        action = self.action_name or self.__class__.__name__
        started = time.perf_counter()
        try:
            response = super().dispatch(request, *args, **kwargs)
        except Exception:
            logger.exception("%s | %s | %s %s | помилка", user, action, request.method, request.path)
            raise
        ms = (time.perf_counter() - started) * 1000
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        logger.log(
            level,
            "%s | %s | %s %s | %s | %.0f ms",
            user, action, request.method, request.path, response.status_code, ms,
        )
        return response
```

`settings.py` — куди писати (раніше `LOGGING` у проєкті не було):

```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'actions': {'format': '{asctime} {levelname} {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'actions'},
        'actions_file': {
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'user_actions.log',
            'encoding': 'utf-8',
            'formatter': 'actions',
        },
    },
    'loggers': {
        'my_app.actions': {
            'handlers': ['console', 'actions_file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
```

Підключення — **першим** у дужках:

```python
class ArticleCreateView(
    UserActionLogMixin, LoginRequiredMixin, AuthorFormMixin, PageTitleMixin, CreateView
):
    action_name = "створення статті"
    ...
```

**Реальний вміст `user_actions.log` після прогону:**

```text
INFO anonymous | перегляд своїх статей | GET /my-articles/ | 302 | 1 ms
INFO admin | перегляд своїх статей | GET /my-articles/ | 200 | 0 ms
INFO admin | створення статті | GET /articles/add/ | 200 | 0 ms
INFO admin | створення статті | POST /articles/add/ | 200 | 1 ms     ← невалідна форма
INFO admin | створення статті | POST /articles/add/ | 302 | 1 ms     ← збережено
ERROR admin | бум | GET /boom/ | помилка                           + повний Traceback
```

**Чому саме так.**

| Рішення | Навіщо |
|---|---|
| `dispatch()`, а не `get()`/`post()` | один метод на всі HTTP-методи й на відмови доступу |
| міксин **першим**, лівіше `LoginRequiredMixin` | інакше анонім відсіється раніше, ніж дійде до логування. Перевірено: `class WrongOrder(LoginRequiredMixin, UserActionLogMixin, View)` — у лозі про анонімний запит **нічого** |
| `try/except` + `raise` | виняток записуємо з трейсом (`logger.exception`), але **не ковтаємо** — далі Django віддасть 500 / `handler500` |
| `%s` у `logger.info("...%s", x)`, а не f-рядок | рядок збирається лише якщо рівень увімкнено; це стандарт модуля `logging` |
| `logging.getLogger("my_app.actions")` | своє ім'я логера → окремо налаштовується в `LOGGING` |
| `action_name` атрибутом | людська назва дії; порожня → ім'я класу |
| `'encoding': 'utf-8'` | інакше кирилиця у файлі на Windows ламається |
| `'propagate': False` | щоб рядок не продублювався через кореневий логер |
| `time.perf_counter()` | точний таймер для вимірювання тривалості |

**Пастки.**

1. `FileHandler` створює **файл**, але не **папку**: `'filename':
   BASE_DIR / 'logs' / 'x.log'` без папки `logs` — проєкт не стартує.
2. Невалідна форма — **200**, як і звичайний GET: зі статусу не видно,
   що користувач помилився. Хочеш бачити — перевизнач у міксині ще й
   `form_invalid()`.
3. `*.log` додано в `.gitignore` — журнал не для git.

У 1С: це **журнал реєстрації** (`ЗаписьЖурналаРегистрации(...)`) з
рівнями «Інформація/Попередження/Помилка». Відмінність: у 1С журнал
веде платформа сама для кожної дії, а в Django — лише ті view, куди
підмішав міксин; решта (адмінка, FBV) у журнал не потрапляє.

### 5.7. Що таке `*args, **kwargs` у `dispatch`

```python
def dispatch(self, request, *args, **kwargs):
    ...
    return super().dispatch(request, *args, **kwargs)
```

| Запис | Що збирає | Тип |
|---|---|---|
| `*args` | «зайві» **позиційні** аргументи | `tuple` |
| `**kwargs` | «зайві» **іменовані** аргументи | `dict` |

У view в `kwargs` приїжджають шматки URL з конвертерів:

| URL-шаблон | Запит | `kwargs` |
|---|---|---|
| `my-articles/` | `/my-articles/` | `{}` |
| `books/<int:pk>/` | `/books/5/` | `{"pk": 5}` |
| `courses/<int:pk>/edit/` | `/courses/3/edit/` | `{"pk": 3}` |

`args` у Django майже завжди порожній — він заповнюється лише з
безіменних груп у `re_path`.

**Навіщо в міксині.** Міксин не знає, до якої view його підмішають і
які параметри вона чекає. `*args, **kwargs` у сигнатурі — «прийми
будь-що», а `*args, **kwargs` у виклику `super()` — «передай далі
**без змін**». Зірочки тут різні за змістом:

- у `def` — **пакують** аргументи в кортеж/словник;
- у виклику — **розпаковують** назад в окремі аргументи.

Якщо забути передати далі — `super().dispatch(request)` — міксин
«з'їсть» `pk`, і `DetailView`/`UpdateView` під ним упаде з
`AttributeError: Generic detail view ... must be called with either an
object pk or a slug` (та сама помилка, що в уроці 13 з `book_id`).

`args` і `kwargs` — лише домовленість про імена, важать зірочки. Але
пишуть завжди саме так.

У 1С аналога немає: процедура приймає рівно оголошені параметри.
Найближче — передавати `Структуру` параметрів і пересилати її далі
цілком, не розбираючи.

### 5.8. За викладачем: `ActionLoggingMixin` і `ArticleListView`

У викладача свій `mixins.py` і в ньому `ActionLoggingMixin` — той самий
міксин логування, що в 5.6; у нас `UserActionLogMixin` перейменовано на
його ім'я.

```python
class ArticleListView(ActionLoggingMixin, ListView):
    model = Article
    template_name = "my_app/article_list.html"
```

Маршрути: `articles/` → `name='article_list'` (на нього веде
`success_url` у `ArticleCreateView`), «мої статті» `my-articles/` →
`user_article_list`. Без `LoginRequiredMixin` — список бачать усі.

Перевірено прогоном:

| Що | Результат |
|---|---|
| анонім `/articles/` | 200, усі статті; у лозі `anonymous \| ArticleListView \| GET /articles/ \| 200` |
| контекст без `context_object_name` | `object_list` і `article_list` (за угодою `<model>_list`) |
| після створення статті | 302 → `/articles/` |
| SQL на 4 статті від 4 авторів | **5** — `1 + 4`, **N+1**: шаблон на кожну статтю тягне `article.author` |

**N+1 лікується** `queryset = Article.objects.select_related("author")`
замість `model = Article` — буде 1 запит з JOIN.

**Пастка вимірювання часу.** У лозі `0 ms`, хоча запитів 5: generic
view повертає `TemplateResponse`, який **рендериться пізніше**, уже
після виходу з `dispatch()`. Тобто міксин міряє підготовку, а шаблон і
ліниві SQL з нього — поза заміром. Для повного часу треба або
`response.render()` у міксині, або вимірювати в middleware.

### 5.9. `ArticleDetailView` і 404 у лозі

За викладачем: `ArticleCreateView` переїхав на `/articles/create/`, у
`ArticleListView` додано `context_object_name = "articles"` і
`ordering = ['-created_at']`, новий

```python
class ArticleDetailView(ActionLoggingMixin, DetailView):
    model = Article
    template_name = "my_app/article_detail.html"
    context_object_name = "article"
```

маршрут `articles/<int:pk>/`, `name='article_detail'`. Шаблони
`error/404.html` і `error/500.html` у викладача ті самі, що в розділі 2.

| Перевірка | Результат |
|---|---|
| `/articles/<pk>/` | 200, заголовок і текст (`linebreaksbr`) |
| старий `/articles/add/` | 404 — адресу змінено |
| `/articles/999/`, `DEBUG=True` | 404, стандартна сторінка Django |
| `/articles/999/`, `DEBUG=False` | 404, **наша** `error/404.html` |

`ordering = ['-created_at']` дублює `Meta.ordering` моделі — не
помилка, атрибут view просто має пріоритет.

**Знайдено прогоном — вада нашого `ActionLoggingMixin`.** `DetailView`
на неіснуючий `pk` кидає `Http404` — **виняток**, тож він потрапляв у
`except Exception` і писався як `ERROR` з повним трейсом на 30 рядків.
Але 404 — штатна ситуація, а не аварія: лог засмічується, справжні
помилки в ньому губляться. Виправлено окремими гілками **вище**
загальної:

```python
try:
    response = super().dispatch(request, *args, **kwargs)
except Http404:
    logger.warning("%s | %s | %s %s | 404", user, action, request.method, request.path)
    raise
except PermissionDenied:
    logger.warning("%s | %s | %s %s | 403", user, action, request.method, request.path)
    raise
except Exception:
    logger.exception(...)
    raise
```

Тепер: `WARNING admin | ArticleDetailView | GET /articles/999/ | 404` —
один рядок; `1 / 0` — як і раніше `ERROR` з трейсом.

Порядок `except` важливий: Python перевіряє їх **зверху вниз**, і
`Http404` — теж `Exception`. Постав `except Exception` першим — до
`Http404` черга не дійде.

### 5.10. Завдання: міксин «робота в неробочий час»

**Умова:** свій міксин; у `dispatch` перевірити час — якщо користувач
заходить з 22:00 до 07:00, фіксуємо, яку сторінку дивляться вночі, і
виводимо попередження.

`my_app/mixins.py`:

```python
class NightWorkMixin:
    """Нічний вхід."""

    night_start = datetime.time(22, 0)
    night_end = datetime.time(7, 0)
    night_message = "Увага: ви працюєте в неробочий час (з 22:00 до 07:00)."

    def is_night(self) -> bool:
        now = timezone.localtime().time()
        return now >= self.night_start or now < self.night_end

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if self.is_night():
            user = request.user.username if request.user.is_authenticated else "anonymous"
            logger.warning(
                "%s | нічний перегляд | %s %s | %s",
                user, request.method, request.path, timezone.localtime().strftime("%H:%M"),
            )
            messages.warning(request, self.night_message)
        return super().dispatch(request, *args, **kwargs)
```

Підключено: `ArticleListView(ActionLoggingMixin, NightWorkMixin, ListView)`
і так само `ArticleDetailView`. У шаблонах — блок
`{% for message in messages %}`.

**Перевірено** (час підмінено через `unittest.mock.patch`):

| Час | Попередження |
|---|---|
| 21:59 | ні |
| **22:00** | так |
| 23:30, 00:00, 03:15 | так |
| **06:59** | так |
| **07:00** | ні |
| 12:00 | ні |
| анонім, 23:00, сторінка статті | так, у лозі `anonymous \| нічний перегляд \| GET /articles/2/ \| 23:00` |
| наступний запит удень | ні — повідомлення показалось один раз і зникло |

**Чому саме так.**

| Рішення | Навіщо |
|---|---|
| `or`, а не `and` | інтервал **перетинає північ**: 22:00–07:00 — це «після 22:00 **або** до 07:00». `and` не спрацює ніколи — такого часу, що водночас ≥ 22 і < 7, немає |
| `>= 22:00`, `< 07:00` | 22:00 рівно — уже ніч, 07:00 рівно — уже ранок |
| `timezone.localtime()`, а не `datetime.now()` | при `USE_TZ = True` Django живе в UTC; `localtime()` переводить у `TIME_ZONE = 'Europe/Kyiv'`. Сервер у іншому поясі — `datetime.now()` збреше |
| `datetime.time(22, 0)` атрибутом | інша зміна — нащадок міняє один рядок, метод не чіпає |
| `is_night()` окремим методом | легко перевизначити й підмінити в тесті |
| `messages.warning` + `logger.warning` | користувачу — попередження на сторінці, адміну — запис у журнал, яку сторінку дивились уночі |
| перевірка **не блокує** | тільки попереджає й пускає далі (`return super().dispatch(...)`); заборонити — `raise PermissionDenied` замість `messages` |

**Пастка.** `messages` показуються, тільки якщо шаблон їх виводить.
Без блоку `{% for message in messages %}` повідомлення «зависне» й
вискочить на першій сторінці, де такий блок є.

У 1С: це як перевірка в `ПриНачалеРаботыСистемы`: `Если
ТекущаяДата()` поза робочим часом — `Предупреждение(...)` і
`ЗаписьЖурналаРегистрации`. Відмінність: у 1С перевірка одна на вхід у
програму, а тут — на кожну сторінку, до якої підмішано міксин.

### 5.11. Рев'ю коду після завдання

`pycodestyle` (79 символів) знайшов 9 задовгих рядків у `mixins.py`.
Заодно прибрано два повтори:

- рядок «ім'я або `anonymous` + метод + шлях» був у двох міксинах →
  спільна функція `request_label(request)`;
- `NightWorkMixin` кликав `timezone.localtime()` **двічі** — для
  перевірки й для логу; рівно на межі 22:00 два виклики могли дати
  різний час. Тепер час береться один раз і передається в
  `is_night(now)`.

Після правок: `pycodestyle` і `pyflakes` — чисто, `manage.py check` —
0 проблем, усі прогони дали ту саму поведінку. Формат рядка логу тепер
`admin | GET /articles/999/ | ArticleDetailView | 404`.

---

## 6. Як змінити час, щоб перевірити нічний міксин

| Спосіб | Що зробити | Плюси й мінуси |
|---|---|---|
| **атрибут у view** | `night_start = datetime.time(21, 0)` у `ArticleListView` | змінюється лише одна сторінка, міксин не чіпаємо — показує, навіщо налаштування винесені в атрибути |
| **часовий пояс сайту** | `TIME_ZONE = 'Asia/Tokyo'` у `settings.py` | жодного рядка коду; о 21:19 за Києвом (18:19 UTC) у Токіо 03:19 — ніч. Але час в адмінці й датах статей теж стане токійським; повернути `'Europe/Kyiv'` |
| **годинник Windows** | не треба | Django при `USE_TZ = True` бере системний час в UTC — спрацює, але зіб'є час усьому серверу |
| **у тесті** | `mock.patch("my_app.mixins.timezone.localtime", return_value=...)` | так перевірено всі межі в 5.10, нічого не міняючи в проєкті |

Перевірено на сервері: `TIME_ZONE = Europe/Kyiv`, `timezone.now()` —
18:11 UTC, `timezone.localtime()` — 21:11 EEST. Перехід на зимовий час
(EET, UTC+2) `localtime()` враховує сам.

---

## 7. Підсумок уроку — що лежить у `DjangoProject2`

| Файл | Що |
|---|---|
| `my_app/mixins.py` | `request_label()`, `ActionLoggingMixin`, `NightWorkMixin`, `OwnerQuerysetMixin`, `AuthorFormMixin`, `PageTitleMixin` |
| `my_app/models.py` | `Article` (міграція `0009_article`) |
| `my_app/forms.py` | `ArticleForm` (`title`, `content`, `widgets`) |
| `my_app/views.py` | `UserArticleListView`, `ArticleCreateView`, `ArticleListView`, `ArticleDetailView`, `custom_page_not_found_view`, `custom_server_error_view` |
| `my_app/urls.py` | `articles/`, `articles/create/`, `articles/<int:pk>/`, `my-articles/` |
| `DjangoProject2/urls.py` | `handler404`, `handler500` |
| `DjangoProject2/settings.py` | `LOGGING` → консоль + `user_actions.log` |
| `templates/error/` | `404.html`, `500.html` |
| `templates/my_app/` | `article_list`, `article_detail`, `article_form`, `user_article_list` |

**Маршрути (поточний стан):**

| Адреса | View | Ім'я | Доступ |
|---|---|---|---|
| `/articles/` | `ArticleListView` | `article_list` | усі; вночі — попередження |
| `/articles/<pk>/` | `ArticleDetailView` | `article_detail` | усі; вночі — попередження |
| `/articles/create/` | `ArticleCreateView` | `article_create` | лише залогінені |
| `/my-articles/` | `UserArticleListView` | `user_article_list` | лише залогінені, свої статті |

Розділи 1–4 записані по ходу заняття, тому там трапляються старі
адреси (`/articles/add/`) та імена — актуальні в таблиці вище.

### Головне з уроку

1. Міксин — клас з однією здатністю; метод господаря + `super()`;
   **лівіше** основного класу; доступ і логування — першими.
2. `LoginRequiredMixin` — «хто ти?» (302 на логін), фільтр у
   `get_queryset()` — «що тобі можна бачити».
3. `form_valid()` + `form.instance.author = self.request.user` — автор
   не з форми, а з запиту.
4. `*args, **kwargs` у `dispatch` — прийняти все й передати далі.
5. Помилка в Django — виняток → HTTP-код. Свої сторінки —
   `handler404`/`handler500` у **проєктному** `urls.py`, працюють лише
   при `DEBUG=False` + `ALLOWED_HOSTS`.
6. `Http404` — не аварія: у лозі `WARNING`, а не `ERROR` з трейсом.
7. Час — `timezone.localtime()`, не `datetime.now()`; інтервал через
   північ — `or`.

