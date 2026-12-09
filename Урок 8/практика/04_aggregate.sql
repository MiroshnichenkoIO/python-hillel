-- Агрегація: рахуємо не рядки, а підсумки по групах.

-- 1. Агрегатні функції без групування — уся таблиця як одна група.
SELECT COUNT(*)      AS книг,
       SUM(stock)    AS усього_примірників,
       ROUND(AVG(price), 2) AS середня_ціна,
       MIN(price)    AS найдешевша,
       MAX(price)    AS найдорожча
FROM books;

-- 2. COUNT(*) рахує рядки, COUNT(стовпець) — рядки, де він не NULL.
SELECT COUNT(*) AS усього_клієнтів,
       COUNT(city) AS із_вказаним_містом
FROM customers;

-- 3. GROUP BY: одна група — один рядок відповіді.
SELECT author_id, COUNT(*) AS книг, ROUND(AVG(price), 2) AS середня
FROM books
GROUP BY author_id
ORDER BY книг DESC;

-- 4. HAVING фільтрує групи, WHERE — рядки до групування.
--    Спершу WHERE відкидає книги дешевші за 200, потім рахуються групи,
--    потім HAVING лишає лише авторів із двома й більше книгами.
SELECT author_id, COUNT(*) AS книг
FROM books
WHERE price > 200
GROUP BY author_id
HAVING COUNT(*) >= 2;

-- 5. Групування за обчисленим значенням.
SELECT year / 100 + 1 AS століття, COUNT(*) AS книг
FROM books
GROUP BY століття
ORDER BY століття;

-- 6. Скільки грошей у кожному замовленні.
SELECT order_id,
       SUM(quantity)         AS позицій,
       SUM(quantity * price) AS сума
FROM order_items
GROUP BY order_id
ORDER BY сума DESC;

-- 7. GROUP_CONCAT склеює значення групи в один рядок.
SELECT author_id, GROUP_CONCAT(title, ' | ') AS книги
FROM books
GROUP BY author_id;
