import logging
import os
import sqlite3

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATABASE = os.path.join(BASE_DIR, "data", "etsy.db")

print("DATABASE =", DATABASE)
def connect():

    return sqlite3.connect(DATABASE)

def create_database():
    from database.database_manager import DatabaseManager
    manager = DatabaseManager(DATABASE)
    
    # 1. Integrity Check
    if os.path.exists(DATABASE):
        manager.check_integrity()
        # Auto-backup on startup for safety
        manager.backup()

    conn = connect()
    cur = conn.cursor()


    # =====================================================
    # Listings
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS listings (
            listing_id TEXT PRIMARY KEY,
            title TEXT,
            description TEXT,
            shop TEXT,
            normalized_shop TEXT,
            price REAL,
            price_min REAL,
            price_max REAL,
            currency TEXT,
            rating REAL,
            review_count INTEGER,
            bestseller INTEGER DEFAULT 0,
            etsy_pick INTEGER DEFAULT 0,
            category TEXT,
            materials TEXT,
            ingredients TEXT,
            image_url TEXT,
            image_urls TEXT,
            listing_url TEXT,
            ships_from_country TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migration: Ensure normalized_shop exists for older databases
    cur.execute("PRAGMA table_info(listings)")
    columns = [row[1] for row in cur.fetchall()]
    if 'normalized_shop' not in columns:
        logger.info("Migrating database: adding normalized_shop column to listings table")
        cur.execute("ALTER TABLE listings ADD COLUMN normalized_shop TEXT")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_shop ON listings(shop)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_normalized_shop ON listings(normalized_shop)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_category ON listings(category)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_price ON listings(price)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_rating ON listings(rating)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listings_last_updated ON listings(last_updated)")
    # =====================================================
    # Listing Price History
    # =====================================================
    # -----------------------------------------------------
    # Migration: Add shop metric verification fields
    # -----------------------------------------------------

    cur.execute("PRAGMA table_info(shops)")
    shop_columns = [row[1] for row in cur.fetchall()]

    shop_verification_columns = {
        "review_status": "TEXT",
        "review_source": "TEXT",
        "rating_status": "TEXT",
        "rating_source": "TEXT",
        "sales_status": "TEXT",
        "sales_source": "TEXT",
        "listings_status": "TEXT",
        "listings_source": "TEXT",
    }

    for column_name, column_type in shop_verification_columns.items():
        if column_name not in shop_columns:
            logger.info(
                "Migrating database: adding "
                f"{column_name} column to shops table"
            )

            cur.execute(
                f"ALTER TABLE shops "
                f"ADD COLUMN {column_name} {column_type}"
            )

    cur.execute("PRAGMA table_info(shop_history)")
    shop_history_columns = [
        row[1]
        for row in cur.fetchall()
    ]

    history_verification_columns = {
        "review_status": "TEXT",
        "review_source": "TEXT",
        "rating_status": "TEXT",
        "rating_source": "TEXT",
        "sales_status": "TEXT",
        "sales_source": "TEXT",
        "listings_status": "TEXT",
        "listings_source": "TEXT",
    }

    for column_name, column_type in history_verification_columns.items():
        if column_name not in shop_history_columns:
            logger.info(
                "Migrating database: adding "
                f"{column_name} column to shop_history table"
            )

            cur.execute(
                f"ALTER TABLE shop_history "
                f"ADD COLUMN {column_name} {column_type}"
            )
    cur.execute("""
        CREATE TABLE IF NOT EXISTS listing_price_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id TEXT NOT NULL,
            observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            price REAL,
            price_min REAL,
            price_max REAL,
            currency TEXT,
            FOREIGN KEY (listing_id)
                REFERENCES listings(listing_id)
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_listing_price_history_listing_time
        ON listing_price_history(listing_id, observed_at)
    """)

    # =====================================================

    # Ingredient Categories
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredient_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =====================================================
    # Ingredients
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    name TEXT UNIQUE NOT NULL,
    inci_name TEXT,
    common_name TEXT,

    category_id INTEGER,

    sap_bar REAL,
    koh_value REAL,

    origin TEXT,
    extraction_method TEXT,
    part_of_plant TEXT,

    melting_point TEXT,
    oil_color TEXT,
    scent TEXT,

    shelf_life TEXT,
    shelf_life_details TEXT,

    usage_instructions TEXT,

    description TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(category_id)
        REFERENCES ingredient_categories(id)

        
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
            FOREIGN KEY(ingredient_id)
                REFERENCES ingredients(id)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ingredient_aliases_ing_id ON ingredient_aliases(ingredient_id)")

    # =====================================================
    # Suppliers
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            website TEXT,
            country TEXT,
            currency TEXT,
            category TEXT,
            enabled INTEGER DEFAULT 1,
            search_url_template TEXT,
            product_url_pattern TEXT,
            notes TEXT,
            
            -- Extraction Rules
            title_selector TEXT,
            price_selector TEXT,
            description_selector TEXT,
            image_selector TEXT,
            sku_selector TEXT,
            ingredient_selector TEXT,
            material_selector TEXT,
            pagination_selector TEXT,
            next_page_selector TEXT,
            
            -- Health
            status TEXT,
            last_test TIMESTAMP,
            response_time REAL,
            products_found INTEGER,
            error_log TEXT,
            
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


    # =====================================================
    # Supplier Products
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS supplier_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            supplier_id INTEGER NOT NULL,
            ingredient_id INTEGER NOT NULL,

            supplier_sku TEXT,
            supplier_name TEXT,

            product_url TEXT,
            image_url TEXT,

            price REAL,
            currency TEXT,

            package_size TEXT,
            stock_status TEXT,

            last_verified TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (supplier_id)
                REFERENCES suppliers(id),

            FOREIGN KEY (ingredient_id)
                REFERENCES ingredients(id),

            UNIQUE(supplier_id, supplier_sku)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_supplier_products_ing_id ON supplier_products(ingredient_id)")
    # =====================================================
    # Ingredient Properties
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredient_properties (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            ingredient_id INTEGER NOT NULL,

            property_name TEXT NOT NULL,

            property_value TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (ingredient_id)
                REFERENCES ingredients(id),

            UNIQUE(ingredient_id, property_name)

        )
    """)
    # =====================================================
    # Unknown Ingredients
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS unknown_ingredients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            times_seen INTEGER DEFAULT 1,
            first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'pending',
            example_listing TEXT
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_unknown_ingredients_status ON unknown_ingredients(status, times_seen DESC)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =====================================================
    # Knowledge Extraction
    # =====================================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS listing_ingredients (
            listing_id TEXT,
            ingredient_name TEXT,
            PRIMARY KEY (listing_id, ingredient_name),
            FOREIGN KEY (listing_id) REFERENCES listings(listing_id)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_listing_ingredients_name ON listing_ingredients(ingredient_name)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredient_cooccurrence (
            ingredient_a TEXT,
            ingredient_b TEXT,
            occurrence_count INTEGER DEFAULT 0,
            PRIMARY KEY (ingredient_a, ingredient_b)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS blacklist_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_type TEXT NOT NULL,
            value TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(rule_type, value COLLATE NOCASE)
        )
    """)

    # Future product-development records are intentionally data-first so the
    # assistant can safely reference them as soon as their UI workflows land.
    cur.execute("""
        CREATE TABLE IF NOT EXISTS inventory_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            quantity REAL,
            unit TEXT,
            unit_cost REAL,
            supplier_id INTEGER,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            notes TEXT,
            formula_json TEXT NOT NULL DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS lye_calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            oils_json TEXT NOT NULL DEFAULT '[]',
            superfat_percent REAL,
            alkali_type TEXT,
            result_json TEXT NOT NULL DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # =====================================================
    # Shop Intelligence
    # =====================================================

    cur.execute("""
        CREATE TABLE IF NOT EXISTS shops (
            shop_id TEXT PRIMARY KEY,
            shop_name TEXT NOT NULL,
            shop_url TEXT,
            rating REAL,
            review_count INTEGER DEFAULT 0,
            sales_count INTEGER DEFAULT 0,
            admirers_count INTEGER DEFAULT 0,
            listings_total_count INTEGER DEFAULT 0,
            first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            -- Candidate / tracking state:
            -- candidate = automatically detected as interesting
            -- tracked   = explicitly approved by the user
            -- ignored   = explicitly rejected by the user
            status TEXT NOT NULL DEFAULT 'candidate',

            UNIQUE(shop_name COLLATE NOCASE)
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_shops_status
        ON shops(status)
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_shops_review_count
        ON shops(review_count DESC)
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_shops_last_seen
        ON shops(last_seen DESC)
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS shop_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id TEXT NOT NULL,
            observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rating REAL,
            review_count INTEGER,
            sales_count INTEGER,
            admirers_count INTEGER,
            listings_total_count INTEGER,

            FOREIGN KEY (shop_id)
                REFERENCES shops(shop_id)
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_shop_history_shop_time
        ON shop_history(shop_id, observed_at)
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_shop_history_review_time
        ON shop_history(review_count, observed_at)
    """)

    conn.commit()
    
    # 2. Index & Rollback Verification
    manager.verify_indexes()
    manager.verify_transaction_rollback()
    
    conn.close()
