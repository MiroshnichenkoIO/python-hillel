-- Підзапити і CTE: запит усередині запиту.

-- 1. Скалярний підзапит — повертає одне значення.
SELECT title, price
FROM books
WHERE price > (SELECT AVG(price) FROM books)
ORDER BY price DESC;

-- 2. Підзапит у списку стовпців.
SELECT title,
       price,
       ROUND(price - (SELECT AVG(price) FROM books), 2) AS відхилення
FROM books
ORDER BY відхилення DESC;

-- 3. Підзапит зі списком значень: IN.
SELECT title
FROM books
WHERE author_id IN (SELECT id FROM authors WHERE country = 'Україна');

-- 4. EXISTS — «чи є хоч один рядок». Часто швидше за IN.
SELECT c.name
FROM customers AS c
WHERE EXISTS (SELECT 1 FROM orders AS o WHERE o.customer_id = c.id);

-- 5. NOT EXISTS — книги, які жодного разу не купили.
SELECT b.title
FROM books AS b
WHERE NOT EXISTS (SELECT 1 FROM order_items AS i WHERE i.book_id = b.id);

-- 6. Підзапит у FROM — тимчасова таблиця на один запит.
SELECT AVG(сума) AS середній_чек
FROM (
    SELECT order_id, SUM(quantity * price) AS сума
    FROM order_items
    GROUP BY order_id
);

-- 7. CTE (WITH) — той самий підзапит, але з іменем і читабельно.
WITH totals AS (
    SELECT order_id, SUM(quantity * price) AS сума
    FROM order_items
    GROUP BY order_id
)
SELECT o.id, c.name, t.сума
FROM totals AS t
JOIN orders AS o ON o.id = t.order_id
JOIN customers AS c ON c.id = o.customer_id
WHERE t.сума > (SELECT AVG(сума) FROM totals)
ORDER BY t.сума DESC;

-- 8. Віконна функція — підсумок поруч із рядком, без згортання в групи.
SELECT title,
       price,
       ROUND(AVG(price) OVER (), 2) AS середня_по_всіх,
       RANK() OVER (ORDER BY price DESC) AS місце
FROM books
ORDER BY місце;
