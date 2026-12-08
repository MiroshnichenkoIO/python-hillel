# Урок 34 — Інтеграція фронтенду та фінальний проєкт

Конспект заняття 8 грудня 2026.

| Розділ | Тема |
|---|---|
| 0 | повторення уроку 33, місток до фронтенду |
| 1 | SPA на React / Vue: Vite, структура, запит до DRF, CORS і proxy, JWT, роутинг, build і nginx |
| 2 | Vite докладніше: dev і build, HMR, `vite.config.js`, `.env`, `public/`, `base`, інтеграція з Django |
| 3 | практика: React SPA до `core1` з уроку 28 (список, картка, вхід JWT, нова книга) |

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
