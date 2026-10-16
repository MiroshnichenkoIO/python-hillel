# Урок 15 — Темплейтінг та контекст у Django

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 14 — міксини

### 0.1. Що таке міксин — одним абзацом

**Міксин** — маленький клас з **однією** здатністю. Сам по собі не
живе (немає батька, немає `get()`/`render`), а **обгортає** метод
класу-господаря: своє «до» → `super().метод()` → своє «після» →
`return`. Підмішується **лівіше** основного класу.

```python
class PageTitleMixin:
    page_title = ""                                   # налаштування

    def get_context_data(self, **kwargs):             # той самий метод, що в господаря
        context = super().get_context_data(**kwargs)  # спочатку — як завжди
        context["page_title"] = self.page_title       # потім — наша добавка
        return context                                # не забути повернути
```

У 1С найближче — **розширення** з `&Перед` / `&После` / `&Вместо`:
`super()` ≈ `ПродолжитьВызов()`. Відмінність: розширення в 1С одне на
модуль, а міксинів на клас можна навішати скільки завгодно, і порядок
задає список у дужках.

### 0.2. Рецепт свого міксина — 5 пунктів

| # | Правило | Що буде, якщо порушити |
|---|---|---|
| 1 | клас **без батька**, ім'я на `Mixin` | не знає, до кого підмішають — і не повинен |
| 2 | метод з **тим самим ім'ям**, що в господаря | інше ім'я — ніхто його не викличе |
| 3 | усередині **`super()`** | міксин **замінить** метод, а не обгорне: форма не збудується, `dispatch` не дійде до `get()` |
| 4 | **`return`** результат `super()` | view поверне `None` → `ValueError: didn't return an HttpResponse` |
| 5 | **лівіше** основного класу | `ListView` спрацює першим, до міксина черга не дійде — **мовчки** |

Налаштування — **атрибутами класу** (`night_start`, `owner_field`,
`page_title`), щоб нащадок міняв один рядок, а не переписував метод.

### 0.3. Які методи обгортали — три «двері»

| Метод | Коли викликається | Наші міксини | Готові Django |
|---|---|---|---|
| `dispatch()` | **першим** на кожен запит, до `get()`/`post()` | `ActionLoggingMixin`, `NightWorkMixin` | `LoginRequiredMixin`, `PermissionRequiredMixin`, `UserPassesTestMixin` |
| `get_queryset()` | коли view дістає записи | `OwnerQuerysetMixin` | — |
| `get_context_data()` | перед рендером шаблону | `PageTitleMixin` | `MultipleObjectMixin` (кладе `page_obj`) |
| `form_valid()` | форма пройшла перевірку | `AuthorFormMixin` | `SuccessMessageMixin` |

### 0.4. MRO — перевірено на нашому `DjangoProject2`

`ArticleListView(ActionLoggingMixin, NightWorkMixin, ListView)` —
**11** класів:

```text
ArticleListView → ActionLoggingMixin → NightWorkMixin → ListView
  → MultipleObjectTemplateResponseMixin → TemplateResponseMixin
  → BaseListView → MultipleObjectMixin → ContextMixin → View → object
```

Хто має власний `dispatch`: `ActionLoggingMixin` → `NightWorkMixin` →
`View`. Тобто запит іде:

```text
ActionLoggingMixin.dispatch   засік час
  └─ super() → NightWorkMixin.dispatch   ніч? → messages.warning
       └─ super() → View.dispatch   GET → get() → render
       ←
  ← записав у лог: статус і мілісекунди
```

`UserArticleListView(ActionLoggingMixin, LoginRequiredMixin,
OwnerQuerysetMixin, PageTitleMixin, ListView)` — **14** класів. Кожен
метод має свій ланцюжок:

| Метод | Ланцюжок по MRO |
|---|---|
| `dispatch` | `ActionLoggingMixin` → `LoginRequiredMixin` → `View` |
| `get_queryset` | `OwnerQuerysetMixin` → `MultipleObjectMixin` |
| `get_context_data` | `PageTitleMixin` → `MultipleObjectMixin` → `ContextMixin` |

**Важно.** `ActionLoggingMixin` стоїть **перед** `LoginRequiredMixin`
навмисно: анонім, якого відправили на логін (302), теж потрапить у
журнал. Поміняти місцями — редирект станеться раніше, ніж лог почне
рахувати.

### 0.5. Сам `ListView` — теж набір міксинів

Подивіться на MRO ще раз: `ListView` сам по собі майже порожній, він
**зібраний з міксинів** Django:

| Міксин Django | Здатність |
|---|---|
| `MultipleObjectMixin` | `get_queryset()`, пагінація, кладе `object_list` / `page_obj` у контекст |
| `ContextMixin` | `get_context_data()` + `extra_context` |
| `TemplateResponseMixin` | `template_name`, `render_to_response()` |
| `MultipleObjectTemplateResponseMixin` | вгадує ім'я шаблону `my_app/article_list.html` |
| `View` | `as_view()`, `setup()`, `dispatch()` |

Тобто ми пишемо міксини **за тим самим рецептом**, за яким Django
написав власні view. Останні два рядки таблиці — **контекст** і
**шаблон** — і є темою сьогоднішнього уроку.

### 0.6. Множинне успадкування — на чому тримаються міксини

Міксин працює лише тому, що в Python клас може мати **кілька батьків**:
`class ArticleListView(ActionLoggingMixin, NightWorkMixin, ListView)`.
У 1С успадкування немає взагалі (є лише розширення та загальні модулі),
тому тут усе нове. Усі приклади нижче прогнано, вивід справжній.

#### 0.6.1. Два батьки з однаковим методом — перемагає лівий

```python
class Printer:
    def work(self):
        return "друкую"


class Scanner:
    def work(self):
        return "сканую"

    def scan(self):
        return "скан"


class Mfu(Printer, Scanner):
    pass
```

```text
Mfu -> Printer -> Scanner -> object
m.work() → друкую        # знайшов у Printer, далі не шукав
m.scan() → скан          # у Printer немає — пішов до Scanner
isinstance(m, Printer), isinstance(m, Scanner) → True True
```

Python шукає метод **по MRO зліва направо** й бере **перший**
знайдений. Звідси правило «міксин — лівіше»: хто лівіше, той перший.

#### 0.6.2. Ромб і `super()` — головне, що треба зрозуміти

```python
class Base:
    def hello(self):
        print("Base")


class Left(Base):
    def hello(self):
        print("Left -> super()")
        super().hello()


class Right(Base):
    def hello(self):
        print("Right -> super()")
        super().hello()


class Child(Left, Right):
    def hello(self):
        print("Child -> super()")
        super().hello()
```

```text
MRO: Child -> Left -> Right -> Base -> object

Child().hello():          Left().hello():
  Child -> super()          Left -> super()
  Left -> super()           Base
  Right -> super()
  Base
```

**Важно.** Один і той самий рядок `super().hello()` у класі `Left`
веде **в різні місця**:

- в об'єкті `Left` — до `Base` (батька);
- в об'єкті `Child` — до `Right`, **сусіда**, про якого `Left` нічого
  не знає.

`super()` — це не «мій батько», а «**наступний клас у MRO того
об'єкта, який зараз працює**». Саме тому `NightWorkMixin` без батька
може кликати `super().dispatch()`: в `ArticleListView` після нього
стоїть `ListView`, і виклик дійде до `View.dispatch`. `Base` при цьому
викликався **рівно один раз**.

#### 0.6.3. Чому не `Батько.метод(self)`

Те саме, але кожен клас кличе батька напряму:

```python
class L2(B2):
    def __init__(self):
        B2.__init__(self)
        ...


class C2(L2, R2):
    def __init__(self):
        L2.__init__(self)
        R2.__init__(self)
```

```text
B2.__init__
L2.__init__
B2.__init__      ← спільний предок ініціалізовано ДВІЧІ
R2.__init__
```

Для `__init__` це перезапис полів, для `save()` — **два записи в
базу**, для `dispatch()` — два виклики view. `super()` проходить
ромб так, що кожен клас трапляється один раз.

#### 0.6.4. Кооперативний `super()` з `**kwargs`

Кожен клас бере **свої** аргументи, а решту передає далі:

```python
class Named(B3):
    def __init__(self, name="", **kwargs):
        self.name = name
        super().__init__(**kwargs)


class Priced(B3):
    def __init__(self, price=0, **kwargs):
        self.price = price
        super().__init__(**kwargs)


class Item(Named, Priced):
    pass
```

```text
Item(name="Кобзар", price=250):
  Named взяв name = Кобзар
  Priced взяв price = 250
  B3, залишилось: {}
  → Кобзар 250

Item(name="x", color="red"):
  B3, залишилось: {'color': 'red'}
  TypeError: object.__init__() takes exactly one argument
```

Зайвий аргумент ніхто не забрав, він дійшов до `object` — і той
відмовився. Саме тому в міксинах пишемо `dispatch(self, request,
*args, **kwargs)` і передаємо `*args, **kwargs` далі **незмінними**:
ми не знаємо, хто стоїть після нас у MRO і що йому потрібно.

#### 0.6.5. Коли Python відмовляється будувати клас

```text
class Bad(Base, Left)  → TypeError: Cannot create a consistent method
                         resolution order (MRO) for bases Base, Left

class X(Printer, Scanner) ; class Y(Scanner, Printer)
class Z(X, Y)          → TypeError: Cannot create a consistent method
                         resolution order (MRO) for bases Printer, Scanner
```

MRO будується алгоритмом **C3** за двома правилами:

1. **Нащадок раніше за батька.** `Bad(Base, Left)` вимагає `Base`
   раніше `Left`, але `Left` — нащадок `Base`. Суперечність.
2. **Порядок у дужках зберігається.** `X` каже «`Printer` раніше
   `Scanner`», `Y` — навпаки. Обидва бажання виконати неможливо.

Помилка виникає **при оголошенні класу**, а не при виклику — тобто
одразу при імпорті модуля, і `runserver` не стартує.

У Django це трапляється, якщо написати `class V(ListView,
LoginRequiredMixin)`? **Ні**: обидва класи не пов'язані між собою, MRO
збудується, просто міксин стане **правіше** й мовчки не спрацює. Тут
Python не захистить — перевіряйте `__mro__`.

#### 0.6.6. Підсумок

| Правило | Звідки видно |
|---|---|
| метод шукається зліва направо, береться перший | 0.6.1 |
| `super()` — наступний у MRO **об'єкта**, не батько класу | 0.6.2 |
| спільний предок через `super()` — один раз | 0.6.2 / 0.6.3 |
| `Батько.метод(self)` у ромбі — двічі | 0.6.3 |
| свої аргументи забрав — решту `**kwargs` далі | 0.6.4 |
| нащадок перед батьком, порядок у дужках не суперечливий | 0.6.5 |
| подивитися порядок | `Клас.__mro__` або `Клас.mro()` |

#### 0.6.7. Як перевірити MRO

```python
# python manage.py shell
>>> from my_app.views import ArticleListView
>>> for k in ArticleListView.__mro__:
...     print(k.__name__)

>>> [k.__name__ for k in ArticleListView.__mro__ if "dispatch" in vars(k)]
['ActionLoggingMixin', 'NightWorkMixin', 'View']
```

- `vars(k)` — тільки те, що оголошено **в самому класі**; фільтр
  показує ланцюжок `super()` для одного методу.
- `__mro__` є лише в **класу**: `ArticleListView().__mro__` →
  `AttributeError` (перевірено). Від об'єкта — `type(self).__mro__`.
- В одному рядку з PowerShell код брати в **одинарні** лапки:
  `python manage.py shell -c 'from ... import V; [print(k.__name__) for k in V.__mro__]'`.
- `Ctrl+H` у PyCharm показує **дерево** батьків, а не порядок MRO.

### 0.7. Контролери на базі міксинів

Досі ми **додавали** міксини до готового `ListView`. Тепер навпаки:
подивимося, що `ListView` сам — це просто зібрані міксини, і
зберемо контролер з деталей самі. Усе прогнано на `DjangoProject2`,
Django 6.1.1, модель `Article` (у базі 1 стаття, «ggg»).

#### 0.7.1. Із чого зібрані generic views (`__bases__`, перевірено)

| View | = батьки | MRO |
|---|---|---|
| `RedirectView` | `View` | 3 |
| `TemplateView` | `TemplateResponseMixin` + `ContextMixin` + `View` | 5 |
| `BaseListView` | `MultipleObjectMixin` + `View` | 5 |
| `ListView` | `MultipleObjectTemplateResponseMixin` + `BaseListView` | 8 |
| `BaseDetailView` | `SingleObjectMixin` + `View` | 5 |
| `DetailView` | `SingleObjectTemplateResponseMixin` + `BaseDetailView` | 8 |
| `FormView` | `TemplateResponseMixin` + `BaseFormView` | 8 |
| `BaseCreateView` | `ModelFormMixin` + `ProcessFormView` | 8 |
| `CreateView` / `UpdateView` / `DeleteView` | `SingleObjectTemplateResponseMixin` + `Base…View` | 11 |

Закономірність: кожен generic view = **«що робимо з даними»** +
**«як віддаємо відповідь»** + `View`.

| Роль | Міксини | Що вміє |
|---|---|---|
| **скелет** | `View` | `as_view()`, `setup()`, `dispatch()`, 405 |
| **дані** | `MultipleObjectMixin` / `SingleObjectMixin` | `get_queryset()`, пагінація / `get_object()` + 404 |
| **форма** | `FormMixin` / `ModelFormMixin` | `get_form()`, `form_valid()`, `success_url` |
| **контекст** | `ContextMixin` | `get_context_data()`, `extra_context` |
| **відповідь** | `TemplateResponseMixin` | `template_name`, `render_to_response()` |
| **`Base…View`** | дані + `View`, **без шаблону** | усе, крім рендеру |

`Base…View` — це контролер **без способу відповісти**: дані дістав,
а що з ними робити — вирішує той, хто підмішає «відповідь».

#### 0.7.2. Сходинка 1 — контролер з трьох деталей вручну

```python
from django.views.generic.base import (
    ContextMixin,
    TemplateResponseMixin,
    View,
)


class HandListView(TemplateResponseMixin, ContextMixin, View):
    template_name = "my_app/article_list.html"

    def get(self, request, *args, **kwargs):
        articles = Article.objects.order_by("-created_at")
        context = self.get_context_data(articles=articles)
        return self.render_to_response(context)
```

Це по суті `TemplateView` + свій `get()`. Пагінації, `model`,
`ordering` немає — дані дістаємо руками. MRO — 5 класів.

#### 0.7.3. Сходинка 2 — додали міксин «даних»

```python
from django.views.generic.list import MultipleObjectMixin


class PartsListView(MultipleObjectMixin, TemplateResponseMixin, View):
    model = Article
    ordering = "-created_at"
    template_name = "my_app/article_list.html"
    context_object_name = "articles"

    def get(self, request, *args, **kwargs):
        self.object_list = self.get_queryset()
        return self.render_to_response(self.get_context_data())
```

Тепер працюють `model`, `ordering`, `paginate_by`,
`context_object_name` — їх дав `MultipleObjectMixin`. А `get()` —
майже рядок у рядок той, що лежить у `BaseListView.get()`.

**Перевірено:** `HandListView`, `PartsListView` і звичайний `ListView`
з тими самими налаштуваннями — усі три `200`, той самий шаблон, стаття
«ggg» на сторінці. Тобто `ListView` = сходинка 2, тільки `get()` уже
написаний, а шаблон вгадується за іменем моделі.

#### 0.7.4. Сходинка 3 — замінили «відповідь»: JSON замість HTML

Беремо `BaseListView` (дані без шаблону) і підмішуємо **свою**
відповідь:

```python
from django.http import JsonResponse
from django.views.generic.list import BaseListView


class JsonResponseMixin:
    def render_to_response(self, context, **kwargs):
        return JsonResponse(self.get_data(context), **kwargs)

    def get_data(self, context):
        return {
            "count": len(context["object_list"]),
            "titles": [a.title for a in context["object_list"]],
        }


class ArticleJsonView(JsonResponseMixin, BaseListView):
    model = Article
    ordering = "-created_at"
```

```text
200 application/json {"count": 1, "titles": ["ggg"]}
MRO: ArticleJsonView -> JsonResponseMixin -> BaseListView
     -> MultipleObjectMixin -> ContextMixin -> View -> object
```

`get_queryset`, `ordering`, контекст — від Django; змінили **лише
один метод** `render_to_response`. Шаблону немає взагалі. Те саме з
однією статтею — `JsonResponseMixin` + `SingleObjectMixin` + `View`:
`{"title": "ggg"}`, неіснуючий `pk` → `Http404` дав
`SingleObjectMixin.get_object()`, ми 404 не писали.

#### 0.7.5. Сходинка 4 — «JSON на вимогу», кооперативно через `super()`

```python
class JsonOnDemandMixin:
    def render_to_response(self, context, **kwargs):
        if self.request.GET.get("format") == "json":
            titles = [a.title for a in context["object_list"]]
            return JsonResponse({"titles": titles})
        return super().render_to_response(context, **kwargs)


class ArticleApiListView(
    ActionLoggingMixin, NightWorkMixin, JsonOnDemandMixin, ListView
):
    model = Article
    ordering = "-created_at"
    template_name = "my_app/article_list.html"
    context_object_name = "articles"
```

```text
/               → 200 text/html          (super() → TemplateResponseMixin)
/?format=json   → 200 application/json   {"titles": ["ggg"]}
render_to_response: ['JsonOnDemandMixin', 'TemplateResponseMixin']
```

Один контролер: журнал, нічне попередження, HTML **або** JSON — і
**жодного рядка** логіки у самому view, лише налаштування.

**Важно.** Цей міксин кличе `super()`, тож йому **потрібен** хтось
далі з `render_to_response`. Підмішати його до `BaseListView` (там
шаблону немає) — `/?format=json` працює, а `/` →
`AttributeError: 'super' object has no attribute
'render_to_response'` (перевірено).

#### 0.7.6. Коли порядок важливий, а коли ні — перевірено

| Клас | Результат | Чому |
|---|---|---|
| `WrongJsonView(BaseListView, JsonResponseMixin)` | **працює**, JSON | `render_to_response` є **лише** в міксині — конкурента немає, MRO його знаходить |
| `LateLogin(BaseListView, LoginRequiredMixin)` | **анонім отримав 200** | `dispatch` є і у `View`, і в міксині; `View` стоїть раніше й **не кличе `super()`** — до охоронця черга не доходить |

Правило: порядок вирішує, **коли два класи мають один метод**. Міксин
правіше — мовчки програє тому, хто лівіше. Найнебезпечніше це для
міксинів доступу: помилки немає, сторінка відкривається — просто
без захисту.

#### 0.7.7. Наш власний контролер з уроку 14 — під тим самим кутом

```python
class UserArticleListView(
    ActionLoggingMixin,    # dispatch      — журнал
    LoginRequiredMixin,    # dispatch      — охоронець
    OwnerQuerysetMixin,    # get_queryset  — лише свої
    PageTitleMixin,        # get_context_data — заголовок
    ListView,              # дані + шаблон + View
):
    model = Article
    template_name = "my_app/user_article_list.html"
    context_object_name = "articles"
    page_title = "Мої статті"
```

Методів у класі **немає** — лише налаштування. Кожна здатність — окремий
міксин, кожен обгортає **свої** двері. Це і є «контролер на базі
міксинів»: view як **конструктор**, а не як код.

#### 0.7.8. Підсумок

| Хочу | Беру |
|---|---|
| стандартна сторінка | готовий `ListView` / `DetailView` / `CreateView` |
| + перевірка / лог / фільтр / змінна | готовий view + свій міксин **лівіше** |
| інший формат відповіді (JSON, CSV) | `Base…View` + свій міксин з `render_to_response` |
| зовсім своя логіка | `TemplateResponseMixin` + `ContextMixin` + `View` + свій `get()` |

У 1С аналогія — **макет + обробник**: `MultipleObjectMixin` —
«запит до регістру», `TemplateResponseMixin` — «вивести в табличний
документ за макетом», `JsonResponseMixin` — «вивантажити в JSON замість
макета». Дані ті самі, змінили лише вивід. Різниця в тому, що в 1С це
різні процедури в одному модулі, а тут — різні класи, які складаються
в один.

**Місток до теми уроку:** з трьох ролей (дані, контекст, відповідь)
сьогодні беремо дві останні — **контекст** (`ContextMixin`, context
processors) і **відповідь через шаблон** (`TemplateResponseMixin`,
`extends`, `include`, фільтри).

### 0.8. Питання для самоперевірки

1. Чому в міксина немає батька, а `super()` у ньому все одно працює?
   Куди він веде в `ArticleListView`, а куди — в `ArticleDetailView`?
2. Що станеться, якщо в `PageTitleMixin.get_context_data` забути
   `return context`? А якщо забути `super()`?
3. `class ArticleListView(ListView, NightWorkMixin)` — помилка буде?
   Що покаже `__mro__` і чи з'явиться попередження вночі?
4. Чому `ActionLoggingMixin` пишемо першим, перед `LoginRequiredMixin`?
5. Чому інтервал 22:00–07:00 перевіряється через `or`, а не `and`?
6. Навіщо `night_start` винесено в атрибут, а не записано числом
   усередині `dispatch`?
7. Чим відрізняється «не пустити» (`LoginRequiredMixin`) від «показати
   лише своє» (`OwnerQuerysetMixin`)? У якому методі живе кожен?
8. У ромбі `Child(Left, Right)` куди веде `super()` з `Left`? А якщо
   створити просто `Left()`?
9. Чому `class Bad(Base, Left)` не створюється, а `class V(ListView,
   LoginRequiredMixin)` створюється, хоча теж неправильний?
10. Навіщо міксину приймати й передавати далі `**kwargs`, якщо сам він
    їх не використовує?
11. Із яких трьох частин зібраний будь-який generic view? Що таке
    `BaseListView` і чим він відрізняється від `ListView`?
12. Як зробити, щоб той самий список статей віддавався як JSON, не
    переписуючи `get_queryset`?
13. Чому `WrongJsonView(BaseListView, JsonResponseMixin)` працює, а
    `LateLogin(BaseListView, LoginRequiredMixin)` пускає аноніма?

### 0.9. Місток до уроку 15

Подивіться, що зараз лежить у `DjangoProject2/templates/my_app/`:

- **14 шаблонів, і жоден не використовує `{% extends %}`**: у кожному
  свій `<html>`, `<head>`, підключення Bootstrap;
- блок `{% for message in messages %}` **скопійовано в 4 шаблони**
  (`article_list`, `article_detail`, `course_list`, `product_list`). Саме
  тому на уроці 14 попередження `NightWorkMixin` «зависало», якщо
  сторінка такого блоку не мала;
- `page_title` кладе в контекст міксин, але лише тим view, куди його
  підмішали.

Сьогодні це виправляємо — та сама ідея «не повторюватись», що й у
міксинах, тільки на боці шаблонів:

| Проблема | Інструмент уроку 15 | Аналог з уроку 14 |
|---|---|---|
| однаковий каркас у кожному файлі | `{% extends "base.html" %}` + `{% block %}` | спадкування view від `ListView` |
| однаковий шматок (повідомлення, меню) | `{% include "partials/messages.html" %}` | міксин — шматок, який вставляють |
| змінна потрібна **всім** сторінкам | **context processor** у `settings.py` | міксин `get_context_data`, але без підмішування в кожну view |
| своя обробка значення в шаблоні | фільтри й теги (`{{ x\|date }}`, `{% load %}`, свої `templatetags`) | — |

Context processors у нас уже є, просто ми їх не помічали:
`request`, `auth` (дає `user`), `messages` (дає `messages`) — саме
тому `{{ user }}` і `messages` доступні в шаблоні без жодного рядка у
view.

---

## 1. Що таке шаблон

### 1.1. Визначення

**Шаблон** — це текстовий файл (зазвичай HTML) з **дірками**, які
заповнюються даними під час запиту. Сам шаблон нічого не рахує й у базу
не ходить: він лише показує те, що йому **принесли**.

```text
шаблон (HTML з дірками) + контекст (словник з даними) = готова сторінка
         Template                    Context                 render()
```

Це **T** у MTV: Model — дані, View — контролер, Template — подання.

У 1С це **макет табличного документа** з параметрами `[Ім'я]`:

| 1С | Django |
|---|---|
| макет у конфігурації | файл `templates/my_app/article_list.html` |
| параметр області `[Наименование]` | `{{ article.title }}` |
| `Область.Параметры.Заполнить(Данные)` | контекст `{"article": ...}` |
| `ТабДок.Вывести(Область)` в циклі | `{% for %}` усередині шаблону |
| `ПолучитьМакет("Список")` | `get_template("my_app/article_list.html")` |

Відмінність: у 1С цикл і умови пишуться в **модулі** (`Для Каждого`,
`Если`), а макет — лише області. У Django цикл і умови живуть **у
самому шаблоні**, а view тільки готує дані.

### 1.2. Чотири види синтаксису DTL

| Синтаксис | Що це | Приклад |
|---|---|---|
| `{{ змінна }}` | вивести значення | `{{ article.title }}` |
| `{{ змінна\|фільтр }}` | вивести, обробивши | `{{ books\|length }}`, `{{ title\|upper }}` |
| `{% тег %}` | логіка: цикл, умова, спадкування | `{% for %}`, `{% if %}`, `{% url %}`, `{% extends %}` |
| `{# коментар #}` | не потрапляє у відповідь | `{# TODO #}` |

### 1.3. Перевірено прогоном (`DjangoProject2`, Django 6.1.1)

```python
from django.template import Context, Template

t = Template("Привіт, {{ name }}! Книг: {{ books|length }}.")
t.render(Context({"name": "Ігор", "books": ["a", "b", "c"]}))
```

| # | Шаблон / контекст | Результат |
|---|---|---|
| 1 | `name="Ігор"`, 3 книги | `Привіт, Ігор! Книг: 3.` |
| 2 | **той самий шаблон**, `name="Оля"`, `[]` | `Привіт, Оля! Книг: 0.` |
| 3 | порожній контекст `{}` | `Привіт, ! Книг: 0.` — **без помилки** |
| 4 | `{% for %}…{{ forloop.counter }}. {{ b\|upper }}…{% empty %}` | `1. КОБЗАР; 2. ЕНЕЇДА;` |
| 5 | `text = "<b>жирний</b>"` | `&lt;b&gt;жирний&lt;/b&gt;`; з `\|safe` — `<b>жирний</b>` |
| 6 | `{{ user.name }} {{ user.missing }} {{ items.0 }} {{ d.key }}` | `admin  10 v` |
| 7 | `get_template("my_app/article_list.html")` | знайдено в `DjangoProject2\templates\my_app\` |
| 8 | `get_template("my_app/nope.html")` | `TemplateDoesNotExist` |

**Що з цього випливає.**

- **(1–2)** Шаблон один — сторінок скільки завгодно: міняється лише
  контекст. Це і є сенс шаблонів.
- **(3)** **Важно.** Змінної немає в контексті — шаблон **мовчки**
  підставляє порожній рядок, а `length` від нічого — 0. Помилки не
  буде. Опечатка `{{ artcle.title }}` дає порожнє місце на сторінці, а
  не трейс. Тому, якщо «нічого не виводиться», першим ділом перевіряйте
  ім'я змінної й `context_object_name`.
- **(5)** **Автоекранування.** `<`, `>` і `&` замінюються на безпечні
  коди, тож HTML/JS, введений користувачем, показується текстом, а не
  виконується (захист від XSS). `|safe` вимикає захист — лише для
  тексту, якому ви довіряєте.
- **(6)** Крапка — універсальний доступ: атрибут (`user.name`), індекс
  списку (`items.0`, не `items[0]`!), ключ словника (`d.key`). Дужок для
  виклику методів немає: `{{ qs.count }}` — Django сам викличе метод
  без аргументів.
- **(7–8)** Шаблон шукається за **відносним шляхом** у папках з
  `TEMPLATES`: спочатку `DIRS` (`BASE_DIR / 'templates'`), потім
  `templates/` кожного застосунку (`APP_DIRS: True`). Не знайшов ніде —
  `TemplateDoesNotExist`, а на сторінці помилки Django перелічує всі
  місця, де шукав.

### 1.4. Хто викликає шаблон

Усі способи зводяться до одного: **знайти шаблон → передати контекст
→ отримати рядок HTML**.

```python
# 1. Руками — так усередині влаштовано все інше
tpl = get_template("my_app/article_list.html")
html = tpl.render({"articles": qs}, request)

# 2. FBV — скорочення: знайти + відрендерити + загорнути в HttpResponse
return render(request, "my_app/article_list.html", {"articles": qs})

# 3. CBV — TemplateResponseMixin.render_to_response() (див. 0.7)
class ArticleListView(ListView):
    template_name = "my_app/article_list.html"
    context_object_name = "articles"
```

`request` передаємо, щоб спрацювали **context processors** — саме вони
додають `user`, `messages`, `request` у кожен шаблон (тема розділів
далі).

### 1.5. Чого в шаблоні бути не повинно

DTL **навмисно** обмежений: немає `=`, немає виклику функцій з
аргументами, немає імпортів, немає запитів у базу «напряму». Логіка —
у view, у шаблоні — лише показ. Щось складне потрібно — пишеться
**фільтр** або **тег** (`templatetags`) і викликається з шаблону. Jinja2
(урок 10, `jinja_site`) дозволяє більше — `{{ f(x) }}`, `items[0]` — але
й легше там натворити.

---

## 2. Із чого складається застосунок Django

### 2.1. Проєкт і застосунок — не одне й те саме

| | **Проєкт** (`DjangoProject2/`) | **Застосунок** (`my_app/`) |
|---|---|---|
| Що це | увесь сайт: налаштування + список застосунків | одна частина сайту з однією темою (магазин, блог, статті) |
| Створюється | `django-admin startproject` | `python manage.py startapp` |
| Скільки | один | скільки завгодно |
| Підключається | — | рядком у `INSTALLED_APPS` + `include()` в `urls.py` проєкту |

У 1С: проєкт — це **конфігурація** (загальні налаштування, ролі,
параметри сеансу), а застосунок — **підсистема** зі своїми
довідниками, документами, формами й звітами. Відмінність: підсистему
Django можна скопіювати в інший проєкт і підключити одним рядком.

```text
DjangoProject2/              ← корінь
├── manage.py                ← пульт керування: runserver, migrate, shell
├── db.sqlite3               ← база
├── DjangoProject2/          ← пакет НАЛАШТУВАНЬ проєкту
│   ├── settings.py          ← INSTALLED_APPS, DATABASES, TEMPLATES, LOGGING
│   ├── urls.py              ← головні маршрути, include(), handler404/500
│   ├── wsgi.py / asgi.py    ← точка входу для бойового сервера
│   └── __init__.py
├── templates/               ← спільні шаблони (TEMPLATES → DIRS)
└── my_app/                  ← ЗАСТОСУНОК
```

### 2.2. Що дає `startapp` — перевірено (Django 6.1.1)

`django-admin startapp shop` створив рівно це:

```text
shop/
├── __init__.py          ← робить папку Python-пакетом
├── admin.py             ← реєстрація моделей в адмінці
├── apps.py              ← паспорт застосунку (AppConfig)
├── models.py            ← моделі = таблиці
├── tests.py             ← тести
├── views.py             ← контролери
└── migrations/
    └── __init__.py      ← сюди makemigrations кладе 0001_…, 0002_…
```

| Файл | За що відповідає | Аналог у 1С |
|---|---|---|
| `models.py` | класи моделей → таблиці в базі | довідники, документи, регістри |
| `migrations/` | історія змін структури бази | оновлення конфігурації БД (реструктуризація) |
| `views.py` | приймає запит → віддає відповідь | модуль форми / HTTP-сервіс |
| `admin.py` | що й як показати в `/admin/` | автоматичні форми списку й елемента |
| `apps.py` | ім'я застосунку, `verbose_name`, `ready()` | властивості підсистеми |
| `tests.py` | автотести (`manage.py test`) | Vanessa / СППР-тести |
| `__init__.py` | «це пакет, з нього можна імпортувати» | — |

**Перевірено:** `apps.py` у Django 6.1 — лише `name = 'shop'`, рядка
`default_auto_field` у шаблоні застосунку вже **немає** (у старих
підручниках він є — там і тип первинного ключа задавався).

### 2.3. Чого `startapp` **не** створює — додаємо самі

Порівняння зі «зрілим» `my_app` у `DjangoProject2`:

| Файл / папка | Навіщо | У нас з уроку |
|---|---|---|
| `urls.py` | маршрути застосунку, `app_name` | 10 |
| `forms.py` | `Form` / `ModelForm`, валідація | 12 |
| `managers.py` | свої менеджери й `QuerySet` | 11 |
| `widgets.py` | свої віджети форм | 12 |
| `mixins.py` | свої міксини для view | 14 |
| `management/commands/seed_data.py` | своя команда `manage.py seed_data` | 12 |
| `templates/my_app/` | шаблони застосунку (`APP_DIRS: True`) | у нас — на рівні проєкту |
| `static/my_app/` | CSS, JS, картинки застосунку | ДЗ 14 (`static/css`) |
| `templatetags/` | свої фільтри й теги | **сьогодні** |
| `views_cbv.py`, `urls_cbv.py`, `queries.py` | наші навчальні файли | 11, 13 |

**Важно.**

- `urls.py` **не створюється** — його завжди дописуємо руками й
  підключаємо в проєктному `urls.py` через `include()`.
- Імена `models.py`, `admin.py`, `apps.py`, `migrations/`,
  `templatetags/`, `management/commands/` — **обов'язкові**: Django шукає
  їх сам. Перейменуєте — він їх не знайде.
- Імена `forms.py`, `mixins.py`, `managers.py`, `widgets.py` —
  **домовленість**: Django про них не знає, ми імпортуємо їх самі.
  Можна назвати інакше, але так їх шукатиме кожен, хто відкриє проєкт.
- Шаблони кладуть у `templates/<ім'я_застосунку>/` — **з повтором
  імені**. Без нього `book_list.html` двох застосунків перетнуться:
  Django візьме перший знайдений.
- Застосунок без рядка в `INSTALLED_APPS` для Django **не існує**:
  моделі не мігрують, шаблони з `APP_DIRS` не шукаються, адмінка не
  бачить моделей.

### 2.4. Як файли працюють разом на одному запиті

```text
GET /articles/
  → DjangoProject2/urls.py      include("my_app.urls")
  → my_app/urls.py              path("articles/", ArticleListView.as_view())
  → my_app/views.py             ArticleListView (+ mixins.py)
      → my_app/models.py        Article.objects… (+ managers.py)
      → templates/my_app/article_list.html   ← тема уроку
  ← HTML
```

---

## 3. Схема запиту — доповнена схема викладача

### 3.1. Що намалював викладач

```text
urls.py ──► views.py ◄──► БД
               │
               ▼
           Templates
```

Схема правильна, але показує лише **середину**. Немає, звідки запит
прийшов і куди пішла відповідь; не видно, **що** саме передається по
стрілках.

### 3.2. Доповнена схема

```text
 ┌──────────┐ 1. GET /articles/
 │ Браузер  │─────────────────────────────┐
 └──────────┘                             ▼
      ▲                     ┌──────────────────────────┐
      │                     │ 2. Middleware            │ сесія, user, CSRF,
      │                     │    (settings.MIDDLEWARE) │ messages
      │                     └────────────┬─────────────┘
      │                                  ▼
      │                     ┌──────────────────────────┐
      │                     │ 3. urls.py проєкту       │ include("my_app.urls")
      │                     │    → urls.py застосунку  │ path(...) → яка view
      │                     └────────────┬─────────────┘
      │                                  ▼ request + kwargs (pk)
      │                     ┌──────────────────────────┐   4. ORM    ┌──────────┐
      │                     │ 5. views.py              │────────────►│models.py │
      │                     │   (+ mixins, forms.py)   │◄────────────│ QuerySet │
      │                     └────────────┬─────────────┘   об'єкти   └────┬─────┘
      │                                  │                            SQL │ ▲ рядки
      │                                  │ 6. контекст {...}              ▼ │
      │                                  │ + context processors      ┌──────────┐
      │                                  ▼   (user, messages)        │    БД    │
      │                     ┌──────────────────────────┐             └──────────┘
      │                     │ 7. Templates             │
      │                     │   base.html + extends    │
      │                     └────────────┬─────────────┘
      │                                  │ 8. рядок HTML
      │      9. HttpResponse (200, HTML) │
      └──────────────────────────────────┘ (назад через middleware)

 10. Браузер окремими запитами тягне /static/css/style.css, Bootstrap…
```

### 3.3. Що додано і чому

| # | Додано | Навіщо на схемі |
|---|---|---|
| 1 | **Браузер** | запит не з'являється сам: це `GET /articles/` або `POST` форми |
| 2 | **Middleware** | ще **до** `urls.py`: з cookie відновлює сесію, кладе `request.user`, перевіряє CSRF у POST. Тому `self.request.user` у view уже є |
| 3 | **два `urls.py`** | проєктний передає в застосунок через `include()`, застосунку — обирає view; з `<int:pk>` виходить `kwargs` |
| 4 | **`models.py` між view і БД** | view **не пише SQL** — вона кличе `Article.objects.filter(...)`; SQL генерує ORM. Стрілка «views ↔ БД» насправді йде через моделі |
| 5 | `mixins.py`, `forms.py` | частини контролера: міксини обгортають view, форма перевіряє POST |
| 6 | **контекст** на стрілці до шаблону | по стрілці йде **словник** `{"articles": qs, ...}`; context processors додають `user`, `messages`, `request` |
| 7 | `base.html` + `extends` | шаблон збирається з кількох файлів (тема уроку) |
| 8 | **стрілка назад від Templates** | у викладача її немає: шаблон **повертає** рядок HTML у view — сам браузеру нічого не шле |
| 9 | **відповідь** | view загортає HTML у `HttpResponse` і віддає; той знову проходить middleware (наприклад, зберігається сесія) |
| 10 | **static** | CSS/JS/картинки не йдуть через view: браузер просить їх **окремими** запитами |

### 3.4. Ті самі кроки в коді (`DjangoProject2`)

```python
# 3. DjangoProject2/urls.py
path("", include("my_app.urls"))
# 3. my_app/urls.py
path("articles/", views.ArticleListView.as_view(), name="article_list")

# 5. my_app/views.py
class ArticleListView(ActionLoggingMixin, NightWorkMixin, ListView):
    model = Article                      # 4. ORM → SQL → БД
    template_name = "my_app/article_list.html"   # 7
    context_object_name = "articles"     # 6. ключ у контексті

# 7. templates/my_app/article_list.html
# {% for article in articles %}{{ article.title }}{% endfor %}
```

**Важно.** Шаблон **не ходить у базу** сам — він лише читає те, що
лежить у контексті. Але якщо в шаблоні звернутися до зв'язку
(`{{ article.author.username }}` у циклі), Django **ліниво** зробить
запит на кожен рядок — це N+1 з уроку 11. Стрілка «Templates → БД»
технічно можлива, і саме її лікують `select_related` у view.

У 1С уся ця схема — **одна** платформа: клієнт ↔ сервер 1С, запит
іде в модуль форми, звідти `Запрос.Выполнить()`, результат —
`ТабДок.Вывести(Макет)`. Django розкладає те саме на окремі файли:
маршрути, контролер, модель, шаблон.

---

## 4. Батьківський шаблон і дочірні шаблони

### 4.1. Ідея

**Батьківський шаблон** (`base.html`) — це **каркас** сторінки: те, що
однакове на всіх сторінках (`<head>`, Bootstrap, меню, підвал). У ньому
залишено **іменовані дірки** — `{% block %}`.

**Дочірній шаблон** каже «я — як `base.html`» (`{% extends %}`) і
**заповнює лише дірки**. Решту бере в батька.

Це те саме спадкування, що й у класах (розділ 0.6):

| Класи Python | Шаблони Django |
|---|---|
| `class ListView(View)` | `{% extends "base.html" %}` |
| метод батька | `{% block content %}…{% endblock %}` у `base.html` |
| перевизначити метод | той самий `{% block content %}` у дочірньому |
| `super().method()` | `{{ block.super }}` |
| не перевизначив — працює батьківський | не заповнив блок — показується вміст з `base.html` |

У 1С найближче — **загальна форма-шаблон** або **макет з областями**
«Шапка / Рядок / Підвал», де шапку й підвал виводять завжди, а
середину — свою. Відмінність: у 1С області складають кодом
(`Вывести(Шапка)`, `Вывести(Рядок)`), а тут дочірній шаблон лише
**оголошує**, чим заповнити дірки, — складає Django.

### 4.2. На прикладі ДЗ 14 (`Урок 14/homework`)

**Батько** — `templates/base.html`:

```django
{% load static %}
<!doctype html>
<html lang="uk">
<head>
    <meta charset="utf-8">
    <title>{% block title %}Книжковий магазин{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="{% static 'css/style.css' %}" rel="stylesheet">
</head>
<body>
<nav class="navbar navbar-dark bg-dark mb-4"> … меню … </nav>
<div class="container">
    {% block content %}{% endblock %}
</div>
</body>
</html>
```

Дві дірки: `title` (зі значенням за замовчуванням) і `content`
(порожня).

**Дитина** — `shop/templates/shop/book_list.html`:

```django
{% extends "base.html" %}

{% block content %}
<h1>Книги</h1>
… форма фільтра, таблиця, пагінація …
{% endblock %}
```

Блок `title` дитина **не** заповнила — у вкладці браузера буде
«Книжковий магазин» з батька. Меню, Bootstrap і CSS — один раз у
`base.html` на всі 4 сторінки магазину.

**Як Django збирає сторінку:**

```text
1. view просить "shop/book_list.html"
2. бачить {% extends "base.html" %} → вантажить батька
3. бере каркас батька
4. кожен {% block X %} батька замінює на {% block X %} дитини,
   якщо дитина його має; інакше лишає батьківський
5. віддає один готовий HTML
```

Шукається `base.html` так само, як будь-який шаблон: `DIRS`
(`BASE_DIR / 'templates'`) → `templates/` застосунків. Тому
`base.html` лежить у **проєктній** папці `templates/` — він спільний
для всіх застосунків.

### 4.3. Перевірено прогоном — 11 правил

Батько для дослідів: `<title>{% block title %}Магазин{% endblock
%}</title>[МЕНЮ]{% block content %}порожньо{% endblock %}[ПІДВАЛ]`.

| # | Дочірній шаблон | Результат |
|---|---|---|
| 1 | `title` = `Книги — {{ block.super }}`, `content` = `список: {{ n }}` | `<title>Книги — Магазин</title>[МЕНЮ]список: 3[ПІДВАЛ]` |
| 2 | лише `{% extends %}`, блоків немає | сторінка батька цілком: `…порожньо…` |
| 3 | текст **поза** блоками | **зник** мовчки |
| 4 | опечатка `{% block contnt %}` | **мовчки** показано `порожньо` з батька — помилки немає |
| 5 | `{% load static %}` **перед** `{% extends %}` | `TemplateSyntaxError: {% extends %} must be the first tag` |
| 6 | звичайний текст перед `{% extends %}` | виведено **перед** `<title>` — зламає HTML |
| 7 | два блоки `content` в одному файлі | `TemplateSyntaxError: 'block' tag with name 'content' appears more than once` |
| 8 | 3 рівні: `base` ← `section` (блок `inner` усередині `content`) ← `page` | `[МЕНЮ][РОЗДІЛ]сторінка[ПІДВАЛ]` — спадкування ланцюжком |
| 9 | `{% static %}` у дитини, `{% load static %}` лише в батька | `TemplateSyntaxError: Invalid block tag 'static'` |
| 10 | те саме + `{% load static %}` **після** `extends` у дитини | працює |
| 11 | `{% include "msg.html" %}` / `with who="гість"` / `with … only` | `<ніч>admin` / `<ніч>гість` / `гість` |

**Висновки.**

- **(1)** `{{ block.super }}` — додати до батьківського, а не замінити:
  «Книги — Магазин». Як `super()` у методі.
- **(3, 4)** **Важно.** У дочірньому шаблоні рахується **лише** вміст
  блоків. Усе поза ними й блоки з **неіснуючими** іменами Django мовчки
  викидає. Не з'явилось на сторінці — перевірте, чи текст усередині
  блоку і чи ім'я блоку збігається з батьківським.
- **(5, 6)** `{% extends %}` — **першим** тегом. Перед ним можна лише
  коментар; текст технічно дозволений, але потрапить на початок
  сторінки.
- **(9, 10)** **Важно.** `{% load %}` **не успадковується**: кожен
  шаблон, який використовує `{% static %}` чи свої фільтри, пише
  `{% load static %}` сам — одразу **після** `extends`.
- **(8)** Рівнів може бути скільки завгодно: `base.html` (весь сайт) →
  `shop/base_shop.html` (бокове меню магазину) → `shop/book_list.html`.
- **(11)** `{% include %}` — **вставка шматка**, а не спадкування.
  Шматок бачить увесь контекст сторінки (`admin`); `with` підміняє
  змінну; `only` залишає **тільки** передане (`messages` зникли).

### 4.4. `extends` проти `include`

| | `{% extends %}` | `{% include %}` |
|---|---|---|
| Що робить | «я — як цей каркас, ось мої дірки» | «встав сюди цей шматок» |
| Скільки в файлі | **один**, першим тегом | скільки завгодно, будь-де |
| Напрям | дитина → батько | сторінка → шматок |
| Типове | `base.html` | `partials/messages.html`, `partials/pagination.html` |
| Аналог у Python | спадкування класу | виклик функції |
| Аналог у 1С | загальний макет з областями | `Вывести(ОбщийМакет.Область)` |

### 4.5. Типовий набір блоків у `base.html`

```django
{% load static %}
<!doctype html>
<html lang="uk">
<head>
    <meta charset="utf-8">
    <title>{% block title %}Мій сайт{% endblock %}</title>
    <link href="…bootstrap…" rel="stylesheet">
    {% block extra_css %}{% endblock %}
</head>
<body>
    {% include "partials/navbar.html" %}
    <div class="container">
        {% include "partials/messages.html" %}
        {% block content %}{% endblock %}
    </div>
    {% block extra_js %}{% endblock %}
</body>
</html>
```

- `title` — кожна сторінка свій заголовок вкладки;
- `extra_css` / `extra_js` — сторінці потрібен свій скрипт — дописує
  в блок, решта сторінок не вантажить зайвого;
- `messages` — **один раз** у `base.html`. Саме цього не вистачало в
  `DjangoProject2`: блок повідомлень скопійовано в 4 шаблони, і
  попередження `NightWorkMixin` «зависало» на сторінках без нього.

### 4.6. Пастки коротко

| Симптом | Причина |
|---|---|
| сторінка без вашого тексту, помилки немає | текст поза `{% block %}` або ім'я блоку з опечаткою |
| `must be the first tag` | `{% load %}` або інший тег перед `{% extends %}` |
| `Invalid block tag 'static'` | у дочірньому немає власного `{% load static %}` |
| `appears more than once` | два однакові блоки в одному файлі |
| `TemplateDoesNotExist: base.html` | `base.html` не в `DIRS` і не в `templates/` застосунку |
| сміття на самому початку сторінки | текст перед `{% extends %}` |

---

### 4.7. Де в наших проєктах уже є батьківський шаблон

Пошук `{% extends` по `d:\PY`:

| Проєкт | Батько | Діти |
|---|---|---|
| **ДЗ 14** `Урок 14/homework` | `templates/base.html` (блоки `title`, `content`) | `book_list`, `book_detail`, `book_form`, `book_confirm_delete` — усі 4 заповнюють лише `content` |
| урок 10 `практика/mysite` | `blog/templates/blog/base.html` | `post_list`, `post_detail` |
| урок 10 `практика/jinja_site` | `blog/jinja2/blog/base.html` | ті самі — **той самий синтаксис** у Jinja2 |
| урок 6 Flask (`практика`, `homework`) | `layout/base.html`, `base.html` | `catalog`, `shop`, `product`, `orders` (Jinja2) |
| **адмінка Django** | `admin/base.html` ← `admin/base_site.html` | `change_list`, `change_form`, `login`… — **3 рівні** |
| **`DjangoProject2`** | **немає** | 14 шаблонів, кожен з власним `<html>` |

Тобто в ДЗ 14 батько вже працює, але **`title` не заповнює жодна
сторінка** — у всіх вкладках «Книжковий магазин». Можна виправити
одним рядком у кожній дитині:

```django
{% extends "base.html" %}

{% block title %}{{ book.title }} — {{ block.super }}{% endblock %}

{% block content %}
…
{% endblock %}
```

---

## 5. Формати дат у шаблоні

Усе перевірено в `DjangoProject2` (`LANGUAGE_CODE = 'uk'`,
`TIME_ZONE = 'Europe/Kyiv'`, `USE_TZ = True`). Значення `x` — момент
**18:05:09 UTC 2 жовтня 2026** (у базі Django зберігає час у UTC).

### 5.1. Фільтр `date` — головний інструмент

| Шаблон | Результат |
|---|---|
| `{{ x }}` (без фільтра) | `02 жовтня 2026 р. 21:05` |
| `{{ x\|date }}` | `02 жовтня 2026 р.` |
| `{{ x\|date:'d.m.Y' }}` | `02.10.2026` |
| `{{ x\|date:'d.m.Y H:i' }}` | `02.10.2026 21:05` |
| `{{ x\|date:'j E Y' }}` | `2 жовтня 2026` |
| `{{ x\|date:'j F Y' }}` | `2 Жовтень 2026` ← **не те** |
| `{{ x\|date:'l, j E' }}` | `П'ятниця, 2 жовтня` |
| `{{ x\|date:'D d M' }}` | `Пт 02 Жов` |
| `{{ x\|date:'c' }}` | `2026-10-02T21:05:09+03:00` (ISO, для `<time datetime>` і API) |
| `{{ x\|date:'SHORT_DATE_FORMAT' }}` | `02.10.2026` — формат мови `uk` |
| `{{ x\|date:'DATETIME_FORMAT' }}` | `02 жовтня 2026 р. 21:05` |
| `{{ x\|time }}`, `{{ x\|time:'H:i' }}` | `21:05` |
| `{{ x\|date:'d.m.Y року' }}` | `02.10.2026 року` |

**Літери формату** (як у PHP, **не** як `strftime` у Python):

| Літера | Що | Приклад |
|---|---|---|
| `d` / `j` | день з нулем / без | `02` / `2` |
| `m` / `n` | місяць числом з нулем / без | `10` / `10` |
| `E` | місяць **у родовому відмінку** | `жовтня` |
| `F` | місяць у називному | `Жовтень` |
| `M` / `N` | скорочено | `Жов` / `Жов.` |
| `Y` / `y` | рік 4 / 2 цифри | `2026` / `26` |
| `l` / `D` | день тижня повністю / коротко | `П'ятниця` / `Пт` |
| `H` / `G` | година 24 з нулем / без | `21` |
| `i` / `s` | хвилини / секунди | `05` / `09` |
| `e` / `T` / `O` | пояс | `EEST` / `EEST` / `+0300` |
| `c` | ISO 8601 | `2026-10-02T21:05:09+03:00` |

**Чому так.**

- **`E`, а не `F`** — для української та російської: «2 жовтня», а не
  «2 Жовтень». Пастка для тих, хто бере формати з англомовних прикладів.
- **Час 21:05, а не 18:05.** Django сам переводить UTC з бази в
  `TIME_ZONE`. Нічого в шаблоні писати не треба — як `localtime()` у
  `NightWorkMixin`.
- **`року` без екранування** спрацював, бо кирилиця — не літери формату.
  Латиниця — інша справа: `'d.m.Y year'` зламає (`y` → `26`); такі
  символи екранують `\y`.
- **Літери — не з Python.** `strftime` пише `%d.%m.%Y`, а тут
  `d.m.Y` без `%`.

### 5.2. Часові пояси в шаблоні — `{% load tz %}`

| Шаблон | Результат |
|---|---|
| `{{ x\|date:'H:i' }}` | `21:05` (Київ) |
| `{{ x\|utc\|date:'H:i e' }}` | `18:05 UTC` |
| `{% localtime off %}{{ x\|date:'H:i' }}{% endlocaltime %}` | `18:05` |
| `{{ x\|timezone:'Asia/Tokyo'\|date:'H:i' }}` | `03:05` |

### 5.3. Відносний час — «3 години тому»

| Шаблон | Результат |
|---|---|
| `{{ p\|timesince }} тому` | `3 години, 12 хвилин тому` |
| `через {{ f\|timeuntil }}` | `через 2 дні, 4 години` |
| `{% load humanize %}{{ p\|naturaltime }}` | `3 години тому` |
| `{{ d\|naturalday }}` | `сьогодні` |
| `{{ n\|intcomma }}` | `1 234 567` |
| `{% now 'Y' %}` | `2026` (поточний рік — для підвалу «© 2026») |

**Важно (перевірено).** `humanize` треба **додати в
`INSTALLED_APPS`** (`'django.contrib.humanize'`). Без цього
`{% load humanize %}` у нашому прогоні спрацював, але видав **англійською**:
`3 hours ago`, `today`, `… from now` — переклади беруться лише зі
встановлених застосунків. Після додавання — `3 години тому`,
`сьогодні`.

### 5.4. Пастки — перевірено

| Що | Результат |
|---|---|
| `date` (без часу, `DateField`) + `\|date:'H:i'` | **`TypeError`** — сторінка падає з 500. Час у форматі для `DateField` не пишемо |
| рядок `"2026-10-02"` замість дати | **порожньо**, без помилки: фільтр `date` працює лише з `date`/`datetime` |
| `None` | порожньо; `\|default:'—'` показує риску |
| дата з бази без `USE_TZ` (naive) | показується як є (`18:05`), без перерахунку в Київ |

### 5.5. Звідки брати дату

```django
{% for article in articles %}
    <time datetime="{{ article.created_at|date:'c' }}">
        {{ article.created_at|date:'j E Y, H:i' }}
    </time>
{% endfor %}
```

`<time datetime="...">` — машиночитна дата (ISO) для пошукових систем,
а всередині — людська.

У 1С те саме — `Формат(Дата, "ДФ='dd.MM.yyyy ЧЧ:мм'")` і
`ДЛФ=DD` → «2 жовтня 2026 р.». Відмінність: у 1С літери свої
(`ЧЧ`, `мм`, `yyyy`), а місяць у родовому відмінку дає сама платформа;
у Django — окрема літера `E`.

---

## 6. Скільки символів — `length` та інші

### 6.1. Перевірено прогоном

| Шаблон | Значення | Результат |
|---|---|---|
| `{{ title\|length }}` | `"Кобзар"` | `6` |
| `{{ text\|length }}` | «Садок вишневий коло хати, хрущі над вишнями гудуть.» | `51` |
| `{{ text\|wordcount }}` | те саме | `8` слів |
| `{{ html\|length }}` | `<p>Привіт, <b>світ</b></p>` | `26` — **разом з тегами** |
| `{{ html\|striptags\|length }}` | те саме | `12` — лише текст |
| `{{ spaces\|length }}` | `"  а  "` | `5` — пробіли теж символи |
| `{{ books\|length }}` | список з 3 | `3` |
| `{{ n\|length }}` | число `12345` | `0` (!) |
| `{{ none\|length }}` | `None` | `0` |
| `{{ emoji\|length }}` | `"Кава ☕ і 👨‍👩‍👧"` | `14` — сімейка з 5 «символів» |
| `{{ title\|length_is:6 }}` | | `TemplateSyntaxError: Invalid filter` |

**Висновки.**

- `length` рахує **символи**, а не байти: «Кобзар» — 6, хоча в UTF-8 це
  12 байт. Тобто `max_length=200` у моделі — теж 200 **символів**.
- **Число й `None` — 0**, без помилки. Спочатку `|stringformat:'s'`,
  якщо треба рахувати цифри.
- Теги HTML рахуються — для «скільки тексту» спершу `|striptags`.
- Емодзі-«сімейка» = 3 людини + 2 невидимі з'єднувачі = 5 символів.
  Буває, що поле «влізло в 200», а виглядає коротшим.
- **`length_is` видалено в Django 5.1** — у старих підручниках є.
  Тепер: `{% if title|length == 6 %}`.

### 6.2. Обрізати й порівнювати

| Шаблон | Результат |
|---|---|
| `{{ text\|truncatechars:20 }}` | `Садок вишневий коло…` (20 разом з `…`) |
| `{{ text\|truncatewords:3 }}` | `Садок вишневий коло …` |
| `{{ html\|truncatechars_html:10 }}` | обрізає текст, **закриваючи теги** |
| `{{ title\|slice:':3' }}` | `Коб` |
| `{% if text\|length > 30 %}довгий{% endif %}` | `довгий` |

Типове використання — анонс у списку:

```django
{% for article in articles %}
    <h2>{{ article.title }}</h2>
    <p>{{ article.content|striptags|truncatechars:150 }}</p>
    <small>{{ article.content|wordcount }} слів</small>
{% endfor %}
```

**Важно.** Порахувати в шаблоні можна, але для **обмеження**
(«назва не довша за 100») потрібна перевірка у формі чи моделі
(`max_length`, `clean_title`, урок 12). Шаблон лише показує — нічого
не забороняє.

У Python той самий підрахунок — `len("Кобзар")` → 6,
`len("Кобзар".encode("utf-8"))` → 12 байт. У 1С — `СтрДлина()`.

---

## 7. Чому `{% endblock %}` у відсотках — три види дужок

### 7.1. Дужки кажуть шаблонізатору, **що робити**

Шаблон — це звичайний HTML, і Django має якось відрізнити «свої»
місця від тексту сторінки. Для цього три пари дужок:

| Дужки | Що означає | Що потрапляє на сторінку | Приклад |
|---|---|---|---|
| `{{ … }}` | **покажи значення** | саме значення | `{{ book.title }}` → `Кобзар` |
| `{% … %}` | **зроби дію** (команда, тег) | нічого саме по собі — лише результат дії | `{% for %}`, `{% if %}`, `{% block %}`, `{% url %}` |
| `{# … #}` | **не чіпай**, це примітка | нічого | `{# TODO #}` |

Звичайна одинарна `{ name }` — це просто текст, Django її не бачить.

**Чому саме `%` і фігурні дужки.** Це домовленість, узята від старших
шаблонізаторів (ASP, JSP, Ruby ERB писали код у `<% … %>`; Jinja2 і
Django — `{% … %}`). Фігурні дужки обрано, бо в HTML вони майже не
трапляються, а `<…>` уже зайняті тегами HTML. Знак `%` — «тут код»,
подвійні `{{` — «тут значення».

### 7.2. Навіщо `end…`

Деякі теги **охоплюють шматок шаблону**: `for`, `if`, `block`, `with`.
Django має знати, де шматок закінчується — як `</div>` закриває
`<div>`. Тому в них є пара:

```django
{% block content %} … {% endblock %}
{% for b in books %} … {% empty %} … {% endfor %}
{% if ok %} … {% else %} … {% endif %}
```

Інші теги — **одиночні**, нічого не охоплюють: `{% extends %}`,
`{% include %}`, `{% url %}`, `{% csrf_token %}`, `{% load %}`,
`{% now %}`.

У 1С — те саме: `Если … КонецЕсли`, `Для Каждого … КонецЦикла`,
`Процедура … КонецПроцедуры`. Відмінність: у 1С ці слова — частина
мови, а тут — частина HTML-файлу, тому їх «загортають» у `{% %}`, щоб
не сплутати з текстом.

### 7.3. Перевірено — що буде, якщо переплутати

| Написали | Результат |
|---|---|
| `{{ name }}` | `Ігор` |
| `{% name %}` | `TemplateSyntaxError: Invalid block tag 'name'` — змінна в дужках для команд |
| `{{ for b in books }}` | `TemplateSyntaxError: Could not parse the remainder` — команда в дужках для значень |
| `{% for b in books %}{{ b }} {% endfor %}` | `А Б ` |
| `{% for b in books %}{{ b }}` — без `endfor` | `TemplateSyntaxError: Unclosed tag 'for'. Looking for one of: empty, endfor` |
| `{% block content %}текст` — без `endblock` | `TemplateSyntaxError: Unclosed tag 'block'. Looking for one of: endblock` |
| `{# прихована примітка #}видно` | `видно` |
| `{%name%}` без пробілів | та сама помилка, що й `{% name %}` — пробіли всередині не важливі |

Повідомлення Django саме підказує, якого `end…` бракує, і номер рядка.

`{% endblock content %}` — можна повторити ім'я блоку для читабельності;
Django перевірить, що воно збігається з відкритим.

---

## 8. За викладачем: `base.html` + `test1.html`

### 8.1. Код зі скріну

`templates/base.html` — батько (розібрано вище: синтаксис правильний;
краще `lang="uk"` і текст за замовчуванням у `title`):

```django
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{% block title %}{% endblock %}</title>
</head>
<body>
{% block content %}{% endblock %}
</body>
</html>
```

`templates/my_app/test1.html` — дитина (на скріні викладач ще набирає):

```django
{% block title %}
    test1
{% endblock %}

{% block content %}
    <div class="test1">
{% endblock %}
```

### 8.2. Чого бракує — перевірено прогоном

**1. Немає `{% extends "base.html" %}` першим рядком.** Без нього
блоки — просто **позначки**, а не «дірки батька». Django виводить їхній
вміст як є:

```text
    test1



    <div class="test1">
```

Ні `<html>`, ні `<head>`, ні `<title>` — сторінка без каркаса, а
«test1» стоїть звичайним текстом у тілі. Помилки **немає** — це
пастка: блоки без `extends` нічого не успадковують.

**2. `<div>` не закритий** — у викладача, найімовірніше, ще не дописано.

**Правильно:**

```django
{% extends "base.html" %}

{% block title %}test1{% endblock %}

{% block content %}
    <div class="test1">Привіт</div>
{% endblock %}
```

Результат прогону:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>
    test1
</title>
</head>
<body>

    <div class="test1">Привіт</div>

</body>
</html>
```

**Пробіли й переноси** всередині блоку переходять у HTML як є
(`<title>\n    test1\n</title>`). Браузер у заголовку вкладки їх
обріже, тож це не помилка, але для `title` охайніше в один рядок:
`{% block title %}test1{% endblock %}`.

### 8.3. Висновок — як читати пару «батько + дитина»

| Файл | Що в ньому | Хто що вирішує |
|---|---|---|
| `base.html` | увесь каркас + **порожні** `block` | **де** будуть дірки |
| `test1.html` | `extends` + **ті самі імена** блоків | **що** покласти в дірки |

Імена блоків (`title`, `content`) — це **зв'язок** між файлами: вони
мусять збігатися до букви (розділ 4.3, пастка з `contnt`).

---

## 9. Свої теги й фільтри — `templatetags/my_tags.py`

### 9.1. Що робить викладач

```python
from django import template
from my_app.models import Article

register = template.Library()


def s…          # ← ще набирає
```

Це **бібліотека своїх тегів і фільтрів** для шаблонів. Вбудованих
(`date`, `length`, `for`, `url`…) не вистачає — пишемо свої на Python
і викликаємо з HTML.

| Рядок | Навіщо |
|---|---|
| папка `my_app/templatetags/` | Django шукає бібліотеки **лише** тут — ім'я обов'язкове (розділ 2.3) |
| файл `my_tags.py` | ім'я файлу = ім'я бібліотеки: `{% load my_tags %}` |
| `from django import template` | модуль з класом `Library` |
| `register = template.Library()` | «реєстр» — **саме з ім'ям `register`**, Django шукає цю змінну |
| `from my_app.models import Article` | тег може сам сходити в базу |

У 1С це **загальний модуль** з експортними функціями, які викликаються
з макета/форми. Відмінність: у шаблоні Django не можна викликати
довільну функцію — тільки зареєстровану через `@register`, і перед
цим підключити бібліотеку `{% load %}`.

### 9.2. Три види — код у `DjangoProject2`

`my_app/templatetags/my_tags.py` (поруч порожній `__init__.py`):

```python
from django import template
from django.db.models import QuerySet

from my_app.models import Article

register = template.Library()


@register.simple_tag
def total_articles() -> int:
    """Кількість статей."""
    return Article.objects.count()


@register.simple_tag
def latest_articles(count: int = 3) -> QuerySet:
    """Останні статті."""
    return Article.objects.order_by("-created_at")[:count]


@register.filter
def reading_time(text: str, speed: int = 200) -> int:
    """Час читання."""
    words = len(str(text).split())
    return max(1, round(words / speed))


@register.inclusion_tag("my_app/tags/latest_articles.html")
def show_latest_articles(count: int = 3) -> dict:
    """Блок статей."""
    articles = Article.objects.order_by("-created_at")[:count]
    return {"articles": articles}
```

`templates/my_app/tags/latest_articles.html` — шаблончик для
`inclusion_tag`:

```django
<ul class="latest-articles">
    {% for article in articles %}
        <li><a href="{% url 'article_detail' article.pk %}">{{ article.title }}</a></li>
    {% empty %}
        <li>Статей ще немає</li>
    {% endfor %}
</ul>
```

| Вид | Декоратор | Виклик у шаблоні | Що повертає |
|---|---|---|---|
| **простий тег** | `@register.simple_tag` | `{% total_articles %}` | значення — одразу на сторінку; або `as змінна` |
| **фільтр** | `@register.filter` | `{{ text\|reading_time }}`, `{{ text\|reading_time:5 }}` | обробляє **одне** значення зліва від `\|` (+ максимум 1 аргумент) |
| **тег-вставка** | `@register.inclusion_tag("…html")` | `{% show_latest_articles 5 %}` | словник → рендерить свій шаблончик і вставляє HTML |

### 9.3. Перевірено прогоном

| Шаблон | Результат |
|---|---|
| `{% load my_tags %}Статей: {% total_articles %}` | `Статей: 1` |
| `{% latest_articles 2 as last %}{% for a in last %}[{{ a.title }}]{% endfor %}` | `[ggg]` |
| `{{ text\|reading_time }} хв` (23 слова) | `1 хв` |
| `{{ text\|reading_time:5 }} хв` | `5 хв` |
| `{% show_latest_articles 5 %}` | `<ul class="latest-articles"><li><a href="/articles/1/">ggg</a></li></ul>` |
| `{% total_articles %}` **без** `{% load my_tags %}` | `TemplateSyntaxError: Invalid block tag 'total_articles'. Did you forget to register or load this tag?` |
| `{% load my_tagz %}` (опечатка) | `TemplateSyntaxError: 'my_tagz' is not a registered tag library` + список доступних |

### 9.4. Пастки

- **`{% load my_tags %}` — у кожному шаблоні**, де теги потрібні, і
  **після** `{% extends %}`. З батька не успадковується (розділ 4.3, п. 9).
- **Після створення папки `templatetags` — перезапустити
  `runserver`.** Бібліотеки збираються при старті; автоперезавантаження
  нову папку не помічає (так написано в документації Django).
- **`__init__.py` у `templatetags/`.** У нашому прогоні (Python 3.12,
  Django 6.1.1) теги запрацювали й **без** нього — папка стала
  namespace-пакетом. Але документація Django вимагає файл, і PyCharm без
  нього гірше підказує імпорти. Порожній `__init__.py` — завжди.
- **`register`** — саме таке ім'я змінної. Інше — `'my_tags' is not a
  valid tag library`.
- Ім'я файлу **не має збігатися** з чужою бібліотекою (`static.py`,
  `humanize.py`) — Django візьме одну з них.
- **Тег, що ходить у базу, — це запит на кожен виклик.** Викликали
  `{% total_articles %}` у циклі на 20 рядків — 20 запитів. Дані для
  сторінки краще готувати у view, а теги — для блоків, потрібних на
  багатьох сторінках (бокова панель, «останні статті» в `base.html`).

### 9.5. Коли що брати

| Хочу | Беру |
|---|---|
| перетворити значення (`текст → хвилини`, `ціна → "250 грн"`) | **фільтр** |
| отримати дані без HTML (`число`, `QuerySet` для `for`) | **`simple_tag`** (+ `as змінна`) |
| готовий шматок HTML з власними даними на будь-якій сторінці | **`inclusion_tag`** |
| те саме, але дані вже є в контексті | просто `{% include %}` |

---

## 10. Статика — `STATIC_URL` і `STATICFILES_DIRS`

### 10.1. Що на скріні викладача

```python
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
```

**Статика** — файли, які сервер віддає **як є**, нічого не
обчислюючи: CSS, JavaScript, картинки, шрифти. На відміну від шаблону,
у них немає `{{ }}`, і view їх не обробляє (розділ 3, п. 10 схеми).

| Налаштування | Що означає | Аналогія |
|---|---|---|
| `STATIC_URL = 'static/'` | **адреса** в браузері: файли доступні за `/static/…` | вивіска «Склад» над дверима |
| `STATICFILES_DIRS = [BASE_DIR / 'static']` | **папка на диску**, де ще шукати статику (крім `static/` застосунків) | сам склад |
| `'django.contrib.staticfiles'` в `INSTALLED_APPS` | застосунок, що вміє знаходити й віддавати статику | комірник складу |

Шукає Django так само, як шаблони (розділ 1.3, п. 7–8):

| Шаблони | Статика |
|---|---|
| `TEMPLATES → DIRS` (проєктна `templates/`) | `STATICFILES_DIRS` (проєктна `static/`) |
| `APP_DIRS: True` → `my_app/templates/` | автоматично → `my_app/static/` |
| `{% extends "base.html" %}` | `{% static 'css/style.css' %}` |

`BASE_DIR / 'static'` — `pathlib`: шлях до папки `static` поруч із
`manage.py`. Знак `/` тут — не ділення, а «склеїти шлях».

### 10.2. Повторено в `DjangoProject2` і перевірено

У нашому `settings.py` був лише `STATIC_URL` — додано
`STATICFILES_DIRS`, створено `static/css/style.css`.

| Перевірка | Результат |
|---|---|
| `manage.py check` **до** створення папки | `staticfiles.W004: The directory '…\static' in the STATICFILES_DIRS setting does not exist` |
| після створення `static/css/style.css` | `no issues` |
| `manage.py findstatic css/style.css` | `Found 'css/style.css' here: …\DjangoProject2\static\css\style.css` |
| `manage.py findstatic css/nope.css` | `No matching file found` |
| `GET /static/css/style.css` (runserver) | `200 text/css 54 bytes` |
| `GET /static/css/nope.css` | `404` |
| `GET /static/admin/css/base.css` | `200`, 24538 bytes — **статика адмінки** з застосунку `django.contrib.admin` |

Останній рядок показує, що папок-джерел багато: наша `static/` +
`static/` кожного застосунку (адмінка свій CSS тримає в собі). Django
шукає по черзі; `findstatic` показує, де саме знайшов.

### 10.3. Як підключити в шаблоні

```django
{% load static %}
<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <title>{% block title %}Мій сайт{% endblock %}</title>
    <link href="{% static 'css/style.css' %}" rel="stylesheet">
</head>
```

`{% static 'css/style.css' %}` → `/static/css/style.css` (перевірено в
розділі 4.3). Писати адресу руками `/static/…` теж запрацює, але
`{% static %}` сам підставить `STATIC_URL` і на бойовому сервері — CDN
чи хеш у назві файлу.

Клас `.test1` з `style.css` — саме для `<div class="test1">` у
`test1.html` викладача (розділ 8): текст стане темно-червоним.

### 10.4. Пастки

| Симптом | Причина |
|---|---|
| `W004 … does not exist` | вказали папку в `STATICFILES_DIRS`, а створити забули |
| `Invalid block tag 'static'` | немає `{% load static %}` у **цьому** шаблоні (не успадковується) |
| CSS не застосувався, у DevTools 404 | шлях від кореня `static/`: `'css/style.css'`, а не `'static/css/style.css'` |
| CSS змінили — у браузері старий | кеш браузера: `Ctrl+F5` |
| `DEBUG = False` — уся статика 404 | `runserver` віддає статику **лише при `DEBUG = True`** (так у документації). На сервері — `collectstatic` у `STATIC_ROOT` і nginx/WhiteNoise |
| `STATIC_ROOT` = та сама папка, що в `STATICFILES_DIRS` | `ImproperlyConfigured`: `STATIC_ROOT` — куди **збирати**, `STATICFILES_DIRS` — звідки **брати** |

**Різниця версій.** У викладача Django 5.2 (посилання
`docs/en/5.2`), `LANGUAGE_CODE = 'en-us'`, `TIME_ZONE = 'UTC'` і рядок
`DEFAULT_AUTO_FIELD`. У нас 6.1.1 — `'uk'`, `'Europe/Kyiv'`, а
`DEFAULT_AUTO_FIELD` у новому проєкті немає (за замовчуванням уже
`BigAutoField`, як і `apps.py` у розділі 2.2).

У 1С статика — це **картинки й стилі в загальних картинках/макетах
конфігурації**: їх не обчислюють, а беруть готовими за іменем.
Відмінність: у 1С вони всередині бази, а тут — звичайні файли на диску,
і браузер просить їх **окремим запитом** після HTML.

---

### 10.5. Ми це вже робили — ДЗ 14

У `Урок 14/homework` статика була налаштована **точно так само**, як
у викладача, і навіть більше:

| Де | Що |
|---|---|
| `bookshop/settings.py:119–121` | `STATIC_URL = 'static/'`, `STATICFILES_DIRS = [BASE_DIR / 'static']`, `STATIC_ROOT = BASE_DIR / 'staticfiles'` |
| `static/css/style.css` | свій CSS: поля форм `form p input/select/textarea` на всю ширину, максимум 500px |
| `templates/base.html:1` | `{% load static %}` |
| `templates/base.html:7` | Bootstrap — **з CDN** (`https://cdn.jsdelivr.net/...`) — це **не** статика Django, браузер бере його з чужого сервера |
| `templates/base.html:8` | `<link href="{% static 'css/style.css' %}" rel="stylesheet">` — **наша** статика |

Тобто CSS на сторінках ДЗ — з двох джерел: Bootstrap з інтернету +
свій `style.css` зі `static/`. `STATIC_ROOT` — третій рядок, якого у
викладача немає: куди `collectstatic` збере всю статику для бойового
сервера (розділ 10.4).

На уроці викладач робить те саме **в `DjangoProject2`**, де статики
досі не було — там шаблони без `{% load static %}`, і Bootstrap (де є)
— теж з CDN.

---

## 11. Рік на кожній сторінці — context processor

Завдання: у підвалі **кожної** сторінки «© 2026». Два способи.

### 11.1. Спосіб 1 — тег `{% now %}` у `base.html`

```django
<footer>© {% now "Y" %} Мій сайт</footer>
```

Один рядок у батьківському шаблоні — і рік на всіх дочірніх
сторінках (розділ 4). Нічого в Python писати не треба. Досить, якщо
рік потрібен **лише для показу**.

### 11.2. Спосіб 2 — свій context processor

**Context processor** — функція, яка отримує `request` і повертає
**словник**. Django викликає **всі** процесори зі `settings.py` перед
**кожним** рендером і докладає їхні словники в контекст. Тобто це
змінна, яку **не треба** класти в кожну view.

`my_app/context_processors.py`:

```python
from django.http import HttpRequest
from django.utils import timezone


def current_year(request: HttpRequest) -> dict:
    """Поточний рік."""
    return {"current_year": timezone.localdate().year}
```

`settings.py` → `TEMPLATES` → `OPTIONS` → `context_processors`:

```python
'context_processors': [
    'django.template.context_processors.request',
    'django.contrib.auth.context_processors.auth',
    'django.contrib.messages.context_processors.messages',
    'my_app.context_processors.current_year',      # ← наш
],
```

`base.html`:

```django
<footer>© {{ current_year }} Мій сайт</footer>
```

Ім'я файлу `context_processors.py` — **домовленість**, не вимога:
Django бере функцію за повним шляхом із `settings.py`.

### 11.3. Перевірено прогоном (`DjangoProject2`)

| Як рендерили | `{{ current_year }}` | `{% now 'Y' %}` | `{{ user }}` |
|---|---|---|---|
| з `request` (як у view) | `2026` | `2026` | `AnonymousUser` |
| **без** `request` (`t.render({})`) | **порожньо** | `2026` | **порожньо** |
| view поклала `current_year = 1999` | `1999` — **view перемагає** | `2026` | `AnonymousUser` |
| `Client().get("/articles/")` → `ArticleListView` | у контексті є, `2026` — у view **жодного рядка** не додавали | | |

`manage.py check` — 0 проблем, `pycodestyle` — чисто.

**Висновки.**

- **Процесори працюють лише з `request`.** `render(request, …)` у FBV і
  всі CBV передають його самі. А `get_template(...).render({})` чи
  `render_to_string(...)` без `request=` — процесорів **немає**: ні
  нашого року, ні `user`, ні `messages`. Тому в розділі 1.4 і
  наголошено: передавати `request`.
- **Те, що поклала view, сильніше за процесор.** Процесор — значення
  «за замовчуванням» для всіх, view може перекрити.
- `user` і `messages` у шаблонах — це **ті самі** процесори з
  `settings.py` (`auth`, `messages`), тільки готові. Тепер видно, звідки
  вони беруться (місток 0.8).

### 11.4. Порівняння

| | `{% now "Y" %}` | context processor | міксин `get_context_data` (урок 14) |
|---|---|---|---|
| Де пишемо | у шаблоні | функція + рядок у `settings.py` | клас + підмішати у view |
| На яких сторінках | де є тег (у `base.html` — на всіх) | **на всіх**, де є `request` | лише у view з міксином |
| Можна в `{% if %}`, рахувати | ні — лише вивести | **так**: `{% if current_year > 2025 %}` | так |
| Ходити в базу | ні | так, але **на кожну сторінку** | так, лише там, де треба |
| Коли брати | просто показати | змінна потрібна **скрізь** (рік, назва сайту, кошик, меню категорій) | змінна потрібна групі view |

**Важно.** Процесор виконується на **кожен** рендер — навіть на
сторінках, де змінна не потрібна. Запит у базу всередині процесора
(«кількість товарів у кошику», «всі категорії для меню») — це +1
запит на **кожну** сторінку сайту.

У 1С context processor схожий на **параметри сеансу**: заповнюються
один раз централізовано (`УстановкаПараметровСеанса`) і доступні в
будь-якій формі без передачі. Відмінність: параметри сеансу
заповнюються раз на вхід, а процесор — **на кожен запит**.

---

### 11.5. За викладачем: `site_settings`

На екрані (`my_app/context_processors.py`):

```python
import datetime


def site_settings(request):
    return {
        'SITE_NAME': settings.SITE_NAME,      # ← сірим: підказка AI PyCharm (Tab to complete)
    }
```

Те саме, що наш `current_year` (11.2), тільки **одна функція — кілька
змінних**: назва сайту з `settings.py` + рік (тому імпорт `datetime`).

**Пастки підказки — перевірено прогоном** (процесор підключали через
`override_settings`, сторінки `/articles/` і `/books/`):

| Варіант | Результат |
|---|---|
| немає `from django.conf import settings` | `NameError: name 'settings' is not defined` — на **обох** сторінках |
| імпорт є, але в `settings.py` немає `SITE_NAME` | `AttributeError: 'Settings' object has no attribute 'SITE_NAME'` — на **обох** |

**Важно.** Помилка в context processor ламає **весь сайт**, а не одну
сторінку: процесор викликається на кожен рендер. Після правки
процесора — відкрити будь-яку сторінку, а не лише ту, над якою
працюєте.

**Правильно (зроблено в `DjangoProject2`):**

```python
import datetime

from django.conf import settings
from django.http import HttpRequest


def site_settings(request: HttpRequest) -> dict:
    """Дані сайту."""
    return {
        "SITE_NAME": settings.SITE_NAME,
        "CURRENT_YEAR": datetime.date.today().year,
    }
```

`settings.py`:

```python
SITE_NAME = 'Мій сайт'

TEMPLATES = [{
    …
    'OPTIONS': {'context_processors': [
        …
        'my_app.context_processors.site_settings',
    ]},
}]
```

Прогон: `/articles/` → `200`, у контексті `SITE_NAME = Мій сайт`,
`CURRENT_YEAR = 2026`; шаблон `{{ SITE_NAME }} © {{ CURRENT_YEAR }}`
→ `Мій сайт © 2026`. `check` і `pycodestyle` — чисто.

**Чому так.**

- `from django.conf import settings`, а **не** `from DjangoProject2
  import settings`: перший — «живі» налаштування з урахуванням
  `override_settings` і змінної `DJANGO_SETTINGS_MODULE`; другий —
  просто файл, тести й інші оточення його не підмінять.
- Свої налаштування (`SITE_NAME`) — **великими літерами** в
  `settings.py`: Django бере звідти лише імена у верхньому регістрі.
- Ключі `SITE_NAME` / `CURRENT_YEAR` великими — так у викладача; у
  шаблоні регістр має збігатися: `{{ site_name }}` буде порожнім.
- `datetime.date.today()` бере дату **сервера**, а
  `timezone.localdate()` — дату за `TIME_ZONE` (Київ). Для року різниця
  лише в ніч на 1 січня, але правильніше `timezone.localdate()` (розділ
  5, `NightWorkMixin`).

У дереві викладача видно ще `static/img`, `static/js`, `static/pdf` —
звичайний поділ статики за типами: `{% static 'img/logo.png' %}`,
`{% static 'js/app.js' %}`.

---

## 12. За викладачем: друга бібліотека — `blog_extras.py`

### 12.1. Що на екрані

```text
my_app/templatetags/
├── __init__.py
├── blog_extras.py     ← новий файл
└── my_tags.py
```

```python
from django import template
from my_app.models import Article

register = template.Library()


@register.filter()      # ← функції під ним ще немає
```

Це **не новий шаблон**, а **друга бібліотека** фільтрів/тегів — так
само, як `my_tags.py` (розділ 9). У шаблоні — `{% load blog_extras %}`.
Червона позначка на рядку 6 у PyCharm — тому що під декоратором ще
немає функції: перевірено, це `SyntaxError: invalid syntax`, і
**весь** модуль не імпортується (а з ним — кожен шаблон, де є
`{% load blog_extras %}`).

Навіщо кілька бібліотек: групувати за темою — `blog_extras` для статей,
`shop_tags` для магазину. Ім'я `<щось>_extras` — домовленість з
документації Django.

### 12.2. Перевірено прогоном

| Шаблон | Результат |
|---|---|
| `@register.filter` / `@register.filter()` | обидва варіанти працюють: `ПРИВІТ!`, `(привіт)` |
| `@register.filter(name='ua_price')` над `def price_ua` | `{{ 250\|ua_price }}` → `250 грн`; `{{ 250\|price_ua }}` → `Invalid filter: 'price_ua'` — у шаблоні **лише** ім'я з `name=` |
| `{% load my_tags blog_extras %}` — в обох є фільтр `shout` | `B:привіт` — **перемагає останній завантажений** |
| `{% load blog_extras my_tags %}` | `ПРИВІТ!` — порядок змінився, переміг інший |
| `{% load shout from my_tags %}` | лише один фільтр: `shout` працює, `paren` → `Invalid filter` |

**Висновки.**

- Дужки в `@register.filter()` не потрібні, але й не шкодять. Потрібні,
  коли передаєте параметри: `name=`, `is_safe=True`.
- Кілька бібліотек — один `{% load a b %}` через пробіл.
- **Однакові імена фільтрів у двох бібліотеках — тиха пастка:**
  помилки немає, просто працює той, хто завантажений **останнім**.
  Як MRO у класах (розділ 0.6) — тільки тут «перемагає правий».

---

### 12.3. «Щось не працює» — `blog_extras.py` викладача, розбір

Код з екрана:

```python
@register.filter(name='cut_words')
def cut_words(value, num_words=5):
    words = value.split()
    if len(words) > num_words:
        return " ".join(words[:num_words]) + "..."
    return value


@register.simple_tag
def total_articles_count():
    return Article.objects.count()


@register.inclusion_tag("my_app/components/latest_articles.html")   # ← рядок 20
```

Відтворено в `DjangoProject2` крок за кроком.

**Причина 1 — декоратор без функції (рядок 20).** Під
`@register.inclusion_tag(...)` ще немає `def`. Результат:

| Що | Результат |
|---|---|
| будь-який `{% load blog_extras %}` | `SyntaxError: invalid syntax (blog_extras.py, line 21)` |
| `{% load my_tags %}` — **інша**, справна бібліотека | **теж** `SyntaxError … blog_extras.py` |
| `python manage.py check` | падає з трейсом на `blog_extras.py` |

**Важно.** Django при старті шаблонного рушія імпортує **всі** файли з
усіх `templatetags/` разом. Одна зламана бібліотека валить **усі**
шаблони сайту, навіть ті, що її не завантажують. Помилка в
`blog_extras.py` → 500 на кожній сторінці.

**Причина 2 — шаблон компонента не там.** У дереві викладача папка
`components` лежить **прямо в `my_app/`** (поруч із `migrations`), а не
в `templates/`. Дописали функцію, поклали шаблон туди ж:

```text
{% latest_articles 2 %} → TemplateDoesNotExist: my_app/components/latest_articles.html
```

Шаблони Django шукає **лише** в `DIRS` (`templates/`) і в
`<застосунок>/templates/`. Правильно:

```text
templates/my_app/components/latest_articles.html       ← DIRS
або
my_app/templates/my_app/components/latest_articles.html ← APP_DIRS
```

Після переносу: `<ul><li>ggg</li></ul>`.

**Причина 3 (можлива) — сервер не перезапущено.** Новий файл у
`templatetags/` — нова бібліотека; список бібліотек збирається при
старті. Після створення `blog_extras.py` — зупинити й запустити
`runserver`.

### 12.4. Пастки в самому `cut_words` — перевірено

| Виклик | Код викладача | Після виправлення |
|---|---|---|
| `{{ text\|cut_words }}` (9 слів) | `Садок вишневий коло хати хрущі...` | те саме |
| `{{ text\|cut_words:3 }}` | `Садок вишневий коло...` | те саме |
| `{{ text\|cut_words:"3" }}` — у лапках | **`TypeError: '>' not supported between 'int' and 'SafeString'`** | `Садок вишневий коло...` |
| `{{ none\|cut_words }}` — поле `None` | **`AttributeError: 'NoneType' object has no attribute 'split'`** | порожньо |
| `{{ missing\|cut_words }}` — змінної немає | порожньо (Django не кличе фільтр для неіснуючої змінної з `''`) | порожньо |

Аргумент фільтра без лапок (`:3`) приходить числом, у лапках (`:"3"`) —
**рядком**. А `None` у полі з `blank=True, null=True` трапляється
постійно.

Виправлена версія (`DjangoProject2/my_app/templatetags/blog_extras.py`):

```python
@register.filter(name="cut_words")
def cut_words(value: str, num_words: int = 5) -> str:
    """Перші слова."""
    words = str(value or "").split()
    num_words = int(num_words)
    if len(words) > num_words:
        return " ".join(words[:num_words]) + "..."
    return " ".join(words)


@register.inclusion_tag("my_app/components/latest_articles.html")
def latest_articles(count: int = 5) -> dict[str, QuerySet]:
    """Останні статті."""
    articles = Article.objects.order_by("-created_at")[:count]
    return {"articles": articles}
```

`templates/my_app/components/latest_articles.html`:

```django
<ul>
    {% for article in articles %}
        <li>{{ article.title }}</li>
    {% endfor %}
</ul>
```

`check` — 0 проблем, `pycodestyle` — чисто, усі виклики з таблиці
працюють. `name='cut_words'` збігається з ім'ям функції — тоді
`name=` можна не писати.

Вбудований аналог — `{{ text|truncatewords:5 }}` (розділ 6.2): ставить
` …` і не падає на `None`. Свій `cut_words` має сенс лише якщо треба
інше закінчення.

### 12.5. Чек-лист «тег не працює»

1. Чи є `def` під **кожним** `@register…`? (`SyntaxError` валить усе)
2. Чи є `templatetags/__init__.py`?
3. Чи перезапущено `runserver` після нового файлу в `templatetags/`?
4. Чи є `{% load blog_extras %}` **у цьому** шаблоні, після `extends`?
5. Шаблон `inclusion_tag` — у `templates/…`, шлях від кореня `templates`?
6. Аргумент у лапках чи без? Чи може значення бути `None`?

---

### 11.6. Викладач дописав `site_settings`

```python
import datetime


def site_settings(request):
    return {
        'SITE_NAME': "My blog",
        'CURRENT_YEAR': datetime.datetime.now().year,
    }
```

Тепер **працює**: підказку PyCharm (`settings.SITE_NAME`) він не
прийняв, а написав назву рядком — імпорт `settings` і рядок у
`settings.py` не потрібні. І папку `components` викладач переніс у
`templates/my_app/components/` — причина 2 з розділу 12.3 усунена.

| | Викладач | У нас (`DjangoProject2`) |
|---|---|---|
| `SITE_NAME` | рядок у коді: `"My blog"` | `settings.SITE_NAME` з `settings.py` |
| рік | `datetime.datetime.now().year` | `datetime.date.today().year` (+ окремий `current_year` через `timezone.localdate()`) |

Обидва варіанти правильні. Різниця:

- рядок у коді — простіше, але щоб змінити назву, правимо **Python-файл**;
  `settings.SITE_NAME` — назва в одному місці з іншими налаштуваннями,
  можна різну для розробки й сервера;
- `datetime.datetime.now()` — час **комп'ютера-сервера** (без поясу);
  для року різниця з `timezone.localdate()` лише в ніч на 1 січня, якщо
  сервер в іншому поясі.

**Не забути:** процесор працює, лише якщо записаний у
`TEMPLATES → OPTIONS → context_processors` у `settings.py`
(`'my_app.context_processors.site_settings'`). Інакше
`{{ SITE_NAME }}` — мовчки порожньо (розділ 1.3, п. 3).

---

## 13. Усе разом — `index.html` викладача, як воно працює

### 13.1. Шаблон з екрана

`templates/index.html`:

```django
{% extends 'base.html' %}
{% load blog_extras %}
{% block content %}
Welcome to '{{ SITE_NAME }}!'

Total of articles: {% total_articles_count %}

    {{ article.title }}
    {{ article.content|cut_words:8 }}
    {% show_latest_articles 3 %}
{% endblock %}

{% block footer %}
    {{ CURRENT_YEAR }} {{ SITE_NAME }}
    All rights reserved.
{% endblock %}
```

На одній сторінці зібрано **все** з уроку:

| Рядок | Що це | Звідки береться | Розділ |
|---|---|---|---|
| `{% extends 'base.html' %}` | каркас сторінки | `templates/base.html` | 4 |
| `{% load blog_extras %}` | своя бібліотека | `my_app/templatetags/blog_extras.py` | 9, 12 |
| `{{ SITE_NAME }}`, `{{ CURRENT_YEAR }}` | змінні на **всіх** сторінках | context processor `site_settings` | 11 |
| `{% total_articles_count %}` | `simple_tag` — запит у базу | `blog_extras.py` | 9 |
| `{{ article.title }}` | змінна від **view** | контекст з `render(..., {"article": ...})` | 1 |
| `\|cut_words:8` | свій фільтр | `blog_extras.py` | 12 |
| `{% show_latest_articles 3 %}` | `inclusion_tag` — шматок HTML | `templates/my_app/components/latest_articles.html` | 9, 12 |
| `{% block footer %}` | заповнення дірки батька | `base.html` | 4 |

### 13.2. Прогін **як є** — що пропало мовчки

Повторено в `DjangoProject2`: `base.html` викладача (лише `title` і
`content`), `index.html` з екрана, view `blog_home_view` на `/blog/`
без контексту.

```html
<title></title>
<body>
Welcome to 'Мій сайт!'
Total of articles: 1
    <ul><li>ggg</li></ul>
</body>
```

Статус **200**, помилок **немає**, але зникли три речі:

| Що зникло | Чому | Правило |
|---|---|---|
| увесь підвал `{% block footer %}` | у `base.html` **немає** блоку `footer` — блок дитини без пари в батька мовчки викидається | 4.3, п. 4 |
| `{{ article.title }}`, `{{ article.content\|cut_words:8 }}` | змінної `article` **немає** в контексті — ні view, ні процесор її не поклали | 1.3, п. 3 |
| текст вкладки | `{% block title %}{% endblock %}` у батька порожній, дитина його не заповнила | 4.2 |

### 13.3. Виправлено — і запрацювало

**`templates/base.html`** — додано блок `footer` (+ `lang="uk"`,
назва вкладки за замовчуванням, CSS зі статики):

```django
{% load static %}
<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <title>{% block title %}{{ SITE_NAME }}{% endblock %}</title>
    <link href="{% static 'css/style.css' %}" rel="stylesheet">
</head>
<body>
{% block content %}{% endblock %}
<footer>
    {% block footer %}© {{ CURRENT_YEAR }} {{ SITE_NAME }}{% endblock %}
</footer>
</body>
</html>
```

**`my_app/views.py`** — view кладе `article`:

```python
def blog_home_view(request: HttpRequest) -> HttpResponse:
    """Головна блогу."""
    article = Article.objects.order_by("-created_at").first()
    return render(request, "index.html", {"article": article})
```

**`my_app/urls.py`**: `path('blog/', blog_home_view, name='blog_home')`.
У `blog_extras.py` функція `inclusion_tag` названа
`show_latest_articles` — як викликає викладач.

Результат `GET /blog/` (3 SQL-запити, `check` — 0 проблем):

```html
<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <title>Мій сайт</title>
    <link href="/static/css/style.css" rel="stylesheet">
</head>
<body>
Welcome to 'Мій сайт!'
Total of articles: 1
    ggg
    Крутая статья
    <ul>
        <li>ggg</li>
</ul>
<footer>
    2026 Мій сайт
    All rights reserved.
</footer>
</body>
</html>
```

`SITE_NAME` у нас «Мій сайт» (із `settings.py`), у викладача — «My
blog» (рядком у процесорі, 11.6).

### 13.4. Як збирається сторінка — по кроках

```text
GET /blog/
 1. urls.py → blog_home_view
 2. view: Article…first()                         → SQL №1
    render(request, "index.html", {"article": …})
 3. context processors (бо є request):
    user, messages, current_year, SITE_NAME, CURRENT_YEAR
 4. index.html: {% extends 'base.html' %} → вантажить каркас
 5. {% load blog_extras %} → фільтри й теги доступні
 6. блок content:
      {{ SITE_NAME }}               ← процесор
      {% total_articles_count %}    → SQL №2
      {{ article.title }}           ← view
      {{ …|cut_words:8 }}           ← фільтр
      {% show_latest_articles 3 %}  → SQL №3 + свій шаблончик
 7. блок footer → у дірку <footer> батька
 8. батьківський каркас + заповнені блоки = один HTML → браузер
 9. браузер окремо просить /static/css/style.css
```

Сервер: `python manage.py runserver 8013` → `http://127.0.0.1:8013/blog/`.

---

## 14. Завдання викладача — `base.html` + `about.html`

**Умова (груповий чат):**

1. Створіть базовий шаблон `base.html`, який містить загальну
   HTML-структуру, підключення стилів через `{% static %}` (спільне), а
   також блоки `{% block title %}` і `{% block content %}`.
2. Створіть сторінку `about.html`, яка успадковує `base.html`.
3. У View для цієї сторінки сформуйте словник контексту з ключами
   `name`, `profession`, `skills` (список рядків). Передайте його до
   шаблону і виведіть на сторінці за допомогою змінних та циклу
   `{% for %}`.

**Зроблено в `DjangoProject2`** (студентський стиль: без коментарів,
docstring 1–2 слова, анотації).

`templates/base.html` — вже створений у розділі 13.3: `{% load static
%}`, `<link href="{% static 'css/style.css' %}">`, блоки `title`,
`content` (+ `footer`).

`templates/about.html`:

```django
{% extends 'base.html' %}

{% block title %}Про мене{% endblock %}

{% block content %}
<div class="about">
    <h1>{{ name }}</h1>
    <p>Професія: {{ profession }}</p>

    <h2>Навички</h2>
    <ul>
        {% for skill in skills %}
            <li>{{ skill }}</li>
        {% empty %}
            <li>Навичок ще немає</li>
        {% endfor %}
    </ul>
</div>
{% endblock %}
```

`my_app/views.py`:

```python
def about_view(request: HttpRequest) -> HttpResponse:
    """Про мене."""
    context = {
        "name": "Ігор Мірошниченко",
        "profession": "Python-розробник",
        "skills": ["Python", "Django", "SQL", "HTML", "CSS"],
    }
    return render(request, "about.html", context)
```

`my_app/urls.py`: `path('about/', about_view, name='about')`.

`static/css/style.css` — додано `body`, `.about`, `.about h1`, `footer`.

**Перевірено:** `GET http://127.0.0.1:8013/about/` → `200`, вкладка
«Про мене», `<h1>Ігор Мірошниченко</h1>`, «Професія: Python-розробник»,
5 пунктів `<li>` з навичками, CSS `/static/css/style.css`, підвал
«© 2026 Мій сайт» з context processor. `manage.py check` — 0 проблем.

**Як пункти умови лягли на код:**

| Пункт | Де виконано |
|---|---|
| спільна HTML-структура | `base.html`: `<!DOCTYPE>`, `<head>`, `<body>` |
| стилі через `{% static %}` | `{% load static %}` + `<link href="{% static 'css/style.css' %}">` |
| блоки `title` і `content` | `{% block title %}`, `{% block content %}` у `base.html` |
| `about.html` успадковує | перший рядок `{% extends 'base.html' %}` |
| словник контексту у View | `context = {"name": …, "profession": …, "skills": [...]}` |
| змінні | `{{ name }}`, `{{ profession }}` |
| цикл | `{% for skill in skills %}` (+ `{% empty %}` на випадок порожнього списку) |

---

## 15. Завдання 2 — каталог товарів картками

**Умова (груповий чат, 21:18):** оформити каталог товарів або статей.

1. Передайте у шаблон список товарів, де кожен товар має поля: `title`,
   `description`, `price`, `is_on_sale` (булеве), `created_at` (дата).
2. За допомогою циклу виведіть товари у вигляді карток.
3. Застосуйте вбудовані фільтри: назву — у верхньому регістрі (`upper`);
   опис обріжте до 60 символів (`truncatechars`); дату створення
   відформатуйте у зручному вигляді (наприклад, `d.m.Y`).

Використовуйте `{% if / else %}`: якщо `is_on_sale` дорівнює `True`,
показуйте бейдж «Знижка!», в іншому разі — звичайну ціну.

**Зроблено в `DjangoProject2`.** Список — словники у view (без моделі й
міграцій: в умові «передайте у шаблон список»).

`my_app/views.py`:

```python
import datetime
from decimal import Decimal
…


def catalog_view(request: HttpRequest) -> HttpResponse:
    """Каталог товарів."""
    products = [
        {
            "title": "Ноутбук Lenovo IdeaPad 5",
            "description": "Легкий ноутбук з екраном 15.6 дюйма, процесором "
                           "Ryzen 7 та 16 ГБ оперативної пам'яті для роботи.",
            "price": Decimal("32999.00"),
            "is_on_sale": True,
            "created_at": datetime.date(2026, 9, 14),
        },
        …                     # ще 3 товари, 2 зі знижкою, 2 без
    ]
    return render(request, "catalog.html", {"products": products})
```

`templates/catalog.html`:

```django
{% extends 'base.html' %}

{% block title %}Каталог{% endblock %}

{% block content %}
<h1>Каталог товарів</h1>

<div class="cards">
    {% for product in products %}
        <div class="card">
            <h3>{{ product.title|upper }}</h3>
            <p>{{ product.description|truncatechars:60 }}</p>
            <p class="date">Додано: {{ product.created_at|date:"d.m.Y" }}</p>
            {% if product.is_on_sale %}
                <span class="badge">Знижка!</span>
                <p class="price sale">{{ product.price }} грн</p>
            {% else %}
                <p class="price">{{ product.price }} грн</p>
            {% endif %}
        </div>
    {% empty %}
        <p>Товарів немає</p>
    {% endfor %}
</div>
{% endblock %}
```

`my_app/urls.py`: `path('catalog/', catalog_view, name='catalog')`.
`static/css/style.css`: `.cards` (flex у рядок з переносом), `.card`
(рамка, тінь, 260px), `.badge` (червона «пігулка»), `.price.sale`.

**Перевірено:** `GET /catalog/` → `200`, 4 картки:

| Товар | `\|upper` | `\|truncatechars:60` | `\|date:"d.m.Y"` | `if` |
|---|---|---|---|---|
| ноутбук | `НОУТБУК LENOVO IDEAPAD 5` | `…процесором Ryzen 7 та …` (обрізано) | `14.09.2026` | **Знижка!** + `32999,00 грн` червоним |
| клавіатура | `МЕХАНІЧНА КЛАВІАТУРА` | повністю (коротший за 60) | `28.09.2026` | `2450,00 грн` |
| монітор | `МОНІТОР DELL 27` | обрізано | `01.10.2026` | **Знижка!** + `11800,00 грн` |
| миша | `БЕЗДРОТОВА МИША` | обрізано | `03.08.2026` | `690,00 грн` |

`check` — 0 проблем, `pyflakes` — чисто.

**Що варто помітити.**

- `truncatechars:60` рахує **разом з `…`**: виходить 59 символів тексту +
  `…`. Короткий опис не чіпає.
- Ціна `32999,00` — **з комою**: це локалізація `LANGUAGE_CODE = 'uk'`
  для `Decimal`. Хочете крапку чи пробіли між тисячами —
  `{{ product.price|floatformat:2 }}` або `humanize`/`intcomma` (розділ 5.3).
- У словниках доступ через крапку — `product.title`, так само як до
  поля моделі (розділ 1.3, п. 6). Тому шаблон **не зміниться**, якщо
  потім замінити список словників на `Product.objects.all()`.
- `created_at` — `datetime.date`, тож у форматі **не можна** `H:i`
  (розділ 5.4: `TypeError`).
- Бейдж і ціна при знижці — разом: товар без ціни в каталозі виглядав би
  дивно; в умові «в іншому разі — звичайну ціну», тож у гілці `else` —
  ціна без виділення.

---
