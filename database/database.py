import sqlite3

DATABASE = "data/etsy.db"


def connect():
    return sqlite3.connect(DATABASE)


def create_database():

    conn = connect()
    cur = conn.cursor()

    # =====================================================
    # Products
    # =====================================================

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            listing_id TEXT UNIQUE,

            keyword TEXT,

            title TEXT,

            shop TEXT,

            price REAL,

            currency TEXT,

            rating REAL,

            reviews INTEGER,

            image TEXT,

            url TEXT,

            scraped_at TEXT

        )
    """)

    # =====================================================
    # Ingredients
    # =====================================================

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredients (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            canonical_name TEXT UNIQUE NOT NULL,

            category TEXT,

            notes TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
    """)

    # =====================================================
    # Ingredient Aliases
    # =====================================================

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredient_aliases (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            ingredient_id INTEGER NOT NULL,

            alias TEXT UNIQUE NOT NULL,

            FOREIGN KEY (ingredient_id)
                REFERENCES ingredients(id)

        )
    """)

    conn.commit()
    conn.close()