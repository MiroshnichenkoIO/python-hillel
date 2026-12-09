-- Дві різні дії, які українською обидві звуться «об'єднання».
--   JOIN  — склеює таблиці ВБІК: до рядка додаються стовпці іншої таблиці.
--   UNION — складає таблиці ВНИЗ: до рядків додаються рядки іншої вибірки.

-- ============ JOIN: більше стовпців ============

-- 1. INNER — лише пари, які знайшлись з обох боків.
SELECT b.title, a.name AS author
FROM books AS b
JOIN authors AS a ON a.id = b.author_id
ORDER BY b.title
LIMIT 3;

-- 2. LEFT — усі книги, навіть без жодного відгуку.
SELECT b.title, COUNT(r.id) AS reviews, ROUND(AVG(r.rating), 2) AS avg_rating
FROM books AS b
LEFT JOIN reviews AS r ON r.book_id = b.id
GROUP BY b.id, b.title
ORDER BY reviews DESC, b.title;

-- 3. FULL OUTER — усе з обох боків. Є в Postgres, у SQLite з версії 3.39.
SELECT c.name AS customer, o.id AS order_id
FROM customers AS c
FULL OUTER JOIN orders AS o ON o.customer_id = c.id
ORDER BY customer NULLS LAST, order_id;

-- 4. USING — коротший запис, коли стовпці називаються однаково.
SELECT r.rating, b.title
FROM reviews AS r
JOIN books AS b ON b.id = r.book_id
LIMIT 3;

-- ============ UNION: більше рядків ============

-- 5. UNION прибирає дублікати, UNION ALL — ні.
SELECT city FROM customers WHERE city IS NOT NULL
UNION
SELECT country FROM authors;

SELECT 'книга' AS тип, title AS назва FROM books WHERE price > 350
UNION ALL
SELECT 'жанр', title FROM genres WHERE title LIKE 'а%';

-- 6. Вимоги UNION: однакова кількість стовпців і сумісні типи.
--    Імена стовпців беруться з ПЕРШОГО запиту.
--    ORDER BY пишеться один раз — у самому кінці.
SELECT name AS хто, 'клієнт' AS роль FROM customers
UNION ALL
SELECT name, 'автор' FROM authors
ORDER BY роль, хто
LIMIT 6;

-- 7. INTERSECT — те, що є в обох вибірках одразу.
--    EXCEPT — те, що є в першій і чого немає в другій.
SELECT book_id FROM reviews
INTERSECT
SELECT book_id FROM order_items;

SELECT id FROM books
EXCEPT
SELECT book_id FROM reviews
ORDER BY id;
