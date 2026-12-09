-- JOIN: зібрати назад те, що нормалізація розклала по таблицях.

-- 1. INNER JOIN — лишає тільки ті пари, де збіг є з обох боків.
SELECT b.title, a.name AS автор, b.year
FROM books AS b
JOIN authors AS a ON a.id = b.author_id
ORDER BY a.name, b.year;

-- 2. LEFT JOIN — усі рядки лівої таблиці, навіть без пари справа.
--    Софія не має замовлень, тому в неї буде NULL.
SELECT c.name, o.id AS замовлення, o.status
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.id
ORDER BY c.name;

-- 3. Класичний прийом: знайти тих, у кого пари немає взагалі.
SELECT c.name
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.id
WHERE o.id IS NULL;

-- 4. Три таблиці підряд: замовлення -> позиції -> книги.
SELECT o.id AS замовлення,
       c.name AS клієнт,
       b.title AS книга,
       i.quantity AS шт,
       i.quantity * i.price AS сума
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_items AS i ON i.order_id = o.id
JOIN books AS b ON b.id = i.book_id
ORDER BY o.id;

-- 5. Зв'язок «багато до багатьох» — через таблицю-місток.
SELECT b.title, g.title AS жанр
FROM books AS b
JOIN book_genres AS bg ON bg.book_id = b.id
JOIN genres AS g ON g.id = bg.genre_id
ORDER BY b.title;

-- 6. JOIN + GROUP BY — найчастіша пара в житті.
SELECT a.name AS автор,
       COUNT(b.id) AS книг,
       ROUND(AVG(b.price), 2) AS середня_ціна
FROM authors AS a
LEFT JOIN books AS b ON b.author_id = a.id
GROUP BY a.id, a.name
ORDER BY книг DESC, автор;

-- 7. Скільки заробила кожна книга.
SELECT b.title,
       COALESCE(SUM(i.quantity), 0)           AS продано,
       COALESCE(SUM(i.quantity * i.price), 0) AS виручка
FROM books AS b
LEFT JOIN order_items AS i ON i.book_id = b.id
GROUP BY b.id, b.title
ORDER BY виручка DESC;

-- 8. CROSS JOIN — усі пари з усіма. 8 книг x 5 жанрів = 40 рядків.
SELECT COUNT(*) AS пар FROM books CROSS JOIN genres;

-- 9. SELF JOIN — таблиця сама з собою: пари земляків.
--    Умова a1.id < a2.id прибирає і пари «сам із собою», і дзеркальні дублі.
SELECT a1.name AS перший, a2.name AS другий, a1.country
FROM authors AS a1
JOIN authors AS a2 ON a1.country = a2.country AND a1.id < a2.id
ORDER BY a1.country, перший;
