
import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).resolve().parent / "inventory.db"


@contextmanager
def get_db_connection():
    """Open, commit/rollback and close a database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database():
    """Create the Inventory Management System database tables."""

    with get_db_connection() as conn:
        cursor = conn.cursor()

        # Users and authentication
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('Admin', 'Staff')),
                must_change_password INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Categories
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                is_predefined INTEGER NOT NULL DEFAULT 0
            )
        """)

        # Suppliers: both phone fields support the generated modules
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER UNIQUE,
                name TEXT NOT NULL,
                contact_person TEXT,
                email TEXT,
                phone_number TEXT,
                phone TEXT,
                business_address TEXT,
                city TEXT,
                state TEXT,
                gstin TEXT,
                payment_terms TEXT,
                status TEXT DEFAULT 'Active'
                    CHECK(status IN ('Active', 'Inactive')),
                notes TEXT
            )
        """)

        # Products: compatibility fields support the generated modules
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER UNIQUE,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                product_name TEXT,
                description TEXT,
                category_id INTEGER NOT NULL,
                supplier_id INTEGER,
                purchase_price REAL NOT NULL CHECK(purchase_price >= 0),
                selling_price REAL NOT NULL CHECK(selling_price >= 0),
                quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                min_stock_level INTEGER NOT NULL DEFAULT 5
                    CHECK(min_stock_level >= 0),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(category_id) REFERENCES categories(id)
                    ON DELETE RESTRICT,
                FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
                    ON DELETE SET NULL
            )
        """)

        # Support the supplier association module
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS product_suppliers (
                product_id INTEGER NOT NULL,
                supplier_id INTEGER NOT NULL,
                PRIMARY KEY(product_id, supplier_id),
                FOREIGN KEY(product_id) REFERENCES products(id)
                    ON DELETE CASCADE,
                FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
                    ON DELETE CASCADE
            )
        """)

        # Stock movement history. Keep history if a product is deleted:
        # product_id is deliberately not a cascading foreign key.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                user_id INTEGER,
                user_responsible TEXT,
                transaction_type TEXT NOT NULL
                    CHECK(transaction_type IN ('Received', 'Issued')),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                transaction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                notes TEXT,
                product_name TEXT,
                sku TEXT
            )
        """)

        # Keep compatibility fields synchronized.
        cursor.executescript("""
            CREATE TRIGGER IF NOT EXISTS sync_supplier_insert
            AFTER INSERT ON suppliers
            BEGIN
                UPDATE suppliers
                SET supplier_id = NEW.id,
                    phone = COALESCE(NEW.phone, NEW.phone_number),
                    phone_number = COALESCE(NEW.phone_number, NEW.phone)
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS sync_product_insert
            AFTER INSERT ON products
            BEGIN
                UPDATE products
                SET product_id = NEW.id,
                    product_name = COALESCE(NEW.product_name, NEW.name)
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS sync_product_name
            AFTER UPDATE OF name ON products
            WHEN NEW.product_name IS NOT NEW.name
            BEGIN
                UPDATE products SET product_name = NEW.name
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS sync_product_name_reverse
            AFTER UPDATE OF product_name ON products
            WHEN NEW.name IS NOT NEW.product_name
            BEGIN
                UPDATE products SET name = NEW.product_name
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS sync_supplier_phone
            AFTER UPDATE OF phone ON suppliers
            WHEN NEW.phone_number IS NOT NEW.phone
            BEGIN
                UPDATE suppliers SET phone_number = NEW.phone
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS sync_supplier_phone_reverse
            AFTER UPDATE OF phone_number ON suppliers
            WHEN NEW.phone IS NOT NEW.phone_number
            BEGIN
                UPDATE suppliers SET phone = NEW.phone_number
                WHERE id = NEW.id;
            END;

            CREATE TRIGGER IF NOT EXISTS record_stock_user_id
            AFTER INSERT ON stock_movements
            WHEN NEW.user_id IS NULL AND NEW.user_responsible IS NOT NULL
            BEGIN
                UPDATE stock_movements
                SET user_id = (
                    SELECT id FROM users
                    WHERE username = NEW.user_responsible
                    LIMIT 1
                )
                WHERE id = NEW.id;
            END;
        """)

        # Default categories are inserted only if the table is empty.
        cursor.execute("SELECT COUNT(*) FROM categories")
        if cursor.fetchone()[0] == 0:
            categories = [
                ("Electronics", "Electronic gadgets and devices", 1),
                ("Office Supplies", "Stationery and office materials", 1),
                ("Furniture", "Desks, chairs and storage", 1),
                ("Hardware", "Tools and maintenance equipment", 1)
            ]
            cursor.executemany("""
                INSERT INTO categories (name, description, is_predefined)
                VALUES (?, ?, ?)
            """, categories)

        # Create a temporary Admin account on first setup.
        cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'Admin'")
        if cursor.fetchone()[0] == 0:
            import bcrypt

            temporary_password = "admin123"
            password_hash = bcrypt.hashpw(
                temporary_password.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute("""
                INSERT INTO users
                    (username, password_hash, role, must_change_password)
                VALUES (?, ?, 'Admin', 1)
            """, ("admin", password_hash))


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized: {DB_PATH}")
