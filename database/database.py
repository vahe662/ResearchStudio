import sqlite3

DATABASE = "data/etsy.db"


def connect():
    return sqlite3.connect(DATABASE)


def create_database():

    conn = connect()

    cur = conn.cursor()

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

    conn.commit()
    conn.close()