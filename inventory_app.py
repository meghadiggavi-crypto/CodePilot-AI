
import sys
import sqlite3
import importlib.util
from pathlib import Path

import streamlit as st

# ------------------------------------------------
# PATHS AND DATABASE
# ------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = (
    BASE_DIR
    / "generated_projects"
    / "inventory_management_system"
    / "generated_code"
)

DB_PATH = BASE_DIR / "inventory.db"

sys.path.insert(0, str(BASE_DIR))

from database import initialize_database


# ------------------------------------------------
# LOAD GENERATED MODULES
# ------------------------------------------------

def load_module(module_name, relative_path):
    module_path = PROJECT_DIR / relative_path

    spec = importlib.util.spec_from_file_location(
        module_name, module_path
    )

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    return module


auth = load_module(
    "inventory_auth",
    "Authentication___RBAC_Module/modules/auth.py"
)

category = load_module(
    "inventory_category",
    "Category_Management_Module/modules/category_management.py"
)

supplier = load_module(
    "inventory_supplier",
    "Supplier_Management_Module/modules/supplier_management.py"
)

products = load_module(
    "inventory_products",
    "Product_Management_Module/modules/products.py"
)

stock = load_module(
    "inventory_stock",
    "Stock_Movement___Alert_Module/modules/stock_movement.py"
)

dashboard = load_module(
    "inventory_dashboard",
    "Dashboard___Reporting_Module/modules/dashboard_reporting.py"
)


# ------------------------------------------------
# APPLICATION
# ------------------------------------------------

st.set_page_config(
    page_title="Inventory Management System",
    page_icon="📦",
    layout="wide"
)

initialize_database()

st.title("📦 Inventory Management System")

# Authentication
if not auth.check_auth():
    st.stop()

user = st.session_state.user

# Compatibility with generated modules
st.session_state.user_role = user.get("role", "Staff")
st.session_state.role = user.get("role", "Staff")
st.session_state.username = user.get("username", "")

st.sidebar.title("Navigation")

if st.sidebar.button("Logout"):
    st.session_state.authenticated = False
    st.session_state.user = None
    st.rerun()

page = st.sidebar.radio(
    "Select Module",
    [
        "Dashboard",
        "Categories",
        "Suppliers",
        "Products",
        "Stock Movement & Alerts"
    ]
)

# ------------------------------------------------
# MODULE ROUTING
# ------------------------------------------------

if page == "Dashboard":
    dashboard.render_dashboard_reporting_module()

elif page == "Categories":
    category.render_category_management()

elif page == "Suppliers":
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row

    try:
        supplier.render_supplier_management(
            connection, user
        )
    finally:
        connection.close()

elif page == "Products":
    products.render_product_management()

elif page == "Stock Movement & Alerts":
    stock.render_stock_movement_module()
