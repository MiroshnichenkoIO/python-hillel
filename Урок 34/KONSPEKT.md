# Урок 34 — Інтеграція фронтенду та фінальний проєкт

Конспект заняття 8 грудня 2026.

| Розділ | Тема |
|---|---|
| 0 | повторення уроку 33, місток до фронтенду |
| 1 | SPA на React / Vue: Vite, структура, запит до DRF, CORS і proxy, JWT, роутинг, build і nginx |
| 2 | Vite докладніше: dev і build, HMR, `vite.config.js`, `.env`, `public/`, `base`, інтеграція з Django |
| 3 | практика: React SPA до `core1` з уроку 28 (список, картка, вхід JWT, нова книга) |
| 4 | DRF API і мережа: DMZ і внутрішня підмережа, nginx-брама з автентифікацією (`auth_request`), Docker-мережі, фаєрвол |
| 5 | те саме на FastAPI: ендпоінт перевірки для `auth_request`, мобільні клієнти з Bearer, два входи (внутрішній і DMZ) |
| 6 | етап деплою: SPA + DRF в Docker (nginx + gunicorn + PostgreSQL), 9 кроків уроку 33 для двох частин, секретні ключі |
| 7 | блочна верстка: блокові й рядкові елементи, box model, семантичні теги, flexbox, grid, адаптивність |
| 8 | як фронтенд зв'язується з бекендом — уся картина на одній сторінці |
| 9 | проєкт викладача `fullstack_task_manager`: FastAPI + SQLModel, шари `api/schemas/services/repositories/models/core`, `.gitignore`, `requirements` і lock, `pydantic-settings`, enum-и, таблиці `User`/`Project`/`Task`, `init_db`, дипломна заготовка з виправленими помилками |
| 10 | підсумок уроку: що зроблено, що запущено, питання для самоперевірки, що далі |

---

## 0. Повторення уроку 33 — Деплой: продакшн-налаштування

### 0.1. Що було

```
dev / prod             код один — налаштування різні (змінні середовища, .env не в git)
прод-мінімум           DEBUG=False, SECRET_KEY зі змінної, ALLOWED_HOSTS, HTTPS-редирект, LOGGING
SECURE_PROXY_SSL_HEADER   за nginx без нього — ERR_TOO_MANY_REDIRECTS
ланцюжок запиту        DNS → nginx → gunicorn → Django → PostgreSQL / Redis; фон — воркер
gunicorn               master стежить, воркери працюють; sync-воркер = 1 запит за раз
wsgi.py                config.wsgi:application, DJANGO_SETTINGS_MODULE через setdefault
event loop             багато очікувань в одному потоці; await — кооперативне перемикання
корутина               виклик без await повертає об'єкт корутини, а не результат
хмара / контейнер / VM контейнер ділить ядро ОС, VM — повна ОС над гіпервізором
9 кроків деплою        app → інфраструктура → image → передача → env → run → migrate → nginx → моніторинг
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| `DEBUG` зі змінної | `os.environ.get("DEBUG") == "True"`, а не `bool(...)` |
| `ALLOWED_HOSTS` | порожній на проді → `400 Bad Request` на все |
| Секрети | у змінних середовища / Secrets; `.env` не в git і не в образі |
| Кеш | `LocMemCache` при кількох воркерах — у кожного свій; на проді Redis |
| `async def` | без `time.sleep()` — тільки `await asyncio.sleep()` |
| Міграції | бекап → `migrate` → новий код |

### 0.3. Питання для самоперевірки

1. Назвіть три налаштування `settings.py`, які обов'язково змінити
   перед деплоєм.
2. Сайт за nginx пише `ERR_TOO_MANY_REDIRECTS`. Чого бракує?
3. `gunicorn --workers 4`: скільки запитів одночасно обробить
   sync-gunicorn? Що з п'ятим?
4. Що поверне виклик корутини без `await`?
5. Чим контейнер відрізняється від віртуальної машини?
6. Чому `.env` не кладуть в образ?
7. У якому порядку: `migrate`, `docker compose up -d`, бекап бази?
8. Бекенд викладено, API на `https://api.example.com` працює. Фронтенд
   на `https://example.com` робить `fetch` — а в консолі браузера
   червоне `blocked by CORS policy`. Чого бракує?
   (Відповідь: `django-cors-headers` і `CORS_ALLOWED_ORIGINS` з
   прод-адресою фронтенду — ось перша тема уроку.)

### 0.4. Місток до уроку 34 — «хто показує дані користувачу»

Увесь курс сторінки малював сам Django: шаблон + контекст →
готовий HTML. З уроку 26 у нас є ще й API (DRF), який віддає
**JSON** — його читає не людина, а програма. Фронтенд — це і є така
програма в браузері: JavaScript бере JSON з API і сам будує сторінку.

```
                    Django-шаблони (уроки 11–22)      фронтенд + API (уроки 26–28, 34)
хто будує HTML      сервер, render(request, ...)       браузер, JavaScript (React, Vue, чистий JS)
що йде по мережі    готовий HTML                       JSON
перехід сторінками  новий запит, сторінка перемальовується   SPA: одна сторінка, міняються блоки
вхід                сесія + cookie, {% csrf_token %}   JWT: Authorization: Bearer <access>
різні адреси        ні (усе з одного сервера)          так → CORS
на проді            nginx → gunicorn                   nginx: / → статика фронтенду (build),
                                                       /api/ → gunicorn
```

Що з попередніх уроків знадобиться саме тут:

| Тема | Урок | Навіщо у фронтенді |
|---|---|---|
| DRF, серіалізатори, ViewSet | 26–27 | API, з якого фронтенд бере дані |
| пагінація, фільтри | 27 | `?page=2&search=...` з JS |
| JWT, `/api/token/`, `/refresh/` | 28 | логін з форми фронтенду, оновлення токена |
| CORS (`CorsMiddleware` першим) | 28 | фронтенд на іншому порту/домені |
| nginx `location` | 31 | `/` — фронтенд, `/api/` — Django |
| CI/CD, деплой | 32–33 | фінальний проєкт викласти цілком |

Що варто подивитися на занятті:

- **де зберігати токен** — `localStorage` (просто, але доступний
  будь-якому JS на сторінці → XSS) чи `httpOnly` cookie (JS його не
  бачить, але потрібен CSRF-захист);
- **оновлення access-токена** — що робить фронтенд, коли API
  відповів `401`;
- **`fetch` / `axios`** — заголовки `Content-Type: application/json`
  і `Authorization`;
- **dev-сервер фронтенду** (`localhost:3000` / `5173`) проти
  **build** — зібрана статика, яку роздає nginx;
- **фінальний проєкт** — вимоги, склад, як здавати.

### 0.5. Як у 1С

| Урок 34 | 1С |
|---|---|
| Django-шаблони (сервер малює HTML) | звичайна форма, яку будує сервер 1С |
| фронтенд + API (JSON) | зовнішній сайт / мобільний застосунок, що ходить у HTTP-сервіс 1С |
| DRF API | HTTP-сервіс конфігурації (`/hs/...`) |
| JWT у заголовку | Basic-авторизація / токен у заголовку запиту до HTTP-сервісу |
| CORS | заголовки `Access-Control-Allow-Origin` у публікації на Apache/IIS |
| build фронтенду в nginx | статичні файли поруч із публікацією бази |

---

## 1. SPA на React / Vue.js — як підняти і з'єднати з Django

### 1.1. Що таке SPA

**SPA (Single Page Application)** — сервер віддає **одну** сторінку
`index.html` і JS-бандл. Далі все робить браузер: малює блоки, міняє
«сторінки» без перезавантаження, дані бере з API як JSON.

```
браузер ── GET /            ──► nginx: index.html + assets/index-a1b2.js   (один раз)
браузер ── GET /api/books/  ──► nginx ─► gunicorn ─► Django (DRF) ─► JSON
          JS малює список з JSON; клік «Книга 5» → JS міняє адресу на /books/5
          і сам перемальовує блок — запиту за HTML немає
```

React і Vue — **бібліотеки для побудови інтерфейсу з компонентів**:
компонент = шматок сторінки (HTML + логіка + стан). Змінився стан —
бібліотека сама оновлює потрібну частину сторінки.

| | React | Vue.js |
|---|---|---|
| Автор | Meta | Евань Ю, спільнота |
| Розмітка | JSX — HTML усередині JS | `<template>` у файлі `.vue` |
| Стан | `useState`, `useEffect` (хуки) | `ref`, `reactive`, `onMounted` |
| Роутер | `react-router-dom` (окремо) | `vue-router` (офіційний) |
| Глобальний стан | Context, Redux, Zustand | Pinia (офіційний) |
| Поріг входу | вищий (JS-мислення) | нижчий (схоже на шаблони Django) |

### 1.2. Інструменти: Node.js, npm, Vite

| JS-світ | Python-світ |
|---|---|
| Node.js | інтерпретатор `python` (JS поза браузером) |
| `npm` | `pip` |
| `package.json` | `requirements.txt` + `pyproject.toml` |
| `package-lock.json` | точні версії (як `pip freeze`) |
| `node_modules/` | `.venv/` — **не в git** |
| `npm run dev` | `python manage.py runserver` |
| `npm run build` | `collectstatic` — готова статика для проду |

**Vite** — dev-сервер з миттєвим перезавантаженням (HMR) і збирач для
проду. `create-react-app` застарів (офіційно з лютого 2025) — нові
проєкти робляться на Vite.

```powershell
node -v          # потрібна LTS-версія (20+)
npm -v
```

### 1.3. Створення проєкту

React:

```powershell
npm create vite@latest frontend -- --template react
cd frontend
npm install                  # ставить залежності в node_modules
npm run dev                  # http://localhost:5173
```

Vue:

```powershell
npm create vue@latest frontend   # питає: TypeScript? Router? Pinia? Vitest? ESLint?
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

`--` у команді React — щоб `--template` дістався `create-vite`, а не
самому `npm`.

Структура поруч із Django:

```
project/
├── backend/                Django + DRF (manage.py, config/, books/)
└── frontend/
    ├── index.html          єдина HTML-сторінка, в ній <div id="root"> / <div id="app">
    ├── package.json
    ├── vite.config.js
    ├── .env.development    VITE_API_URL=...
    └── src/
        ├── main.jsx        React: createRoot(...).render(<App />)
        ├── App.jsx         кореневий компонент
        └── components/
        (Vue: main.js — createApp(App).mount('#app'), App.vue, components/*.vue)
```

### 1.4. Перший запит до DRF

DRF з пагінацією (урок 27) віддає
`{"count": 12, "next": "...?page=2", "previous": null, "results": [...]}` —
список лежить у `results`.

React — `src/components/BookList.jsx`:

```jsx
import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL;

export default function BookList() {
  const [books, setBooks] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(`${API}/books/`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => setBooks(data.results))
      .catch((e) => setError(e.message));
  }, []);                       // [] — один раз після першого показу

  if (error) return <p>Помилка: {error}</p>;
  return (
    <ul>
      {books.map((b) => (
        <li key={b.id}>{b.title} — {b.price}</li>
      ))}
    </ul>
  );
}
```

Vue — `src/components/BookList.vue`:

```vue
<script setup>
import { onMounted, ref } from "vue";

const API = import.meta.env.VITE_API_URL;
const books = ref([]);
const error = ref(null);

onMounted(async () => {
  try {
    const r = await fetch(`${API}/books/`);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    books.value = (await r.json()).results;
  } catch (e) {
    error.value = e.message;
  }
});
</script>

<template>
  <p v-if="error">Помилка: {{ error }}</p>
  <ul v-else>
    <li v-for="b in books" :key="b.id">{{ b.title }} — {{ b.price }}</li>
  </ul>
</template>
```

Vue-шаблон майже як шаблон Django: `{{ }}`, `v-for` ≈ `{% for %}`,
`v-if` ≈ `{% if %}`. Різниця: виконується **в браузері**, і при зміні
`books` список перемальовується сам.

`fetch` кидає помилку лише коли мережі нема. На `404`/`500` — ні, тому
перевірка `r.ok` обов'язкова.

### 1.5. Як фронтенд дістається до Django в розробці

Фронтенд на `localhost:5173`, Django на `127.0.0.1:8000` — різні
**origin** (схема + хост + порт) → браузер застосовує CORS.

**Спосіб 1 — CORS** (як в уроці 28, але порт Vite — 5173, а не 3000):

```python
# settings.py
INSTALLED_APPS += ["corsheaders"]
MIDDLEWARE = ["corsheaders.middleware.CorsMiddleware", *MIDDLEWARE]  # першим
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",     # localhost і 127.0.0.1 — різні origin
]
```

```
# frontend/.env.development
VITE_API_URL=http://127.0.0.1:8000/api
```

**Спосіб 2 — proxy у Vite** (браузер бачить один origin, CORS не
потрібен):

```js
// vite.config.js
export default defineConfig({
  plugins: [react()],            // або vue()
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
```

```
# frontend/.env.development
VITE_API_URL=/api
```

Запит `fetch("/api/books/")` іде на 5173, Vite пересилає його Django.
Це та сама схема, що й на проді з nginx (розділ 1.8), — тому proxy
зручніший.

Змінні Vite: тільки з префіксом `VITE_` потрапляють у код
(`import.meta.env.VITE_API_URL`). Вони **вшиваються в бандл** — їх
бачить будь-хто у браузері. Секретів у фронтенді не буває.

### 1.6. JWT із фронтенду (урок 28)

```js
// src/api.js
const API = import.meta.env.VITE_API_URL;

export async function login(username, password) {
  const r = await fetch(`${API}/token/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) throw new Error("Невірний логін або пароль");
  const { access, refresh } = await r.json();
  localStorage.setItem("access", access);
  localStorage.setItem("refresh", refresh);
}

export async function apiFetch(path, options = {}) {
  const send = () =>
    fetch(`${API}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("access")}`,
        ...options.headers,
      },
    });

  let r = await send();
  if (r.status === 401 && (await refreshToken())) {
    r = await send();              // access прострочився — оновили і повторили
  }
  return r;
}

async function refreshToken() {
  const r = await fetch(`${API}/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: localStorage.getItem("refresh") }),
  });
  if (!r.ok) return false;         // refresh теж помер — на сторінку входу
  localStorage.setItem("access", (await r.json()).access);
  return true;
}
```

| Де тримати токен | Плюс | Мінус |
|---|---|---|
| `localStorage` | просто, видно в DevTools | читає будь-який JS на сторінці → XSS краде токен |
| пам'ять (змінна) | XSS важче | зникає при оновленні сторінки |
| `httpOnly` cookie (ставить сервер) | JS не бачить взагалі | треба CSRF-захист і `credentials: "include"` + `CORS_ALLOW_CREDENTIALS = True` |

Для навчального проєкту — `localStorage`; для проду — `httpOnly`
cookie для refresh.

### 1.7. Роутинг на клієнті

```powershell
npm install react-router-dom      # React
# у Vue роутер ставиться при npm create vue@latest (Router: Yes)
```

```jsx
// React, main.jsx
import { BrowserRouter, Route, Routes } from "react-router-dom";

createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<BookList />} />
      <Route path="/books/:id" element={<BookDetail />} />
      <Route path="/login" element={<Login />} />
    </Routes>
  </BrowserRouter>
);
```

```js
// Vue, src/router/index.js
const routes = [
  { path: "/", component: BookList },
  { path: "/books/:id", component: BookDetail },
  { path: "/login", component: Login },
];
export default createRouter({ history: createWebHistory(), routes });
```

Це аналог `urls.py`, але працює в браузері: `/books/5` сервер не бачить,
адресу розбирає JS. Звідси пастка проду — розділ 1.8.

### 1.8. Build і прод: nginx роздає фронтенд, проксує API

```powershell
npm run build        # → frontend/dist/: index.html + assets/*.js, *.css з хешем в імені
npm run preview      # подивитися зібране локально
```

```nginx
server {
    listen 80;
    server_name example.com;

    root /var/www/frontend/dist;          # зібраний фронтенд

    location /api/ {
        proxy_pass http://127.0.0.1:8000; # gunicorn
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /admin/  { proxy_pass http://127.0.0.1:8000; }
    location /static/ { alias /var/www/static/; }   # статика Django (адмінка, DRF)

    location / {
        try_files $uri $uri/ /index.html; # будь-який шлях SPA → index.html
    }
}
```

Без `try_files ... /index.html`: на сайті клікаємо до `/books/5` —
працює (адресу міняє JS), а **F5** на `/books/5` → nginx шукає файл
`books/5` → **404**.

Фронтенд і API на одному домені → CORS на проді не потрібен. Якщо
API на `api.example.com` — у `CORS_ALLOWED_ORIGINS` прод-адреса
фронтенду.

Варіант для маленького проєкту: Django сам віддає `dist/index.html`
як шаблон, а `assets/` — через `STATICFILES_DIRS`/whitenoise. Простіше
в деплої, але фронтенд і бекенд прив'язані один до одного.

### 1.9. Пастки

| Пастка | Наслідок |
|---|---|
| `CORS_ALLOWED_ORIGINS` з портом 3000, а Vite на 5173 | `blocked by CORS policy` |
| `localhost` у CORS, а сайт відкрито як `127.0.0.1` | теж CORS — різні origin |
| `fetch(".../books")` без `/` на POST | Django `APPEND_SLASH` → `RuntimeError` / редирект, тіло POST губиться |
| не перевірено `r.ok` | `404`/`500` мовчки, `data.results` — `undefined` |
| `data` замість `data.results` при пагінації | `books.map is not a function` |
| змінна без `VITE_` | `import.meta.env.X` — `undefined` |
| секрет у `.env` фронтенду | вшитий у бандл, видно всім |
| `useEffect` без `[]` + `setState` | нескінченні запити |
| у dev `useEffect` спрацьовує двічі | це `StrictMode`, на проді один раз — не баг |
| `node_modules/`, `dist/` в git | сотні МБ; в `.gitignore` |
| немає `try_files ... /index.html` | 404 при F5 на внутрішній сторінці |
| змінили `.env`, не перезапустили `npm run dev` / не перезібрали | стара адреса API |

### 1.10. Як у 1С

| SPA | 1С |
|---|---|
| `index.html` + JS-бандл | веб-клієнт 1С: браузер вантажить застосунок один раз, далі обмін даними |
| компонент | елемент форми / форма |
| стан (`useState`, `ref`) | реквізити форми — змінив, поле оновилося |
| `fetch` до API | `HTTPСоединение` / `HTTPЗапрос` до HTTP-сервісу |
| `npm install` + `package.json` | підключені розширення / зовнішні компоненти зі списком версій |
| `npm run build` → `dist/` | збирання `.cf` для поставки |
| Vite proxy / nginx `location /api/` | публікація HTTP-сервісу на тому ж веб-сервері, що й веб-клієнт |

---

## 2. Vite докладніше

Версія на грудень 2026: **Vite 8.4** (`npm view vite version`),
потребує Node `^20.19` або `>=22.12`. `vite` — по-французьки «швидко».
Автор — Евань Ю (той самий, що й Vue), але Vite працює з React, Vue,
Svelte, чистим JS.

### 2.1. Навіщо збирач взагалі

Браузер не розуміє багато з того, що пишемо:

| Пишемо | Браузер хоче |
|---|---|
| JSX (`<li>{b.title}</li>`), `.vue`, TypeScript | чистий JavaScript |
| `import { useState } from "react"` (голе ім'я пакета) | шлях до файлу `/node_modules/...` |
| сотні дрібних файлів | мало файлів — менше запитів |
| пробіли, коментарі, довгі імена | мінімізований код |
| `app.js` | `app-a1b2c3.js` — нове ім'я при зміні (кеш браузера не віддасть старе) |

Збирач (bundler) усе це перетворює. Старий підхід (webpack,
create-react-app): **перед** стартом dev-сервера зібрати весь проєкт в
один бандл. Великий проєкт — хвилина на старт і секунди на кожну
правку.

### 2.2. Ідея Vite: у розробці не збирати

```
                 dev (npm run dev)                        build (npm run build)
як віддає        кожен файл окремо, за запитом браузера   один раз збирає все в dist/
формат           нативні ES-модулі (<script type="module">)  бандли з хешем в імені
перетворення     тільки той файл, який попросили          усе дерево, мінімізація, tree-shaking
швидкість        старт < 1 с незалежно від розміру        секунди–хвилини
хто робить       dev-сервер Vite + Oxc (JSX/TS → JS)       Rolldown (Rust; до Vite 8 — Rollup)
```

Браузер сам уміє `import` (ES-модулі). Vite лише віддає йому файли,
дорогою перетворюючи JSX/`.vue`/TS у JS. Відкрили сторінку списку — 
перетворено лише ті модулі, що вона імпортує.

**Попереднє збирання залежностей (pre-bundling).** Пакети з
`node_modules` (React — десятки внутрішніх файлів) Vite при першому
старті склеює в кілька ES-модулів і кешує в `node_modules/.vite/`.
Тому перший `npm run dev` повільніший, наступні — миттєві. Дивні
помилки після оновлення пакетів → `npx vite --force` (перебудувати
кеш).

### 2.3. HMR — гаряча заміна модулів

**HMR (Hot Module Replacement)**: зберегли `BookList.jsx` → Vite через
WebSocket каже браузеру «модуль змінився» → браузер підтягує **лише
його** і замінює компонент. Сторінка не перезавантажується, **стан
лишається** (введене у форму, відкритий список).

Порівняння: `runserver` при зміні `.py` перезапускає весь процес, а
браузер треба оновити вручну.

Зміна `vite.config.js` → Vite перезапускає сервер сам. Зміна `.env` —
**треба перезапустити** `npm run dev` вручну.

### 2.4. Файли проєкту

```
frontend/
├── index.html          ТОЧКА ВХОДУ (у корені, не в public/!)
├── vite.config.js      налаштування
├── package.json        залежності + scripts
├── .env, .env.development, .env.production
├── public/             копіюється в dist/ як є: favicon.ico, robots.txt
└── src/
    ├── main.jsx
    ├── App.jsx
    └── assets/         картинки, які імпортують у код — отримають хеш
```

`index.html` — не шаблон, а справжній вхід: Vite читає його і йде за
`<script type="module">`:

```html
<!doctype html>
<html lang="uk">
  <head>
    <meta charset="UTF-8" />
    <title>Bookshop</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

`package.json` — scripts, як команди `manage.py`:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": { "react": "^19.3.1", "react-dom": "^19.3.1" },
  "devDependencies": { "vite": "^8.4.0", "@vitejs/plugin-react": "^6.3.0", "oxlint": "^1.94.0" }
}
```

`dependencies` — потрібне застосунку; `devDependencies` — тільки для
розробки і збирання (сам Vite у браузер не потрапляє). `^8.4.2` —
будь-яка 8.x не нижче 8.4.2; точні версії фіксує `package-lock.json`
(його **комітять**). Версії плагінів у прикладі — орієнтовні, точні
ставить `npm create` (тут — з практики, `create-vite` 9.4). Шаблон
додає ще `"lint": "oxlint"` — швидкий лінтер на Rust, як Ruff для
Python (урок 32).

### 2.5. `public/` проти `src/assets/`

```jsx
import logo from "./assets/logo.png";   // → /assets/logo-8f3a1c.png
<img src={logo} />

<img src="/favicon.ico" />               // з public/, ім'я без змін
```

| | `src/assets/` | `public/` |
|---|---|---|
| Як підключати | `import` у коді | абсолютний шлях `/ім'я` |
| Ім'я в `dist/` | з хешем | як є |
| Не використовується | не потрапить у збірку | копіюється все одно |
| Для чого | картинки, шрифти компонентів | `favicon.ico`, `robots.txt`, файли з фіксованою адресою |

### 2.6. `vite.config.js`

```js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";   // для Vue: import vue from "@vitejs/plugin-vue"
import { fileURLToPath, URL } from "node:url";

export default defineConfig({
  plugins: [react()],

  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },                                        // import X from "@/components/X"
  },

  server: {
    port: 5173,
    strictPort: true,       // порт зайнятий — помилка, а не тихо 5174
    host: "127.0.0.1",      // у Docker: "0.0.0.0", інакше ззовні не достукатися
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/media": "http://127.0.0.1:8000",      // картинки, завантажені в Django
    },
  },

  base: "/",                // сайт не в корені домену → "/shop/"

  build: {
    outDir: "dist",
    sourcemap: false,       // true — у DevTools видно вихідний код (і всім іншим теж)
  },
});
```

**`defineConfig`** — нічого не робить, лише дає підказки редактору
(як анотації типів).

**`proxy`** працює **тільки** в `npm run dev`. У `dist/` його немає —
на проді цю роль бере nginx (розділ 1.8).

**`base`** — префікс усіх шляхів у зібраних файлах. Сайт у підкаталозі
(`https://ai.ibis-arm.com/shop/`), а `base: "/"` → `index.html`
шукає `/assets/index-a1b2.js` у корені домену → **білий екран** і 404
у консолі. Аналог у Django — `FORCE_SCRIPT_NAME` / `STATIC_URL` з
префіксом.

### 2.7. Змінні середовища і режими

Vite читає файли в такому порядку (наступний перекриває попередній):

```
.env                     завжди
.env.local               завжди, не в git (особисті налаштування)
.env.[mode]              .env.development при dev, .env.production при build
.env.[mode].local        не в git
```

```
# .env.development
VITE_API_URL=/api

# .env.production
VITE_API_URL=https://example.com/api
```

```js
import.meta.env.VITE_API_URL   // ваша змінна — тільки з префіксом VITE_
import.meta.env.MODE           // "development" / "production"
import.meta.env.DEV            // true у npm run dev
import.meta.env.PROD           // true у зібраному
import.meta.env.BASE_URL       // значення base
```

Режим можна задати: `vite build --mode staging` → читає
`.env.staging`.

Головна відмінність від Django: змінні Django читаються **під час
роботи** сервера, змінні Vite **підставляються під час `build`** і
вшиваються в JS текстом. Наслідки:

- змінили адресу API → **перезібрати** (`npm run build`), а не
  перезапустити;
- усе з `VITE_` бачить кожен відвідувач — ключі, паролі сюди не можна;
- один `dist/` не можна покласти і на тестовий, і на робочий сервер з
  різними API (або збирати двічі, або відносний шлях `/api` — тоді
  працює всюди за nginx).

### 2.8. `build` і `preview`

```powershell
npm run build
```

```
dist/index.html                   0.46 kB
dist/assets/index-BbX8Qd2k.css    1.20 kB │ gzip:  0.62 kB
dist/assets/index-DkV3c9aN.js   194.50 kB │ gzip: 61.10 kB
```

Що відбулося:

- **tree-shaking** — з бібліотек викинуто те, що не імпортували;
- **мінімізація** — без пробілів і коментарів, короткі імена;
- **хеш в імені** — змінився код → нове ім'я → браузер точно візьме
  нове; тому nginx може кешувати `assets/` хоч на рік, а
  `index.html` — ні;
- **code-splitting** — `const Admin = lazy(() => import("./Admin"))` →
  окремий файл, вантажиться лише коли відкрили сторінку.

```powershell
npm run preview     # http://localhost:4173 — роздає dist/
```

`preview` — перевірити збірку локально (чи не білий екран, чи вірний
`base`). Це **не** прод-сервер, як і `runserver`; на проді — nginx.

### 2.9. Vite і Django — три схеми

| Схема | Як | Коли |
|---|---|---|
| Окремо (SPA) | `dist/` роздає nginx, `/api/` → gunicorn | фронтенд повністю на React/Vue — основний варіант |
| Django віддає `index.html` | `dist/` у `STATICFILES_DIRS`, view рендерить `index.html` | маленький проєкт, один контейнер |
| Vite для шаблонів Django | пакет `django-vite`: `{% vite_asset 'src/main.js' %}`, у Vite `build.manifest: true` | сторінки на шаблонах Django, а окремі «острівці» — компоненти React/Vue |

Третя схема: у розробці тег вставляє `<script>` з dev-сервера Vite
(HMR працює), на проді — шлях до файлу з хешем, знайдений у
`dist/.vite/manifest.json`.

### 2.10. Пастки Vite

| Пастка | Наслідок |
|---|---|
| Node старіший за 20.19 | `vite` не стартує |
| `index.html` перенесли в `public/` | Vite не знаходить точку входу |
| змінили `.env`, не перезапустили dev | стара адреса API |
| змінили `.env.production`, не перезібрали | на проді стара адреса |
| сайт у підкаталозі, `base: "/"` | білий екран, 404 на `assets/*.js` |
| `proxy` налаштовано, на проді `/api` не працює | proxy лише для dev — потрібен nginx |
| у Docker `host` за замовчуванням | dev-сервер не відкривається з хоста → `--host 0.0.0.0` |
| `npm run preview` як прод | не для навантаження, без HTTPS |
| `sourcemap: true` на проді | вихідний код видно всім |
| дивні помилки після `npm install` | `npx vite --force` / видалити `node_modules/.vite` |
| `package-lock.json` не в git | на сервері інші версії пакетів |

### 2.11. Як у Python / Django / 1С

| Vite | Python / Django | 1С |
|---|---|---|
| `npm run dev` | `runserver` | запуск з конфігуратора (F5) |
| HMR | autoreload (але без збереження стану) | — |
| `npm run build` → `dist/` | `collectstatic` → `STATIC_ROOT` | збирання `.cf` для поставки |
| хеш в імені файлу | `ManifestStaticFilesStorage` | номер версії конфігурації |
| `.env.production` → вшито при build | `.env` читається під час роботи | — (параметри в базі) |
| `proxy` у dev | — | — |
| `base` | `FORCE_SCRIPT_NAME`, `STATIC_URL` | ім'я публікації `/ibis/` |
| `package-lock.json` | `pip freeze` | — |

---

## 3. Практика: React SPA до `core1` з уроку 28

Папка `Урок 34/практика/frontend`. Бекенд — **без змін** `core1` з
уроку 28 (`Урок 28/практика/core1`, venv уроку 26, порт **8028**).
Зв'язок — через proxy Vite, тому `CORS_ALLOWED_ORIGINS` (там
`localhost:3000`) не чіпали.

### 3.1. Як створено

```powershell
cd "D:\PY\Урок 34\практика"
npm create vite@latest frontend -- --template react --no-interactive
cd frontend
npm install
npm install react-router-dom
```

`--no-interactive` — не питати нічого (create-vite 9 інакше пропонує
одразу встановити й запустити). Із шаблону прибрано демо: `App.css`,
`assets/hero.png`, `react.svg`, `vite.svg`, `public/icons.svg`.

### 3.2. Запуск — два вікна

```powershell
# вікно 1 — Django
cd "D:\PY\Урок 28\практика\core1"
& "D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8028

# вікно 2 — фронтенд
cd "D:\PY\Урок 34\практика\frontend"
npm run dev
```

Відкривати **http://localhost:5173** (див. пастку 3.5 про
`127.0.0.1`).

### 3.3. Файли

```
frontend/
├── index.html              lang="uk", title «Books — core1»
├── vite.config.js          alias @ → src, port 5173 strictPort, proxy /api → 127.0.0.1:8028
├── .env.development        VITE_API_URL=/api
├── .env.production         VITE_API_URL=/api  (за nginx той самий шлях)
└── src/
    ├── main.jsx            StrictMode + BrowserRouter
    ├── App.jsx             меню + Routes: /, /books/:id, /login, /new, *
    ├── api.js              login, logout, apiFetch (Bearer + 401 → refresh → повтор), errorText (429)
    ├── index.css
    └── pages/
        ├── BookList.jsx    GET /api/books/?page=&author=  — таблиця, пошук, Назад/Далі
        ├── BookDetail.jsx  GET /api/books/:id/  — BookDetailSerializer: категорія, відгуки
        ├── Login.jsx       POST /api/token/
        └── BookCreate.jsx  POST /api/books/ з токеном → перехід на картку нової книги
```

Як це лягає на `core1`:

| Фронтенд | `core1` |
|---|---|
| `?page=2` | `PageNumberPagination`, `PAGE_SIZE = 5` |
| `?author=Шевч` | `BookFilter.author` — `icontains` |
| картка: категорія, відгуки | `get_serializer_class` → `BookDetailSerializer` для `retrieve` |
| «Додати книгу» лише після входу | `IsAuthenticatedOrReadOnly`; `owner` ставить `perform_create` |
| дата з `<input type="date">` + `T00:00:00Z` | `published_date` — `DateTimeField` |
| access живе 5 хв → `apiFetch` сам оновлює | `SIMPLE_JWT` `ACCESS_TOKEN_LIFETIME` |

Стан фільтра й сторінки — в адресі (`useSearchParams`), а не тільки в
`useState`: F5 і «Назад» у браузері зберігають сторінку й пошук.

### 3.4. Перевірено (8 грудня 2026)

- список: «Усього: 10», 5 рядків, «Далі →» активна, «← Назад» — ні;
- клік «Кобзар» → `/books/6`: категорія «Поезія», 2 відгуки;
- F5 на `/books/1` → 200 (dev-сервер Vite сам віддає `index.html`
  на будь-який шлях; на проді це робить `try_files`, розділ 1.8);
- `npm run build` → `dist/assets/index-*.js` 265 КБ (gzip 84 КБ);
  `npm run lint` (oxlint) — чисто;
- вхід і «Додати книгу» — перевірити самому під своїм користувачем
  (пароль у `Admin` — ваш; `demo` без пароля не увійде).

### 3.5. Що вилізло на практиці

**StrictMode + тротлинг = 429.** У лозі Django кожна сторінка — **два**
однакові запити:

```
"GET /api/books/?page=1 HTTP/1.1" 200
"GET /api/books/?page=1 HTTP/1.1" 200
"GET /api/books/6/ HTTP/1.1" 200
"GET /api/books/6/ HTTP/1.1" 200
Too Many Requests: /api/books/
"GET /api/books/?page=2 HTTP/1.1" 429
```

У розробці `<StrictMode>` навмисно запускає `useEffect` двічі (шукає
ефекти без прибирання). У `core1` анонімам — `5/minute` (урок 27) →
третя сторінка вже `429`. Фронтенд показує «Забагато запитів
(тротлінг DRF), зачекайте хвилину» (`errorText` в `api.js`). Після
входу ліміт `user` — 10/хв. На проді (`npm run build`) StrictMode
двічі не викликає.

**`localhost` ≠ `127.0.0.1` для Vite на Windows.** `netstat`:
`[::1]:5173` — Vite слухає лише IPv6-localhost. `http://127.0.0.1:5173`
не відкривається, `http://localhost:5173` — так. Щоб працювало обидва
— `server.host: "127.0.0.1"` або `npm run dev -- --host`.

**`next` з DRF вказує не туди.** У відповіді через proxy:
`"next": "http://127.0.0.1:8028/api/books/?page=2"` — абсолютна адреса
Django, а не 5173. Якщо зробити `fetch(data.next)`, браузер піде
напряму на 8028 → CORS. Тому `BookList` бере з `next`/`previous` лише
«є/нема» (активність кнопки), а запит будує сам з номером сторінки.

**`<input type="date">` дає `2026-12-08`, а поле — `DateTimeField`.**
DRF прийме і просту дату, але час без зони прочитає в `TIME_ZONE`
сервера; `T00:00:00Z` робить його однозначним — північ за UTC.

---

## 4. DRF API і мережа: DMZ, внутрішня підмережа, nginx-брама

Питання на занятті: «API — це коли в застосунок заходять з інтернету?
Адмін казав: дві підмережі, перша — загальна ізольована, друга — наша
із застосунком і базою; пройшов автентифікацію — nginx пускає у
внутрішню». Це **дві різні речі**, які на проді працюють разом.

### 4.1. API — це «що», мережа — це «звідки»

**API (DRF)** — спосіб, яким **програма** розмовляє з Django: запит
`GET /api/books/` → відповідь JSON. Не сторінка для людини, а «вікно
видачі» для інших програм. Хто ним користується:

| Клієнт | Приклад |
|---|---|
| наш фронтенд (SPA) | React з розділу 3 |
| мобільний застосунок | Android / iOS |
| інша система | 1С через `HTTPСоединение`, Celery-воркер, скрипт |

Чи доступний API з інтернету — **не питання DRF**. Той самий код
може:

- слухати лише всередині закритої мережі (бачать тільки свої сервіси);
- бути відкритим назовні через nginx;
- бути відкритим назовні, але тільки після входу (те, що описав адмін).

Це вирішує **мережа + nginx**, а не Django.

### 4.2. Схема, яку описав адмін

```
                  ІНТЕРНЕТ / офісна мережа
                           │  тільки 443 (HTTPS)
                           ▼
  ┌──────────────── Підмережа 1: DMZ ("загальна ізольована") ────────────────┐
  │                                                                          │
  │   nginx (reverse proxy)  ── 1) є вхід? ──►  сервіс автентифікації        │
  │        │                 ◄── 200 / 401 ──   (Django / oauth2-proxy /     │
  │        │                                     Keycloak, AD/LDAP)          │
  └────────┼─────────────────────────────────────────────────────────────────┘
           │ 2) так → пересилає запит (proxy_pass), тільки порт 8000
           ▼
  ┌──────────────── Підмережа 2: внутрішня ("наша") ─────────────────────────┐
  │                                                                          │
  │   gunicorn + Django/DRF  ──►  PostgreSQL :5432                           │
  │                          ──►  Redis :6379, Celery-воркер                 │
  │                                                                          │
  │   з інтернету сюди маршруту НЕМАЄ                                        │
  └──────────────────────────────────────────────────────────────────────────┘
```

**DMZ** (demilitarized zone, «демілітаризована зона») — підмережа між
інтернетом і внутрішньою мережею. Там лише те, що мусить бути видно
ззовні: nginx. Якщо nginx зламають — у зломника нема бази й коду, лише
проксі, з якого назовні відкрито один порт до застосунку.

**Головне уточнення:** користувача **не переводять** у внутрішню
мережу. Його комп'ютер так і лишається в інтернеті. nginx — це
посередник: приймає запит, перевіряє вхід і **сам** робить запит
у внутрішню мережу від свого імені, а відповідь передає назад. Як
працівник на прохідній: відвідувач у цех не заходить, працівник бере
його папір, несе в цех і виносить відповідь.

(Коли користувача справді «пускають у мережу» — це **VPN**, розділ
4.7.)

### 4.3. Крок за кроком: запит користувача

1. Браузер: `GET https://app.example.com/api/books/`. DNS (урок 33)
   дає публічну адресу nginx у DMZ.
2. nginx знімає HTTPS (сертифікат лежить тут).
3. nginx робить **внутрішній підзапит** до сервісу автентифікації:
   «ось cookie / токен цього запиту — він свій?»
4. Сервіс відповідає:
   - `200` + заголовок `X-Auth-User: ivanenko` — свій;
   - `401` — ні.
5. `401` → nginx не йде далі: для сторінки — редирект на `/login/`,
   для API — `401` у JSON. **У внутрішню мережу запит не потрапив.**
6. `200` → nginx пересилає запит на `web:8000` у внутрішню
   підмережу, додає `X-Auth-User`, `X-Forwarded-Proto`, `X-Real-IP`.
7. Django/DRF обробляє: **власні** права (`IsOwnerOrReadOnly`,
   групи), ходить у PostgreSQL, віддає JSON.
8. nginx повертає відповідь браузеру.

Дві перевірки — це не дубль:

| Рівень | Що вирішує | Чим |
|---|---|---|
| nginx-брама | «чи пускати взагалі хоч кудись» — свій / чужий | `auth_request`, oauth2-proxy |
| Django / DRF | «що саме цьому користувачу можна» — чужу книгу не редагувати | `permission_classes`, групи |

Якщо брамою щось пропустять (помилка в конфігу) — Django все одно не
віддасть чуже. Це називається **захист у глибину**.

### 4.4. nginx: `auth_request`

Модуль `ngx_http_auth_request_module` — є в офіційному образі
`nginx`. Для кожного запиту робить підзапит; `2xx` — пропустити,
`401`/`403` — відмовити.

```nginx
upstream app {
    server web:8000;                          # gunicorn у внутрішній мережі
}

server {
    listen 443 ssl;
    server_name app.example.com;
    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    # 1. підзапит перевірки — ззовні недоступний (internal)
    location = /_auth {
        internal;
        proxy_pass http://app/auth/check/;
        proxy_pass_request_body off;          # тіло не потрібне, лише cookie/заголовки
        proxy_set_header Content-Length "";
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header Host $host;          # інакше Host = "app" → Django 400 (ALLOWED_HOSTS)
    }

    # 2. що відкрито без входу: сторінка входу, видача токена, health-check
    location /login/     { proxy_pass http://app; }
    location /api/token/ { proxy_pass http://app; }
    location = /health/  { proxy_pass http://app; }

    # 3. API — без входу 401 (фронтенд сам покаже форму входу)
    location /api/ {
        auth_request /_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;
        proxy_set_header X-Auth-User $auth_user;   # перезаписує те, що прислав клієнт
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://app;
    }

    # 4. сторінки — без входу редирект на /login/
    location / {
        auth_request /_auth;
        error_page 401 = @login;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://app;
    }

    location @login {
        return 302 /login/?next=$request_uri;
    }
}
```

`proxy_set_header X-Auth-User $auth_user` важливий: інакше хитрий
клієнт сам надішле `X-Auth-User: admin`. Django може довіряти цьому
заголовку **лише тому**, що до нього нема іншого шляху, крім через
nginx (внутрішня мережа).

### 4.5. Хто перевіряє вхід — три варіанти

**A. Сам Django** — найпростіше, коли користувачі вже в Django:

```python
# accounts/views.py
from django.http import HttpResponse


def auth_check(request):
    """Перевірка входу для nginx auth_request."""
    if not request.user.is_authenticated:      # сесія з cookie sessionid
        return HttpResponse(status=401)
    response = HttpResponse(status=200)
    response["X-Auth-User"] = request.user.username
    return response
```

```python
# urls.py
path("auth/check/", auth_check),
```

Тут вхід — **сесія в cookie**, бо браузер при звичайному переході
по сторінці сам надсилає cookie, а заголовок `Authorization: Bearer`
— ні (його додає лише наш JS у `fetch`). Для SPA + JWT тоді кладуть
токен в `httpOnly` cookie (розділ 1.6) і в `auth_check` перевіряють
його через `JWTAuthentication().get_validated_token(...)`.

**B. oauth2-proxy + Keycloak / Authentik** — окремі сервіси входу
(SSO, «єдиний вхід»). Користувачі — з **Active Directory / LDAP**
компанії, тобто зі своїм доменним логіном. nginx через
`auth_request` питає oauth2-proxy, той — Keycloak. Django отримує
готове `X-Auth-User` і сам паролів не зберігає. Для робочого проєкту з
працівниками в домені — найімовірніший варіант.

**C. Без брами в nginx** — nginx лише пересилає, вхід повністю в
DRF (JWT, як в уроці 28). Простіше, але тоді будь-який запит з
інтернету **доходить** до Django у внутрішній мережі — саме від цього
адмін і хоче захиститися.

### 4.6. Те саме в Docker Compose — дві мережі

```yaml
services:
  nginx:
    image: nginx:1.29-alpine
    ports:
      - "443:443"                 # назовні — тільки nginx
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./certs:/etc/nginx/certs:ro
    networks: [dmz, internal]     # у двох мережах — міст між ними

  web:
    build: .
    command: gunicorn config.wsgi:application -b 0.0.0.0:8000 -w 3
    env_file: .env
    networks: [internal]          # ports: немає — ззовні не дістати

  db:
    image: postgres:17
    env_file: .env
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks: [internal]

networks:
  dmz: {}
  internal:
    internal: true                # без виходу в інтернет і без входу ззовні

volumes:
  pgdata:
```

| Сервіс | Мережі | Що бачить |
|---|---|---|
| nginx | `dmz` + `internal` | інтернет (через `ports`) і `web` |
| web | `internal` | `db`, `nginx`; інтернету — ні |
| db | `internal` | `web`; назовні порт 5432 **не** опубліковано |

`internal: true` закриває і **вихід** в інтернет: Django не надішле
лист через зовнішній SMTP, не достукається до Sentry чи стороннього API.
Якщо треба — окрема мережа `egress` лише для того сервісу або вихід
через свій проксі-шлюз (так у нас ходять в інтернет агенти на сервері
ai — через `/web/` шлюз).

Строгіше — три мережі: `dmz` (nginx), `app` (nginx + web),
`data` (web + db). Тоді навіть зламаний nginx не бачить базу.

### 4.7. Те саме на справжніх серверах — фаєрвол

Коли DMZ і внутрішня мережа — окремі VLAN/підмережі (а не Docker),
межу тримають правила фаєрвола. Приклад, що попросити в адміна:

| Звідки | Куди | Порт | Дозволено |
|---|---|---|---|
| інтернет | nginx (DMZ) | 443 (і 80 для редиректу) | так |
| інтернет | будь-що у внутрішній | будь-який | **ні** |
| nginx (DMZ) | застосунок (внутр.) | 8000 | так |
| nginx (DMZ) | база (внутр.) | 5432 | **ні** |
| застосунок | база | 5432 | так |
| застосунок | інтернет | 443 | тільки якщо треба (SMTP, API), краще через проксі |
| адміни | сервери | 22 (SSH) | лише з VPN / адмінської мережі |

**VPN** (WireGuard, OpenVPN) — інший підхід: користувач проходить
автентифікацію і його комп'ютер **справді** отримує адресу у
внутрішній мережі. Це для адмінів і розробників (SSH, база), а не
для звичайних користувачів сайту.

### 4.8. Що уточнити в адміна перед реалізацією

1. Де закінчується HTTPS і хто дає сертифікат — nginx у DMZ?
2. Звідки користувачі: свої в Django чи доменні (AD/LDAP)? Від цього
   — варіант A чи B (4.5).
3. Чи є вже Keycloak / SSO в компанії?
4. Які порти відкриті DMZ → внутрішня? (потрібен лише порт
   gunicorn).
5. Чи потрібен застосунку вихід в інтернет — пошта, Sentry, зовнішні
   API — і через що.
6. Що відкрито без входу: `/login/`, `/api/token/`, `/health/`
   (для моніторингу, урок 31), статика сторінки входу.
7. Куди йдуть логи nginx і хто бачить відмови `401`.
8. Чи потрібен доступ інших систем (1С, мобільний) — їм вхід через
   браузер не підходить, потрібен ключ / токен у заголовку (як
   `X-Api-Key` у stats-db).

### 4.9. Пастки

| Пастка | Наслідок |
|---|---|
| у `web` або `db` залишили `ports:` | доступні з інтернету в обхід nginx |
| не перезаписано `X-Auth-User` у nginx | клієнт сам себе «авторизує» заголовком |
| брама в nginx, а в DRF `AllowAny` | помилка в конфігу nginx → усе відкрито |
| `/login/` теж під `auth_request` | нескінченний редирект на вхід |
| сторінки на JWT у `localStorage` | `auth_request` не бачить токен при звичайному переході — потрібна cookie |
| `internal: true`, а застосунок шле пошту назовні | таймаут на відправці |
| `ALLOWED_HOSTS` без імені, з яким nginx ходить (`Host $host`) | `400 Bad Request` |
| нема `X-Forwarded-Proto` | `ERR_TOO_MANY_REDIRECTS` (урок 33) |
| у `location = /_auth` нема `Host $host` | підзапит іде з `Host: app` (ім'я upstream) → Django `400`, nginx → `500` для всіх |
| health-check під входом | моніторинг бачить «лежить», хоча працює |

### 4.10. Як у 1С

| Схема | 1С |
|---|---|
| nginx у DMZ | Apache / IIS з публікацією бази, винесений у DMZ |
| застосунок і БД у внутрішній мережі | сервер 1С (`rphost`) і SQL у внутрішній мережі |
| порт DMZ → внутр. лише 8000 | з веб-сервера відкриті лише порти кластера 1С (1540–1541, 1560–1591) |
| `auth_request` / SSO | ОС-автентифікація (доменна) на публікації |
| права в DRF | ролі 1С та RLS |
| API (DRF) для інших систем | HTTP-сервіс `/hs/...` |
| VPN | RDP / тонкий клієнт через VPN до внутрішньої мережі |

---

## 5. Те саме на FastAPI

Схема розділу 4 від фреймворку не залежить: nginx, підмережі й
фаєрвол однакові. Міняється тільки **хто відповідає на `/_auth`**.

### 5.1. Чим FastAPI-сервіс відрізняється від Django-сайту

| | Django-сайт (розділ 4.5) | FastAPI API для мобільних / SPA |
|---|---|---|
| Клієнт | браузер переходить сторінками | застосунок робить запити сам |
| Вхід | сесія в cookie | JWT у заголовку `Authorization: Bearer ...` |
| Що бачить `auth_request` | cookie | заголовок `Authorization` — nginx передає його в підзапит сам |
| Без входу | редирект на `/login/` | просто `401` JSON |
| Перевірка в застосунку | `permission_classes` | `Depends(current_user)` |

Для мобільних клієнтів пастки «JWT у `localStorage` не видно nginx»
немає: токен і так іде в заголовку кожного запиту.

### 5.2. Ендпоінт перевірки

Той самий секрет і та сама функція, що вже перевіряють токен у
`Depends` — щоб правила брами й застосунку не розійшлися.

```python
# core/gate.py
from fastapi import APIRouter, Header, HTTPException, Response

from core.auth import check_not_revoked, decode_token

router = APIRouter()

APP_BY_PREFIX = {
    "/orders/": "orders",
    "/scanner/": "scanner",
}


@router.get("/auth/verify", include_in_schema=False)
async def verify(
    authorization: str = Header(default=""),
    original_uri: str = Header(default="", alias="X-Original-URI"),
) -> Response:
    """Відповідь для nginx auth_request: 204 — пустити, 401/403 — ні."""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401)
    user = decode_token(token)                 # прострочений / підроблений → 401
    await check_not_revoked(user)
    app_id = next(
        (app for prefix, app in APP_BY_PREFIX.items()
         if original_uri.startswith(prefix)),
        None,
    )
    if app_id and user["app_id"] != app_id:   # токен «Сканера» не відкриє «Замовлення»
        raise HTTPException(status_code=403)
    return Response(
        status_code=204,
        headers={"X-Auth-User": user["login"], "X-Auth-App": user["app_id"]},
    )
```

```python
# main.py
app.include_router(gate.router)
```

Чому це дешево: перевірка JWT — лише підпис (HMAC), без бази;
відкликання — один запит до Redis. Але виконується на **кожен**
зовнішній запит; при великому навантаженні — `proxy_cache` у nginx на
30–60 с за ключем `$http_authorization`.

Відповідати nginx можна тільки `2xx`, `401` або `403`. Будь-що інше
(впав сервіс, `500`, таймаут) nginx перетворює на `500` для
користувача — брама є єдиною точкою відмови, тому health-check і
моніторинг на неї обов'язкові.

### 5.3. nginx у DMZ — тільки те, що має бути видно

```nginx
limit_req_zone $binary_remote_addr zone=login:10m rate=10r/m;

upstream api {
    server 10.20.0.10:8050;          # застосунок у внутрішній підмережі
}

server {
    listen 443 ssl;
    server_name api.example.com;

    location = /_auth {
        internal;
        proxy_pass http://api/auth/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header X-Original-URI $request_uri;
    }

    # відкрито без токена — тільки видача токенів, з лімітом
    location ~ ^/(orders|scanner)/token$ {
        limit_req zone=login burst=5 nodelay;
        proxy_pass http://api;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }

    # API застосунків — тільки з токеном
    location ~ ^/(orders|scanner)/ {
        auth_request /_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;
        proxy_set_header X-Auth-User $auth_user;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_pass http://api;
    }

    # усе інше (docs, openapi.json, службові, звіти) ззовні не існує
    location / {
        return 404;
    }
}
```

Найсильніший захист тут — не `auth_request`, а **білий список**
`location`: внутрішні служби в DMZ-конфіг просто не потрапляють.

### 5.4. Два входи

```
офіс, Wi-Fi складу, 1С ──► внутрішній nginx (allow 10.0.0.0/8; deny all) ──┐
                                                                           ├─► застосунок ─► БД
інтернет (телефони) ──► nginx у DMZ (білий список + auth_request) ─────────┘
```

Внутрішні клієнти і 1С ходять як раніше, напряму. DMZ — додатковий
вхід лише для тих, хто поза мережею, і лише до потрібних шляхів.

### 5.5. Пастки FastAPI за брамою

| Пастка | Наслідок |
|---|---|
| uvicorn без `--proxy-headers` або адреса DMZ-nginx не в `FORWARDED_ALLOW_IPS` | у логах і лімітах входу — IP nginx, а не телефона; лімит по IP блокує всіх одразу |
| `/docs`, `/openapi.json` не закриті в DMZ | ззовні видно всі ендпоінти й схеми |
| `proxy_set_header Host` на рівні `server`, а в `location` свій `proxy_set_header` | заголовки `server` у цей `location` **не успадковуються** — `Host` губиться; спільні заголовки — `include` у кожен `location` |
| `verify` з `async`, але всередині синхронний важкий виклик | стоїть event loop — і вся брама (урок 33) |
| ендпоінт без `Depends(current_user)` «бо nginx перевіряє» | помилка в конфігу nginx → відкрито |
| `Response` з тілом на `auth_request` | зайве; достатньо `204` + заголовки |
| у DMZ-nginx `location /` з `proxy_pass` «на все» | назовні виходить усе, що є в застосунку |

---

## 6. Етап деплою: SPA + DRF разом

Урок 33 викладав **один** Django-проєкт. Тепер частин дві, і вони
різні за природою:

| | Бекенд (DRF) | Фронтенд (React / Vue) |
|---|---|---|
| що це на проді | **процес** (gunicorn), що працює постійно | **файли** (`dist/`), процесу немає |
| збирання | `pip install` у Docker-образ | `npm run build` → `index.html` + `assets/` |
| хто віддає | gunicorn за nginx | сам nginx, як картинки |
| налаштування | змінні середовища **під час запуску** | змінні `VITE_*` **під час збирання** (вшиті в JS) |
| секрети | так, тут їм місце | **ніколи** — усе, що в бандлі, бачить кожен |
| оновлення | новий образ, `migrate`, перезапуск | нові файли; кеш браузера — пастка |

### 6.1. Схема

```
браузер ──► :80/443  nginx (контейнер web) ───────────── мережа edge
                     │  /            → index.html, assets/ (файли з dist)
                     │  /static/     → статика Django (адмінка, DRF) — volume
                     │  /api/, /admin/ ─► gunicorn :8000 (backend)
                     │                       │
                     └───────────── мережа internal (без виходу назовні)
                                             ▼
                                        PostgreSQL (db)
```

Фронтенд і API **на одному домені** → браузер не бачить «чужого
origin» → CORS не потрібен (`CORS_ALLOWED_ORIGINS = []`). У розробці
те саме робив proxy Vite (розділ 1.5), на проді — nginx.

### 6.2. Дев'ять кроків уроку 33 — для двох частин

| № | Крок | Бекенд | Фронтенд |
|---|---|---|---|
| 1 | app | `settings_prod.py`, тести, `check --deploy` | `npm run lint`, `npm run build` локально без помилок |
| 2 | інфраструктура | PostgreSQL, сервер, домен, 80/443 | — (той самий nginx) |
| 3 | image | `backend.Dockerfile` | `frontend.Dockerfile`: Node збирає → nginx роздає |
| 4 | передача | `docker push` / `save` | так само — це теж образ |
| 5 | env | `.env` на сервері: ключі, паролі | `VITE_API_URL=/api` — **відносний**, тоді одна збірка годиться скрізь |
| 6 | run | `docker compose up -d` | у тому ж compose |
| 7 | migrate | окремий сервіс `migrate` **до** старту backend | — |
| 8 | nginx | `proxy_pass` на gunicorn | `try_files ... /index.html`, кеш `assets/` |
| 9 | моніторинг | логи gunicorn, Sentry | Sentry для JS, консоль браузера |

### 6.3. Практика: `практика/deploy/`

Той самий фронтенд (розділ 3) і `core1` з уроку 28 — у Docker.
`core1` **не змінено**: прод-налаштування лежать поруч і докладаються в
образ під час збирання.

| Файл | Що робить |
|---|---|
| `settings_prod.py` | `from .settings import *` + усе секретне й серверне зі змінних середовища |
| `requirements.txt` | пакети core1 + `gunicorn` + `psycopg` (PostgreSQL) |
| `backend.Dockerfile` | python:3.12-slim, `pip install`, код, користувач `app` (не root), gunicorn |
| `backend.Dockerfile.dockerignore` | **не** брати в образ `db.sqlite3`, `__pycache__`, `http-client*.json` (там паролі Postman/PyCharm) |
| `frontend.Dockerfile` | два етапи: `node:24-alpine` робить `npm ci` + `npm run build`, у `nginx:alpine` іде **тільки** `dist/` |
| `frontend.Dockerfile.dockerignore` | без `node_modules`, `dist` |
| `nginx.conf` | `/api/`, `/admin/` → gunicorn; `/static/`; `/assets/` на рік; `/` → `index.html` |
| `compose.yml` | `db` → `migrate` → `backend` → `web`; мережі `internal` і `edge` |
| `.env.example` | шаблон змінних (без значень секретів) — у git |
| `make_env.py` | створює `.env` з випадковими секретами, на екран їх не друкує |
| `.gitignore` | `.env` |

**Багатоетапний Dockerfile фронтенду:**

```dockerfile
FROM node:24-alpine AS build      # етап 1: є Node, npm, node_modules (сотні МБ)
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci                        # рівно те, що в lock-файлі
COPY . .
RUN npm run build                 # → /app/dist

FROM nginx:1.29-alpine            # етап 2: тільки nginx + готові файли
COPY --from=deploy nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
```

У кінцевому образі немає ні Node, ні `node_modules`, ні вихідного коду
— лише кілька сотень КБ статики.

**Порядок запуску в `compose.yml`:**

```yaml
  migrate:
    <<: *backend
    command: sh -c "python manage.py migrate --noinput && python manage.py collectstatic --noinput"
    depends_on:
      db:
        condition: service_healthy                    # чекати, поки PostgreSQL прийме з'єднання

  backend:
    <<: *backend
    depends_on:
      migrate:
        condition: service_completed_successfully     # стартувати тільки після успішної міграції
```

Це та пастка з уроку 33 (12.1): «`migrate` після `run app`» — тут
новий код **не стартує**, доки міграція не пройшла; впала міграція —
старий контейнер працює далі.

**Мережі** — та сама ідея, що в розділі 4.6:

```yaml
networks:
  edge:                # сюди дивиться порт 8034
  internal:
    internal: true     # db і backend: ні входу ззовні, ні виходу в інтернет
```

`web` (nginx) — в обох мережах, це єдині «двері».

**Кеш у `nginx.conf`:**

```nginx
location /assets/ {                 # index-Bx3k9.js — хеш в імені міняється з кожною збіркою
    add_header Cache-Control "public, max-age=31536000, immutable";
    try_files $uri =404;
}

location / {                        # index.html — завжди питати сервер
    add_header Cache-Control "no-cache";
    try_files $uri $uri/ /index.html;
}
```

Якщо закешувати і `index.html` — після деплою користувач далі бачить
стару версію (стара сторінка посилається на старі `assets/`).

### 6.4. Секретні ключі

**Що таке секрет у нашому проєкті:**

| Секрет | Що ним роблять | Якщо вкрали |
|---|---|---|
| `SECRET_KEY` (Django) | підпис сесій, CSRF-токенів, посилань скидання пароля | підробка сесій, скидання паролів |
| ключ підпису JWT | simplejwt підписує access/refresh; за замовчуванням це **той самий `SECRET_KEY`** | можна **самому випустити токен** будь-якого користувача, хоч адміна, без пароля |
| `POSTGRES_PASSWORD` | вхід у базу | усі дані |
| ключі зовнішніх сервісів | Sentry DSN, SMTP, оплата, ШІ-API | гроші, розсилка спаму від вашого імені |

**Де секретів бути не повинно:**

| Місце | Чому |
|---|---|
| код і git | історія вічна: видалений коміт усе одно лишається у клонах, форках, кешах GitHub |
| Docker-образ | `docker history`, шари образу — витягнути можна з будь-якої копії образу в реєстрі |
| **фронтенд** | `VITE_*` вшиваються в JS — їх видно в DevTools. У браузера **немає** способу сховати ключ |
| логи | `print(settings.DATABASES)` → пароль у Sentry і у файлі логів |
| чат, пошта, скріншоти | розходяться неконтрольовано |

У `core1/settings.py` (урок 28) `SECRET_KEY = "django-insecure-…"` —
прямо в коді. Для навчання так і генерує `startproject`, префікс
`django-insecure-` для того, щоб `check --deploy` кричав. На прод цей
ключ іти не може: він уже в git.

**Де секрети мають бути:**

1. **Змінні середовища** з `.env` на сервері (права `600`, власник —
   той, хто запускає compose). У git — тільки `.env.example` з
   порожніми значеннями.
2. **Docker / Compose secrets** — файл монтується в
   `/run/secrets/<ім'я>`, не видно в `docker inspect` (на відміну від
   `environment`).
3. **Секрети CI** (GitHub Actions → Settings → Secrets, урок 32) —
   пайплайн підставляє їх під час деплою.
4. **Менеджер секретів** (HashiCorp Vault, AWS Secrets Manager) — для
   великих систем; людям — менеджер паролів.

**Як у нас:**

```python
# settings_prod.py
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]   # [] а не .get(): нема ключа — не стартувати
SIMPLE_JWT = {
    **SIMPLE_JWT,
    "SIGNING_KEY": os.environ.get("JWT_SIGNING_KEY", SECRET_KEY),   # окремий ключ для JWT
}
```

`os.environ["..."]` замість `.get("...", "якийсь-дефолт")`: з дефолтом
сервер тихо стартує зі **слабким** ключем, якого забули задати. Краще
впасти з `KeyError` при старті.

**Згенерувати ключ:**

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Або як у практиці — `python make_env.py`: пише випадкові значення
одразу у `.env`, **не друкуючи** їх (на екрані й в історії терміналу
нічого не лишається).

**`python-dotenv` — `.env` без Docker.** Docker сам читає `.env`
(`env_file:` у compose). А при запуску `manage.py runserver` чи
`gunicorn` напряму файл ніхто не читає — `os.environ["DJANGO_SECRET_KEY"]`
дасть `KeyError`. Це робить бібліотека `python-dotenv`:

```powershell
pip install python-dotenv
```

```python
# settings.py
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")             # рядки ІМ'Я=значення → os.environ

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG") == "True"
```

| Що | Як поводиться |
|---|---|
| змінна вже є в середовищі (сервер, CI, Docker) | `load_dotenv` її **не** перезаписує (`override=False` за замовчуванням) — справжнє середовище важливіше за файл |
| файлу `.env` немає | помилки немає, просто нічого не завантажено → далі `KeyError` на `os.environ[...]` |
| `.env` у git | секрет у git — `.env` одразу в `.gitignore`, у git тільки `.env.example` |
| значення — завжди рядок | `"False"` — непорожній рядок → `bool("False") is True`; тому порівнюємо `== "True"` |

Альтернатива — `django-environ` (`env.bool("DEBUG")`, `env.db()`
розбирає `DATABASE_URL`), ідея та сама.

**Зміна ключа (ротація)** — що зламається:

| Змінили | Наслідок |
|---|---|
| `SECRET_KEY` | усі вийшли з адмінки (сесії), посилання «скинути пароль» недійсні |
| ключ JWT | усі access/refresh недійсні → SPA отримує 401 → refresh теж 401 → користувач на `/login` |
| `POSTGRES_PASSWORD` | міняти **і** в базі (`ALTER USER`), **і** в `.env`; змінна `POSTGRES_PASSWORD` діє лише при **першому** створенні тому бази |

Плавна ротація `SECRET_KEY` — `SECRET_KEY_FALLBACKS = [старий]`
(Django 4.1+): нові підписи — новим ключем, старі ще приймаються; через
якийсь час старий прибрати. Окремий `JWT_SIGNING_KEY` дає змогу
«вигнати всіх з мобільних/SPA» (вкрадений токен), не чіпаючи сесії
адмінки.

**Ключ потрапив у git / чат — що робити:** вважати скомпрометованим і
**змінити**. Почистити історію (`git filter-repo`) — корисно, але не
достатньо: копії вже могли розійтися.

**Фронтенду потрібен ключ стороннього API** (карти, ШІ, оплата) — не
класти в `VITE_*`, а зробити ендпоінт у DRF, який сам іде в сторонній
сервіс із ключем із `.env`; фронтенд звертається тільки до свого API.

Перевірка, що прод-налаштування на місці:

```powershell
docker compose exec backend python manage.py check --deploy
```

### 6.5. Запуск

```powershell
cd "D:\PY\Урок 34\практика\deploy"
python make_env.py                      # один раз: .env з випадковими секретами
docker compose up -d --build            # зібрати 2 образи, підняти 4 сервіси
docker compose ps                       # migrate — Exited (0), решта — Up
docker compose exec backend python manage.py createsuperuser --noinput   # логін/пароль з .env
```

Відкрити <http://localhost:8034>. Пароль адміна — у
`.env` (`DJANGO_SUPERUSER_PASSWORD`), у чат і конспект його не писати.

Оновлення після зміни коду:

```powershell
docker compose up -d --build            # migrate відпрацює знову, потім backend і web
```

Зупинити: `docker compose down` (база в томі `pgdata` лишається);
`docker compose down -v` — **з видаленням бази**.

**Перевірено (8 грудня 2026)** — `python smoke_test.py` (бере логін і
пароль з `.env`, на екран їх не друкує):

```
OK  / -> index.html no-cache
OK  /books/1 (маршрут SPA)
OK  /assets/index-DVrjVZYc.js public, max-age=31536000, immutable
OK  /static/ (collectstatic)
OK  GET /api/books/ {"count":0,"next":null,"previous":null,"results":[]}
OK  POST /api/token/
OK  POST /api/books/ з JWT {"id":1,"title":"Деплой без болю",...}
OK  POST без токена -> 401
```

- образи: `books34-web` — 93 МБ (nginx + статика, без Node), `books34-backend` — 273 МБ;
- в образі бекенду немає `db.sqlite3` і `http-client*.json` — `.dockerignore` спрацював;
- `check --deploy` — 4 попередження, усі про HTTPS (`SECURE_SSL_REDIRECT`,
  `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HSTS): локально HTTPS
  немає; на сервері вмикається `DJANGO_SSL_REDIRECT=True`. Попередження
  про слабкий `SECRET_KEY` **немає** — ключ з `make_env.py`;
- **що вилізло:** `migrate` і `backend` спершу обидва мали `build:` з
  одним ім'ям образу → паралельне збирання, помилка `image ... already
  exists`. Тепер `build:` тільки в `backend`, `migrate` бере готовий
  образ (`pull_policy: never`);
- **секрети з `env_file` видно в `docker inspect`** (розділ
  `Config.Env`) кожному, хто має доступ до Docker на сервері. Для
  навчального стенду нормально, на проді — Compose secrets (6.4).

### 6.6. Пастки деплою SPA + API

| Пастка | Наслідок |
|---|---|
| `VITE_API_URL=http://localhost:8028/api` у прод-збірці | у користувача браузер іде на **його** localhost; збірка під кожен домен окремо |
| немає `try_files ... /index.html` | F5 на `/books/5` → 404 |
| `index.html` закешований | після деплою стара версія, поки не Ctrl+F5 |
| секрет у `VITE_*` | ключ у JS, видно всім |
| `SECRET_KEY` з `.get(..., "dev-key")` | прод стартує з відомим ключем → підробка JWT |
| `.env` без `.gitignore` або без `.dockerignore` | секрети в git / в образі |
| `http-client.private.env.json` потрапив в образ | паролі з PyCharm HTTP Client — у кожній копії образу |
| backend стартує раніше за `migrate` | 500 на нових полях |
| `collectstatic` не зроблено або том не спільний з nginx | адмінка і сторінки DRF без стилів |
| `DEBUG=True` на проді | при помилці — сторінка з налаштуваннями та шляхами |
| тротлінг DRF за nginx без `NUM_PROXIES` | ліміт рахується по `X-Forwarded-For`, який клієнт може підробити, або по IP nginx — один ліміт на всіх |
| `Host $host` замість `$http_host` при нестандартному порту | DRF у `next` пише адресу без порту → посилання пагінації ведуть не туди |

### 6.7. Як у 1С

| Деплой SPA + API | 1С |
|---|---|
| `frontend.Dockerfile` (збирання → тільки статика) | публікація тонкого/веб-клієнта: на веб-сервер іде лише те, що віддається |
| `backend` + `migrate` | оновлення конфігурації БД, потім запуск сеансів |
| `.env` на сервері, не в git | параметри підключення до кластера на сервері, не в `.cf` |
| `SECRET_KEY` | ключ, яким сервер підписує сеанс; витік — вхід без пароля |
| `VITE_*` у бандлі | усе, що є в модулі **на клієнті**, користувач може побачити — секрети тільки в серверних модулях |
| ендпоінт-проксі для чужого API | HTTP-запит до стороннього сервісу з серверного модуля, ключ у константі/безпечному сховищі |

---

## 7. Блочна верстка

**Верстка** — як розставити частини сторінки (шапка, меню, контент,
підвал) на екрані. **Блочна** — сторінку складають з прямокутних
блоків (`<div>` і семантичні теги), а розташування задає CSS.

### 7.1. Звідки назва: таблична проти блочної

| | Таблична (1990-ті – 2000-ні) | Блочна (зараз) |
|---|---|---|
| як | уся сторінка — `<table>`, колонки — `<td>` | блоки `<div>`, `<header>`, `<main>`…; розташування — CSS |
| структура і вигляд | змішані в HTML | HTML — **що це**, CSS — **як виглядає** |
| телефон | таблиця не стискається | блоки перебудовуються (`flex-wrap`, `@media`) |
| читалки екрана, SEO | «таблиця з 3 колонок» | «меню», «основний вміст», «стаття» |
| змінити дизайн | переписати HTML | змінити CSS |

`<table>` лишається — **для табличних даних** (список книг у нашій
SPA, розділ 3), а не для розкладки сторінки.

### 7.2. Блокові й рядкові елементи

| | Блокові (`display: block`) | Рядкові (`display: inline`) |
|---|---|---|
| приклади | `div`, `p`, `h1`–`h6`, `ul`, `li`, `section`, `form` | `span`, `a`, `strong`, `em`, `img`, `input`, `button` |
| з нового рядка | так | ні, стоять у рядку з текстом |
| ширина | уся доступна | за вмістом |
| `width`, `height`, вертикальні `margin` | працюють | **ігноруються** |

`display: inline-block` — у рядку, але розміри задавати можна (кнопки,
бейджі). `display: none` — елемента немає взагалі (не займає місце).

### 7.3. Box model — з чого складається блок

```
┌──────────────── margin (зовнішній відступ, прозорий) ──────────────┐
│  ┌──────────── border (рамка) ───────────────────────────────────┐  │
│  │  ┌──────── padding (внутрішній відступ, фон блоку) ───────┐   │  │
│  │  │                                                        │   │  │
│  │  │                 content (width × height)               │   │  │
│  │  │                                                        │   │  │
│  │  └────────────────────────────────────────────────────────┘   │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

```css
.card {
    width: 300px;
    padding: 16px;
    border: 1px solid #ccc;
    margin: 0 auto;           /* по центру по горизонталі */
}
```

Скільки займе `.card`? За замовчуванням (`box-sizing: content-box`)
`width` — **тільки вміст**: 300 + 2·16 + 2·1 = **334 px**. Тому майже в
кожному проєкті першим рядком:

```css
*, *::before, *::after {
    box-sizing: border-box;   /* width = вміст + padding + border = рівно 300px */
}
```

Пастка: вертикальні `margin` двох блоків поспіль **схлопуються** —
`margin-bottom: 20px` + `margin-top: 30px` дає 30, а не 50.

### 7.4. Семантичні теги

```html
<body>
    <header>логотип, назва</header>
    <nav>меню</nav>
    <main>
        <section>
            <h2>Новинки</h2>
            <article>картка книги</article>
            <article>картка книги</article>
        </section>
        <aside>фільтри / реклама</aside>
    </main>
    <footer>контакти</footer>
</body>
```

Для браузера це ті самі `div` (блокові), різниця — у **сенсі**: читалки
екрана, пошуковики, інші розробники розуміють, де що. `<main>` — один
на сторінку. `div` — коли сенсу немає, просто обгортка для стилів.

### 7.5. Flexbox — у рядок або в стовпчик (одна вісь)

```css
.header {
    display: flex;
    justify-content: space-between;  /* по головній осі: логотип ліворуч, меню праворуч */
    align-items: center;             /* по поперечній: по центру за висотою */
    gap: 16px;                       /* проміжок між дітьми */
}

.cards {
    display: flex;
    flex-wrap: wrap;                 /* не влазить — на новий рядок */
}

.card {
    flex: 1 1 250px;                 /* рости, стискатися, базова ширина 250px */
}
```

| Властивість | Кому | Що робить |
|---|---|---|
| `display: flex` | батьку | діти стають у рядок |
| `flex-direction: column` | батьку | у стовпчик |
| `justify-content` | батьку | розподіл по головній осі: `flex-start`, `center`, `space-between` |
| `align-items` | батьку | по поперечній осі: `stretch`, `center` |
| `gap` | батьку | відступ між дітьми (замість `margin` кожному) |
| `flex: 1` | дитині | забрати вільне місце |

Класичне завдання «блок по центру екрана»:

```css
.page {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 100vh;
}
```

### 7.6. Grid — сітка (дві осі)

```css
.layout {
    display: grid;
    grid-template-columns: 220px 1fr;          /* меню 220px, решта — контент */
    grid-template-rows: auto 1fr auto;         /* шапка, вміст, підвал */
    grid-template-areas:
        "header header"
        "nav    main"
        "footer footer";
    gap: 16px;
    min-height: 100vh;
}

header { grid-area: header; }
nav    { grid-area: nav; }
main   { grid-area: main; }
footer { grid-area: footer; }

.cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));  /* стільки колонок, скільки влізе */
    gap: 16px;
}
```

`fr` — частка вільного місця (`1fr 2fr` — третина і дві третини).

| Flexbox | Grid |
|---|---|
| одна вісь: ряд **або** стовпчик | дві осі: ряди **і** колонки |
| розмір від вмісту | розмір від сітки |
| меню, шапка, кнопки в ряд, картка всередині | каркас сторінки, галерея карток |

Зазвичай разом: каркас — grid, усередині блоків — flex.

### 7.7. Адаптивність — `@media`

```css
@media (max-width: 768px) {        /* екран вужчий за 768px — телефон */
    .layout {
        grid-template-columns: 1fr;
        grid-template-areas:
            "header"
            "nav"
            "main"
            "footer";
    }
}
```

У `<head>` обов'язково (Vite кладе сам):

```html
<meta name="viewport" content="width=device-width, initial-scale=1.0">
```

Без нього телефон малює сторінку як на 980px і зменшує — `@media` не
спрацює.

**Mobile first** — базові стилі під телефон, а `@media (min-width: …)`
додає колонки для ширших екранів.

### 7.8. `position` — вийти з потоку

| Значення | Як |
|---|---|
| `static` | за замовчуванням, у потоці |
| `relative` | у потоці, зсув `top/left` від свого місця; «якір» для `absolute` усередині |
| `absolute` | поза потоком, від найближчого батька з `position` ≠ `static` (бейдж «-20%» у куті картки) |
| `fixed` | від вікна, не скролиться (кнопка «вгору») |
| `sticky` | у потоці, доки не доскролили, далі прилипає (шапка таблиці, меню) |

Розкладку сторінки `absolute` не роблять — тільки flex/grid.

### 7.9. Блочна верстка в React / Vue

Ті самі теги і CSS, відмінності в синтаксисі:

| HTML | React (JSX) | Vue |
|---|---|---|
| `class="card"` | `className="card"` | `class="card"` |
| `style="gap: 8px"` | `style={{ gap: 8 }}` (об'єкт, camelCase) | `:style="{ gap: '8px' }"` |
| `<label for="x">` | `htmlFor="x"` | `for="x"` |
| один `.css` на сайт | `import './BookList.css'` або CSS-модулі `BookList.module.css` | `<style scoped>` у `.vue` |

Компонент = блок: `<BookCard>` — це `<article className="card">` зі
своїм CSS. Блочна верстка й компоненти добре лягають одне на одне.

### 7.10. Пастки

| Пастка | Наслідок |
|---|---|
| `width` у `span` | не працює — рядковий; `display: inline-block` або `block` |
| без `box-sizing: border-box` | блок ширший, ніж `width`, вилазить за батька |
| розкладка `<table>`-ом | не адаптується, читалки бачать таблицю |
| відступи `margin` кожному замість `gap` | зайвий відступ біля краю, схлопування |
| немає `meta viewport` | на телефоні все дрібне, `@media` мовчить |
| `height: 100px` для блоку з текстом | текст вилазить; висота — від вмісту, якщо треба — `min-height` |
| `position: absolute` для всього | при зміні розміру вікна блоки налазять одне на одне |
| `<div>` скрізь замість `<button>`/`<a>` | немає клавіатури, фокусу, читалки не знають, що це кнопка |

### 7.11. Як у 1С

| Верстка | Форма 1С |
|---|---|
| `div`-блок | група форми |
| `display: flex` (рядок) | група «Горизонтальна» |
| `flex-direction: column` | група «Вертикальна» |
| `gap`, `padding` | відступи групи / елементів |
| `flex: 1` | «Розтягувати по горизонталі» |
| `grid` з областями | форма з колонками груп |
| `@media` | різне розміщення для веб-клієнта/мобільного клієнта (адаптивна форма) |
| таблична верстка | табличний документ замість форми — для звіту добре, для інтерфейсу ні |

---

## 8. Як фронтенд зв'язується з бекендом — уся картина

Питання на занятті. Відповідь одним реченням: **фронтенд і бекенд — дві
окремі програми, які спілкуються тільки HTTP-запитами з JSON**;
фронтенд виконується в браузері користувача, бекенд — на сервері.

### 8.0. Схема викладача (Paint, 20:35)

![F (UI + Browser) ↔ REST API (JSON) ↔ B (DB → Server)](img/01_frontend_api_backend.svg)

Що на дошці:

| Блок | Що це |
|---|---|
| **F** — фронтенд | верх — **UI** (те, що бачить користувач: кнопки, таблиці, форми), низ — **Browser** (де цей UI живе і виконується: JS у браузері користувача) |
| **REST API** | «вікно» між ними; дані через нього ходять у форматі **JSON** |
| **B** — бекенд | **DB** (база даних) і **Server** (Django + DRF); стрілка DB → Server: дані з бази бере тільки сервер |
| стрілки F ⇄ API ⇄ B | в обидва боки: туди — запит, назад — відповідь у JSON |

Як читати:

1. Користувач клікає в **UI** → JS у **браузері** робить HTTP-запит до
   **REST API** (`GET /api/books/`).
2. API — це вхід у **бекенд**: сервер (view DRF) бере дані з **DB**
   через ORM.
3. Сервер перетворює їх на **JSON** (serializer) і віддає назад через
   API.
4. Фронтенд отримує JSON і перемальовує **UI**.

На схемі REST API намальоване **окремим блоком**, хоча фізично воно
всередині бекенду (urls + views + serializers DRF). Так підкреслено
головне: F і B **не знають** одне про одного нічого, крім API — це
**контракт** (8.4). Можна замінити React на Vue або Django на FastAPI —
доки API той самий, друга сторона не помітить.

### 8.1. Хто де працює

```
 БРАУЗЕР КОРИСТУВАЧА                          СЕРВЕР
┌──────────────────────────┐                ┌──────────────────────────────┐
│ index.html + JS (React)  │  1. GET /      │ nginx: віддає файли dist/    │
│                          │ ─────────────► │  (один раз — завантажити SPA)│
│ компонент BookList       │                │                              │
│   fetch('/api/books/')   │  2. GET /api/books/?page=1                    │
│                          │ ─────────────► │ nginx → gunicorn → Django    │
│                          │                │   urls → ViewSet → ORM → БД  │
│                          │  3. 200 JSON   │   Serializer: модель → JSON  │
│   setBooks(data.results) │ ◄───────────── │                              │
│   React перемальовує     │                │                              │
│   таблицю                │                │                              │
└──────────────────────────┘                └──────────────────────────────┘
```

Бекенд **не знає**, як виглядає сторінка: віддає тільки дані. Фронтенд
**не має** доступу до бази: тільки до URL API.

### 8.2. Що їх зв'язує — п'ять речей

| № | Що | Де в нашому проєкті | Розділ |
|---|---|---|---|
| 1 | **адреса API** — куди слати | `VITE_API_URL=/api` у `.env.*`; `apiFetch(path)` у `src/api.js` | 1.4, 2.7 |
| 2 | **протокол** — HTTP-методи = дії | `GET` список/картка, `POST` створити, `PUT`/`PATCH` змінити, `DELETE` видалити | 1.4 |
| 3 | **формат** — JSON в обидва боки | DRF `Serializer` ↔ `response.json()` / `JSON.stringify(body)` | 1.4 |
| 4 | **хто я** — автентифікація | JWT: `POST /api/token/` → `Authorization: Bearer <access>`; 401 → refresh | 1.6 |
| 5 | **дозвіл браузера** — той самий origin | dev: proxy Vite; прод: nginx на одному домені; інакше CORS | 1.5, 6.1 |

### 8.3. Один запит від кліку до таблиці

```javascript
// спрощено з src/pages/BookList.jsx (розділ 3)
useEffect(() => {
    apiFetch(`/books/?page=${page}`)          // 1. JS шле HTTP-запит
        .then((r) => r.json())                // 4. текст відповіді → об'єкт JS
        .then((data) => setBooks(data.results)); // 5. стан змінився → React перемальовує
}, [page]);
```

```python
# спрощено з books/views.py (урок 26–28)
class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all()             # 2. Django бере з БД
    serializer_class = BookSerializer         # 3. модель → JSON
```

| Крок | Де | Що відбувається |
|---|---|---|
| 1 | браузер | `fetch` → `GET /api/books/?page=1`, заголовок `Authorization` |
| 2 | сервер | nginx → gunicorn → Django: `urls` → `BookViewSet.list` → права → тротлінг → ORM |
| 3 | сервер | `BookSerializer` → `{"count":10,"next":...,"results":[...]}`, статус 200 |
| 4 | браузер | `r.json()` |
| 5 | браузер | `setBooks(...)` → React оновлює тільки таблицю, сторінка **не перезавантажується** |

### 8.4. Контракт — про що домовляються

Фронтенд і бекенд часто пишуть різні люди. Їх зв'язує **контракт
API**: які URL, які поля в JSON, які коди помилок.

| Бекенд обіцяє | Фронтенд розраховує |
|---|---|
| `GET /api/books/` → `count`, `next`, `previous`, `results[]` | пагінація з `data.next` / `data.previous` |
| `published_date` — дата-час ISO | `'2026-12-08' + 'T00:00:00Z'` (розділ 3) |
| 401 — не увійшов, 403 — не можна, 400 — помилка в полях, 429 — забагато запитів | показати вхід / повідомлення / помилку під полем |

Контракт описують у **OpenAPI** (Swagger): `drf-spectacular` для DRF,
у FastAPI — `/docs` автоматично. Змінили поле на бекенді без
попередження — фронтенд ламається, хоча обидві частини «працюють».

### 8.5. Порівняння зі старим способом (Django-шаблони)

| | Шаблони Django (уроки 10–22) | SPA + API (урок 34) |
|---|---|---|
| що повертає сервер | готовий **HTML** | **JSON** |
| хто малює сторінку | сервер (`render`) | браузер (React) |
| клік по посиланню | нова сторінка цілком | `fetch`, оновлюється шматок |
| форма | `POST` форми + CSRF + редирект | `fetch` з JSON + JWT |
| хто ще може користуватися | тільки браузер | браузер, мобільний застосунок, 1С, скрипт — той самий API |

### 8.6. Як у 1С

| Фронтенд ↔ бекенд | 1С |
|---|---|
| фронтенд у браузері | клієнт (тонкий/веб), `&НаКлієнті` |
| бекенд | сервер 1С, `&НаСервері` |
| HTTP-запит з JSON | виклик серверної процедури — але тут **явний** і через мережу |
| DRF API | HTTP-сервіс 1С (`/hs/books/`) |
| JWT у заголовку | автентифікація HTTP-сервісу |
| з клієнта до бази напряму не можна | з `&НаКлієнті` немає доступу до запитів — тільки через сервер |

---

## 9. Проєкт викладача: `fullstack_task_manager` (20:59–23:01)

Повторено в `практика/fullstack_task_manager/` за скриншотами, код — як у
викладача. Менеджер задач: бекенд на **FastAPI + SQLModel**, фронтенд
окремо (папка поки порожня).

### 9.1. Структура (21:30)

```
fullstack_task_manager/
├── .venv/                  віртуальне оточення (Python 3.11 у викладача)
├── backend/
│   ├── app/
│   │   ├── api/            HTTP: роутери FastAPI (router.py)
│   │   ├── core/           налаштування і підключення: config.py, database.py
│   │   ├── models/         таблиці БД (SQLModel, table=True)
│   │   ├── repositories/   запити до БД: get, list, create, delete
│   │   ├── schemas/        Pydantic-схеми: що приходить і що віддаємо в JSON
│   │   ├── services/       бізнес-логіка: правила, перевірки
│   │   ├── __init__.py
│   │   └── main.py         створення FastAPI(), підключення роутерів
│   ├── .env                значення змінних — НЕ в git
│   └── .env.example        шаблон змінних — у git
├── frontend/               SPA (далі)
├── .gitignore
├── README.md
├── requirements.txt        прямі залежності
└── requirements-lock.txt   pip freeze — точні версії всього
```

`router.py` лежить в `app/api/` (видно в дереві о 21:44). Вміст
`.env.example` на скриншотах не показано.

### 9.2. Шари бекенду — хто кого викликає

```
HTTP-запит ──► api (router)          приймає запит, валідує через schemas, віддає відповідь
                 │
                 ▼
               services               бізнес-правила: «задачу не можна закрити двічі»
                 │
                 ▼
               repositories           тільки робота з БД: session.get / select / add / commit
                 │
                 ▼
               models ──► БД          таблиця Task
core — збоку, для всіх: config (налаштування), database (engine, session)
```

| Шар | Знає про HTTP? | Знає про БД? | Навіщо окремо |
|---|---|---|---|
| `api` | так | ні | замінити REST на інше — не чіпаючи логіку |
| `schemas` | формат JSON | ні | `TaskCreate` (без `id`), `TaskRead` (з `id`) — клієнт не може підсунути `id` |
| `services` | ні | ні (через репозиторій) | логіку можна тестувати без HTTP і без БД |
| `repositories` | ні | так | замінити SQLite на PostgreSQL — правки в одному місці |
| `models` | ні | так | опис таблиць |
| `core` | ні | налаштування з'єднання | одне місце для конфігурації |

Порівняння з Django (уроки 10–28): там шари склеєні фреймворком —
`models.py` (models + repositories через ORM-менеджер), `serializers.py`
(schemas), `views.py` (api + services). У FastAPI структуру обирає сам
розробник — це вона.

### 9.3. `.gitignore` (21:02 → 21:31)

```gitignore
__pycache__
*.py[cod]
*.egg-info/
.pytest_cache/

venv/
.venv/

.env
.env.*
!.env.example

node_modules/
dist/
npm-debug.log*

.idea

*.db
*.sqlite

.DS_Store
Thumbs.db
```

| Рядок | Що виключає |
|---|---|
| `__pycache__`, `*.py[cod]` | скомпільований байткод Python: `.pyc`, `.pyo`, `.pyd` (`[cod]` — один з трьох символів) |
| `*.egg-info/`, `.pytest_cache/` | службові папки збирання пакета і pytest |
| `venv/`, `.venv/` | віртуальне оточення — відтворюється з `requirements` |
| `.env`, `.env.*` | секрети: `.env`, `.env.local`, `.env.production`… |
| `!.env.example` | **`!` — виняток**: шаблон усе ж потрапляє в git |
| `node_modules/`, `dist/`, `npm-debug.log*` | фронтенд: залежності npm (відтворюються `npm ci`), зібраний бандл, логи npm |
| `.idea` | налаштування PyCharm |
| `*.db`, `*.sqlite` | файл бази SQLite — дані не в git |
| `.DS_Store`, `Thumbs.db` | сміття macOS і Windows |

Один `.gitignore` у корені — і для бекенду (Python), і для фронтенду
(Node).

На скриншоті 21:31 рядок 11 ще набирається (`!.env`). Без
продовження до `!.env.example` він **скасував би** рядок 9 — `.env` з
секретами пішов би в git. Перевірити, що ігнорується, а що ні:

```powershell
git check-ignore -v backend/.env backend/.env.example
# .gitignore:9:.env            backend/.env           ← ігнорується
# .gitignore:11:!.env.example  backend/.env.example   ← виняток, у git
```

(перевірено у практиці).

### 9.4. `README.md` (21:04)

```markdown
# Full stack application for task management.



## Technologies

### Backend
- Python
- FastAPI
- SQ
```

(на скриншоті рядок 9 ще набирається — далі `SQLModel`).

### 9.5. `requirements.txt` і `requirements-lock.txt` (21:07, 21:18)

```text
fastapi
uvicorn[standard]
sqlmodel
```

| Пакет | Що це |
|---|---|
| `fastapi` | вебфреймворк (роутери, валідація через Pydantic, `/docs`) |
| `uvicorn[standard]` | ASGI-сервер, що запускає FastAPI; `[standard]` — додатки: `uvloop` (не на Windows), `httptools`, `watchfiles` для `--reload`, `websockets` |
| `sqlmodel` | ORM від автора FastAPI: **одна** класова модель = таблиця SQLAlchemy + схема Pydantic |

Перевірка встановлення (21:18):

```powershell
python -c "import fastapi, uvicorn, sqlmodel, pydantic_setting; print('All dependencies installed successfully!')"
# ModuleNotFoundError: No module named 'pydantic_setting'
```

Помилка у викладача — **одрук**: модуль називається `pydantic_settings`
(з `s`), а пакет для `pip` — `pydantic-settings` (через дефіс). Його
немає в `requirements.txt` на скриншоті 21:07, але `config.py` (21:34)
його імпортує — у `requirements.txt` треба дописати `pydantic-settings`.

```powershell
pip install pydantic-settings
python -c "import fastapi, uvicorn, sqlmodel, pydantic_settings; print('All dependencies installed successfully!')"
# All dependencies installed successfully!
```

Далі:

```powershell
pip freeze > requirements-lock.txt
```

| | `requirements.txt` | `requirements-lock.txt` |
|---|---|---|
| що | тільки **прямі** залежності, без версій | **усі** пакети, разом із залежностями залежностей, з точними версіями |
| хто пише | людина | `pip freeze` |
| у практиці | 3 рядки | 22 рядки: `fastapi==0.165.2`, `starlette==1.10.0`, `pydantic==2.14.4`, `SQLAlchemy==2.1.10`, `uvicorn==0.56.0`… |
| ставити | при розробці: `pip install -r requirements.txt` (свіжі версії) | на сервері / в Docker: `pip install -r requirements-lock.txt` (рівно те, що тестували) |
| у фронтенді | `package.json` | `package-lock.json` |

### 9.6. `.env` і `.env.example` (21:27–21:30)

```dotenv
APP_NAME=Full Stack Task Manager
```

(рядок 2 у `.env` ще набирається.) `.env` лежить у `backend/` — поруч
з кодом, який його читає. `.env.example` — та сама структура без
секретних значень, щоб інший розробник знав, які змінні потрібні.

### 9.7. `core/config.py` — `pydantic-settings` (21:32–21:34)

```python
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """
    App config...
    """
    APP_NAME: str = "Full Stack Task Manager"
```

`BaseSettings` — як модель Pydantic, але значення полів бере зі
**змінних середовища** (і з `.env`, якщо вказати). Порядок:

1. змінна середовища `APP_NAME` (сервер, Docker, CI);
2. рядок у `.env` (коли підключено через `model_config`);
3. значення за замовчуванням у класі (`"Full Stack Task Manager"`).

Плюс — **типи**: `DEBUG: bool` з рядка `"false"` дасть `False`, а
`PORT: int` з `"abc"` — помилку при старті, а не посеред роботи
(порівняйте з `os.environ.get("DEBUG") == "True"` у Django, розділ 6.4).

`SettingsConfigDict` уже імпортовано — далі в класі, найімовірніше,
з'явиться:

```python
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env")
```

**Увага на `BASE_DIR`:** `Path(__file__).resolve().parent` для
`backend/app/core/config.py` — це папка **`backend/app/core`**, а
`.env` лежить у `backend/`. Щоб дійти до нього, потрібно
`.parent.parent.parent`. У практиці перевірено:

```text
BASE_DIR → ...\fullstack_task_manager\backend\app\core
```

Далі (21:36) викладач так і підключив — див. 9.8: `.env` не
знаходиться.

### 9.8. `core/config.py` повністю (21:36)

```python
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """
    App config...
    """
    APP_NAME: str = "Full Stack Task Manager"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "sqlite:///./task_manager.db"
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
```

| Рядок | Що це |
|---|---|
| `DEBUG: bool = False` | рядок `"true"`/`"1"`/`"yes"` з середовища → `True` (pydantic перетворює сам) |
| `API_V1_PREFIX` | усі роутери API під `/api/v1/...`: з'явиться v2 — v1 продовжує працювати для старих клієнтів |
| `DATABASE_URL` | `sqlite:///./task_manager.db` — три `/` = відносний шлях; на проді — `postgresql+psycopg://user:pass@host/db` зі змінної |
| `model_config = SettingsConfigDict(...)` | налаштування самого класу (в Pydantic v2 замість внутрішнього `class Config`) |
| `env_file=BASE_DIR / ".env"` | звідки читати `.env` |
| `env_file_encoding="utf-8"` | щоб кирилиця в `.env` не зламалась на Windows |
| `extra="ignore"` | у `.env` є змінні, яких немає в класі (наприклад, для Docker) — не падати |
| `settings = Settings()` | **один** об'єкт на весь застосунок: `from core.config import settings` |

**Перевірено в практиці** — `.env` не читається:

```text
(BASE_DIR / '.env').exists()  →  False      # шукає backend/app/core/.env
settings.DEBUG                →  False      # навіть якщо в .env DEBUG=True
```

`pydantic-settings` **мовчить**, коли `env_file` немає — працюють
значення за замовчуванням, і помилку не видно, доки не зміниш щось у
`.env` і не здивуєшся, що нічого не змінилось. Виправлення —
`BASE_DIR = Path(__file__).resolve().parent.parent.parent` (до
`backend/`) або `env_file=BASE_DIR.parent.parent / ".env"`.

### 9.9. `core/database.py` (21:38–21:40)

```python
from sqlmodel import Session, create_engine
from .config import settings


connect_args = {}

if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {
        "check_same_thread": False,
    }

engine = create_engine(settings.DATABASE_URL, echo=settings.DEBUG, connect_args=connect_args)


def get_session():
    with Session(engine) as session:
        yield session
```

(на скриншоті 21:40 рядок 16 ще набирається, рядок `yield session` — не
видно; це стандартне продовження з документації SQLModel.)

| Що | Навіщо |
|---|---|
| `create_engine(url)` | **engine** — пул з'єднань з БД, один на застосунок (як `DATABASES` у Django) |
| `echo=settings.DEBUG` | у режимі DEBUG друкувати кожен SQL-запит у консоль |
| `check_same_thread: False` | SQLite за замовчуванням забороняє користуватися з'єднанням з іншого потоку; FastAPI виконує синхронні ендпоінти в пулі потоків → без цього `ProgrammingError`. Для PostgreSQL параметр не потрібен — тому `if ... startswith("sqlite")` |
| `Session(engine)` | **сесія** — «одиниця роботи»: `add`, `commit`, `exec(select(...))` |
| `with ... as session` | сесія закриється сама, навіть якщо була помилка |
| `yield session` | генератор-залежність FastAPI: до `yield` — відкрити, віддати сесію в ендпоінт, після відповіді — закрити |

Як використовуватиметься (далі в уроці):

```python
@router.get("/tasks")
def list_tasks(session: Session = Depends(get_session)):
    ...
```

`Depends(get_session)` — FastAPI сам викличе `get_session()` на кожен
запит: **нова сесія на кожен запит**, закривається після відповіді.

`from .config import settings` — **відносний** імпорт (з тієї ж папки
`core`), а в `main.py` — абсолютні `from core.config import ...`. Обидва
працюють, якщо запускати з `backend/app` (9.12).

### 9.10. `api/router.py` (21:44)

```python
from fastapi import APIRouter


router = APIRouter()


@router.get("/health")
async def health_check():
    return {"status": "ok"}
```

(на скриншоті 21:44 видно рядки 1–7, шлях ще набирається `"/hea"`.
Тіло функції на уроці так і не показали — у практиці **власна
відповідь** `{"status": "ok"}`, щоб застосунок запускався.)

`APIRouter` — «міні-застосунок» з набором маршрутів, як `urls.py`
окремого app у Django. `main.py` підключає його з префіксом.

`/health` — ендпоінт «я живий» для моніторингу, Docker `healthcheck`,
балансувальника (урок 33, крок 9).

### 9.11. `main.py` (21:45–22:08)

```python
from fastapi import FastAPI
from app.api.router import router
from app.core.config import settings



app = FastAPI(
    title=settings.APP_NAME,
    description="Full Stack Task Manager API",
    version="1.0.0",
    debug=settings.DEBUG,
)


app.include_router(
    router,
    prefix=settings.API_V1_PREFIX,
)


@app.get('/', tags=["Root"])
async def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
    }
```

(о 21:51 `root` повертав `{"message": "Welcome to Full Stack Task
Manager API"}`, о 21:52 викладач замінив на словник з трьома полями.
Імпорти спершу були `from api.router` / `from core.config`, о 22:08 —
з префіксом `app.`; чому — 9.12.)

| Що | Навіщо |
|---|---|
| `FastAPI(title, description, version)` | потрапляють у документацію `/docs` (Swagger) і `/openapi.json` |
| `debug=settings.DEBUG` | при помилці — traceback у відповіді; тільки для розробки |
| `include_router(router, prefix="/api/v1")` | `/health` з роутера стає `/api/v1/health` |
| `tags=["Root"]` | група в `/docs` |
| `"docs": "/docs"` | підказка клієнту, де документація |

### 9.12. Запуск (21:53–22:08) — пошук правильної команди

**Що було у викладача:**

| Час | Що | Результат |
|---|---|---|
| 21:56 | запуск з **кореня** `fullstack_task_manager` | `ModuleNotFoundError: No module named 'app'` |
| 21:58 | відкрив `uvicorn/config.py` → `load_app` → `import_from_string(self.app)` | побачив: uvicorn просто робить `importlib.import_module("app.main")` |
| 21:59 | `main.py`: `from app.api.router import router` | помилка та сама — справа не в імпортах, а в тому, **звідки** шукати `app` |
| 22:08 | `main.py`: `from app.api.router`, `from app.core.config` + команда нижче | **працює**: `GET /` 200, `/docs` 200, `/openapi.json` 200 |

Робоча команда (з кореня проєкту):

```powershell
python -m uvicorn app.main:app --reload --app-dir backend
```

| Частина | Що означає |
|---|---|
| `python -m uvicorn` | запустити uvicorn тим Python, що з `.venv` (надійніше, ніж просто `uvicorn`) |
| `app.main:app` | модуль `app/main.py` → змінна `app` у ньому (`FastAPI(...)`) |
| `--app-dir backend` | додати `backend/` у `sys.path` — звідти Python знайде пакет `app` |
| `--reload` | перезапуск при зміні файлів (`Will watch for changes in ... fullstack_task_manager`) |

**Чому `No module named 'app'`.** `import app.main` шукає папку `app`
у `sys.path`: там поточна папка (корінь проєкту) і `site-packages`.
У корені є `backend/`, а `app` — **всередині** `backend`, тому не
знайдено. `--app-dir backend` додає `backend` у пошук.

**Чому імпорти стали `app.…`.** Тепер «коренем» для Python є
`backend/`, тож усі модулі проєкту — це `app.api…`, `app.core…`,
`app.models…`. Старі `from api.router` шукали б `backend/api` — не
знайшли б. Правило: **абсолютні імпорти рахуються від папки, яка в
`sys.path`** (тут — `backend`).

Альтернатива — запуск з `backend`:

```powershell
cd backend
uvicorn app.main:app --reload
```

Перевірено в практиці (команда викладача з кореня; без `--app-dir` —
та сама `ModuleNotFoundError: No module named 'app'`):

| Запит | Відповідь |
|---|---|
| `GET /` | `{"application":"Full Stack Task Manager","status":"running","docs":"/docs"}` |
| `GET /api/v1/health` | `{"status":"ok"}` |
| `GET /docs` | 200 — Swagger UI |
| `GET /openapi.json` | `"title":"Full Stack Task Manager"`, `"version":"1.0.0"`, шлях `/api/v1/health` |

`DATABASE_URL = "sqlite:///./task_manager.db"` — шлях **від поточної
папки**, а не від `--app-dir`: з командою викладача файл БД з'явиться в
**корені** проєкту; запустили з `backend` — там буде інша, порожня
база. `*.db` у `.gitignore` — тому в git не піде.

### 9.12a. `models/enums.py` (22:10–22:14)

```python
from enum import Enum


class TaskStatus(str, Enum):
    TODO = 'todo'
    IN_PROGRESS = 'in_progress'
    REVIEW = "review"
    DONE = 'done'
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
```

(лапки — як у викладача: частина одинарні, частина подвійні. PEP 8
радить одні в усьому файлі.)

**Enum** — фіксований набір значень: статус задачі може бути тільки
одним із п'яти. Замість «чарівних рядків» `"in_progres"` (з одруком — і
ніхто не помітить) — `TaskStatus.IN_PROGRESS` (одрук → `AttributeError`
одразу).

**Чому `(str, Enum)`, а не просто `Enum`.** О 22:12 викладач показав
діаграму класів PyCharm для `TaskPriority`: два батьки — `str` (з усім
його `typing.Sequence`, `Hashable`…) і `enum.Enum` (метаклас `EnumMeta`).
MRO (порядок пошуку методів):

```text
TaskPriority → str → Enum → object          (перевірено в практиці)
```

Кожен елемент **одночасно** і член enum, і рядок:

| Перевірка (практика) | Результат | Навіщо |
|---|---|---|
| `TaskStatus.TODO == 'todo'` | `True` | порівнювати з рядком з БД / запиту |
| `TaskStatus('done')` | `TaskStatus.DONE` | з рядка JSON → член enum |
| `json.dumps({'s': TaskStatus.IN_PROGRESS})` | `{"s": "in_progress"}` | у JSON іде просто рядок — фронтенд отримує `"in_progress"` |
| `[p.value for p in TaskPriority]` | `['low', 'medium', 'high', 'critical']` | список для `<select>` у фронтенді |

З чистим `Enum` `json.dumps` впав би з `TypeError: Object of type
TaskStatus is not JSON serializable`, а `== 'todo'` давало б `False`.

У Python 3.11+ є готовий `enum.StrEnum` — те саме коротше
(`class TaskStatus(StrEnum)`).

**Де знадобиться:**

| Де | Як |
|---|---|
| модель SQLModel | `status: TaskStatus = TaskStatus.TODO` — у БД рядок, у Python — enum |
| схема Pydantic | запит з `"status": "doing"` → **422** автоматично: такого значення немає |
| `/docs` | Swagger показує випадаючий список допустимих значень |
| фронтенд | ті самі рядки `'todo'`, `'in_progress'`… — частина **контракту API** (8.4) |

`REVIEW` між `IN_PROGRESS` і `DONE`, `CANCELLED` окремо — типовий
життєвий цикл задачі (як колонки дошки Kanban).

### 9.12b. `models/entities.py` — таблиці (22:16–22:37)

```python
from datetime import datetime, timezone
from sqlalchemy import Column, Enum as SAEnum, Text
from sqlmodel import Field, Relationship, SQLModel
from app.models.enums import TaskPriority, TaskStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = 'user'

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=255)
    full_name: str = Field(max_length=150)
    hashed_password: str = Field(max_length=255)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    projects: list["Project"] = Relationship(back_populates="owner")
    assigned_tasks: list["Task"] = Relationship(back_populates="assignne",
                                                sa_relationship_kwargs={
                                                    "foreign_key": "Task.assignee_id",
                                                },
                                                )
```

(далі о 22:22 починається наступний клас — `Project`, ще набирається.)

**Імпорти:**

| Що | Навіщо |
|---|---|
| `datetime, timezone` | час створення в UTC |
| `Column, Enum as SAEnum, Text` з **SQLAlchemy** | SQLModel побудований на SQLAlchemy; коли можливостей `Field` мало — беремо колонку SQLAlchemy напряму: `Text` — довгий текст (опис задачі), `SAEnum` — колонка-enum у БД (`as SAEnum`, бо `Enum` з модуля `enum` — інший клас) |
| `Field, Relationship, SQLModel` | поле таблиці, зв'язок між таблицями, базовий клас |
| `TaskPriority, TaskStatus` | наші enum (9.12a) для полів задачі |

**`utc_now()`** — окрема функція, бо `default_factory` потребує
**функцію**, яку викликають при кожному створенні запису.
`Field(default=datetime.now(...))` обчислився б **один раз** при імпорті
модуля — і всі записи мали б однаковий час.

`datetime.now(timezone.utc)` — час **з часовим поясом** (aware).
`datetime.utcnow()` застарілий (deprecated з Python 3.12) і повертає
час без поясу.

**`class User(SQLModel, table=True)`** — `table=True` робить клас
**таблицею** БД. Без нього — просто Pydantic-схема (так робитимуть
`schemas/`).

| Поле | Що в БД |
|---|---|
| `__tablename__ = 'user'` | ім'я таблиці (інакше — `user` з імені класу; `user` — зарезервоване слово в PostgreSQL, там краще `users`) |
| `id: int \| None = Field(default=None, primary_key=True)` | первинний ключ; `None` до `INSERT` — номер видає БД |
| `email ... index=True, unique=True, max_length=255` | `VARCHAR(255)`, індекс для швидкого пошуку при вході, унікальний |
| `full_name ... max_length=150` | `VARCHAR(150)` |
| `hashed_password` | **хеш**, не пароль (урок 16): пароль у БД ніколи не зберігають |
| `is_active ... default=True` | «м'яке» блокування без видалення |
| `created_at ... default_factory=utc_now` | час створення |
| `projects: list["Project"] = Relationship(back_populates="owner")` | **не колонка**: Python-атрибут, `user.projects` — список проєктів; зворотний бік — `Project.owner` |
| `assigned_tasks: list["Task"]` | задачі, призначені користувачу; зворотний бік — `Task.assignee` |

`"Project"`, `"Task"` у лапках — **forward reference**: ці класи
оголошено нижче у файлі; SQLAlchemy знайде їх за іменем пізніше.

**Навіщо `sa_relationship_kwargs` з ключем.** У задачі, найімовірніше,
буде **два** посилання на `User` (наприклад, `assignee_id` — виконавець
і `creator_id` / `reporter_id` — автор). Тоді SQLAlchemy не знає, за
яким із них будувати `assigned_tasks`, і падає з
`AmbiguousForeignKeysError`. Параметр явно каже: «за `Task.assignee_id`».
Як `related_name` + явне поле у Django, коли є два `ForeignKey` на одну
модель.

**Два недогляди на скриншоті 22:22** (перевірено в практиці):

1. `"foreign_key"` — у SQLAlchemy параметр називається **`foreign_keys`**
   (множина). З `foreign_key` клас `User` падає **вже при імпорті**:

   ```text
   TypeError: RelationshipProperty.__init__() got an unexpected keyword argument 'foreign_key'
   ```

2. `back_populates="assignne"` — одрук (подвійне `n`). Має **точно**
   збігатися з іменем атрибута на іншому боці (`Task.assignee`), інакше
   при першому зверненні до моделей — `InvalidRequestError: ... has no
   property 'assignne'`.

Правильно:

```python
    assigned_tasks: list["Task"] = Relationship(back_populates="assignee",
                                                sa_relationship_kwargs={
                                                    "foreign_keys": "Task.assignee_id",
                                                },
                                                )
```

У практиці файл поки **як у викладача** (з помилками) — подивимося, чи
виправить він сам, коли запустить.

**`Project` (22:24–22:26)** — далі в тому ж файлі:

```python
class Project(SQLModel, table=True):
    __tablename__ = 'project'
    id: int | None = Field(
        default=None,
        primary_key=True
    )

    name: str = Field(
        max_length=200,
        index=True,
    )

    description: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )

    owner_id: int = Field(
        foreign_key="user.id",
        index=True,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
    )

    owner: User = Relationship(
        back_populates="projects",
    )

    tasks: list["Task"] = Relationship(
        back_populates="project",
    )
```

(тут викладач перейшов на запис `Field(` з кожним аргументом в окремому
рядку — у `User` вони були в один рядок.)

| Поле | Що в БД |
|---|---|
| `name ... max_length=200, index=True` | `VARCHAR(200)` з індексом — пошук і сортування проєктів за назвою |
| `description: str \| None` + `sa_column=Column(Text, nullable=True)` | `TEXT` без обмеження довжини, може бути `NULL`. `sa_column` — «дай мені колонку SQLAlchemy як є»; інші параметри `Field` (як `max_length`) тоді не діють |
| `owner_id ... foreign_key="user.id"` | **колонка** `owner_id INTEGER REFERENCES user(id)`; `"user.id"` — **ім'я таблиці** (`__tablename__`), не класу |
| `index=True` на `owner_id` | швидко знайти «усі проєкти користувача»; БД сама індекс на FK не створює (SQLite, PostgreSQL) |
| `owner: User = Relationship(back_populates="projects")` | **не колонка**: `project.owner` → об'єкт `User`; пара до `User.projects`. `User` без лапок — клас уже оголошено вище |
| `tasks: list["Task"] = Relationship(back_populates="project")` | `project.tasks` — задачі проєкту; у `Task` мають бути `project_id` (FK) і `project` (зв'язок) |

**Колонка проти зв'язку:**

```text
owner_id  — колонка в таблиці project: число 5
owner     — атрибут Python: project.owner → User(id=5, email=...) — SQLAlchemy сам зробить SELECT
projects  — зворотний бік у User: user.projects → [Project, Project, ...]
```

`back_populates` з обох боків **має збігатися з іменем атрибута на
протилежному боці**: `User.projects` ↔ `Project.owner`. Тому
`"assignne"` у `User` (вище) — помилка.

Як у Django (урок 11): `owner = models.ForeignKey(User,
related_name="projects")` робить **одразу** і колонку `owner_id`, і
`project.owner`, і `user.projects`. У SQLModel це три окремі рядки.

**`Task` (22:27, почато):**

```python
class Task(SQLModel, table=True):
    __tablename__ = 'task'

    id: int | None = Field(
        default=None,
        primary_key=True
    )
```

**`Task` далі (22:30–22:31):**

```python
    title: str = Field(
        max_length=200,
        index=True,
    )

    description: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )

    status: TaskStatus = Field(
        default=TaskStatus.TODO,
        as_column=Column(
            SAEnum(TaskStatus,
                   values_callable=lambda enum_cls: [
                       item.value for item in enum_cls
                   ],
                   native_enum=False,
                   ),
            nullable=False,
            dafault=TaskStatus.TODO,
        ),
    )

    priority: TaskPriority      # 22:31 — ще набирається
```

**`status` — колонка-enum.** Звичайний `status: TaskStatus = Field(...)`
SQLModel теж збереже, але викладач налаштовує колонку вручну через
`SAEnum` (SQLAlchemy `Enum`):

| Параметр | Що робить |
|---|---|
| `SAEnum(TaskStatus, ...)` | колонка, що приймає тільки значення з `TaskStatus` |
| `values_callable=lambda enum_cls: [item.value for item in enum_cls]` | що писати в БД: **значення** (`'in_progress'`), а не **імена** (`'IN_PROGRESS'`) |
| `native_enum=False` | не створювати тип `ENUM` у БД (у PostgreSQL це `CREATE TYPE`, змінювати його — окрема міграція); замість цього `VARCHAR` + перевірка в Python. Додали новий статус — міграція БД не потрібна |
| `nullable=False` | `NOT NULL` |
| `default=TaskStatus.TODO` | значення за замовчуванням на рівні SQLAlchemy |

`values_callable` — перевірено в практиці:

```text
без values_callable: ['TODO', 'IN_PROGRESS', 'REVIEW', 'DONE', 'CANCELLED']
з values_callable:   ['todo', 'in_progress', 'review', 'done', 'cancelled']   (VARCHAR(11))
```

За замовчуванням SQLAlchemy пише в БД **імена** членів enum. Тоді в
базі `IN_PROGRESS`, а в API/JSON — `in_progress` (бо `str`-enum, 9.12a).
`values_callable` робить так, щоб у БД, в API і у фронтенді був **один
і той самий** рядок.

**Ще два одруки на скриншоті 22:31** (перевірено в практиці):

3. `as_column=` замість **`sa_column=`** (PyCharm підкреслив жовтим):

   ```text
   TypeError: Field() got an unexpected keyword argument 'as_column'
   ```

4. `dafault=` замість **`default=`** усередині `Column(...)`:

   ```text
   TypeError: Additional arguments should be named <dialectname>_<argument>, got 'dafault'
   ```

   (SQLAlchemy вважає невідомі аргументи `Column` налаштуваннями
   діалекту БД, як `postgresql_using`, — і лається на формат імені.)

Разом з двома в `User` (`foreign_key`, `assignne`) — **чотири**
місця, через які модуль не імпортується. PyCharm підсвічує їх
(лічильник угорі праворуч: 3 помилки, 1–2 попередження) — варто
дивитися на нього, перш ніж запускати.

**`Task` далі (22:36)** — `priority` (рядки 94–100 на скриншоті закриті,
видно кінець), ключі й дати:

```python
            ),
            nullable=False,
            dafault=TaskPriority.MEDIUM,
        ),
    )

    project_id: int = Field(
        foreign_key='project.id',
        index=True,
    )

    assignee_id: int | None = Field(
        default=None,
        foreign_key='user.id',
        index=True,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
    )
```

| Поле | Що в БД |
|---|---|
| `priority` | як `status`: `VARCHAR` зі значеннями `low/medium/high/critical`, за замовчуванням `medium`; той самий одрук `dafault` |
| `project_id: int` | обов'язковий FK — задача **завжди** в проєкті |
| `assignee_id: int \| None`, `default=None` | необов'язковий FK — задача може бути ще нікому не призначена (`NULL`) |
| `created_at` | час створення |
| `updated_at` + `default_factory=utc_now` | **тільки при створенні**: при зміні задачі не оновиться сам — це недогляд (виправлено в дипломній версії через `sa_column_kwargs={"onupdate": utc_now}`) |

**Зв'язки `Task` (22:37):**

```python
    project: Project = Relationship(
        back_populates="tasks",
    )

    assignee: User | None = Relationship(
        back_populates="assigned_tasks",
        sa_relationship_kwargs={
            # 22:37 — ще набирається
        }
    )
```

Тепер усі пари `back_populates` замкнені:

| Бік 1 | Бік 2 |
|---|---|
| `User.projects` | `Project.owner` |
| `Project.tasks` | `Task.project` |
| `User.assigned_tasks` | `Task.assignee` ← тому в `User` треба `"assignee"`, а не `"assignne"` |

`assignee: User | None` — `None`, бо `assignee_id` може бути `NULL`
(задача ще без виконавця).

### 9.12b-2. `core/init_db.py` — створення таблиць (22:39–22:40)

```python
from sqlmodel import SQLModel
from app.core.database import engine
from app.models.entities import User, Project, Task


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)
    print("DB tables created")



if __name__ == "__main__":
    create_db_and_tables()
```

(повністю — скриншот 22:43; між функцією і `if` у викладача три
порожні рядки, PEP 8 — два.)

| Що | Навіщо |
|---|---|
| `SQLModel.metadata` | «реєстр» усіх класів з `table=True`, які Python **уже імпортував** |
| `create_all(engine)` | `CREATE TABLE` для кожної таблиці з реєстру, **якої ще немає**; існуючі не чіпає |
| `from app.models.entities import User, Project, Task` | у функції ці імена не використовуються — імпорт потрібен **заради побічного ефекту**: при імпорті класи реєструються в `metadata`. Без нього `create_all` мовчки створить **нуль** таблиць |

PyCharm підсвітить імпорт як «unused» — прибирати **не можна**. У
дипломній версії поруч `# noqa: F401`, щоб лінтер (Ruff, урок 32) теж
не прибрав.

`create_all` — не міграції: додали поле в модель — у вже створеній
таблиці колонка **не з'явиться**. Для цього — Alembic (як `migrate` у
Django). Для заготовки з SQLite — видалити `task_manager.db` і
створити заново.

Перевірено тестом у дипломній версії: після `create_db_and_tables()` у
БД рівно три таблиці — `user`, `project`, `task` (8 passed).

**Запуск як скрипт (22:41):**

```python
if __name__ == "__main__":
    create_db_and_tables()
```

```powershell
python -m app.core.init_db
# Error while finding module specification for 'app.core.init_db' (ModuleNotFoundError: No module named 'app')
```

Та сама причина, що з uvicorn (9.12): команда з **кореня** проєкту, а
пакет `app` — у `backend/`. У `python -m` немає `--app-dir`, тому:

```powershell
cd backend
python -m app.core.init_db
```

(або з кореня: `$env:PYTHONPATH = "backend"; python -m app.core.init_db`).

`python -m app.core.init_db` (модуль), а не `python app/core/init_db.py`
(файл): при запуску файлом Python додає в `sys.path` папку
`app/core`, і `from app.core.database ...` не знайдеться.

**Пастка — дві різні бази.** `DATABASE_URL = "sqlite:///./task_manager.db"`
— шлях від **поточної папки**:

| Що запускаємо | Звідки | Де файл БД |
|---|---|---|
| `init_db` | `backend/` | `backend/task_manager.db` — таблиці створено |
| сервер `uvicorn ... --app-dir backend` | корінь | `./task_manager.db` у **корені** — інший файл, без таблиць |

Сервер звернеться до порожньої бази → `no such table: task`. У
дипломній версії шлях абсолютний, від `BASE_DIR` (= `backend/`):

```python
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'task_manager.db').as_posix()}"
```

Тепер звідки б не запускали — один файл `backend/task_manager.db`
(перевірено тестом, 9 passed). `.as_posix()` — щоб на Windows у URL
були `/`, а не `\`.

Що створив `create_all` (вивід при `DEBUG=True` — це `echo=settings.DEBUG`
з `database.py`):

```sql
CREATE TABLE user (id INTEGER NOT NULL, email VARCHAR(255) NOT NULL, full_name VARCHAR(150) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL, is_active BOOLEAN NOT NULL, created_at DATETIME NOT NULL, PRIMARY KEY (id))
CREATE UNIQUE INDEX ix_user_email ON user (email)
CREATE TABLE project (..., owner_id INTEGER NOT NULL, ..., FOREIGN KEY(owner_id) REFERENCES user (id))
CREATE INDEX ix_project_name ON project (name)
CREATE INDEX ix_project_owner_id ON project (owner_id)
CREATE TABLE task (id INTEGER NOT NULL, title VARCHAR(200) NOT NULL, description TEXT,
    status VARCHAR(11) NOT NULL, priority VARCHAR(8) NOT NULL,
    project_id INTEGER NOT NULL, assignee_id INTEGER, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
    PRIMARY KEY (id), FOREIGN KEY(project_id) REFERENCES project (id), FOREIGN KEY(assignee_id) REFERENCES user (id))
CREATE INDEX ix_task_assignee_id / ix_task_title / ix_task_project_id
```

Видно все рішення з моделей: `status VARCHAR(11)` і `priority VARCHAR(8)`
(не `ENUM` — `native_enum=False`), `description TEXT` без `NOT NULL`,
`assignee_id` без `NOT NULL`, індекси там, де `index=True`, унікальний —
на `email`.

**Що вийшло у викладача (22:49).** Після кількох спроб (одна з них —
`ModuleNotFoundError: No module named 'app.core.app'`) він запустив
через `python -c` з ручним `sys.path`:

```powershell
python -c "import sys; sys.path.insert(0, 'backend'); import app; from app.core.config import settings;  from app.core.database import engine; from app.core.init_db import create_db_and_tables; print('IMPORTS OK'); print('DB:', settings.DATABASE_URL); create_db_and_tables()"
```

`sys.path.insert(0, 'backend')` — те саме, що `--app-dir backend` у
uvicorn або `cd backend`: пакет `app` знайшовся. І тепер вилізла
помилка з моделей, передбачена в 9.12b:

```text
File ".../backend/app/core/init_db.py", line 3, in <module>
    from app.models.entities import User, Project, Task
File ".../backend/app/models/entities.py", line 11, in <module>
    class User(SQLModel, table=True):
...
TypeError: RelationshipProperty.__init__() got an unexpected keyword argument 'foreign_key'
```

О 22:52 видно, що в `Task.assignee` той самий одрук:

```python
    assignee: User | None = Relationship(
        back_populates="assigned_tasks",
        sa_relationship_kwargs={
            "foreign_key": "Task.assignee_id",
        },
    )
```

О 22:53 викладач виправив `back_populates="assignne"` → `"assignee"`
у `User`, але `"foreign_key"` лишив — запуск дав **ту саму**
`TypeError: ... 'foreign_key'`. Помилку треба читати дослівно: в
останньому рядку трейсбеку названо **ім'я аргументу**, яке не так.

О 22:57 `foreign_keys` і `sa_column` виправлено — `User` пройшов,
падає вже `Task`, рядок 82:

```text
File ".../models/entities.py", line 82, in Task
    sa_column=Column(
File ".../sqlalchemy/sql/schema.py", line 2457, in __init__
    self._extra_kwargs(**dialect_kwargs)
```

`_extra_kwargs(**dialect_kwargs)` — SQLAlchemy отримала аргумент, якого
не знає, і пробує розібрати його як налаштування діалекту БД. Це
`dafault=TaskStatus.TODO` (рядок 90) → `default=`. Те саме — у
`priority` (`dafault=TaskPriority.MEDIUM`).

О 23:00 — повний кінець трейсбеку, як і передбачалось:

```text
File ".../sqlalchemy/sql/schema.py", line 2539, in _extra_kwargs
    self._validate_dialect_kwargs(kwargs)
File ".../sqlalchemy/sql/base.py", line 844, in _validate_dialect_kwargs
    raise TypeError(
TypeError: Additional arguments should be named <dialectname>_<argument>, got 'dafault'
```

О 23:01 викладач виправив `dafault` у `status` і `priority` (у
`Task.assignee` — уже `"foreign_keys"`), і запуск пройшов:

```text
IMPORTS OK
DB: sqlite:///./task_manager.db
DB tables created
```

Усього за 22:41–23:01 — **п'ять** виправлень, кожне знайдено окремим
запуском: `foreign_key` → `foreign_keys` (×2), `assignne` → `assignee`,
`as_column` → `sa_column`, `dafault` → `default` (×2). Python падає на
**першій** помилці й далі не дивиться — тому «одна правка — один
запуск». Лічильник помилок PyCharm / підкреслення Pylance у VS Code
показували частину з них ще до запуску.

`DB: sqlite:///./task_manager.db` і запуск з кореня проєкту — файл
`task_manager.db` з'явився в **корені**. Сервер викладач теж запускає з
кореня (`--app-dir backend`), тож у нього обидва бачать одну базу. Але
`cd backend; python -m app.core.init_db` створив би іншу — пастка з
9.12b-2 (у виправленій версії шлях абсолютний).

Читати трейсбек — **знизу вгору**: останній рядок — що сталося
(`got 'dafault'`), рядки над ним — бібліотека (`site-packages`), а
**перший рядок з нашим файлом** (`entities.py, line 82`) — де шукати
помилку у своєму коді.

Виправлення — `"foreign_keys"` (множина) **в обох** місцях: у
`User.assigned_tasks` і в `Task.assignee`. Після цього черга дійде до
`as_column` / `dafault` у `Task` і `assignne` (9.12b) — у виправленій версії всі чотири вже прибрано, `init_db`
відпрацьовує: `DB tables created`.

### 9.12c. Дипломна заготовка — з виправленими помилками

Проєкт викладача — основа диплома. Лежить у папці уроку, як усі
практики курсу; код у ньому — **з виправленими помилками**, а дослівний
код викладача (з помилками) — у розділах 9.1–9.12b вище.

```text
D:\PY\Урок 34\практика\fullstack_task_manager
```

Запуск — та сама команда з кореня проєкту:

```powershell
cd "D:\PY\Урок 34\практика\fullstack_task_manager"
.venv\Scripts\activate
python -m uvicorn app.main:app --reload --app-dir backend
python -m pytest            # 9 тестів
cd backend; python -m app.core.init_db      # створити таблиці
```

**Що виправлено порівняно з кодом викладача:**

| Файл | Було | Стало |
|---|---|---|
| `core/config.py` | `BASE_DIR = ...parent` → `.env` не читався | `...parent.parent.parent` (папка `backend`); перевірено: `DEBUG=True` з `.env` підхоплюється |
| `requirements.txt` | без `pydantic-settings` | додано; `requirements-lock.txt` перезібрано |
| `entities.py` `User` | `"foreign_key"`, `back_populates="assignne"` | `"foreign_keys"`, `"assignee"` |
| `entities.py` `Task.status`, `priority` | `as_column=`, `dafault=` | `sa_column=`, `default=` |
| `entities.py` `Task.updated_at` | не оновлювався | `sa_column_kwargs={"onupdate": utc_now}` |
| `entities.py` `Task` | немає `project`, `assignee` — а `Project.tasks` і `User.assigned_tasks` на них посилаються (`back_populates`) | додано обидва `Relationship` (о 22:37 викладач додав так само) |
| `main.py`, `database.py`, `enums.py` | 3 порожні рядки після імпортів, рядок > 79 символів, лапки впереміш | PEP 8 |
| `.env.example` | порожній | усі 4 змінні з `Settings` |
| `README.md` | `- SQ` | технології + як запустити |
| — | тестів немає | `backend/tests/`: моделі (значення за замовчуванням, enum у БД як `'todo'`/`'medium'`, зв'язки в обидва боки, `updated_at`) і API (`/`, `/api/v1/health`, `/docs`), `init_db` (створює всі три таблиці; шлях до SQLite абсолютний) — **9 passed** |

Тести моделей — на SQLite **в пам'яті** (`sqlite://`): кожен тест —
чиста база, файл `task_manager.db` не чіпається.

### 9.13. Пастки проєкту

| Пастка | Наслідок |
|---|---|
| `BASE_DIR = ...parent` у `core/config.py` | `.env` шукається в `app/core/`, не знаходиться, **без помилки** — працюють значення за замовчуванням |
| `pydantic_setting` в перевірці | `ModuleNotFoundError` — модуль `pydantic_settings` |
| `pydantic-settings` немає в `requirements.txt` | на новій машині `pip install -r requirements.txt` → `config.py` падає на імпорті |
| `requirements-lock.txt` зроблено **до** встановлення `pydantic-settings` (21:18) | у lock-файлі його немає; `pip freeze` повторити |
| `uvicorn app.main:app` з кореня без `--app-dir backend` | `No module named 'app'` |
| імпорти `from api…` при запуску через `--app-dir backend` | `No module named 'api'` — потрібно `from app.api…` |
| `uvicorn` замість `python -m uvicorn` | може запуститися uvicorn з іншого Python, не з `.venv` |
| відносний `sqlite:///./...` | база залежить від папки запуску |
| `class X(Enum)` без `str` | не серіалізується в JSON, `== 'todo'` → `False` |
| `debug=True` на проді | traceback з кодом — у відповідь користувачу |
| `create_all` без імпорту моделей | таблиць немає, **без помилки**: `SQLModel.metadata` про них не знає |
| описка в імені аргументу `Field` (`dafault`, `as_column`) | `TypeError: ... got an unexpected keyword argument` — тільки під час запуску |
| `"foreign_key"` у `sa_relationship_kwargs` | помилка SQLAlchemy при першому зверненні до моделей; правильно `"foreign_keys"` |
| `back_populates` з опискою (`assignne`) | `has no property 'assignne'` — назви мають збігатися в обох класах |

### 9.14. Як у 1С

| `fullstack_task_manager` | 1С |
|---|---|
| `models` | об'єкти метаданих (довідник «Задачі») |
| `repositories` | модуль менеджера з запитами |
| `services` | загальний модуль з бізнес-логікою (`&НаСервері`) |
| `api` | HTTP-сервіс |
| `schemas` | структура JSON для обміну (XDTO-пакет) |
| `core/config.py` | константи / параметри сеансу |
| `.env` | параметри підключення, які не зберігаються в конфігурації |
| `requirements-lock.txt` | точна версія платформи і конфігурації, на якій перевіряли |

---

## 10. Підсумок уроку

### 10.1. Що було на занятті

| Тема | Головне |
|---|---|
| SPA + DRF | фронтенд (React, Vite) — окремий застосунок у браузері; з бекендом говорить тільки через HTTP + JSON |
| Vite | у розробці не збирає (ES-модулі + HMR), для проду — `npm run build` → папка `dist/` |
| CORS і proxy | у розробці — proxy Vite або `django-cors-headers`; на проді nginx віддає `dist/` і проксує `/api/` — одне джерело, CORS не потрібен |
| Мережа | API у внутрішній підмережі, назовні — тільки nginx у DMZ з перевіркою входу (`auth_request`) |
| Деплой SPA + DRF | Docker: nginx (статика фронтенду) + gunicorn (Django) + PostgreSQL; секрети — тільки зі змінних середовища |
| Блочна верстка | box model, flex (одна вісь), grid (дві осі), `@media` |
| Фінальний проєкт | FastAPI + SQLModel, шари `api / schemas / services / repositories / models / core`; на уроці — налаштування, модель даних і створення таблиць |

### 10.2. Практика уроку

| Папка | Що там | Статус |
|---|---|---|
| `практика/frontend/` | React SPA до `core1` з уроку 28 | перевірено в браузері (розділ 3.4) |
| `практика/deploy/` | SPA + DRF у Docker Compose, порт 8034 | `smoke_test.py` — 8/8 |
| `практика/fullstack_task_manager/` | дипломна заготовка, код викладача з виправленими помилками | `pytest` — 9 passed, `init_db` створює `user`, `project`, `task` |

### 10.3. Де зупинився викладач

Створено таблиці (`DB tables created`, 23:01). Порожні поки шари
`schemas`, `repositories`, `services` і ендпоінти задач — наступний
крок: Pydantic-схеми для запиту і відповіді, CRUD для `Task`,
`Project`, `User`, потім фронтенд до цього API. Як робити диплом —
викладач пояснить окремо.

### 10.4. Питання для самоперевірки

1. Чому на проді CORS не потрібен, якщо nginx віддає і `dist/`, і `/api/`?
2. Що потрапляє в браузер зі змінних `VITE_*` і чому туди не можна класти секрети?
3. Чим `os.environ["SECRET_KEY"]` кращий за `os.environ.get("SECRET_KEY", "dev")` на проді?
4. Чим flexbox відрізняється від grid — коли що брати?
5. Навіщо `--app-dir backend` у команді uvicorn і що буде без нього?
6. Чому `class TaskStatus(str, Enum)`, а не просто `Enum`?
7. Чому `init_db.py` імпортує `User`, `Project`, `Task`, хоча ніде їх не використовує?
8. Навіщо `values_callable` у `SAEnum` — що без нього збережеться в базу?
9. Чому відносний шлях `sqlite:///./task_manager.db` може дати дві різні бази?
10. Як читати трейсбек і де в ньому рядок, який треба виправляти?

**Відповіді:**

1. Сторінка і API — з одного джерела (той самий домен і порт), браузер не вважає запит міждоменним.
2. Їх значення вшиваються в JS-файли збірки — будь-хто бачить їх у DevTools.
3. Без змінної сервер не стартує — помилку видно одразу, а не підробні токени з відомим ключем.
4. Flex — одна вісь (рядок кнопок, меню); grid — рядки і колонки разом (макет сторінки, картки).
5. Каже Python шукати пакет `app` у папці `backend`; без нього — `No module named 'app'`.
6. Значення поводиться як рядок: `== "todo"` працює, серіалізується в JSON без перетворень.
7. Щоб класи потрапили в `SQLModel.metadata`; без імпорту `create_all` не знає про таблиці.
8. Без нього SQLAlchemy зберігає **імена** членів (`TODO`), з ним — значення (`todo`), як у API.
9. `./` — відносно папки запуску: з кореня і з `backend` — різні файли.
10. Знизу вгору: останній рядок — що сталося, перший рядок з нашим файлом — де виправляти.

---

## 11. Фінальний проєкт — ДЗ 34.1

Захищається як диплом: показ живого сайту, архітектура, питання.

**Завдання (коротко):** два окремі Django-проєкти з REST API між ними.
ProjectA — книжковий магазин з усіх попередніх ДЗ; ProjectB — додатковий
сервіс (warehouse management, analytics або payment gateway). Обидва:
Django 4.2+, DRF, PostgreSQL, Redis, Celery, Docker Compose, NGINX,
Gunicorn. Обов'язково: Custom User, permissions & groups, CBV з
наслідуванням, JWT, Celery, i18n (2+ мови), кешування, Bootstrap;
міжсервісні запити з error handling і logging; coverage ≥ 70 %; CI/CD,
прод, Sentry; README з архітектурною діаграмою, Swagger. Опціонально —
SPA (React + Vite + TypeScript або Vue 3) з роутингом, state management,
axios interceptors.

**Важливо:** у класі викладач почав диплом на FastAPI
(`fullstack_task_manager`, розділ 9), а завдання вимагає **два Django**.
Перевіряють за текстом завдання → обидва проєкти на Django; з уроку
беремо ідеї: шари (окремий клієнт для іншого сервісу), мережі
`edge` / `internal` (розділ 4.6), порядок старту в compose (розділ 6.3).

**Обрано:** ProjectB — склад + аналітика залишків (швидкість продажів,
на скільки днів вистачить, сегменти Stock / OverStock / DeadStock).
Резервів немає — тільки прихід і відвантаження.

Повний опис проєкту — [ДИПЛОМ.md](ДИПЛОМ.md).

### 11.1. Чому каса на JavaScript, а не на Python

Браузер виконує тільки JavaScript (і WebAssembly). Python працює на
сервері, тож екран, який має реагувати без перезавантаження сторінки,
пишуть мовою браузера.

| Частина | Де працює | Мова |
|---|---|---|
| ціни, залишки, права, продажі, повернення (`store/`) | сервер | Python |
| сторінки магазину (шаблони Django) | сервер | Python |
| екран каси: кошик, камера, кнопки (`pos/`) | браузер касира | JavaScript |

Касу можна зробити й на шаблонах Django, як магазин. Але тоді кожна дія
перезавантажує сторінку, а для камери-сканера JavaScript потрібен усе одно.

**Як у 1С:** `&НаКлиенте` — це JavaScript, `&НаСервере` — Python. У 1С обидві
частини пишуть однією мовою, бо платформа сама переводить клієнтський код
для вебклієнта в JavaScript. У Django цього немає.

**Головне правило:** екран нічого не вирішує. Він надсилає товар і
кількість, а ціну, залишок і права перевіряє Python на сервері: код у
браузері користувач може змінити.

**А якщо екран каси на Flask?** Flask, як і Django, працює на сервері й
віддає браузеру готовий HTML. JavaScript він не замінює: для камери й
кошика без перезавантаження той самий JS потрібен і з Flask. Вийшов би ще
один сервер, який робить те, що Django вже вміє.

Екран повністю на Python дають інші інструменти, наприклад Flet
(інтерфейс на Flutter) або NiceGUI (сам створює JavaScript для браузера).

### 11.2. Чек окремо від продажу: сервіс `fiscal`

Продаж і чек — дві різні події. Продаж зберігаємо одразу, а чек реєструє
окремий сервіс: він може не відповідати, а черга в магазині чекати не буде.

```
каса → store: продаж збережено, залишок списано
         └─ Celery: send_receipt ──► fiscal: чек «очікує»
                                        └─ Celery: ПРРО ──► номер чека
```

| Що сталося | Що робимо |
|---|---|
| `fiscal` не відповідає | чек «очікує», щохвилини пробуємо знову |
| відповідь загубилась | шлемо той самий ключ (UUID): другий чек не з'явиться |
| ПРРО відмовив | «помилка», менеджер бачить причину в журналі й натискає «Надіслати ще раз» |
| є незареєстровані чеки | зміну закрити не можна: Z-звіт був би неповний |

**`transaction.on_commit`** — завдання Celery ставимо лише після збереження
продажу. Інакше worker може почати раніше й не знайти продаж у базі.

**Змінний ПРРО:** `FiscalProvider` описує три дії (відкрити зміну, закрити
зміну, чек), `FakeProvider` виконує їх без інтернету. Checkbox буде ще одним
класом, а магазин і каса не зміняться.

**Як у 1С:** `FiscalProvider` — як підсистема підключуваного обладнання:
драйвер міняємо, документ «Чек ККМ» лишається той самий. Черга чеків —
як регламентне завдання, що повторює невдалий обмін.

### 11.3. Checkbox: чужий REST API

Наш код тут — клієнт: входимо, беремо токен, шлемо JSON.

| Запит | Навіщо |
|---|---|
| `POST cashier/signinPinCode` | пін-код + ключ ліцензії каси → токен; тримаємо в Redis |
| `POST shifts`, `POST shifts/close` | відкрити й закрити зміну |
| `GET receipts/<uuid>` | чи є вже такий чек |
| `POST receipts/sell` | чек; повернення — той самий запит із `is_return` |

**Спочатку GET, потім POST.** Якщо відповідь на POST загубилась, чек міг
створитися. Тому перед кожною спробою питаємо про чек за нашим UUID.

**Одиниці:** ціна в копійках, кількість у тисячних (1 шт = 1000). Так у
JSON немає дробів і похибок округлення.

**Яка помилка — така й дія:** немає зв'язку, 401, 429, 5xx → чек чекає,
повторимо самі. Інші 4xx → «помилка», бо повтор дасть те саме.

**Тести без інтернету:** замість `requests.request` підставляємо
`FakeCheckbox` — клас, який пам'ятає зміну й чеки. Тестових чеків у
Checkbox лише 100 на місяць, витрачати їх у CI не можна.

### 11.4. Самовивіз: замовлення сайту й каса

Людина замовила на сайті, прийшла в магазин, заплатила — і отримала чек.
Зв'язок уже був у моделі: `Sale.order` — продаж знає своє замовлення. Додали
до `Order` два поля: `pickup` (магазин) і `issued_at` (коли видали).

| Замовлення | Касир натискає | Запит | Чек |
|---|---|---|---|
| не оплачене | «До оплати» | `POST /api/pos/orders/<id>/pay/` | каса магазину |
| оплачене на сайті | «Видати» | `POST /api/pos/orders/<id>/issue/` | уже є, другого не робимо |

**Головне правило: одна оплата — один чек.** Тому «видати» і «оплатити» —
дві різні дії.

**Ціна — із замовлення**, а не поточна: покупець погодився саме на неї.

**Залишок — обраного магазину:** його перевіряємо під час оформлення і з
нього списуємо. Без самовивозу лишається склад сайту.

**Двоє одночасно:** `select_for_update` блокує рядок замовлення. Другий касир
чекає, а потім бачить «Замовлення вже оплачено». Якщо гроші прийшли ще й зі
Stripe, замовлення стає проблемним: менеджер повертає зайве.

**Як у 1С:** `Order` — «Замовлення клієнта», `Sale` — «Чек ККМ», введений на
підставі. Різниця: тут товар не резервується, тож до приходу покупця його
можуть продати.

### 11.5. Підготовка до хмари: мало пам'яті й безкоштовна база

Удома — десять контейнерів, у хмарі платимо за пам'ять кожного. Тому там
чотири сервіси: `pos` (NGINX + каса), `store`, `fiscal`, `redis`.

**Gunicorn і Celery в одному контейнері** (команда `all`). Правило «один
контейнер — один процес» порушили свідомо, щоб заощадити. Якщо один із
процесів упав, `wait -n` це помічає, контейнер завершується з помилкою, і
хмара запускає його знову. Інакше сайт працював би, а чеки мовчки стояли.

**`--pool solo`** — worker виконує завдання сам, без дочірніх процесів:
`store` разом із Gunicorn займає близько 185 МБ.

**База, що засинає.** Neon рахує години роботи й присипляє базу після 5 хвилин
тиші. Перевірка «чи є чеки в черзі» щохвилини не дала б їй заснути, і
безкоштовні години скінчилися б. Тому `RETRY_MINUTES`: удома 1, у хмарі 30.
Звичайний чек це не затримує: його шлемо одразу після продажу.

**NGINX і нові адреси.** Після оновлення контейнер отримує іншу IP-адресу, а
NGINX пам'ятає стару — сайт відповідає 404 або 502. `resolver` і змінна в
`proxy_pass` змушують його питати адресу знову.

**Як у 1С:** `RETRY_MINUTES` — розклад регламентного завдання, який міняємо
без зміни конфігурації.

### 11.6. Статуси замовлення, кур'єр і скасування

Раніше було лише «оплачено / ні». Тепер є окреме поле `status`:

| Статус | Хто ставить | Що далі |
|---|---|---|
| нове | сайт | оплатити або скасувати |
| оплачене | оплата чи менеджер | кур'єр, видача або скасування |
| у кур'єра | менеджер, дія «Передати кур'єру» | видане |
| видане | каса або менеджер | кінець |
| скасоване | покупець (нове) або менеджер (оплачене) | кінець |

**Чому `paid` лишився.** `status` каже, де замовлення, `paid` — чи є гроші. Це
різні питання: скасоване замовлення могло бути оплачене, і гроші треба повернути.

**Чому статус не можна змінити у формі адмінки.** За зміною стоїть дія: списати
товар, створити чек. Якщо просто поміняти поле, цього не станеться. Тому поле лише
для читання, а змінюють його дії, які викликають функції з `orders/services.py`.

**Правило «кур'єр — лише оплачене»** перевіряємо двічі: форма не дає обрати
готівку для доставки, а `send_by_courier` не пропускає неоплачене.

**Скасування оплаченого:** `cancel_sale` створює повернення на всі рядки — товар
повертається на склад, чек повернення йде у `fiscal`. Гроші в платіжній системі
менеджер повертає сам, тому замовлення має позначку «проблемне».

**Як у 1С:** статус — як стан «Замовлення клієнта», а дія адмінки — кнопка
«Провести»: змінюються не лише реквізити, а й рухи.

### 11.7. Готівка на касі: внесення, вилучення, X-звіт

```
готівка в касі = на початок + виручка готівкою + внесено − вилучено
```

- **Службове внесення** — розмінні гроші на початок дня.
- **Службова видача** — інкасація: забрали виручку з каси.
- **X-звіт** — підсумки без закриття зміни; **Z-звіт** закриває зміну.

Суму в касі не зберігаємо, а щоразу рахуємо з документів, тож вона не розійдеться
з ними. Зберігаємо лише `cash_start` — залишок попередньої зміни.

Операції живуть у `fiscal`, бо там зміна й ПРРО. У Checkbox це `receipts/service`:
видача — сума зі знаком мінус. Ключ UUID захищає від подвійного натискання, а
блокування каси — від двох вилучень одночасно.

**Відкладений чек** (покупець забув гаманець) лежить у `localStorage` браузера: це
ще не продаж, тож сервер про нього не знає.

**Як у 1С:** «Внесення / Виймання грошей з каси ККМ», а `get_totals` — запит до
регістру залишків замість збереженого числа.

### 11.8. Три звіти на одному базовому класі

`BaseReportView` перевіряє право, читає відбір із адреси й показує сторінку.
Кожен звіт додає лише `get_report`: продажі, залишки, замовлення.

**Як у 1С:** спільна форма звіту, а схема компонування в кожного своя.

### 11.9. Пастка: міграція, яка працювала вдома й упала в хмарі

```
cannot CREATE INDEX "orders_order" because it has pending trigger events
```

Одна міграція додавала поля з індексом і тут же заповнювала їх (`RunPython`).
PostgreSQL виконує міграцію однією транзакцією: після `UPDATE` у таблиці лишаються
відкладені перевірки зовнішніх ключів, і змінювати її структуру вже не можна.
Удома помилки не було, бо на тих даних відкладених перевірок не виникло.

**Правило:** структура — в одній міграції, дані — в наступній (`0005`, `0006`).

Помилка нічого не зіпсувала: транзакція скасувалась повністю. Але сайт не
запустився, бо `migrate` стоїть у старті контейнера.

**Як у 1С:** спочатку реструктуризація бази, потім обробка заповнення.

### 11.10. Code review: що знайшла перевірка і як виправили (15.12)

Перед захистом прогнали автоматичне рев'ю коду (середній
рівень) по всій папці `homework`: ~25 тис. рядків, 302 файли. Воно не
шукає стиль — лише місця, де за певних даних буде **неправильний результат**.
Знайшло 7 важливих помилок і 3 дрібні. Усі виправлено, на кожну — тест, який на
старому коді падає (крім таймауту й черги каси — там тестів немає).

| # | Де | Що було не так | Як виправили |
|---|---|---|---|
| 1 | `cart/cart.py` | кошик запам'ятовував ціну в сесії при додаванні; ціна виросла — покупець платить стару | у сесії лише кількість, ціна щоразу з бази |
| 2 | `cart/cart.py` | товару немає — у кошику рядок з кількістю 0, Stripe падає | рядок з 0 одразу прибираємо |
| 3 | `sales/services.py` | з `offline=true` сервер брав ціну каси на віру — через API можна «продати» за 1 копійку | ціна каси не далі 20 % від ціни складу (`MAX_PRICE_DIFF`), продаж не старший за 7 днів (`OFFLINE_DAYS`) |
| 4 | `sales/services.py`, `get_sales` | вивантаження в облік могло назавжди пропустити продаж (пояснення нижче) | нове поле `recorded_at`, вивантаження зупиняється на першому свіжому продажу |
| 5 | `api/views.py` | PATCH замовлення змінював магазин самовивозу без перевірки залишку | після зміни — `check_lines` ще раз, у транзакції; немає товару → 400, зміна скасовується |
| 6 | `orders/api.py` | каса магазину A могла оплатити й видати замовлення магазину B | `pay` / `issue` приймають `?warehouse=` і шукають лише замовлення цього магазину, чуже → 404 |
| 7 | `fiscal`, `CashRegister` | усі каси з Checkbox — одна зміна Checkbox: закрили в одній — закрилась в усіх | `UniqueConstraint` з умовою: Checkbox лише на одній касі |
| 8 | `pos/src/useQueue.js` | відхилений офлайн-продаж надсилався кожні 30 с вічно; після зміни касира йшов від імені нового | відхилені не надсилаються самі (кнопка «Відправити ще раз»); у черзі запам'ятовується касир |
| 9 | `clients/fiscal.py` | таймаут 25 с, а закриття зміни в Checkbox — до ~75 с | для відкриття й закриття зміни — `SHIFT_TIMEOUT = 90` |
| 10 | `sales/tasks.py` | чеки з помилкою стояли в черзі перед тими, що чекають | спершу ті, що чекають, потім з помилкою |

**Пункт 4 докладніше — курсор вивантаження.** Облік (1С) забирає продажі
порціями: «дай усе після №100», запам'ятовує останній номер і наступного разу
просить «після №101». Свіжі продажі (молодші за хвилину) не віддаємо: їхня
транзакція могла ще не завершитись. Свіжість рахували за `created_at`. Але в
офлайн-продажу `created_at` — це час каси, тобто в минулому:

```
12:00:00  онлайн-продаж  id=100, created_at=12:00:00  → ще «свіжий», не віддаємо
12:00:05  з черги каси   id=101, created_at=11:30     → «старий», віддаємо
          облік запам'ятав last_id=101 → id=100 не прийде вже ніколи
```

Виправлення: окреме поле `recorded_at` — коли продаж **записали на сервері**
(його не підробиш часом каси). Шукаємо найменший id серед записаних менше
хвилини тому й віддаємо лише те, що **до** нього:

```python
fresh = Sale.objects.filter(
    id__gt=after, recorded_at__gt=timezone.now() - EXPORT_DELAY
).aggregate(first=Min("id"))["first"]
sales = Sale.objects.filter(id__gt=after, lines__in=lines)
if fresh:
    sales = sales.filter(id__lt=fresh)
```

Міграція `0004_recorded_at` — лише структура (урок 11.9). Старим продажам
Django поставить час міграції, тож хвилину після деплою вивантаження буде
порожнім — це нормально.

**Пункт 7 — `UniqueConstraint` з умовою.** Звичайна унікальність на `provider`
заборонила б і дві навчальні каси. Умова `condition=Q(provider="checkbox")`
робить частковий індекс: унікальність лише серед рядків з Checkbox.
`violation_error_message` — текст для адмінки (`full_clean`), а в базі —
`IntegrityError`, навіть якщо зберігати повз форму.

**Пункт 10 — чому не «прибрати чеки з помилкою зовсім».** Рев'ю радило саме
так. Але повтор помилкових задуманий: менеджер виправляє причину в `fiscal`
(«Повторити»), і магазин, надіславши той самий UUID, отримує вже
зареєстрований чек (тест `test_rejected`). Тому лише змінили порядок. **Рев'ю
не завжди має рацію — кожну пораду звіряйте з тим, як задумано.**

**Що з цього взяти:**
- ціну, яку прислав клієнт (браузер, каса, мобільний застосунок), **не можна
  брати на віру** — лише звірити з сервером;
- курсор «після номера» ламається, якщо фільтр поруч дивиться на інше поле, ніж
  порядок номерів;
- перевірка при створенні не діє при зміні: якщо зміна впливає на перевірене
  (магазин → залишок), перевіряти знову;
- дію над чужим об'єктом обмежує не лише право («касир»), а й **чий** об'єкт
  (магазин каси).

**Як у 1С:** ціна в кошику — як ціна в документі, заповнена при додаванні рядка
і не перезаповнена перед проведенням. `recorded_at` — як «Дата створення»
документа поряд із «Датою» документа: вивантаження в план обміну йде за
реєстрацією змін, а не за датою документа. Частковий індекс — як перевірка
унікальності «лише для рядків з видом = …» у `ОбработкаПроверкиЗаполнения`.

### 11.11. Гілки здачі й CI: один коміт на ДЗ, лист «Deployment crashed» (15.12)

**Історія гілок здачі.** Гілки здачі вкладені одна в одну:
`lesson_25` → `lesson_28` → `lesson_31` → `lesson_33` → `lesson_34` (кожна
починається з попередньої). У старих комітах лишились службові коментарі в
тестах, тому історію переписали: **один коміт на кожне ДЗ**, вміст файлів той
самий, що після чистки, дата — дата здачі.

```bash
# новий коміт = дерево (вміст) гілки + новий батько, без rebase
git commit-tree "origin/lesson_25^{tree}" -p 6e17031 -m "ДЗ 25.1. ..."
# далі lesson_28 — від нового lesson_25 і т.д.; потім звірка:
git rev-parse "$new^{tree}" "origin/lesson_25^{tree}"   # хеші однакові
# пуш лише якщо на GitHub ще той коміт, від якого рахували
git push --force-with-lease=lesson_25:11b3774 origin $new:refs/heads/lesson_25
```

| Гілка | Коміт |
|---|---|
| `lesson_25` | `397f0cf` ДЗ 25.1 |
| `lesson_28` | `fcfd370` ДЗ 28.1 |
| `lesson_31` | `d7a6cbc` ДЗ 31.1 |
| `lesson_33` | `6763ccf` ДЗ 33.1 (три коміти в одному) |
| `lesson_34` | `43406b0` ДЗ 34.1 |

- `commit-tree` бере **готовий вміст** — конфліктів, як у `rebase`, не буває;
  звірка хешів дерева доводить, що код не змінився;
- `--force-with-lease` замість `--force`: якщо гілку хтось оновив, пуш
  відмовить, а не затре чужу роботу;
- старі коміти зникли з гілок, але **за прямим посиланням з хешем** GitHub ще
  якийсь час їх показує — повністю прибирає лише сам GitHub (або підтримка).

**Старі запуски CI.** У вкладці Actions лишались запуски для комітів, яких у
гілках уже немає (15 у `lesson_34`, 11 у `lesson_33`). Їх видалили:
`gh api -X DELETE repos/<власник>/<репо>/actions/runs/<id>`; запуск, що ще йде,
спершу `gh run cancel`. Тепер у кожній гілці — один запуск, для поточного
коміту. У `lesson_25`…`lesson_31` запусків немає зовсім: файл
`.github/workflows/` уперше з'явився в `lesson_33`.

**Лист Railway «Deployment crashed for store».** Сайт при цьому працював.
Причина — у `store/docker-entrypoint.sh` (режим `all`: Celery і Gunicorn в
одному контейнері): після `wait` скрипт **завжди** виходив з `exit 1`. Під час
оновлення Railway зупиняє стару версію сигналом `SIGTERM`, вона чесно
завершується — але з кодом 1, і Railway вважає це падінням.

```bash
stop=0
trap 'stop=1' TERM INT        # зупинку попросили ззовні
wait -n || true               # чекаємо, поки завершиться хоч один процес
kill $(jobs -p) 2>/dev/null || true
wait || true
[ "$stop" = 1 ] && exit 0     # штатна зупинка — без помилки
exit 1                        # процес упав сам — Railway перезапустить
```

Перевірено імітацією (`sleep` замість Celery і Gunicorn): `SIGTERM` → код 0;
один процес завершився сам → код 1.

**Що з цього взяти:**
- код виходу — це повідомлення для платформи: 0 «все гаразд», не 0 «впав,
  перезапусти». Помилковий код дає зайві тривоги, а пропущений — мовчазне падіння;
- переписати опубліковану історію можна, але це домовленість з усіма, хто
  працює з гілкою; посилання на старі хеші перестануть вести в гілку.

**Як у 1С:** один коміт на ДЗ — як згорнути кілька версій сховища в одну перед
поставкою. `--force-with-lease` — як «захопити об'єкт у сховищі»: не дасть
перезаписати чужі зміни. Код виходу — як `ЗавершитьРаботуСистемы` з кодом
повернення для планувальника: регламентне завдання, що завершилось «з
помилкою», хоча все зробило, — лише заважає помітити справжні збої.
