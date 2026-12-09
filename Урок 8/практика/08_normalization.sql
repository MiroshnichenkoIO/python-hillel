-- Нормалізація крок за кроком на одній «поганій» таблиці.

DROP TABLE IF EXISTS orders_flat;

-- ============ 0НФ: як воно приїжджає з Excel ============
-- Одна таблиця, у якій намішано все: клієнт, місто, книги, автори, жанри.
CREATE TABLE orders_flat (
    order_id       INTEGER,
    customer_name  TEXT,
    customer_email TEXT,
    customer_city  TEXT,
    book_titles    TEXT,   -- кілька значень в одній комірці!
    author_name    TEXT,
    author_country TEXT,
    quantity       INTEGER,
    price          REAL
);

INSERT INTO orders_flat VALUES
    (1, 'Ігор',  'igor@example.com',  'Київ',  'Кобзар, Місто', 'Тарас Шевченко', 'Україна', 3, 250.00),
    (2, 'Ігор',  'igor@example.com',  'Київ',  'Колгосп тварин', 'Джордж Орвелл', 'Велика Британія', 1, 290.00),
    (3, 'Олена', 'olena@example.com', 'Львів', 'Лісова пісня',   'Леся Українка', 'Україна', 1, 180.50);

-- Три біди цієї таблиці:
--   1) в одній комірці кілька книг — не знайдеш книгу запитом;
--   2) 'Ігор' і 'Київ' записані двічі — надлишковість;
--   3) якщо Ігор змінить пошту, треба правити всі його рядки — і легко
--      забути один (аномалія оновлення).

-- ============ 1НФ: одна комірка — одне значення ============
DROP TABLE IF EXISTS nf1;
CREATE TABLE nf1 (
    order_id       INTEGER,
    book_title     TEXT,
    customer_name  TEXT,
    customer_email TEXT,
    customer_city  TEXT,
    author_name    TEXT,
    author_country TEXT,
    quantity       INTEGER,
    price          REAL,
    PRIMARY KEY (order_id, book_title)
);

INSERT INTO nf1 VALUES
    (1, 'Кобзар',         'Ігор',  'igor@example.com',  'Київ',  'Тарас Шевченко', 'Україна', 2, 250.00),
    (1, 'Місто',          'Ігор',  'igor@example.com',  'Київ',  'Валер''ян Підмогильний', 'Україна', 1, 320.00),
    (2, 'Колгосп тварин', 'Ігор',  'igor@example.com',  'Київ',  'Джордж Орвелл', 'Велика Британія', 1, 290.00),
    (3, 'Лісова пісня',   'Олена', 'olena@example.com', 'Львів', 'Леся Українка', 'Україна', 1, 180.50);

-- Стало краще: тепер книгу можна знайти.
SELECT * FROM nf1 WHERE book_title = 'Місто';

-- Але дані клієнта досі повторюються в кожному рядку.
SELECT customer_name, COUNT(*) AS скільки_разів_записаний
FROM nf1 GROUP BY customer_name;

-- ============ 2НФ: прибрати часткову залежність ============
-- Ключ тут складений: (order_id, book_title).
-- Клієнт залежить тільки від order_id — тобто від ЧАСТИНИ ключа.
-- Автор залежить тільки від book_title — теж від частини.
-- Виносимо їх у свої таблиці.

DROP TABLE IF EXISTS nf2_orders;
DROP TABLE IF EXISTS nf2_books;
DROP TABLE IF EXISTS nf2_items;

CREATE TABLE nf2_orders (
    order_id       INTEGER PRIMARY KEY,
    customer_name  TEXT,
    customer_email TEXT,
    customer_city  TEXT
);

CREATE TABLE nf2_books (
    book_title     TEXT PRIMARY KEY,
    author_name    TEXT,
    author_country TEXT,
    price          REAL
);

CREATE TABLE nf2_items (
    order_id   INTEGER REFERENCES nf2_orders (order_id),
    book_title TEXT REFERENCES nf2_books (book_title),
    quantity   INTEGER,
    PRIMARY KEY (order_id, book_title)
);

INSERT INTO nf2_orders SELECT DISTINCT order_id, customer_name, customer_email, customer_city FROM nf1;
INSERT INTO nf2_books SELECT DISTINCT book_title, author_name, author_country, price FROM nf1;
INSERT INTO nf2_items SELECT order_id, book_title, quantity FROM nf1;

-- ============ 3НФ: прибрати транзитивну залежність ============
-- У nf2_books країна залежить не від книги, а від АВТОРА:
--     book_title -> author_name -> author_country.
-- Так само в nf2_orders пошта й місто залежать від клієнта, а не від
-- номера замовлення. Виносимо автора й клієнта в окремі таблиці.

DROP TABLE IF EXISTS nf3_authors;
DROP TABLE IF EXISTS nf3_customers;
DROP TABLE IF EXISTS nf3_books;
DROP TABLE IF EXISTS nf3_orders;

CREATE TABLE nf3_authors (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL
);

CREATE TABLE nf3_customers (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    city  TEXT
);

CREATE TABLE nf3_books (
    id        INTEGER PRIMARY KEY,
    title     TEXT NOT NULL,
    author_id INTEGER NOT NULL REFERENCES nf3_authors (id),
    price     REAL NOT NULL
);

CREATE TABLE nf3_orders (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES nf3_customers (id)
);

INSERT INTO nf3_authors (name, country)
SELECT DISTINCT author_name, author_country FROM nf2_books;

INSERT INTO nf3_customers (name, email, city)
SELECT DISTINCT customer_name, customer_email, customer_city FROM nf2_orders;

INSERT INTO nf3_books (title, author_id, price)
SELECT b.book_title, a.id, b.price
FROM nf2_books AS b JOIN nf3_authors AS a ON a.name = b.author_name;

INSERT INTO nf3_orders (id, customer_id)
SELECT o.order_id, c.id
FROM nf2_orders AS o JOIN nf3_customers AS c ON c.email = o.customer_email;

-- Тепер пошта Ігоря записана рівно один раз:
SELECT COUNT(*) AS записів_про_ігоря FROM nf3_customers WHERE name = 'Ігор';

-- А зібрати все назад — це JOIN:
SELECT b.title, a.name AS автор, a.country
FROM nf3_books AS b JOIN nf3_authors AS a ON a.id = b.author_id
ORDER BY b.title;
