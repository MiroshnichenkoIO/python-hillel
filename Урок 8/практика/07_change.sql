-- Зміна даних: INSERT, UPDATE, DELETE, транзакція.
-- Головне правило: спершу напиши SELECT з тим самим WHERE, подивись, що
-- він вибрав, і тільки тоді міняй слово SELECT на UPDATE або DELETE.

-- 1. Вставка одного і кількох рядків.
INSERT INTO genres (title) VALUES ('есеїстика');
INSERT INTO authors (name, country, born_year) VALUES
    ('Микола Хвильовий', 'Україна', 1893),
    ('Іван Багряний',    'Україна', 1906);

-- 2. UPSERT: вставити або оновити, якщо вже є (SQLite і PostgreSQL).
INSERT INTO genres (title) VALUES ('поезія')
ON CONFLICT (title) DO NOTHING;

-- 3. RETURNING віддає щойно вставлений рядок разом із згенерованим id.
INSERT INTO customers (name, email, city)
VALUES ('Артем', 'artem@example.com', 'Одеса')
RETURNING id, name;

-- 4. Оновлення з умовою. Без WHERE оновиться ВСЯ таблиця.
UPDATE books SET price = price * 1.1 WHERE author_id = 4;

-- 5. Оновлення кількох стовпців одразу.
UPDATE orders SET status = 'paid', created_at = date('now') WHERE id = 3;

-- 6. Видалення.
DELETE FROM order_items WHERE order_id = 4;
DELETE FROM orders WHERE status = 'cancelled';

-- 7. Транзакція: або всі дії, або жодної.
BEGIN;
UPDATE books SET stock = stock - 1 WHERE id = 1;
INSERT INTO orders (customer_id) VALUES (2);
INSERT INTO order_items (order_id, book_id, quantity, price)
VALUES (last_insert_rowid(), 1, 1, 250.00);
COMMIT;

-- 8. ROLLBACK скасовує все, що зробили після BEGIN.
BEGIN;
UPDATE books SET price = 1.0;
ROLLBACK;

SELECT COUNT(*) AS книг, MIN(price) AS найдешевша FROM books;

-- 9. А ось так база не дасть видалити книгу, на яку є замовлення:
--    ON DELETE RESTRICT у зовнішньому ключі -> IntegrityError.
--    DELETE FROM books WHERE id = 1;
