import re
import sqlite3
import datetime
import json
import csv
from io import StringIO
from database.database import connect


class SupplierRepository:

    def get_count(self) -> int:
        """Return total number of suppliers."""
        connection = connect()
        try:
            cursor = connection.execute("SELECT COUNT(*) FROM suppliers")
            return cursor.fetchone()[0]
        finally:
            connection.close()

    def _build_where_clause(self, search_text: str, fields: list[str]) -> tuple[str, list]:
        """Shared logic for building SQLite WHERE clauses from search text."""
        search_terms = re.findall(r"[a-z0-9]+", (search_text or "").casefold())[:8]
        conditions = []
        parameters = []

        for term in search_terms:
            like = f"%{term}%"
            term_conditions = []
            for field in fields:
                term_conditions.append(f"LOWER(COALESCE({field}, '')) LIKE ?")
                parameters.append(like)
            conditions.append(f"({' OR '.join(term_conditions)})")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return where_clause, parameters

    def get_all_detailed_products(self, search_text=""):
        """Get all supplier products with full details for comparison."""
        fields = ["s.name", "sp.supplier_name", "i.name"]
        where_clause, parameters = self._build_where_clause(search_text, fields)

        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute(f"""
                SELECT
                    s.name AS supplier_name,
                    COALESCE(i.name, sp.supplier_name) AS product_name,
                    sp.price,
                    sp.currency,
                    sp.package_size,
                    sp.stock_status
                FROM supplier_products sp
                JOIN suppliers s ON s.id = sp.supplier_id
                LEFT JOIN ingredients i ON i.id = sp.ingredient_id
                {where_clause}
            """, parameters).fetchall()
        finally:
            connection.close()

    def search_products(self, search_text="", limit=20):
        """Return compact, price-aware supplier records for local AI research."""
        fields = ["s.name", "sp.supplier_name", "sp.supplier_sku", "i.name", "i.inci_name", "i.common_name"]
        where_clause, parameters = self._build_where_clause(search_text, fields)

        safe_limit = int(limit)
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute(f"""
                SELECT
                    s.name AS supplier_name,
                    COALESCE(i.name, sp.supplier_name, sp.supplier_sku) AS product_name,
                    i.inci_name,
                    sp.supplier_sku,
                    sp.price,
                    sp.currency,
                    sp.package_size,
                    sp.stock_status,
                    sp.product_url
                FROM supplier_products sp
                JOIN suppliers s ON s.id = sp.supplier_id
                LEFT JOIN ingredients i ON i.id = sp.ingredient_id
                {where_clause}
                ORDER BY
                    CASE WHEN sp.price IS NULL THEN 1 ELSE 0 END,
                    sp.price ASC,
                    s.name COLLATE NOCASE,
                    product_name COLLATE NOCASE
                LIMIT ?
            """, [*parameters, safe_limit]).fetchall()
        finally:
            connection.close()

    def get_supplier_summaries(self, limit=20):
        """Return a small aggregate view when a supplier question has no term."""
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute("""
                SELECT
                    s.name AS supplier_name,
                    COUNT(sp.id) AS product_count,
                    MIN(sp.price) AS lowest_price,
                    MAX(sp.price) AS highest_price
                FROM suppliers s
                LEFT JOIN supplier_products sp ON sp.supplier_id = s.id
                GROUP BY s.id
                ORDER BY s.name COLLATE NOCASE
                LIMIT ?
            """, (int(limit),)).fetchall()
        finally:
            connection.close()

    def get_all_suppliers(self, search_text=""):
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            if search_text:
                like = f"%{search_text}%"
                return connection.execute("""
                    SELECT * FROM suppliers 
                    WHERE name LIKE ? OR website LIKE ? OR category LIKE ?
                    ORDER BY name ASC
                """, (like, like, like)).fetchall()
            else:
                return connection.execute("SELECT * FROM suppliers ORDER BY name ASC").fetchall()
        finally:
            connection.close()

    def get_supplier_by_id(self, supplier_id):
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
            return row
        finally:
            connection.close()

    def get_supplier(self, name):
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute("""
                SELECT *
                FROM suppliers
                WHERE LOWER(name) = LOWER(?)
            """, (name,)).fetchone()
            return row
        finally:
            connection.close()

    def add_supplier(self, supplier_data):
        """
        Adds a new supplier. supplier_data can be a dict or a Supplier object.
        """
        if hasattr(supplier_data, "__dict__"):
            data = {k: v for k, v in supplier_data.__dict__.items() if k != "id" and v is not None}
        else:
            data = supplier_data

        keys = list(data.keys())
        placeholders = ", ".join(["?"] * len(keys))
        columns = ", ".join(keys)
        
        connection = connect()
        try:
            cursor = connection.cursor()
            cursor.execute(f"INSERT INTO suppliers ({columns}) VALUES ({placeholders})", list(data.values()))
            connection.commit()
            return cursor.lastrowid
        finally:
            connection.close()

    def update_supplier(self, supplier_id, supplier_data):
        if hasattr(supplier_data, "__dict__"):
            data = {k: v for k, v in supplier_data.__dict__.items() if k != "id" and v is not None}
        else:
            data = supplier_data

        data["updated_at"] = datetime.datetime.now().isoformat()
        
        keys = list(data.keys())
        set_clause = ", ".join([f"{k} = ?" for k in keys])
        
        connection = connect()
        try:
            connection.execute(f"UPDATE suppliers SET {set_clause} WHERE id = ?", list(data.values()) + [supplier_id])
            connection.commit()
        finally:
            connection.close()

    def delete_supplier(self, supplier_id):
        connection = connect()
        try:
            # Also delete related products? Maybe not, just keep them orphaned or delete them.
            # Requirement doesn't specify, but usually it's good to keep data.
            connection.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))
            connection.commit()
        finally:
            connection.close()

    def set_enabled(self, supplier_id, enabled):
        connection = connect()
        try:
            connection.execute("UPDATE suppliers SET enabled = ? WHERE id = ?", (1 if enabled else 0, supplier_id))
            connection.commit()
        finally:
            connection.close()

    def export_suppliers(self):
        """Export all suppliers to a CSV string."""
        suppliers = self.get_all_suppliers()
        if not suppliers:
            return ""
        
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=suppliers[0].keys())
        writer.writeheader()
        for s in suppliers:
            writer.writerow(dict(s))
        return output.getvalue()

    def import_suppliers(self, csv_data):
        """Import suppliers from a CSV string."""
        f = StringIO(csv_data)
        reader = csv.DictReader(f)
        connection = connect()
        try:
            cursor = connection.cursor()
            for row in reader:
                # Remove ID if present to avoid conflicts, or handle updates
                if "id" in row: del row["id"]
                
                keys = list(row.keys())
                placeholders = ", ".join(["?"] * len(keys))
                columns = ", ".join(keys)
                
                cursor.execute(f"INSERT OR REPLACE INTO suppliers ({columns}) VALUES ({placeholders})", list(row.values()))
            connection.commit()
        finally:
            connection.close()

    def find_supplier_product(self, supplier_id, supplier_sku):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            SELECT id
            FROM supplier_products
            WHERE supplier_id = ?
              AND supplier_sku = ?
        """, (supplier_id, supplier_sku))

        row = cur.fetchone()

        conn.close()

        return row

    def add_supplier_product(
        self,
        ingredient_id,
        supplier_id,
        supplier_sku,
        supplier_name,
        product_url,
        image_url=None
    ):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO supplier_products
            (
                ingredient_id,
                supplier_id,
                supplier_sku,
                supplier_name,
                product_url,
                image_url
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            ingredient_id,
            supplier_id,
            supplier_sku,
            supplier_name,
            product_url,
            image_url
        ))

        conn.commit()
        conn.close()

    def save_product(self, product):
        print("=" * 60)
        print("SAVE PRODUCT")
        print("=" * 60)

        print(f"Supplier : {product.supplier}")
        print(f"SKU      : {product.supplier_sku}")
        print(f"Name     : {product.name}")
        print(f"URL      : {product.product_url}")

        supplier = self.get_supplier(product.supplier)

        if supplier is None:
            print("Creating supplier...")

            self.add_supplier(product.supplier)

            supplier = self.get_supplier(product.supplier)

        print("Supplier ID:", supplier[0])

        return supplier
