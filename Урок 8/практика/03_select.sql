-- Вибірка: SELECT, WHERE, ORDER BY, LIMIT.
-- Порядок виконання запиту не такий, як порядок написання:
-- FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY -> LIMIT.

-- 1. Усі рядки і всі стовпці. У навчанні зручно, у коді * не пишуть.
SELECT * FROM books;

-- 2. Тільки потрібні стовпці + псевдонім через AS.
SELECT title AS назва, price AS ціна FROM books;

-- 3. Обчислення прямо у вибірці.
SELECT title, price, ROUND(price * 0.8, 2) AS ціна_зі_знижкою FROM books;

-- 4. Фільтр за умовою.
SELECT title, year FROM books WHERE year < 1950;

-- 5. Кілька умов: AND, OR, дужки.
SELECT title, price, stock
FROM books
WHERE price < 300 AND stock > 0;

-- 6. Діапазон і перелік.
SELECT title, year FROM books WHERE year BETWEEN 1900 AND 1950;
SELECT title FROM books WHERE author_id IN (1, 2, 3);

-- 7. Пошук за шматком тексту: % — будь-скільки символів, _ — рівно один.
SELECT title FROM books WHERE title LIKE '%драма%';

-- 8. NULL порівнюють не через =, а через IS NULL.
SELECT name, city FROM customers WHERE city IS NULL;

-- 9. Сортування: за замовчуванням ASC, DESC — навпаки.
SELECT title, price FROM books ORDER BY price DESC;
SELECT title, year FROM books ORDER BY year ASC, title ASC;

-- 10. Обмеження і зсув — те саме, що limit/offset у FastAPI.
SELECT title, price FROM books ORDER BY price DESC LIMIT 3;
SELECT title, price FROM books ORDER BY price DESC LIMIT 3 OFFSET 3;

-- 11. Унікальні значення.
SELECT DISTINCT country FROM authors;

-- 12. CASE — якщо-то-інакше всередині SQL.
SELECT title,
       stock,
       CASE
           WHEN stock = 0 THEN 'немає'
           WHEN stock < 5 THEN 'закінчується'
           ELSE 'є'
       END AS наявність
FROM books
ORDER BY stock;
