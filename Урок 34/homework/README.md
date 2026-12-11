# ДЗ 34.1. Фінальний проєкт

«Все для котиків» — мобільна каса та інтернет-магазин. Товари, ціни й
залишки надходять у JSON з будь-якої облікової системи, після оплати
створюється чек через ПРРО.

## Архітектура

```mermaid
flowchart LR
    buyer([Покупець]) --> nginx
    cashier([Касир]) --> nginx
    system([Облікова система]) -- "JSON" --> nginx
    nginx -- "/" --> store
    nginx -- "/pos/" --> pos[каса: React]
    pos -. "/api/pos/" .-> nginx

    subgraph A["store — магазин"]
        store[Django + DRF] --> storedb[(PostgreSQL)]
        storecelery[Celery] --> storedb
    end

    subgraph B["fiscal — чеки"]
        fiscal[Django + DRF] --> fiscaldb[(PostgreSQL)]
        fiscalcelery[Celery] --> fiscaldb
    end

    redis[(Redis)]
    store --> redis
    storecelery --> redis
    fiscal --> redis
    fiscalcelery --> redis
    store -- "зміни, REST + JWT" --> fiscal
    storecelery -- "чеки, REST + JWT" --> fiscal
    fiscalcelery --> prro[ПРРО Checkbox]
    fiscal --> prro
    manager([Менеджер]) --> fiscal
```

## Запуск

1. Скопіювати `store/.env.example` у `store/.env.docker`, а
   `fiscal/.env.example` — у `fiscal/.env.docker`, замінити `change-me`.
   `FISCAL_PASSWORD` магазину і `STORE_PASSWORD` сервісу чеків однакові.
2. `docker compose up -d --build`
3. `docker compose exec store_web python manage.py seed_shop`
4. `docker compose exec fiscal_web python manage.py seed_fiscal`

| Адреса | Що там |
|---|---|
| http://localhost:8035 | магазин |
| http://localhost:8035/pos/ | каса |
| http://localhost:8035/api/docs/ | Swagger магазину |
| http://localhost:8036 | журнал чеків |
| http://localhost:8036/api/docs/ | Swagger сервісу чеків |

## У хмарі (Railway)

| Сервіс | Що в ньому |
|---|---|
| `pos` | NGINX: каса `/pos/`, решту передає в `store` |
| `store` | Gunicorn і Celery (команда `all`), том для фото |
| `fiscal` | Gunicorn і Celery (команда `all`) |
| `redis` | черги й кеш |

Бази — у Neon. `RETRY_MINUTES=30`: щохвилинна перевірка не давала б базі
заснути. Користувачів створює `seed_shop --users` з паролем `SEED_PASSWORD`.

## Замовлення сайту

```mermaid
stateDiagram-v2
    [*] --> нове
    нове --> оплачене: оплата
    оплачене --> курʼєр: доставка
    курʼєр --> видане
    оплачене --> видане: самовивіз
    нове --> видане: оплата на касі
    нове --> скасоване
    оплачене --> скасоване: товар на склад, чек повернення
```

- Кур'єр отримує лише оплачене замовлення, тому доставка — тільки карткою.
- Готівкою платять у магазині під час самовивозу.
- Нове замовлення скасовує покупець, оплачене — менеджер в адмінці.

## Звіти

`/sales/report/` — продажі, `/sales/stock/` — залишки, `/sales/orders/` —
замовлення. Посилання є в меню сайту і на головній сторінці адмінки.

## Готівка на касі

Розділ «Чеки»: внести, вилучити, X-звіт, закрити зміну. Вилучити більше, ніж є
в касі, не можна. Залишок переходить у наступну зміну.

## Замовлення із самовивозом

| Замовлення | Що робить касир | Чек |
|---|---|---|
| не оплачене | приймає готівку або картку й видає товар | каса магазину |
| оплачене на сайті | лише видає товар | уже створено після оплати на сайті |

Ціна береться із замовлення, товар списується із залишку обраного магазину.

## Якщо сервіс чеків не відповідає

```mermaid
sequenceDiagram
    participant К as Каса
    participant S as store
    participant F as fiscal
    participant П as ПРРО
    К->>S: продаж (UUID)
    S-->>К: збережено, чек «очікує»
    S--xF: чек (той самий UUID)
    Note over S,F: щохвилини повторюємо
    S->>F: чек (той самий UUID)
    F->>П: реєстрація
    П-->>F: фіскальний номер
    S->>F: чек (той самий UUID)
    F-->>S: «зареєстровано», номер
```
