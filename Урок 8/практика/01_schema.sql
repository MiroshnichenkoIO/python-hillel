-- DDL: створення структури бази книгарні.
-- Порядок таблиць має значення: спершу ті, на які посилаються.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS book_genres;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS genres;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS customers;

CREATE TABLE authors (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    country    TEXT NOT NULL DEFAULT 'Україна',
    born_year  INTEGER CHECK (born_year BETWEEN 1000 AND 2100)
);

CREATE TABLE genres (
    id     INTEGER PRIMARY KEY,
    title  TEXT NOT NULL UNIQUE
);

CREATE TABLE books (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    author_id  INTEGER NOT NULL REFERENCES authors (id) ON DELETE RESTRICT,
    year       INTEGER CHECK (year BETWEEN 1450 AND 2100),
    price      REAL NOT NULL CHECK (price > 0),
    stock      INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    UNIQUE (title, author_id)
);

-- Зв'язок «багато до багатьох»: книга має кілька жанрів, жанр — кілька книг.
CREATE TABLE book_genres (
    book_id   INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
    genre_id  INTEGER NOT NULL REFERENCES genres (id) ON DELETE CASCADE,
    PRIMARY KEY (book_id, genre_id)
);

CREATE TABLE customers (
    id     INTEGER PRIMARY KEY,
    name   TEXT NOT NULL,
    email  TEXT NOT NULL UNIQUE,
    city   TEXT
);

CREATE TABLE orders (
    id           INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    created_at   TEXT NOT NULL DEFAULT (date('now')),
    status       TEXT NOT NULL DEFAULT 'new'
                 CHECK (status IN ('new', 'paid', 'sent', 'cancelled'))
);

-- Ціна дублюється навмисно: у момент замовлення вона фіксується
-- і не повинна змінитись, коли книга подорожчає.
CREATE TABLE order_items (
    id        INTEGER PRIMARY KEY,
    order_id  INTEGER NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    book_id   INTEGER NOT NULL REFERENCES books (id) ON DELETE RESTRICT,
    quantity  INTEGER NOT NULL CHECK (quantity > 0),
    price     REAL NOT NULL CHECK (price > 0)
);

-- Індекси на зовнішні ключі. PRIMARY KEY і UNIQUE базa індексує сама,
-- а REFERENCES — ні: саме по цих стовпцях ідуть усі JOIN.
CREATE INDEX idx_books_author_id ON books (author_id);
CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_book_id ON order_items (book_id);
