# Урок 32 — CI/CD: автоматизація розробки

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 31 — Веб-роутинг, NGINX та моніторинг

### 0.1. Що було

```
WSGI                 def application(environ, start_response) — домовленість «сервер ↔ Python»
ASGI                 async def app(scope, receive, send) — те саме, але асинхронно (WebSocket, довгі з'єднання)
схема продакшну      браузер → nginx :80/:443 → gunicorn :8000 → Django → (помилка) → Sentry
nginx                роутинг за адресою (location), статика з диска, HTTPS, таймаути, балансування
location / proxy_pass   «цей шлях — на цей порт»; location /static/ + alias — «ці файли — з цієї папки»
nginx.exe -t / -s reload   спочатку перевірити конфіг, потім перечитати без зупинки
urls.py              path(...), include(...), app_name + name= → reverse() / resolve()
APPEND_SLASH         /products → 301 на /products/; /products/2 без слеша в шаблоні → 404
STATIC_ROOT          куди collectstatic складає всю статику для nginx
middleware           обгортка навколо кожного запиту — місце для логів, часу відповіді, моніторингу
Sentry               ловить необроблені винятки (500) і шле на sentry.io; DSN — у змінну середовища
health-check         GET /health/ → 200 / 503; метрики, дашборди, алерти
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| nginx і Python | nginx не знає Django: лише «файл з диска» або «передати далі» |
| `location` і `include` | одна ідея на двох рівнях: префікс адреси → хто обробляє |
| Статика на проді | роздає nginx: `collectstatic` + `STATIC_ROOT` + `alias` — без будь-чого з трьох сайт без CSS |
| Конфіг | перед `reload` — завжди `-t` |
| Шляхи | у конфігах абсолютні; відносні залежать від поточної папки |
| Sentry | бачить лише те, що «вилетіло» з в'юхи (500); 404 — не помилка |
| Секрети | DSN, паролі, ключі — у змінні середовища, **не в git** |
| Версії | `send_default_pii` зламав старт у sentry-sdk 3.0 → у `requirements.txt` фіксувати межі (`<4.0`) |

### 0.3. Питання для самоперевірки

1. Чим WSGI-застосунок відрізняється від ASGI? Коли потрібен саме ASGI?
2. Запит `GET /static/css/style.css` — хто його обробляє на проді:
   nginx чи Django? А `GET /products/2/`?
3. Чому після правки `nginx.conf` спочатку `nginx -t`, а лише потім
   `nginx -s reload`? Що буде, якщо конфіг зламаний і зробити reload?
4. Навіщо `app_name` і `name=` у `urls.py`, якщо можна написати адресу
   рядком у шаблоні?
5. Сторінка повернула 404. Чи прийде подія в Sentry? А якщо в'юха
   впала з `ZeroDivisionError`?
6. Чому DSN Sentry не можна просто вписати в `settings.py` і закомітити?
7. Ви оновили `sentry-sdk` з 2.x до 3.0 — і сайт не стартує. Як можна
   було дізнатися про це **до** того, як зламався прод?
   (Відповідь: запускати тести й перевірки **автоматично** на кожен
   коміт — ось тема уроку.)

### 0.4. Місток до уроку 32 — «хто перевіряє і викладає код»

Усе, що ми робили досі, — **руками**: запустити `pytest`, подивитись
на PEP 8, зібрати Docker-образ, скопіювати на сервер, `collectstatic`,
`migrate`, перезапустити gunicorn, `nginx -t && reload`. Кожен крок
можна забути або зробити не в тому порядку.

**CI/CD** — це конвеєр, який робить ці кроки **сам** на кожен `git push`:

```
розробник ──git push──► GitHub / GitLab / Gitea
                              │
                              ▼
               ┌──────── CI (Continuous Integration) ────────┐
               │ 1. взяти код (checkout)                       │
               │ 2. поставити Python і залежності              │
               │ 3. лінтер (flake8 / ruff) — PEP 8, помилки    │
               │ 4. тести (pytest / manage.py test)            │
               │ 5. зібрати Docker-образ                       │
               └──────────────┬──────────────────────────────┘
                     усе зелене?│  ні → ❌ червоний хрестик, мердж заборонено
                              ▼
               ┌──────── CD (Continuous Delivery / Deployment) ┐
               │ 6. викласти образ на сервер                   │
               │ 7. migrate, collectstatic                     │
               │ 8. перезапустити сервіси                      │
               │ 9. перевірити /health/ → 200                  │
               └───────────────────────────────────────────────┘
```

| Термін | Що означає |
|---|---|
| **CI** — Continuous Integration | кожен коміт автоматично збирається і проходить тести; зламане видно одразу, а не через тиждень |
| **CD** — Continuous **Delivery** | після CI збірка **готова** до викладки, але кнопку «в прод» тисне людина |
| **CD** — Continuous **Deployment** | викладка в прод теж автоматична — без людини |
| **pipeline** (конвеєр) | послідовність кроків від коміту до проду |
| **job / step** | окрема задача конвеєра / один крок у ній |
| **runner** | машина, яка виконує кроки (сервер GitHub або свій) |
| **artifact** | результат збірки: образ, архів, звіт тестів |
| **secrets** | паролі й ключі для конвеєра — зберігаються в налаштуваннях репозиторію, не в коді |

Інструменти: **GitHub Actions** (файли `.github/workflows/*.yml`),
GitLab CI (`.gitlab-ci.yml`), Jenkins, Gitea Actions (сумісні з GitHub).

Зв'язок з попередніми уроками:

| Звідки | Що з цього стає кроком конвеєра |
|---|---|
| урок 24 (pytest) | `pytest` — серце CI: без тестів конвеєру нічого перевіряти |
| урок 18–19 (Docker, Compose) | `docker build` / `docker compose up -d` — збірка і викладка |
| урок 31 (nginx, Sentry) | `collectstatic`, `nginx -t && reload`, перевірка `/health/`, DSN як secret |
| PEP 8 | `flake8` / `ruff check` — лінтер падає раніше, ніж викладач зауважить |

### 0.5. Як у 1С

| CI/CD | 1С |
|---|---|
| git-репозиторій | **хранилище конфігурації** (або EDT + git) |
| `git push` | «Поместить в хранилище» |
| CI: тести на кожен коміт | Vanessa-Automation / xUnitFor1C / СППР, запуск після поміщення в хранилище |
| лінтер (flake8, ruff) | **АПК** (автоматизована перевірка конфігурацій), BSL Language Server, «Проверка конфигурации» (CheckConfig) |
| збірка артефакту | вивантаження `.cf` / `.cfu` з хранилища |
| CD: викладка | оновлення робочої бази з `.cf` (пакетний режим конфігуратора `/UpdateDBCfg`) |
| runner | сервер, на якому за розкладом крутиться скрипт оновлення (наприклад `deploy.ps1`) |
| secrets | пароль користувача бази для пакетного режиму — у сховищі паролів, не в скрипті |
| Continuous Delivery | «готове до перенесення», а переносить людина — як партія в КІС |

Відмінність: у 1С оновлення бази часто вимагає монопольного режиму
(вигнати користувачів), тому «автоматично на кожен коміт у прод» майже
не роблять — це **Delivery**, не **Deployment**. У веб-застосунку
Django новий контейнер піднімається поруч зі старим, і викладка може
бути без зупинки.

### 0.6. Continuous Delivery vs Continuous Deployment (питання на занятті)

Обидва — «CD», і обидва йдуть **після** CI (лінтер + тести + збірка
зелені). Різниця **одна**: хто вирішує, що нова версія йде в прод.

```
                CI                    Delivery                       Deployment
коміт ─► лінтер, тести, збірка ─► образ готовий, лежить на staging ─► прод
                                        │
            Continuous Delivery:        └─ людина тисне «Deploy» (кнопка, approve, тег)
            Continuous Deployment:      └─ ніхто не тисне — пішло саме
```

| | Continuous **Delivery** | Continuous **Deployment** |
|---|---|---|
| В прод іде | **за рішенням людини** (кнопка, approve, тег `v1.2`) | **кожен** коміт у `main`, що пройшов перевірки |
| Остання перевірка | людина: QA, замовник, «не в п'ятницю ввечері» | лише автоматика: тести, health-check |
| Коли в прод | коли вирішили (раз на день / тиждень / спринт) | через хвилини після мерджу |
| Чого вимагає | добрі тести + staging | **дуже** добрі тести, моніторинг (Sentry, метрики), швидкий відкат, feature flags |
| Ризик | менший: людина може зупинити | помилка в тестах = помилка в проді за хвилини |
| Де типово | банки, 1С/ERP, мобільні застосунки (App Store все одно перевіряє), бази з міграціями | SaaS, вебсервіси, сайти (Netflix, GitHub, Amazon — десятки викладок на день) |

Головне: **у Delivery прод-викладка ЗАВЖДИ можлива** (артефакт
готовий і перевірений) — але це бізнес-рішення. **У Deployment вона
просто відбувається.** Deployment = Delivery мінус кнопка.

У GitHub Actions різниця — буквально кілька рядків:

```yaml
jobs:
  deploy:
    needs: test                 # спершу CI
    runs-on: ubuntu-latest
    environment: production     # у налаштуваннях environment можна
                                # увімкнути "Required reviewers" → Delivery;
                                # без reviewers → Deployment
```

Або Delivery через ручний запуск: `on: workflow_dispatch` — кнопка
«Run workflow» на GitHub.

Як у 1С: розробник поміщає в хранилище → вночі робот збирає `.cf`,
ганяє тести й АПК → **готовий `.cf`** = Delivery. Оновлення робочої
бази — коли адміністратор вибере вікно (монопольний режим, без
користувачів). Автоматичне оновлення робочої бази на кожне поміщення
в хранилище = Deployment — у 1С майже не роблять: оновлення вимагає
виключного доступу, а реструктуризація великої бази йде годинами.

### 0.7. А в наших робочих застосунках це є? (питання на занятті)

Розібрали робочі проєкти (`unified-server`, `instructions`,
`rag-api`, `excel-svc` та ін. на сервері ai). Що є:

```
зараз:  розробник ─ git push ─► Gitea ─ (тиша) ...
        розробник ─ ssh на сервер ─► deploy.sh ─► git fetch + reset --hard
                                                ─► docker compose build
                                                ─► docker compose up -d
                                                ─► curl /ready (до 30 спроб)
```

| Крок конвеєра | Є? | Як зараз |
|---|---|---|
| git-сервер | ✅ | Gitea на сервері ai |
| тести | ⚠️ є, але **вручну** | `apps/*/tests`, `stats-test-db` — запускає розробник, якщо не забув |
| лінтер | ❌ | — |
| збірка образу | ✅ скриптом | `docker compose build` у `deploy.sh` |
| викладка | ✅ скриптом | `docker compose up -d` |
| health-check після викладки | ✅ | `curl /ready` у `deploy.sh` |
| **запуск на кожен push** | ❌ | `deploy.sh` запускає людина через SSH |

Висновок: **CD-половина автоматизована скриптом, але CI немає.**
Це «скриптова викладка» з ручним запуском — по суті Delivery, тільки
без головного: ніщо не перевіряє код **до** того, як він поїде на
сервер. Тест, який упав, ніхто не побачить, якщо його не запустити.

Як дотягнути до справжнього CI/CD без нових сервісів:

1. **Gitea Actions** — вбудовані в Gitea, синтаксис як у GitHub
   Actions (`.gitea/workflows/*.yml`). Потрібен лише `act_runner`
   (контейнер на тому ж сервері).
2. Workflow на кожен push: `ruff check` + `pytest` → червоний/зелений
   статус біля коміту.
3. Job `deploy` з `needs: test` — викликає той самий `deploy.sh`.
   Ручний запуск (`workflow_dispatch`) = Delivery; автоматично після
   зелених тестів у `main` = Deployment.
4. Токени й паролі — у Secrets репозиторію, не у файлах.

Як у 1С: це як мати готовий скрипт оновлення бази, але запускати його
руками і без «Проверки конфигурации» перед ним.

---

## 1. Схема конвеєра CI/CD (схема викладача, Paint, 20:14)

```
dev                 розробник пише код у своїй гілці
 │
 ▼
git push            код іде на GitHub / GitLab / Gitea — це тригер конвеєра
 │
 ▼
Auto tests          ┐
 │                  │
 ▼                  │  CI — Continuous Integration
Linting             │  (перевірки: впало щось — далі не йдемо)
 │                  │
 ▼                  │
docker image        ┘  збірка артефакту: docker build -t app:<версія> .
 │
 ▼
docker reg.         docker push у реєстр образів (Docker Hub, GHCR, GitLab Registry, свій)
 │
 ▼
manual appr.        ручне підтвердження: людина тисне «так, у прод»
 │
 ▼
Prod depl.          сервер тягне образ з реєстру і запускає: docker pull + up -d
```

### 1.1. Кроки — що і навіщо

| # | Крок | Що відбувається | Навіщо |
|---|---|---|---|
| 1 | **dev** | розробка локально, у своїй гілці | — |
| 2 | **git push** | код потрапляє на git-сервер | **тригер**: сервер бачить новий коміт і запускає конвеєр сам |
| 3 | **Auto tests** | `pytest` / `manage.py test` на чистій машині (runner) | зламане видно одразу; «у мене працює» не рахується — перевіряє чиста машина |
| 4 | **Linting** | `flake8` / `ruff check` (PEP 8, невикористані імпорти, синтаксис) | однаковий стиль і дрібні помилки без участі людини |
| 5 | **docker image** | `docker build` — код + Python + залежності в один образ | **те саме**, що перевірили, — те й поїде в прод (без «а на сервері інша версія пакета») |
| 6 | **docker reg.** | `docker push` у **реєстр** (registry) з тегом версії | склад готових образів: сервер бере звідти; є історія версій → відкат = запустити попередній тег |
| 7 | **manual appr.** | людина підтверджує (approve, кнопка) | остання перевірка: час, QA, замовник |
| 8 | **Prod depl.** | на сервері `docker pull` + `docker compose up -d`, далі `/health/` | новий код у роботі |

### 1.2. Головне в схемі

- **Крок 7 `manual approval` = це Continuous Delivery** (розділ 0.6).
  Прибрати його — і та сама схема стане Continuous Deployment.
- **Будь-який червоний крок зупиняє конвеєр.** Тести впали — образ не
  збирається, у реєстр нічого не йде, у прод — тим більше.
- **Новий термін — Docker registry**. Досі (уроки 18–19) образ
  збирали **на тій самій машині**, де запускали. У конвеєрі збирає
  runner, а запускає сервер → між ними потрібен «склад» образів.
  Тег — версія: `app:1.4.2` або `app:<sha коміту>`.
- **Порядок тести → лінтер** — як у викладача. На практиці лінтер
  частіше ставлять **першим**: він працює секунди, а тести — хвилини;
  нема сенсу чекати тести, якщо в коді синтаксична помилка. Або
  запускають обидва паралельно.

### 1.3. Порівняння з нашим `deploy.sh` (розділ 0.7)

| Крок схеми | У нас |
|---|---|
| Auto tests, Linting | ❌ немає |
| docker image | збирається **на самому сервері** (`docker compose build`) |
| docker reg. | ❌ немає — образ одразу запускається там, де зібраний |
| manual appr. | людина сама заходить по SSH і запускає скрипт |
| Prod depl. | ✅ `up -d` + перевірка `/ready` |

### 1.4. Як у 1С

| Схема | 1С |
|---|---|
| dev | розробка в конфігураторі / своїй базі розробника |
| git push | «Поместить в хранилище» |
| Auto tests | Vanessa-Automation / xUnitFor1C |
| Linting | АПК, BSL Language Server, «Проверка конфигурации» |
| docker image | вивантажений `.cf` / `.cfu` |
| docker reg. | папка з версіями `.cf` (архів релізів) |
| manual appr. | адміністратор вибирає вікно оновлення |
| Prod depl. | оновлення робочої бази: `/UpdateDBCfg` |

### 1.5. QA і QC — що це і де вони в конвеєрі (питання на занятті)

| | **QA** — Quality Assurance (забезпечення якості) | **QC** — Quality Control (контроль якості) |
|---|---|---|
| Питання | «як **зробити**, щоб помилок не було?» | «чи **є** помилки в цій версії?» |
| Дивиться на | **процес** розробки | **продукт** (конкретну збірку) |
| Коли | постійно, **до** і під час розробки | **після** того, як збірку зроблено |
| Приклади | правила code review, PEP 8, «без тестів не мерджимо», сам конвеєр CI/CD, Definition of Done | запуск тестів, ручне тестування тестувальником, перевірка на staging, приймання замовником |
| Результат | менше помилок у майбутньому | знайдені помилки в цій версії |

Коротко: **QA запобігає, QC знаходить.** QC — частина QA.

У схемі викладача (розділ 1):

```
dev ─► git push ─► Auto tests ─► Linting ─► image ─► reg. ─► manual appr. ─► Prod
                   └──── QC автоматичний ────┘               └ QC ручний ┘
└──────────────── QA: сам факт, що конвеєр є і його не можна обійти ─────────────┘
```

- `Auto tests`, `Linting` — **автоматичний QC** (перевіряють цей коміт).
- `manual approval` — часто тут **ручний QC**: тестувальник (у
  командах його посада теж називається «QA», звідси плутанина)
  проганяє збірку на staging і дає «ок».
- Правило «в прод тільки через конвеєр, зелені тести обов'язкові» —
  це вже **QA**: процес, який не пускає погане далі.

Як у 1С: «Проверка конфигурации» і прогін Vanessa перед оновленням
— QC; регламент «без перевірки в тестовій базі в робочу не
переносимо», стандарти розробки 1С (its.1c.ru/db/v8std) — QA.

---

## 2. Етапи конвеєра — 7 стадій (схема викладача, Paint, 20:21)

```
1) Source    ─► 2) Build ─► 3) Test ─► 4) QC ─► 5) Package ─► 6) Release ─► 7) Deploy
   код у git      зібрати     тести     якість    упакувати      версія        у прод
```

Це та сама схема з розділу 1, але **за стадіями**, а не за
інструментами. Такий поділ — загальноприйнятий: він однаковий для
будь-якої мови і будь-якого CI (GitHub Actions, GitLab CI, Jenkins).

### 2.1. Стадії — що і навіщо

| # | Стадія | Що відбувається | Для Python / Django | Вхід → вихід |
|---|---|---|---|---|
| 1 | **Source** | конвеєр забирає код з git (тригер — push / merge request) | `actions/checkout`, `git clone` | коміт → робоча копія коду |
| 2 | **Build** | підготувати код до запуску | Python не компілюється → «збірка» = поставити Python потрібної версії і `pip install -r requirements.txt`; у Java/C#/Go — компіляція | код → код, що запускається |
| 3 | **Test** | автоматичні тести | `pytest`, `manage.py test` (unit, інтеграційні) | збірка → «тести зелені» |
| 4 | **QC** | контроль якості коду (розділ 1.5) | лінтер `ruff`/`flake8`, покриття тестами `coverage`, перевірка безпеки `bandit`/`pip-audit`, `manage.py check --deploy` | → «якість у нормі» або стоп |
| 5 | **Package** | упакувати в **артефакт** — одну річ, яку можна викласти | `docker build` (образ) або `python -m build` (`.whl`) | код → образ / архів |
| 6 | **Release** | дати артефакту **версію** і покласти на склад | тег `v1.4.2` у git, `docker push app:1.4.2` у registry, release notes (що змінилось) | артефакт → версія в реєстрі |
| 7 | **Deploy** | викласти версію в середовище | `docker pull` + `docker compose up -d`, `migrate`, `collectstatic`, `/health/` | версія → працює в проді |

### 2.2. Зіставлення з першою схемою (розділ 1)

| Стадія (розділ 2) | Крок (розділ 1) |
|---|---|
| 1 Source | dev → git push |
| 2 Build | — (у першій схемі не намальовано; ховається в Auto tests: щоб запустити тести, треба поставити залежності) |
| 3 Test | Auto tests |
| 4 QC | Linting |
| 5 Package | docker image |
| 6 Release | docker reg. |
| 7 Deploy | manual appr. → Prod depl. |

### 2.3. Що важливо

- **Build ≠ Package.** Build — «щоб запускалось і тестувалось»
  (на runner'і). Package — «щоб можна було віднести на сервер»
  (один файл/образ). У Docker-світі вони часто зливаються в один
  `docker build`, тоді тести запускають **усередині** образу.
- **Release ≠ Deploy.** Release — версія **існує** і готова
  (`app:1.4.2` у реєстрі). Deploy — версія **працює** на сервері.
  Одну й ту саму release можна задеплоїти на staging, потім на прод,
  а при проблемах — передеплоїти попередню (відкат).
- **Ручне підтвердження** (manual approval) зазвичай стоїть
  **між Release і Deploy** — це Continuous Delivery (розділ 0.6).
- **Ранні стадії — швидкі й дешеві, пізні — довгі й дорогі.** Тому
  помилку краще впіймати на 3–4, ніж на 7.

### 2.4. Як у 1С

| Стадія | 1С |
|---|---|
| Source | хранилище конфігурації |
| Build | отримати конфігурацію з хранилища в збірочну базу |
| Test | Vanessa-Automation / xUnitFor1C |
| QC | АПК, BSL LS, «Проверка конфигурации» (CheckConfig) |
| Package | вивантажити `.cf` / файл оновлення `.cfu` |
| Release | номер версії у властивостях конфігурації (`2.4.1.15`), опис змін |
| Deploy | оновлення робочої бази (`/UpdateDBCfg`) |

---

## 3. Workflow — опис конвеєра у файлі (GitHub Actions)

**Workflow** (робочий процес) — це конвеєр з розділів 1–2, записаний
**у файлі YAML** всередині репозиторію. GitHub сам знаходить такі
файли і виконує їх.

```
my_project/
├── .github/
│   └── workflows/
│       ├── ci.yml          ← один файл = один workflow
│       └── deploy.yml      ← їх може бути кілька
├── manage.py
└── requirements.txt
```

Workflow — у git, поруч із кодом → змінюється через коміт, видно
історію, у кожній гілці може бути свій.

### 3.1. Ієрархія: workflow → job → step

```
workflow  (файл ci.yml)          «весь конвеєр»
 ├─ on:   коли запускати          push, pull_request, вручну, за розкладом
 └─ jobs:
     ├─ job "test"                 окрема віртуальна машина (runner)
     │   ├─ step 1  checkout       ┐
     │   ├─ step 2  setup python   │ кроки виконуються по черзі
     │   ├─ step 3  pip install    │ на одній машині
     │   └─ step 4  pytest         ┘
     └─ job "build"  needs: test   запуститься лише якщо test зелений
         └─ ...
```

| Рівень | Що це | Як у розділі 2 |
|---|---|---|
| **workflow** | весь файл, увесь конвеєр | 1–7 разом |
| **event / trigger** (`on:`) | що запускає | 1 Source (push) |
| **job** | група кроків на **окремій** машині; jobs за замовчуванням ідуть **паралельно** | Test, QC, Package... |
| **step** | одна команда (`run:`) або готова дія (`uses:`) | `pip install`, `pytest` |
| **action** (`uses:`) | готовий крок з маркетплейсу: `actions/checkout@v4`, `actions/setup-python@v5` | — |
| **runner** (`runs-on:`) | машина, де виконується job: `ubuntu-latest` або свій сервер | — |
| `needs:` | залежність: job чекає інший | стрілки на схемі |

### 3.2. Приклад: CI для Django-проєкту

`.github/workflows/ci.yml`:

```yaml
name: CI                              # назва у вкладці Actions

on:                                   # 1) Source — тригери
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest            # чиста машина GitHub
    steps:
      - uses: actions/checkout@v4     # забрати код

      - uses: actions/setup-python@v5 # 2) Build — Python потрібної версії
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: pip install -r requirements.txt ruff

      - name: Lint                    # 4) QC
        run: ruff check .

      - name: Tests                   # 3) Test
        run: python manage.py test
        env:
          SECRET_KEY: ${{ secrets.DJANGO_SECRET_KEY }}   # секрет із налаштувань репо

  docker:                             # 5) Package + 6) Release
    needs: test                       # тільки якщо test зелений
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t ghcr.io/${{ github.repository }}:${{ github.sha }} .
      # далі: docker login + docker push у реєстр
```

Що бачить розробник: вкладка **Actions** на GitHub → список запусків,
біля коміту ✅ або ❌, у pull request — «All checks have passed» або
кнопка Merge заблокована.

### 3.3. Ловушки YAML

- **Відступи — пробілами**, як у Python; табуляція — помилка.
- `on:` — ключ, а не «увімкнено»; `branches: [main]` — список.
- Секрети — тільки `${{ secrets.ІМ'Я }}`, значення задаються в
  Settings → Secrets and variables → Actions. У файлі — **ніколи**.
- Кожен job — **нова чиста машина**: що поставили в job `test`, того
  нема в job `docker` (тому там знову `checkout`).

### 3.4. Інші системи — та сама ідея

| Система | Файл workflow |
|---|---|
| GitHub Actions | `.github/workflows/*.yml` |
| Gitea Actions | `.gitea/workflows/*.yml` (синтаксис GitHub) |
| GitLab CI | `.gitlab-ci.yml` (`stages:`, `script:`) |
| Jenkins | `Jenkinsfile` (Groovy) |

### 3.5. Як у 1С

| Workflow | 1С |
|---|---|
| файл `ci.yml` | скрипт збірки (наприклад `deploy.ps1`, vanessa-runner `env.json`) |
| `on: push` | регламентне завдання / обробник «після поміщення в хранилище» |
| job / step | етапи скрипта: отримати з хранилища → перевірити → вивантажити `.cf` |
| `secrets.*` | пароль адміністратора бази зі сховища паролів, не в скрипті |
| `needs: test` | «оновлювати, лише якщо CheckConfig без помилок» |

---

## 4. GitHub Actions — платформа

**GitHub Actions** — вбудований у GitHub сервіс CI/CD. Нічого
ставити не треба: поклали `.github/workflows/*.yml` у репозиторій
(розділ 3) → GitHub сам виконує його на своїх машинах.

### 4.1. З чого складається

| Частина | Що це |
|---|---|
| **вкладка Actions** | у репозиторії на github.com: список запусків, логи кожного кроку, кнопка «Re-run», «Run workflow» |
| **workflow** | YAML-файл з описом конвеєра (розділ 3) |
| **runner** | машина, що виконує job: **GitHub-hosted** (`ubuntu-latest`, `windows-latest`, `macos-latest` — чиста ВМ на кожен job) або **self-hosted** (свій сервер з агентом) |
| **Marketplace** | тисячі готових actions: `actions/checkout`, `actions/setup-python`, `docker/build-push-action`, `actions/cache`... |
| **Secrets / Variables** | Settings → Secrets and variables → Actions; у логах значення маскуються `***` |
| **Environments** | `staging`, `production` з правилами: Required reviewers (= manual approval), лише з гілки `main` |
| **Artifacts** | файли, які job зберігає після себе: звіт покриття, зібраний `.whl` (`actions/upload-artifact`) |
| **GHCR** | `ghcr.io` — реєстр Docker-образів GitHub (docker reg. зі схеми розділу 1) |

### 4.2. Тригери (`on:`)

```yaml
on:
  push:                    # коміт у гілку
    branches: [main]
  pull_request:            # відкрили / оновили PR
  workflow_dispatch:       # кнопка «Run workflow» — ручний запуск
  schedule:
    - cron: '0 3 * * *'    # щодня о 03:00 UTC (нічна збірка)
  release:
    types: [published]     # опублікували реліз
```

### 4.3. Корисні можливості

**Матриця** — той самий job на кількох версіях одночасно:

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.11', '3.12', '3.13']
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: pip                  # кеш пакетів — повторний запуск швидший
      - run: pip install -r requirements.txt
      - run: pytest
```

→ 3 паралельні job'и. Саме так ловиться проблема «на 3.12 працює, на
3.13 — ні» (як sentry-sdk 2.x → 3.0 в уроці 31).

**Сервіси** — БД для тестів поруч із job'ом:

```yaml
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_PASSWORD: ${{ secrets.TEST_DB_PASSWORD }}
        ports: ['5432:5432']
```

**Бейдж** у README — зелений/червоний значок останнього запуску:

```markdown
![CI](https://github.com/<owner>/<repo>/actions/workflows/ci.yml/badge.svg)
```

**Захист гілки** (Settings → Branches → Branch protection): «Require
status checks to pass» — кнопка Merge у PR неактивна, поки CI червоний.
Ось тут CI стає **QA** (розділ 1.5): обійти перевірку неможливо.

### 4.4. Ліміти й вартість

- Публічні репозиторії — безкоштовно без ліміту хвилин на GitHub-hosted runner'ах.
- Приватні — є безкоштовні хвилини на місяць (залежать від тарифу), Windows і macOS рахуються дорожче за Linux.
- Self-hosted runner — хвилини не рахуються, машина ваша.

### 4.5. Як працює запуск — по кроках

```
git push ─► GitHub бачить .github/workflows/ci.yml з on: push
         ─► ставить job у чергу ─► вільний runner бере job
         ─► чиста ВМ: checkout → setup-python → pip → ruff → pytest
         ─► кожен step: exit code 0 → далі; ≠ 0 → job червоний, решта step пропущені
         ─► статус ✅/❌ біля коміту, у PR, на бейджі; лист автору при падінні
```

### 4.6. Як у 1С

| GitHub Actions | 1С |
|---|---|
| вкладка Actions з логами | журнал виконання регламентних завдань / лог скрипта збірки |
| GitHub-hosted runner | — (у 1С свій сервер збірки обов'язковий: потрібна платформа й ліцензія) |
| self-hosted runner | сервер, де стоїть платформа 1С і крутиться скрипт оновлення |
| matrix за версіями Python | перевірка конфігурації на кількох версіях платформи (8.3.24 / 8.3.27) |
| Branch protection | заборона поміщати в хранилище без перевірки (регламент) |
| Marketplace actions | готові інструменти спільноти: vanessa-runner, OneScript-бібліотеки |

---

## 5. Практика: проєкт `ci_cd_demo` (викладач, 20:37)

Новий маленький проєкт — калькулятор із тестами. На ньому далі
будуватимемо workflow GitHub Actions: код простий навмисно, щоб
фокус був на конвеєрі, а не на Django.

У нас: `Урок 32/практика/ci_cd_demo`, свій `.venv` на **Python 3.11**
(як у викладача: 3.11.9; у нас 3.11.15), `pytest 8.3.5`.

### 5.1. Структура

```
ci_cd_demo/
├── .venv/                 # віртуальне оточення (не в git)
├── calculator/
│   ├── __init__.py        # порожній — робить папку пакетом
│   └── operations.py      # add, subtract, multiply, divide
├── tests/
│   ├── __init__.py
│   └── test_operations.py
├── .gitignore
└── requirements.txt
```

### 5.2. `requirements.txt`

```
pytest==8.3.5
```

Версія **зафіксована** (`==`) — runner у CI поставить рівно те, що й
у вас локально (урок 31: несподіване оновлення sentry-sdk зламало
старт).

### 5.3. `calculator/operations.py`

Код викладача (скриншот 20:53; спершу відновлювали з тестів — у
викладача ще й анотації типів і інший текст помилки):

```python
def add(a: int, b: int) -> int:
    return a + b


def subtract(a: int, b: int) -> int:
    return a - b


def multiply(a: int, b: int) -> int:
    return a * b


def divide(a: float, b: float) -> float:
    if b == 0:
        raise ValueError("Division by zero")

    return a / b
```

Сірі написи в PyCharm поруч із функціями — `2 usages` (скільки разів
викликається в проєкті) і `testuser` (автор рядка з git — так звана
inline-анотація git blame). У коді їх нема.

### 5.4. `tests/test_operations.py`

Рядки 13–23 — зі скриншоту, рядки 1–10 відновлено (не видно, але
`collected 4 items` і назви тестів у виводі їх підтверджують):

```python
import pytest
from calculator.operations import add, subtract, multiply, divide


def test_add():
    assert add(10, 5) == 15


def test_subtract():
    assert subtract(10, 5) == 5


def test_multiply():
    assert multiply(10, 5) == 50


def test_divide():
    assert divide(10, 5) == 0.5


def test_divide():
    with pytest.raises(ValueError):
        divide(10, 0)
```

### 5.5. Запуск

```powershell
pip install -r requirements.txt
pytest -v
```

```
collected 4 items

tests/test_operations.py::test_add PASSED                [ 25%]
tests/test_operations.py::test_subtract PASSED           [ 50%]
tests/test_operations.py::test_multiply PASSED           [ 75%]
tests/test_operations.py::test_divide PASSED             [100%]

4 passed
```

`-v` (verbose) — кожен тест окремим рядком. Без нього — лише крапки `....`.

### 5.6. Пастка: дві функції `test_divide`

> `== 0.5` викладач, найімовірніше, написав **навмисно** — показати
> червоний тест. Але через однакові імена тест не виконався, і демонстрація
> не вийшла: зелено. Див. 14.5.

Тестів у файлі **5**, а `pytest` зібрав **4**. Чому:

- Дві функції з **однаковим ім'ям** `test_divide`. У Python друга
  `def` просто **перезаписує** першу (як присвоєння змінній двічі).
  Pytest бачить у модулі лише останню.
- PyCharm це помічає: жовтий трикутник **⚠ 1** угорі справа і
  підкреслене ім'я на рядку 21 — «Redeclared 'test_divide' defined
  above without usage».
- Через це **перший тест не виконується взагалі** — і тому
  `assert divide(10, 5) == 0.5` (насправді `10 / 5 = 2.0`, тест
  мав би впасти!) проходить непомітно. Перевірено у нас: з `0.5`
  усе одно `4 passed`.

Виправлення — різні імена:

```python
def test_divide():
    assert divide(10, 5) == 2


def test_divide_by_zero():
    with pytest.raises(ValueError):
        divide(10, 0)
```

→ `collected 5 items`. Мораль для CI: **зелений конвеєр ≠ код
перевірено**. Лінтер (стадія QC) ловить саме такі речі: `ruff check`
видасть `F811 Redefinition of unused 'test_divide'` — ще одна
причина ставити лінтер у workflow.

Як у 1С: дві процедури з однаковим іменем у модулі — **помилка
компіляції**, модуль не збереться. Python мовчки бере останню.

### 5.7. Викладач виправив тест (20:40)

Другий тест перейменовано на `test_divide_by_zero` → `collected 5
items`, `5 passed` (у нас так само). Перший `test_divide` тепер
справді виконується, значить очікуване значення виправлене на `2`
(рядка на скриншоті не видно, але з `0.5` тест упав би).

---

## 6. Git-репозиторій і GitHub (викладач, 20:39–20:40)

Щоб GitHub Actions було що запускати, код має бути на GitHub.

### 6.1. Локальний репозиторій

```powershell
git init       # Initialized empty Git repository in .../ci_cd_demo/.git/
git add .      # додати в індекс усе з папки
```

Попередження після `git add .`:

```
warning: in the working copy of '.idea/inspectionProfiles/Project_Default.xml',
LF will be replaced by CRLF the next time Git touches it
```

Це **не помилка**: на Windows git (`core.autocrlf=true`) зберігає в
репозиторії кінці рядків `LF`, а у робочій папці перетворює на `CRLF`.
Просто повідомляє, що файл, який зараз з `LF`, наступного разу стане
`CRLF`.

### 6.2. Пастка: `.gitignore` порожній

На скриншоті `.gitignore` відкрито — і він **порожній** (рядок 1,
курсор). А `git add .` уже виконано. Тобто в індекс потрапило все:

| Що потрапило | Чому погано |
|---|---|
| `.idea/` | налаштування PyCharm конкретного комп'ютера — у кожного свої (саме про ці файли попередження LF/CRLF) |
| `.venv/` | тисячі файлів бібліотек, ще й під Windows; у CI оточення створюється заново з `requirements.txt` (у викладача в коміт таки **не** потрапив — розділ 6.5) |
| `__pycache__/`, `.pytest_cache/` | сміття, що з'являється при кожному запуску |

Банер PyCharm «Some of the ignored directories are not excluded from
indexing» — про це ж: IDE натякає налаштувати, що ігнорувати.

Правильний порядок — **спершу `.gitignore`, потім `git add`**:

```gitignore
.venv/
__pycache__/
*.pyc
.pytest_cache/
.idea/
.env
```

Якщо вже додали — прибрати з індексу (файли на диску лишаються):

```powershell
git rm -r --cached .venv .idea
git status          # перевірити, що лишилось тільки потрібне
```

Чому для CI це важливо: runner бере **лише те, що в git**. Нема
`requirements.txt` у git — CI не поставить залежності; є `.venv` з
Windows у git — на Linux-runner'і він усе одно непридатний.

> У нас проєкт лежить усередині репозиторію курсу `d:\PY`, тому
> `git init` у `ci_cd_demo` **не робили** (вийшов би вкладений
> репозиторій). `.venv/`, `.idea/`, кеші вже ігнорує кореневий
> `d:\PY\.gitignore`.

### 6.3. Новий репозиторій на GitHub (`github.com/new`)

| Поле | Значення у викладача | Чому |
|---|---|---|
| Repository name | `ci-cd-python-demo` | ✅ «is available» — ім'я вільне |
| Visibility | **Public** | GitHub Actions для публічних репо — безлімітно безкоштовно (розділ 4.4) |
| Add README | **Off** | ┐ репозиторій має бути **порожнім**: |
| Add .gitignore | **No .gitignore** | │ інакше на GitHub з'явиться свій перший коміт, |
| Add license | **No license** | ┘ і `git push` локальної історії відхилять (історії різні) |
| Hash algorithm | SHA-1 (Preview: SHA-256) | за замовчуванням; змінити після створення не можна |

→ **Create repository**. Далі GitHub покаже команди «push an existing
repository»:

```powershell
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<owner>/ci-cd-python-demo.git
git push -u origin main
```

Зверніть увагу: у PyCharm гілка зараз **`master`** (видно у верхній
панелі). `git branch -M main` перейменовує її — інакше workflow з
`branches: [main]` (розділ 3.2) не спрацює на push у `master`.

### 6.4. Як у 1С

| Git / GitHub | 1С |
|---|---|
| `git init` | створити хранилище конфігурації |
| `.gitignore` | — (у хранилище йде тільки конфігурація; у EDT + git — так само `.gitignore` для `bin/`, `.settings/`) |
| `git add` + `commit` | «Поместить в хранилище» з коментарем |
| порожній репо на GitHub | нове порожнє хранилище, куди вперше поміщають конфігурацію |
| `git push` у remote | хранилище на сервері хранилищ (`tcp://...`), а не у файловій папці |

### 6.5. Перший коміт (викладач, 20:41)

```powershell
git add .
git commit -m "Initial project"
```

```
[master (root-commit) ee33cfa] Initial project
 16 files changed, 186 insertions(+)
 create mode 100644 .gitignore
 create mode 100644 .idea/.gitignore
 create mode 100644 .idea/ci_cd_demo.iml
 create mode 100644 .idea/inspectionProfiles/Project_Default.xml
 create mode 100644 .idea/inspectionProfiles/profiles_settings.xml
 create mode 100644 .idea/misc.xml
 create mode 100644 .idea/modules.xml
 create mode 100644 calculator/__init__.py
 create mode 100644 calculator/__pycache__/__init__.cpython-311.pyc
 create mode 100644 calculator/__pycache__/operations.cpython-311.pyc
 create mode 100644 calculator/operations.py
 create mode 100644 requirements.txt
 create mode 100644 tests/__init__.py
 create mode 100644 tests/__pycache__/__init__.cpython-311.pyc
 create mode 100644 tests/__pycache__/test_operations.cpython-311-pytest-8.3.5.pyc
 create mode 100644 tests/test_operations.py
```

Як читати:

| Що | Значення |
|---|---|
| `master` | гілка (ще не перейменована на `main`) |
| `(root-commit)` | перший коміт — без батька |
| `ee33cfa` | короткий хеш коміту |
| `16 files changed, 186 insertions(+)` | 16 нових файлів, 186 рядків |
| `create mode 100644` | новий звичайний файл (не виконуваний) |

Що потрапило в коміт — розбір пастки з розділу 6.2:

| Файли | Чи мало потрапити |
|---|---|
| `calculator/*.py`, `tests/*.py`, `requirements.txt`, `.gitignore` | ✅ так — це і є проєкт |
| `.idea/*` (6 файлів) | ❌ налаштування PyCharm (`.idea/.gitignore` — це PyCharm сам створив, він ховає лише `workspace.xml`) |
| `__pycache__/*.pyc` (4 файли) | ❌ скомпільований байткод, з'являється сам при запуску; ще й прив'язаний до версії (`cpython-311`) |
| `.venv/` | ✅ **не** потрапив — добре |
| `.pytest_cache/` | ✅ не потрапив — pytest кладе всередину свій `.gitignore` з `*` |

Тобто `.venv` усе ж відсічено (або в `.gitignore` щось дописали
перед другим `git add .`, або PyCharm поклав `.gitignore` усередину
`.venv`), а `__pycache__` і `.idea` — ні. Виправлення — дописати в
`.gitignore` і прибрати з індексу:

```powershell
git rm -r --cached .idea calculator/__pycache__ tests/__pycache__
git commit -m "Remove IDE and cache files"
```

Для CI це не смертельно (runner перезапише `.pyc`), але засмічує
репозиторій і дає конфлікти між розробниками.

---

## 7. Workflow `tests.yml` — пишемо на GitHub (викладач, 20:45)

Між 20:41 і 20:45 код уже запушено: репозиторій на GitHub не
порожній, адреса редактора — `.../ci-cd-python-demo/new/main`, тобто
гілка на GitHub — **`main`**.

### 7.1. Створення файлу прямо у браузері

На GitHub: **Add file → Create new file**, у полі імені пишемо шлях
з косими рисками — `.github/workflows/tests.yml`. GitHub сам створює
папки (у «хлібних крихтах» видно `ci-cd-python-demo / .github /
workflows / tests.yml in main`).

Що є в редакторі:

| Елемент | Навіщо |
|---|---|
| **Edit / Preview** | редагування / перегляд |
| **Spaces · 2 · No wrap** | відступи пробілами по 2 — стандарт для YAML |
| підказки (`Ctrl+Space`) | GitHub знає схему workflow: підставляє ключі і значення (на скриншоті — варіанти `runs-on`) |
| панель **Marketplace** | пошук готових actions (Cache, Setup Node.js, Setup Java...) — розділ 4.1 |
| **Commit changes...** | збереження = коміт у `main` |

> Пастка: файл, створений у браузері, — це **новий коміт на GitHub**,
> якого немає локально. Перед наступним `git push` з PyCharm треба
> `git pull`, інакше push відхилять (`rejected — fetch first`).

### 7.2. Код (рядки 1–14, на момент 20:45)

```yaml
name: Python CI

on:
  push:
    branches:
      - main

  pull_request:
    branches:
      - main

jobs:
  tests:
    runs-on: ub
```

Розбір:

| Рядок | Що означає |
|---|---|
| `name: Python CI` | назва workflow у вкладці **Actions** |
| `on:` → `push:` → `branches: - main` | запускати на кожен push у гілку `main` |
| `pull_request:` → `branches: - main` | і на кожен PR, який **цілиться** в `main` (перевірка до мерджу) |
| `jobs:` → `tests:` | один job з ім'ям `tests` (ім'я — будь-яке) |
| `runs-on:` | на якій машині (runner) виконувати |

`branches:` тут записано **списком у стовпчик** (`- main`) — це те
саме, що `branches: [main]` з розділу 3.2, просто інший синтаксис
YAML.

### 7.3. Варіанти `runs-on` (з підказки GitHub)

| Значення | Що це |
|---|---|
| `ubuntu-22.04`, `ubuntu-24.04` | конкретна версія Linux — збірка не зміниться, коли GitHub оновить «latest» |
| `ubuntu-22.04-arm`, `ubuntu-24.04-arm` | процесор ARM (а не x86) |
| `ubuntu-latest` | найновіша стабільна Ubuntu — найчастіший вибір |
| `ubuntu-slim` | полегшений runner (швидко стартує, для простих задач) |

Те саме правило, що з `pytest==8.3.5`: `latest` — зручно, конкретна
версія — передбачувано.

### 7.4. У нас

Файл `практика/ci_cd_demo/.github/workflows/tests.yml` — поки ті самі
14 рядків (у `runs-on` поставили `ubuntu-latest`, бо у викладача
рядок ще не дописаний). Доповнюватимемо за викладачем.

### 7.5. `steps` — кроки job'а (викладач, 20:48)

```yaml
jobs:
  tests:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python_version: "3.12"
      - name: Install dependencies
```

| Рядок | Що означає |
|---|---|
| `steps:` | список кроків; кожен починається з `-` |
| `- name:` | підпис кроку в логах Actions (необов'язковий, але без нього в логах буде сама команда) |
| `uses: actions/checkout@v4` | готовий action: **склонувати репозиторій** на runner. Без нього машина порожня — тестувати нічого |
| `uses: actions/setup-python@v5` | готовий action: поставити Python потрібної версії і додати в `PATH` |
| `with:` | параметри (inputs) для action'а |
| `@v4`, `@v5` | версія action'а — як `pytest==8.3.5`, тільки для кроків |

Формат `uses: <власник>/<репозиторій>@<версія>` — action — це теж
репозиторій на GitHub (`github.com/actions/checkout`).

### 7.6. Пастки в коді на 20:48

> Чи `python_version` — навмисна пастка, щоб показати анотації, чи
> описка, — по скриншотах не видно. Викладач виправив її о 21:31, уже
> після запуску #1. Див. 14.5.

1. **`python_version` → має бути `python-version` (через дефіс).**
   Імена параметрів action'а беруться з його `action.yml`, і в
   `setup-python` параметр називається `python-version`. З
   підкресленням action **не падає**: у лозі буде попередження
   `Unexpected input(s) 'python_version'`, і він візьме Python, що
   вже стоїть на runner'і, — **не 3.12**. Тихо зелений, але не те,
   що просили (та сама історія, що з двома `test_divide`, розділ 5.6).
2. **Червона хвиля під `- name: Install dependencies` (рядок 24)** —
   крок недописаний: у кожного кроку має бути `uses:` **або** `run:`.
   Редактор GitHub перевіряє схему і підсвічує. Далі викладач, певно,
   допише:

   ```yaml
       - name: Install dependencies
         run: |
           python -m pip install --upgrade pip
           pip install -r requirements.txt
   ```
3. **Python 3.12 у CI, а локально 3.11.9** — тести ганятимуться не на
   тій версії, на якій розробник їх писав. Для цього проєкту не
   критично, але правило: версія в CI = версія на проді. Розходження
   ловлять матрицею (розділ 4.3).
4. Рядок 19 порожній між кроками, а перед `Install dependencies` —
   ні: на роботу не впливає, просто нерівно.

Версія в лапках `"3.12"` — **правильно**: без лапок YAML прочитав би
число `3.12`, а `3.10` взагалі як `3.1` (класична пастка).

### 7.7. `tests.yml` повністю (викладач, 20:50)

```yaml
name: Python CI

on:
  push:
    branches:
      - main

  pull_request:
    branches:
      - main

jobs:
  tests:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python_version: "3.12"

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run tests
        run: pytest -v
```

Нове тут — `run:`:

| Рядок | Що означає |
|---|---|
| `run: pytest -v` | **своя команда** в shell runner'а (на `ubuntu-latest` — bash). Альтернатива `uses:` |
| `run: \|` | **багаторядковий** блок YAML: кожен рядок нижче — окрема команда, виконуються по черзі |
| `python -m pip install --upgrade pip` | оновити pip (у викладача локально був «notice: a new release of pip») |
| `pip install -r requirements.txt` | поставити `pytest==8.3.5` — **ось навіщо** `requirements.txt` мав потрапити в git |
| `pytest -v` | запуск тестів; код виходу ≠ 0 (хоч один тест упав) → крок червоний → job червоний |

`uses:` vs `run:`:

| `uses:` | `run:` |
|---|---|
| готовий action з чужого репозиторію | своя команда shell |
| параметри — через `with:` | параметри — прямо в команді |
| `actions/checkout@v4` | `pytest -v` |

Відповідність стадіям (розділ 2):

```
Checkout repository   → 1 Source
Setup Python          ┐
Install dependencies  ┘ 2 Build
Run tests             → 3 Test
(лінтера ще нема)     → 4 QC — пізніше або домашнє
```

Порожній рядок перед `Install dependencies` викладач додав —
нерівність з 7.6 (п. 4) прибрана. `python_version` з підкресленням
**лишився** (7.6, п. 1): Python у CI буде не 3.12, а той, що стоїть
на runner'і; у лозі кроку Setup Python — `Unexpected input(s)`.

Чому `pytest` знайде `calculator`: у `tests/` лежить `__init__.py`,
тож pytest піднімається до першої папки без `__init__.py` — це корінь
репозиторію — і додає його в `sys.path`. Без `tests/__init__.py` на
runner'і можна було б отримати `ModuleNotFoundError: calculator`.

Далі — **Commit changes...** (коміт `tests.yml` у `main`) → це сам
по собі push у `main` → workflow запуститься одразу.

### 7.8. `tests.yml` — розбір рядок за рядком

Спершу — як читати YAML взагалі:

| Запис | Що це | Як у Python |
|---|---|---|
| `ключ: значення` | пара | `{"ключ": "значення"}` |
| відступ на 2 пробіли | вкладеність: усе з відступом належить ключу вище | вкладений словник |
| `- щось` | елемент списку | `[щось, ...]` |
| `- name: ...` + рядки з тим самим відступом під ним | елемент списку, який сам — словник | `[{"name": ..., "uses": ...}]` |
| `run: \|` | багаторядковий текст | `"""..."""` |

Тобто весь файл — це один великий **словник**. Ось він «у Python»:

```python
{
    "name": "Python CI",
    "on": {
        "push": {"branches": ["main"]},
        "pull_request": {"branches": ["main"]},
    },
    "jobs": {
        "tests": {
            "runs-on": "ubuntu-latest",
            "steps": [
                {"name": "Checkout repository", "uses": "actions/checkout@v4"},
                {"name": "Setup Python", "uses": "actions/setup-python@v5",
                 "with": {"python_version": "3.12"}},
                {"name": "Install dependencies",
                 "run": "python -m pip install --upgrade pip\n"
                        "pip install -r requirements.txt\n"},
                {"name": "Run tests", "run": "pytest -v"},
            ],
        },
    },
}
```

Тепер кожен рядок:

```yaml
name: Python CI
```
Назва workflow. Так він підписаний у вкладці **Actions** і біля
коміту («Python CI / tests»). На роботу не впливає.

```yaml
on:
```
**Коли** запускати (тригери). Усе, що під ним з відступом, — події.

```yaml
  push:
    branches:
      - main
```
Подія «хтось зробив push». `branches` обмежує: лише push **у гілку
`main`**. Push у гілку `feature-x` workflow не запустить.

```yaml
  pull_request:
    branches:
      - main
```
Подія «відкрили або оновили pull request». Тут `branches` — це
гілка, **куди** хочуть злити (`feature-x → main`). Тести пройдуть
**до** мерджу, і в PR буде видно ✅ або ❌.

```yaml
jobs:
```
**Що** робити. Під ним — список job'ів (тут один).

```yaml
  tests:
```
Ім'я job'а — придумали самі. Видно у вкладці Actions. Якщо job'ів
кілька, вони йдуть паралельно (поки нема `needs:`).

```yaml
    runs-on: ubuntu-latest
```
На **якій машині**. GitHub створює чисту віртуальну машину з Ubuntu
на кожен запуск і знищує після. На ній уже є git, bash, якийсь Python,
Docker — але **немає нашого коду**.

```yaml
    steps:
```
Кроки job'а — **список**, виконуються **по черзі** на тій самій
машині. Що поставив попередній крок, бачить наступний. Якщо крок
упав — решта пропускаються.

```yaml
      - name: Checkout repository
        uses: actions/checkout@v4
```
Крок 1. `name` — підпис у лозі. `uses` — взяти **готовий action**
`checkout` від GitHub версії 4. Він робить `git clone` нашого
репозиторію (саме той коміт, що запустив workflow) у робочу папку
машини. **Без цього кроку на машині нема ні `calculator/`, ні
`tests/`, ні `requirements.txt`.**

```yaml
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python_version: "3.12"
```
Крок 2. Action `setup-python` ставить Python і додає в `PATH`, щоб
команди `python` і `pip` у наступних кроках брали саме його. `with` —
параметри action'а (як аргументи функції). `"3.12"` у лапках — щоб
YAML не прочитав як число.
⚠️ Параметр має називатися `python-version` (через дефіс) — з
`python_version` action його ігнорує (розділ 7.6).

```yaml
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
```
Крок 3. `run` — **своя команда** в терміналі машини (bash). `|`
означає «далі кілька рядків»: кожен рядок — окрема команда.
1-а оновлює pip, 2-а ставить усе з `requirements.txt` (у нас —
`pytest==8.3.5`). Те саме, що ви робили в терміналі PyCharm, лише
без `.venv`: машина одноразова, ізолювати нема від чого.

```yaml
      - name: Run tests
        run: pytest -v
```
Крок 4. Запуск тестів — та сама команда, що локально. Pytest
повертає код виходу: **0** — усі пройшли, **1** — хоч один упав.
GitHub дивиться лише на цей код: 0 → крок ✅, не 0 → крок ❌ → job ❌
→ workflow ❌ → червоний хрестик біля коміту + лист автору.

### 7.9. Що відбувається після «Commit changes» — по секундах

```
1. Коміт tests.yml потрапляє в main                    = push у main
2. GitHub бачить .github/workflows/tests.yml, on: push, branches: main → збігається
3. Ставить job "tests" у чергу
4. Піднімає чисту ВМ ubuntu-latest                      (~5–20 с)
5. Checkout repository   → git clone коміту
6. Setup Python          → Python у PATH
7. Install dependencies  → pip install pytest==8.3.5
8. Run tests             → pytest -v → 5 passed → код 0
9. ВМ знищується; у вкладці Actions — ✅ Python CI, біля коміту — зелена галочка
```

Весь шлях — та сама послідовність, що ви робите руками:
`git clone` → поставити Python → `pip install -r requirements.txt` →
`pytest`. **CI = ваші ручні кроки, записані у файл і виконані на
чистій машині на кожен push.**

### 7.10. Як у 1С

| `tests.yml` | 1С-аналог |
|---|---|
| `on: push: main` | «після поміщення в хранилище» |
| `runs-on` — чиста машина | чиста збірочна база, створена з нуля |
| `checkout` | отримати конфігурацію з хранилища в збірочну базу |
| `setup-python` | потрібна версія платформи на сервері збірки |
| `pip install -r requirements.txt` | підключити потрібні розширення / бібліотеки |
| `pytest -v` | запуск Vanessa-Automation / xUnitFor1C |
| код виходу 0 / 1 | код виходу `1cv8.exe` у пакетному режимі (CheckConfig: 0 — без помилок) |

### 7.11. Результат: workflow закомічено (викладач, 20:52)

Сторінка репозиторію `ci-cd-python-demo` (`tree/main`):

```
main · 1 Branch · 0 Tags                               c9d55cc · now · 2 Commits
mzokovvladimir  Add GitHub Actions workflow for Python CI  ●   ← жовта крапка

.github/workflows   Add GitHub Actions workflow for Python CI   now
.idea               Initial project                              11 minutes ago
calculator          Initial project
tests               Initial project
.gitignore          Initial project
requirements.txt    Initial project
```

| Що видно | Значення |
|---|---|
| **2 Commits** | `Initial project` (push з PyCharm) + `Add GitHub Actions workflow for Python CI` (Commit changes у браузері) |
| `c9d55cc` | хеш другого коміту |
| **● жовта/помаранчева крапка** біля коміту | workflow **виконується зараз**. Далі стане ✓ зеленою (усе пройшло) або ✗ червоним (упало). Натиснути — побачити кроки |
| `.idea` у списку | наслідок пастки з 6.2/6.5: налаштування PyCharm поїхали на GitHub |
| `Languages: Python 100%` | GitHub сам рахує мови за файлами |

Статуси біля коміту:

| Значок | Що означає |
|---|---|
| ● жовтий | в черзі або виконується |
| ✓ зелений | усі job'и пройшли |
| ✗ червоний | хоч один job упав |
| (нічого) | для цього коміту workflow не запускався |

### 7.12. Локально: гілка `main` і `git pull` (20:53)

У PyCharm гілка тепер **`main`** (до цього була `master`) — значить,
перед push її перейменували (`git branch -M main`, розділ 6.3).

Коміт з `tests.yml` зроблено **на GitHub**, локально його нема — у
PyCharm у дереві проєкту ще нема папки `.github`. Тому наступна
дія в терміналі — забрати його:

```powershell
git pull
```

Без цього наступний `git push` відхилять: `rejected ... (fetch first)`
— на сервері є коміт, якого нема у вас (розділ 7.1).

---

## 8. Перший запуск workflow і `push` → `rejected` (викладач, 20:54–20:58)

> Частину заняття з 20:54 і до кінця (21:47) записано **за скриншотами**:
> у слухача зникло світло. Що видно на скриншотах — переписано точно;
> що відновлено чи домислено — позначено.

### 8.1. Запуск #1 — зелений (сторінка `actions/runs/...`)

```
✅ Add GitHub Actions workflow for Python CI #1
Triggered via push 2 minutes ago · mzokovvladimir pushed c9d55cc main
Status: Success      Total duration: 22s      Artifacts: –

tests.yml  on: push
  ✅ tests  18s

Annotations — 4 warnings
⚠ tests  Node.js 20 is deprecated. The following actions target Node.js 20 but are
         being forced to run on Node.js 24: actions/checkout@v4, actions/setup-python@v5.
⚠ tests  Unexpected input(s) 'python_version', valid inputs are ['python-version',
         'python-version-file', 'cache', 'architecture', 'check-latest', 'token',
         'cache-dependency-path', 'update-environment', ...]
⚠ tests  The 'python-version' input is not set. The version of Python currently in
         `PATH` will be used.
⚠ tests  Unexpected input(s) 'python_version', ... (те саме вдруге)
```

| Що | Значення |
|---|---|
| `#1` | порядковий номер запуску цього workflow |
| **Triggered via push** | тригер — `on: push` (коміт `c9d55cc` у `main`) |
| **Total duration 22s** / `tests 18s` | весь запуск / сам job (решта — черга і старт ВМ) |
| **Artifacts: –** | файлів-результатів не зберігали (розділ 4.1) |
| **Annotations** | попередження і помилки з кроків — **читати завжди**, навіть коли ✅ |

**Пастка з 7.6 підтвердилась**: на `python_version` action відповів
`Unexpected input(s)` і «`python-version` не задано — беру Python з
`PATH`». Тести пройшли **не на 3.12**, а статус — зелений. Саме тому
анотації треба читати.

Попередження про **Node.js 20** — не наша помилка: actions `checkout@v4`
і `setup-python@v5` написані на JavaScript під Node 20, а GitHub уже
запускає їх на Node 24. Лікується оновленням версій actions, коли
вийдуть нові.

Вкладка **Actions** (`.../actions`): ліворуч список workflow (`Python
CI`), праворуч — запуски з фільтрами Event / Status / Branch / Actor,
`Auto-refresh: 30s`.

### 8.2. Локальний коміт і `git push` → `rejected` (20:54)

```powershell
git add .
git commit -m "Add GitHub Actions workflow"
# [main 5c9c6a6] Add GitHub Actions workflow
#  1 file changed, 1 deletion(-)
git push
```

```
To https://github.com/mzokovvladimir/ci-cd-python-demo.git
 ! [rejected]        main -> main (fetch first)
error: failed to push some refs to 'https://github.com/.../ci-cd-python-demo.git'
hint: Updates were rejected because the remote contains work that you do not
hint: have locally. This is usually caused by another repository pushing to
hint: the same ref. If you want to integrate the remote changes, use
hint: 'git pull' before pushing again.
```

Два моменти:

1. **Назва коміту не відповідає змісту.** «Add GitHub Actions
   workflow», а змінено `1 file, 1 deletion` — у `divide` прибрано
   порожній рядок перед `return`. `tests.yml` локально **нема**: його
   створили на GitHub.
2. **`rejected (fetch first)`** — передбачена пастка з 7.1/7.12: на
   GitHub є коміт `c9d55cc` (tests.yml), якого нема локально. Git не
   дає перезаписати чужу історію. Рішення — **`git pull`** (злити
   віддалений коміт зі своїм), потім `git push`.

```
GitHub:   A (Initial project) ── c9d55cc (tests.yml)
локально: A (Initial project) ── 5c9c6a6 ── d4c494c
          → гілки розійшлися → push відхилено
git pull  → merge-коміт (або git pull --rebase → лінійна історія) → git push ✅
```

### 8.3. Навмисний баг (20:55–20:58)

Викладач ламає `add`:

```python
def add(a: int, b: int) -> int:
    return a - b          # було a + b
```

```powershell
git add .
git commit -m "Introduce calculation bug"
# [main d4c494c] Introduce calculation bug
#  1 file changed, 1 insertion(+), 1 deletion(-)
```

Задум: запушити → CI впаде → червоний ❌. **Але push не пройшов** (8.2),
тому на вкладці Actions о 20:56 і 20:58 — досі **1 workflow run**
(зелений #1). CI не бачить того, чого нема на GitHub.

Мораль: **CI перевіряє лише те, що запушено.** Для конвеєра локального
коміту не існує.

---

## 9. Покриття тестами: `pytest-cov` (викладач, 21:03–21:05)

### 9.1. Встановлення і запуск

```powershell
pip install pytest pytest-cov        # coverage 7.18.0, pytest-cov 7.1.0
pytest --cov=calculator --cov-report=term-missing
```

```
tests\test_operations.py:6: AssertionError
E       assert 5 == 15
E        +  where 5 = add(10, 5)

=========================== tests coverage ============================
_________ coverage: platform win32, python 3.11.9-final-0 _____________

Name                       Stmts   Miss  Cover   Missing
--------------------------------------------------------
calculator\__init__.py         0      0   100%
calculator\operations.py      10      0   100%
--------------------------------------------------------
TOTAL                         10      0   100%
FAILED tests/test_operations.py::test_add - assert 5 == 15
================= 1 failed, 4 passed in 0.11s =================
```

| Параметр | Що робить |
|---|---|
| `--cov=calculator` | рахувати покриття **лише** пакета `calculator` (не тестів, не `.venv`) |
| `--cov-report=term-missing` | таблиця в терміналі + колонка **Missing** — номери рядків, які не виконав жоден тест |
| `--cov-fail-under=80` | (у CI, 9.2) якщо покриття < 80 % — pytest завершується з помилкою |

Колонки: **Stmts** — інструкцій у файлі, **Miss** — скільки не
виконано, **Cover** — відсоток.

**Головний урок цього скриншоту:** покриття **100 %**, а тест
**упав**. Покриття показує, що рядок **виконувався**, а не що він
**правильний**. `return a - b` виконався — значить «покритий». 100 %
coverage ≠ 0 багів.

Після запуску в корені з'явився файл **`.coverage`** (база даних
покриття) — його треба додати в `.gitignore`.

Помилку тепер видно **локально** — те, що мав показати CI (8.3).

### 9.2. Покриття і безпека в `tests.yml` (21:14, на GitHub)

Викладач редагує workflow прямо на GitHub (`edit/main/.github/workflows/tests.yml`):

```yaml
      - name: Run tests
        run: |
          pytest \
            --cov=calculator \
            --cov-report=term-missing \
            --cov-fail-under=80
  security:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Check dependencies
        run: |
          python -m pip install pip-audit
          pip-audit -r requirements.txt
```

| Що | Пояснення |
|---|---|
| `\` у кінці рядка | перенесення **однієї** команди bash на кілька рядків (усе — один виклик `pytest`) |
| `--cov-fail-under=80` | **поріг якості**: менше 80 % — job червоний. Це вже стадія QC (розділ 2) |
| job `security` | **другий job** — іде **паралельно** з `tests` (нема `needs:`) |
| `pip-audit -r requirements.txt` | перевіряє пакети з `requirements.txt` по базі відомих вразливостей (CVE). Знайшов — exit 1 → ❌ |
| `- uses: actions/checkout@v4` без `name:` | можна: у логах підпис буде «Run actions/checkout@v4» |

⚠️ **Пастки:**

1. **`pytest-cov` нема в `requirements.txt`** (там лише
   `pytest==8.3.5`). Локально викладач поставив його руками
   (`pip install pytest pytest-cov`), а runner ставить **тільки**
   `requirements.txt` → у CI буде
   `pytest: error: unrecognized arguments: --cov=calculator` → ❌.
   Правило: **усе, що ставите руками для CI-кроку, має бути в
   `requirements.txt`** (або в `requirements-dev.txt`). Правильно:
   ```
   pytest==8.3.5
   pytest-cov==7.1.0
   ```
2. **Job `security` без `setup-python`** — візьме системний Python
   runner'а. Для `pip-audit` не критично, але версія невідома.
3. Між `--cov-fail-under=80` і `security:` нема порожнього рядка —
   читається гірше; на роботу не впливає.

---

## 10. Лінтер Ruff (викладач, 21:19–21:27)

**Ruff** — лінтер і форматер для Python, написаний на Rust. Замінює
`flake8` (помилки, PEP 8), `isort` (сортування імпортів), `black`
(форматування) і `pyupgrade` — один інструмент, у десятки разів
швидший. Це стадія **QC** конвеєра.

### 10.1. Підготовка: «зіпсований» стиль (21:19–21:22)

Щоб Ruff було що знайти, викладач псує форматування `add`:

```python
def add(a:int,b:int)->int:
    return a-b
def subtract(a: int, b: int) -> int:
```

(Нема пробілів, нема двох порожніх рядків між функціями; баг `a - b` лишився.)

```powershell
pip install ruff        # ruff-0.17.6
```

### 10.2. `ruff check .` — пошук проблем

```
I001 [*] Import block is un-sorted or un-formatted
 --> tests\test_operations.py:1:1
  |
1 | / import pytest
2 | | from calculator.operations import add, subtract, multiply, divide
  | |_________________________________________________________________^
help: Organize imports
  |
1 | import pytest
  - from calculator.operations import add, subtract, multiply, divide
2 |
3 + from calculator.operations import add, divide, multiply, subtract
4 +
Found 1 error.
[*] 1 fixable with `--fix`.
```

Як читати:

| Частина | Значення |
|---|---|
| `I001` | **код правила**: `I` — група isort (імпорти), `001` — номер |
| `[*]` | Ruff уміє виправити сам |
| `--> tests\test_operations.py:1:1` | файл : рядок : колонка |
| `-` червоним / `+` зеленим | що буде видалено / додано (diff) |
| `help:` | що зробити |

Що не так з імпортами: між **стороннім** пакетом (`pytest`) і
**своїм** (`calculator`) має бути порожній рядок (групи імпортів за
PEP 8), а імена в `from ... import` — за алфавітом.

Зверніть увагу: **`check` не скаржиться на `def add(a:int,b:int)->int:`**.
`check` шукає **помилки й погані практики**; пробіли й порожні рядки —
робота **`format`**.

### 10.3. `--fix` і `ruff format`

```powershell
ruff check . --fix      # Found 1 error (1 fixed, 0 remaining).
ruff format .           # 2 files reformatted, 2 files left unchanged
```

| Команда | Що робить |
|---|---|
| `ruff check .` | лише **показує** проблеми; exit 1, якщо є |
| `ruff check . --fix` | виправляє безпечні (`[*]`) |
| `ruff check . --fix --unsafe-fixes` | ще й «небезпечні» — ті, що можуть змінити поведінку |
| `ruff format .` | **переписує** файли в єдиному стилі (як `black`): пробіли, лапки, порожні рядки |
| `ruff format . --check` | **не** переписує, лише exit 1, якщо щось відформатувалося б — **для CI** |

Після `format` функція знову виглядає як треба:

```python
def add(a: int, b: int) -> int:
    return a - b
```

(Баг `a - b` форматер, звісно, не виправив — це логіка, а не стиль.)

### 10.4. `bad_code.py` — демонстрація правил (21:26–21:27)

```python
import os
import sys

def calculate(a,b):
    unused_variable = 10
    result=a+b
    return result
```

`ruff check .` → **`Found 4 errors.`** `[*] 3 fixable with --fix (1 unsafe
fix available with --fix --unsafe-fixes).` На скриншоті видно останню:

```
help: Remove assignment to unused variable `unused_variable`
4 | def calculate(a,b):
  -     unused_variable = 10
5 |     result=a+b
note: This is an unsafe fix and may change runtime behavior
```

Повний список (перевірили в себе тим самим ruff 0.17.6):

| Код | Рядок | Що | Виправляє `--fix` |
|---|---|---|---|
| `I001` | 1 | блок імпортів не відсортовано / не відформатовано | ✅ |
| `F401` | 1 | `os` imported but unused | ✅ (видалить імпорт) |
| `F401` | 2 | `sys` imported but unused | ✅ |
| `F841` | 5 | local variable `unused_variable` is assigned to but never used | ⚠️ лише з `--unsafe-fixes` |

Чому `F841` — **unsafe**: праву частину присвоєння Ruff видалив би
разом зі змінною. Тут це `10`, а якби було `x = send_email()` —
видалення змінило б поведінку (лист не пішов би). Тому Ruff питає
дозволу.

`result=a+b` і `def calculate(a,b):` без двох порожніх рядків — знову
**не** помилки `check`, а справа `ruff format`.

### 10.5. Групи правил

| Префікс | Звідки | Що ловить |
|---|---|---|
| `E` | pycodestyle | стиль PEP 8 (відступи, пробіли, довжина рядка) |
| `W` | pycodestyle | попередження стилю (пробіли в кінці рядка) |
| `F` | Pyflakes | справжні помилки: невикористані імпорти/змінні, невизначені імена, `F811` — повторне визначення (наші дві `test_divide`, розділ 5.6) |
| `I` | isort | порядок імпортів |
| `B` | flake8-bugbear | підозрілі конструкції: змінюваний аргумент за замовчуванням `def f(x=[])`, `except:` без типу |
| `UP` | pyupgrade | застарілий синтаксис → новий (`List[int]` → `list[int]`, `%`-форматування → f-рядки) |

---

## 11. `pyproject.toml` — налаштування Ruff (викладач, 21:28–21:30)

```toml
[tool.ruff]
line-length = 88
target-version = "py312"

[tool.ruff.lint]
select = [
    "E",
    "F",
    "I",
    "B",
    "UP"
]

[tool.ruff.format]
quote-style = "double"
indent_style = "space"
```

| Рядок | Що означає |
|---|---|
| `pyproject.toml` | **один** файл налаштувань проєкту для всіх інструментів (Ruff, pytest, coverage, black, mypy...) — кожен читає свою секцію `[tool.<ім'я>]` |
| `[tool.ruff]` | загальні налаштування Ruff |
| `line-length = 88` | максимальна довжина рядка (88 — як у black; PEP 8 каже 79) |
| `target-version = "py312"` | під яку версію Python перевіряти (`UP` пропонуватиме синтаксис 3.12) |
| `[tool.ruff.lint]` → `select` | **які групи правил** увімкнути (10.5) |
| `[tool.ruff.format]` | налаштування форматера |
| `quote-style = "double"` | рядки — у подвійних лапках |
| `indent_style = "space"` | відступи пробілами |

Навіщо файл: **однакові правила для всіх** — у вас, у колеги, у CI.
Без нього кожен запускає Ruff зі своїми налаштуваннями.

⚠️ **Пастки (не схоже на навмисні — див. 14.5):**

1. **`indent_style` → має бути `indent-style` (через дефіс).** У
   налаштуваннях Ruff усі ключі — через дефіс. Ruff суворий до
   невідомих ключів і **не запускається взагалі**:
   ```
   ruff failed
     Cause: Failed to parse ...\pyproject.toml
     Cause: TOML parse error at line 16, column 1
      |
   16 | indent_style = "space"
   ```
   Перевірено в нас (ruff 0.17.6). Та сама помилка, що з
   `python_version` у workflow (7.6), — **підкреслення замість
   дефіса**, але тут не тихо, а з падінням. У CI job `quality`
   (розділ 12) через це буде ❌ ще до будь-якої перевірки коду.
2. **`target-version = "py312"`, а локально Python 3.11.** Ruff може
   запропонувати синтаксис 3.12, який на 3.11 не запуститься. Версія
   має збігатися з тією, на якій код реально працює.

---

## 12. Workflow з трьома job'ами: `quality` (викладач, 21:31–21:33)

Викладач переписує `tests.yml` на GitHub. Початок файлу тепер:

```yaml
name: Python CI

on:
  push:
    branches: [main]

  pull_request:
    branches: [main]


jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install Ruff
        run: pip install ruff

      - name: Lint
        run: ruff check .

      - name: Format check
        run: ruff format . --check

  tests:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
```

Що змінилось:

| Було | Стало | Чому |
|---|---|---|
| `branches:` + `- main` у стовпчик | `branches: [main]` | те саме, коротший запис списку YAML |
| `python_version` | **`python-version`** | **виправлено** — після анотацій із запуску #1 (8.1) |
| 2 job'и (`tests`, `security`) | **3**: `quality` + `tests` + `security` | лінтер винесено в окремий job |

Job `quality`:

| Крок | Що |
|---|---|
| `checkout` + `setup-python` | без `name:` — коротко |
| `pip install ruff` | Ruff не в `requirements.txt` → ставимо окремо (у цьому job'і так і треба) |
| `ruff check .` | лінтер (10.2) |
| `ruff format . --check` | перевірка форматування **без** зміни файлів |

Три job'и йдуть **паралельно** (жодного `needs:`). На вкладці Actions
— три окремі квадратики, у кожного свій ✅/❌.

```
push ─┬─► quality   ruff check, ruff format --check
      ├─► tests     pip install -r requirements.txt, pytest --cov ... --cov-fail-under=80
      └─► security  pip-audit -r requirements.txt
```

За стадіями розділу 2: `quality` і `security` — **QC**, `tests` — **Test**.

**Що станеться при наступному push (передбачення, не перевірено на GitHub):**

| Job | Результат | Причина |
|---|---|---|
| `quality` | ❌ | `pyproject.toml` з `indent_style` — Ruff не стартує (11); а якби стартував — `bad_code.py` дає 4 помилки (10.4) |
| `tests` | ❌ | `pytest-cov` нема в `requirements.txt` (9.2); і навіть з ним `test_add` падає через баг `a - b` (8.3) |
| `security` | ✅ найімовірніше | залежить від того, чи є відомі CVE у `pytest==8.3.5` на день запуску |

Повний (відновлений) `tests.yml` — у
`практика/ci_cd_demo/.github/workflows/tests.yml`: блоки `Run tests` і
`security` взято з версії 21:14 (на кадрах 21:31–21:33 їх не видно).

---

## 13. Jenkins і `Jenkinsfile` (викладач, 21:40–21:47)

### 13.1. Що таке Jenkins

**Jenkins** — найстаріший (з 2011 року) і досі дуже поширений сервер
CI/CD. Відмінності від GitHub Actions:

| | GitHub Actions | Jenkins |
|---|---|---|
| Де працює | хмара GitHub | **ваш** сервер (Java-застосунок, ставите самі) |
| Опис конвеєра | `.github/workflows/*.yml` (YAML) | **`Jenkinsfile`** у корені репозиторію (Groovy-DSL) |
| Звідки код | лише GitHub | будь-який git (GitHub, GitLab, Gitea, Bitbucket), SVN |
| Машини | runner'и GitHub (чисті ВМ) | **агенти** — ваші машини (Windows, Linux) |
| Розширення | Marketplace actions | **плагіни** (тисячі) |
| Ціна | хвилини (для приватних репозиторіїв) | безкоштовний, але сервер і адміністрування — ваші |
| Де типово | open source, нові проєкти на GitHub | компанії з власною інфраструктурою, закриті мережі |

PyCharm, побачивши `Jenkinsfile`, показує банер «Plugins supporting
Jenkinsfile files found» — пропонує плагін для підсвітки синтаксису.

### 13.2. `Jenkinsfile` викладача (зібрано з кадрів 21:40, 21:42, 21:44, 21:47)

```groovy
pipeline {
    agent any

    parameters {
        choice(
            name: 'ENVIRONMENT',
            choices: ['dev', 'staging', 'production'],
            description: 'Select environment'
        )
    }

    stages {
        stage('Checkout') {
            steps {
                echo 'Getting source code'
            }
        }
        stage('Install dependencies') {
            steps {
                bat 'python -m pip install -r requirements.txt'
            }
        }
        stage('Lint') {
            steps {
                bat 'ruff check .'
            }
        }
        stage('Tests') {
            steps {
                bat 'pytest -v'
            }
        }
    }

    post {
        success {
            echo 'Pipeline completed successfully'
        }
        failure {
            echo 'Pipeline failed'
        }
    }
}
```

Відновлено: назву стейджа з першим `bat` (на кадрі видно лише його
`bat`), кінець `description` (на кадрі обірвано: `'Select envi...'`) і
закривні дужки `post`. О 21:42 стейдж `Tests` ще називався `Install
dependencies` з тим самим `pip install` — викладач скопіював блок, а
потім переписав його на `pytest -v`.

### 13.3. Розбір

| Блок | Що означає | Аналог у GitHub Actions |
|---|---|---|
| `pipeline { }` | увесь конвеєр (декларативний синтаксис) | файл workflow |
| `agent any` | виконати на **будь-якому** вільному агенті | `runs-on: ubuntu-latest` |
| `parameters { choice(...) }` | **параметр запуску**: при «Build with Parameters» Jenkins покаже список `dev / staging / production`; у коді — `params.ENVIRONMENT` | `on: workflow_dispatch: inputs:` |
| `stages { stage('...') { } }` | стадії — ідуть **по черзі**; в інтерфейсі Jenkins — колонки Stage View | кроки одного job'а / job'и з `needs:` |
| `steps { }` | команди всередині стадії | `steps:` |
| `echo '...'` | вивести текст у лог | `run: echo ...` |
| `bat '...'` | команда **Windows** (cmd) на агенті | `run:` на `windows-latest` |
| `sh '...'` | команда **Linux** (bash) | `run:` на `ubuntu-latest` |
| `post { success {} failure {} }` | що робити **після** конвеєра залежно від результату (ще є `always`, `unstable`) | крок з `if: success()` / `if: failure()` |

### 13.4. Пастки і що не дописано

1. **`bat` — лише для Windows-агента.** На Linux-агенті треба `sh`.
   Викладач працює на Windows — тому `bat`.
2. **Стейдж `Checkout` нічого не забирає** — лише `echo`. Справжнє
   отримання коду — `checkout scm` (а в job'і типу «Pipeline script
   from SCM» Jenkins і так клонує репозиторій перед стартом). Тут —
   заглушка для наочності.
3. **`ruff` нема в `requirements.txt`** → `bat 'ruff check .'` дасть
   `'ruff' is not recognized as an internal or external command` →
   стадія ❌. Та сама пастка, що з `pytest-cov` (9.2).
4. **Параметр `ENVIRONMENT` ніде не використовується** — показали
   лише синтаксис. Використовують його так:
   ```groovy
   stage('Deploy') {
       when {
           expression { params.ENVIRONMENT == 'production' }
       }
       steps {
           input message: 'Deploy to production?'
           bat 'docker compose up -d'
       }
   }
   ```
   `when` — виконати стадію лише за умови; `input` — **ручне
   підтвердження** (той самий `manual approval` зі схеми розділу 1,
   тобто Continuous Delivery).
5. **Немає віртуального оточення**: `pip install` іде в Python агента,
   і на спільному агенті різні проєкти перетирають пакети один одному.
   У Jenkins зазвичай створюють `.venv` у робочій папці job'а або
   запускають у Docker-агенті (`agent { docker { image 'python:3.12' } }`).

### 13.5. Той самий конвеєр — у двох системах

```
GitHub Actions (tests.yml)            Jenkins (Jenkinsfile)
on: push                              тригер: webhook / poll SCM
jobs.tests.runs-on: ubuntu-latest     agent any
steps:                                stages:
  checkout                              Checkout
  setup-python                          (Python уже є на агенті)
  pip install -r requirements.txt       Install dependencies
  (job quality) ruff check .            Lint
  pytest ...                            Tests
(статус ✅/❌ біля коміту)              post { success / failure }
```

---

## 14. Підсумок уроку

### 14.1. Що зроблено на практиці (`ci_cd_demo`)

| Час | Що |
|---|---|
| 20:37 | проєкт-калькулятор, 4→5 тестів (пастка з двома `test_divide`) |
| 20:39–20:41 | `git init`, перший коміт (з `.idea` і `__pycache__` — пастка порожнього `.gitignore`), репозиторій на GitHub |
| 20:44–20:50 | `.github/workflows/tests.yml` у браузері: checkout → setup-python → pip → pytest |
| 20:52 | запуск #1 ✅ за 22 с — але з `Unexpected input 'python_version'` |
| 20:54–20:58 | навмисний баг `a - b`, `push` → `rejected (fetch first)` — CI бага не побачив |
| 21:03–21:05 | `pytest-cov`: 100 % покриття при тесті, що впав |
| 21:14 | у workflow: `--cov-fail-under=80`, job `security` з `pip-audit` |
| 21:19–21:27 | Ruff: `check`, `--fix`, `format`, `bad_code.py` (I001, F401 ×2, F841) |
| 21:28–21:30 | `pyproject.toml` з налаштуваннями Ruff |
| 21:31–21:33 | job `quality` (ruff check + format --check), `python-version` виправлено |
| 21:40–21:47 | `Jenkinsfile`: stages, `bat`, `post`, `parameters choice` |

### 14.2. Що важливо запам'ятати

1. **CI = ваші ручні кроки, записані у файл** і виконані на чистій
   машині на кожен push. Чого нема в git (і в `requirements.txt`), того
   нема і в CI.
2. **Зелений ≠ правильний.** Три приклади за урок: дві `test_divide`
   (тест не виконувався), `python_version` (не та версія Python),
   100 % coverage з тестом, що впав. Читайте анотації й логи.
3. **Дефіс, а не підкреслення**: `python-version` в actions,
   `indent-style` у Ruff. У першому випадку — тихе ігнорування, у
   другому — падіння.
4. **`git push` відхилено (fetch first)** → спершу `git pull`. Особливо
   після правок файлів прямо на GitHub.
5. **Лінтер — до тестів або паралельно**: секунди проти хвилин; ловить
   те, що тести пропускають (`F811`, невикористані імпорти).
6. **`.gitignore` — до першого `git add`**: `.venv/`, `.idea/`,
   `__pycache__/`, `.pytest_cache/`, `.coverage`, `.env`.
7. **Delivery vs Deployment** = чи є ручне підтвердження (Environments
   з reviewers у GitHub, `input` у Jenkins).

### 14.3. Питання для самоперевірки

1. Workflow зелений, а в анотаціях `Unexpected input(s) 'python_version'`.
   На якій версії Python пройшли тести?
2. Покриття 100 %, але тест упав. Як таке можливо і що тоді показує coverage?
3. Чому `git push` після створення файлу на GitHub відхилено і що робити?
4. Локально `pytest --cov` працює, а в CI — `unrecognized arguments: --cov`. Чому?
5. Чим `ruff check . --fix` відрізняється від `ruff format .`? А `ruff format . --check`?
6. Чому виправлення `F841` Ruff вважає «unsafe»?
7. Три job'и у workflow без `needs:` — у якому порядку вони виконуються?
8. Чим `bat` відрізняється від `sh` у `Jenkinsfile`? Що робить `post { failure { } }`?
9. Як у Jenkins зробити ручне підтвердження перед деплоєм у production?

### 14.5. Що викладач зламав навмисно, а що — справжні помилки

Частину «поломок» викладач робив **спеціально** — щоб конвеєр, тести чи
лінтер мали що зловити. Це не помилки, а **демонстрація**: так
перевіряють, що перевірка взагалі працює. Хороша звичка й для себе:
**зламай навмисно і подивись, чи конвеєр стане червоним.** Якщо ні —
перевірка нічого не варта.

| Що | Навмисно? | Навіщо / чому так вважаємо | Що показало |
|---|---|---|---|
| `return a - b` в `add` (20:55) | ✅ так | коміт так і названо: «Introduce calculation bug» | тест `test_add` червоний (`assert 5 == 15`); 100 % coverage при цьому |
| `def add(a:int,b:int)->int:` без пробілів і порожніх рядків (21:19–21:22) | ✅ так | щоб `ruff format` було що виправити | `ruff format .` → «2 files reformatted» |
| `bad_code.py` (21:26) | ✅ так | файл і названо «поганий код» | `ruff check` → 4 помилки, одна unsafe |
| `assert divide(10, 5) == 0.5` (20:37) | 🟡 найімовірніше | показати тест, що падає | **не спрацювало**: друга `test_divide` перекрила першу — справжня пастка (5.6) |
| `python_version` у `tests.yml` (20:48) | ❓ невідомо | могло бути, щоб показати анотації | запуск #1 зелений, у записках — `Unexpected input(s)`; виправлено о 21:31 |
| `push` → `rejected (fetch first)` (20:54) | ❓ невідомо | може, щоб показати конфлікт історій | через це баг `a - b` не дійшов до CI |
| порожній `.gitignore` → `.idea`, `__pycache__` у git | ❌ схоже на недогляд | — | засмічений репозиторій |
| `pytest-cov` не в `requirements.txt` | ❌ схоже на недогляд | — | у CI: `unrecognized arguments: --cov` |
| `indent_style` у `pyproject.toml` | ❌ схоже на недогляд | — | Ruff не запускається взагалі |
| `ruff` не в `requirements.txt` для Jenkins | ❌ схоже на недогляд | — | `'ruff' is not recognized` |

Як відрізнити: навмисне викладач **називає** (назва коміту, назва
файлу) і одразу **показує результат**. Недогляд — тихий: його ніхто не
коментує, а наслідок проявився б пізніше.

### 14.4. Як у 1С — урок цілком

| Урок 32 | 1С |
|---|---|
| GitHub + `git push` | хранилище конфігурації + «Поместить» |
| `tests.yml` / `Jenkinsfile` | скрипт збірки (vanessa-runner, `deploy.ps1`), запуск за розкладом або після поміщення |
| `pytest` | Vanessa-Automation / xUnitFor1C |
| `ruff check` | АПК, BSL Language Server |
| `ruff format` | «Форматировать» у конфігураторі / EDT |
| `pyproject.toml` | налаштування АПК / `.bsl-language-server.json` — однакові правила для всіх |
| `pytest-cov` | замір покриття (Coverage41C) |
| `pip-audit` | — (версії БСП і бібліотек перевіряють вручну) |
| `rejected (fetch first)` | «Объект захвачен» / спершу «Обновить конфигурацию из хранилища» |
| `parameters choice ENVIRONMENT` | параметр скрипта: яку базу оновлювати (тестову / робочу) |
| `input` перед деплоєм | адміністратор підтверджує оновлення робочої бази |
| Jenkins | у 1С-світі саме Jenkins — найпоширеніший CI (vanessa-runner + Jenkins — класична зв'язка) |
