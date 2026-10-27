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
