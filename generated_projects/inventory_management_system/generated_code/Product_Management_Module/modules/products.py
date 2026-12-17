import streamlit as st
import pandas as pd
from database import get_db_connection

def get_categories():
    """Fetch all available product categories."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM categories ORDER BY name ASC;")
        return cursor.fetchall()

def get_suppliers():
    """Fetch all active suppliers for product association."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM suppliers WHERE status = 'Active' ORDER BY name ASC;")
        return cursor.fetchall()

def render_product_management():
    """Render the Product Management interface in Streamlit."""
    st.header("📦 Product Management")
    
    user_role = st.session_state.get("role", "Staff")
    is_admin = (user_role == "Admin")

    tabs = st.tabs(["View Products", "Add New Product", "Edit / Delete Product"])

    # Tab 1: View Products
    with tabs[0]:
        st.subheader("Inventory Catalog")
        
        with get_db_connection() as conn:
            query = '''
                SELECT 
                    p.id,
                    p.name AS "Product Name",
                    p.sku AS "SKU",
                    c.name AS "Category",
                    s.name AS "Supplier",
                    p.purchase_price AS "Purchase Price",
                    p.selling_price AS "Selling Price",
                    p.quantity AS "Stock Qty",
                    p.min_stock_level as "Min Stock"
                FROM products p
                LEFT JOIN categories c ON p.category_id = c.id
                LEFT JOIN suppliers s ON p.supplier_id = s.id
                ORDER BY p.name ASC;
            '''
            df = pd.read_sql(query, conn)

        if df.empty:
            st.info("No products found in the inventory.")
        else:
            # Search and filter options
            search_term = st.text_input("Search by Product Name or SKU", "")
            if search_term:
                df = df[
                    df["Product Name"].str.contains(search_term, case=False, na=False) |
                    df["SKU"].str.contains(search_term, case=False, na=False)
                ]

            st.dataframe(df, use_container_width=True)
            st.caption(f"Total products displayed: {len(df)}")

    # Tab 2: Add New Product
    with tabs[1]:
        if not is_admin:
            st.warning("Access Denied: Only Admin users can add new products.")
        else:
            st.subheader("Add New Product")
            categories = get_categories()
            suppliers = get_suppliers()

            cat_dict = {cat["name"]: cat["id"] for cat in categories}
            sup_dict = {sup["name"]: sup["id"] for sup in suppliers}

            with st.form("add_product_form"):
                col1, col2 = st.columns(2)
                
                with col1:
                    name = st.text_input("Product Name *")
                    sku = st.text_input("SKU (Stock Keeping Unit) *")
                    category_name = st.selectbox("Category *", list(cat_dict.keys()) if cat_dict else [""])
                    supplier_name = st.selectbox("Supplier", ["None"] + list(sup_dict.keys()))
                    description = st.text_area("Description")

                with col2:
                    purchase_price = st.number_input("Purchase Price ($) *", min_value=0.0, format="%.2f")
                    selling_price = st.number_input("Selling Price ($) *", min_value=0.0, format="%.2f")
                    initial_quantity = st.number_input("Initial Stock Quantity *", min_value=0, step=1)
                    min_stock_level = st.number_input("Minimum Stock Level Alert *", min_value=0, step=1, value=5)

                submitted = st.form_submit_button("Save Product")

                if submitted:
                    if not name or not sku or not category_name:
                        st.error("Please fill in all mandatory fields (Name, SKU, Category).")
                    else:
                        category_id = cat_dict.get(category_name)
                        supplier_id = sup_dict.get(supplier_name) if supplier_name != "None" else None

                        
                        try:
                            product_saved = False

                            with get_db_connection() as conn:
                                cursor = conn.cursor()

                                cursor.execute(
                                    "SELECT id FROM products WHERE sku = ?;",
                                    (sku,)
                                )

                                if cursor.fetchone():
                                    st.error(
                                        f"A product with SKU '{sku}' already exists."
                                    )
                                else:
                                    cursor.execute("""
                                        INSERT INTO products (
                                            name, sku, description,
                                            category_id, supplier_id,
                                            purchase_price, selling_price,
                                            quantity, min_stock_level
                                        )
                                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                                    """, (
                                        name, sku, description,
                                        category_id, supplier_id,
                                        purchase_price, selling_price,
                                        initial_quantity, min_stock_level
                                    ))

                                    product_saved = True

                            # Run only after the database transaction commits
                            if product_saved:
                                st.success(
                                    f"Product '{name}' successfully added!"
                                )
                                st.rerun()

                        except Exception as e:
                            st.error(f"Error saving product: {e}")

                        except Exception as e:
                            st.error(f"Error saving product: {e}")

    # Tab 3: Edit / Delete Product
    with tabs[2]:
        if not is_admin:
            st.warning("Access Denied: Only Admin users can edit or delete products.")
        else:
            st.subheader("Edit or Delete Existing Product")
            
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, name, sku FROM products ORDER BY name ASC;")
                products = cursor.fetchall()

            if not products:
                st.info("No products available to edit or delete.")
            else:
                prod_options = {f"{p['name']} (SKU: {p['sku']})": p['id'] for p in products}
                selected_prod_label = st.selectbox("Select Product to Modify", list(prod_options.keys()))
                selected_prod_id = prod_options[selected_prod_label]

                # Fetch complete product details
                with get_db_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT * FROM products WHERE id = ?;", (selected_prod_id,))
                    prod = cursor.fetchone()

                if prod:
                    categories = get_categories()
                    suppliers = get_suppliers()

                    cat_dict = {cat["name"]: cat["id"] for cat in categories}
                    sup_dict = {sup["name"]: sup["id"] for sup in suppliers}

                    # Reverse lookup for selectbox defaults
                    current_cat_name = next((k for k, v in cat_dict.items() if v == prod["category_id"]), list(cat_dict.keys())[0])
                    current_sup_name = next((k for k, v in sup_dict.items() if v == prod["supplier_id"]), "None")

                    with st.form("edit_product_form"):
                        col1, col2 = st.columns(2)

                        with col1:
                            edit_name = st.text_input("Product Name *", value=prod["name"])
                            edit_sku = st.text_input("SKU *", value=prod["sku"])
                            edit_category = st.selectbox("Category *", list(cat_dict.keys()), index=list(cat_dict.keys()).index(current_cat_name))
                            sup_list_options = ["None"] + list(sup_dict.keys())
                            edit_supplier = st.selectbox("Supplier", sup_list_options, index=sup_list_options.index(current_sup_name) if current_sup_name in sup_list_options else 0)
                            edit_desc = st.text_area("Description", value=prod["description"] if prod["description"] else "")

                        with col2:
                            edit_purchase_price = st.number_input("Purchase Price ($) *", min_value=0.0, value=float(prod["purchase_price"]), format="%.2f")
                            edit_selling_price = st.number_input("Selling Price ($) *", min_value=0.0, value=float(prod["selling_price"]), format="%.2f")
                            edit_quantity = st.number_input("Stock Quantity *", min_value=0, value=int(prod["quantity"]), step=1)
                            edit_min_stock = st.number_input("Minimum Stock Level Alert *", min_value=0, value=int(prod["min_stock_level"]), step=1)

                        col_update, col_delete = st.columns(2)
                        update_submitted = col_update.form_submit_button("Update Product")
                        delete_submitted = col_delete.form_submit_button("Delete Product", type="primary")

                        if update_submitted:
                            if not edit_name or not edit_sku:
                                st.error("Name and SKU cannot be empty.")
                            else:
                                new_cat_id = cat_dict.get(edit_category)
                                new_sup_id = sup_dict.get(edit_supplier) if edit_supplier != "None" else None

                                try:
                                    with get_db_connection() as conn:
                                        cursor = conn.cursor()
                                        # Check SKU uniqueness excluding current product
                                        cursor.execute("SELECT id FROM products WHERE sku = ? AND id != ?;", (edit_sku, selected_prod_id))
                                        if cursor.fetchone():
                                            st.error(f"Another product with SKU '{edit_sku}' already exists.")
                                        else:
                                            cursor.execute('''
                                                UPDATE products SET 
                                                    name = ?, sku = ?, description = ?, category_id = ?, 
                                                    supplier_id = ?, purchase_price = ?, selling_price = ?, 
                                                    quantity = ?, min_stock_level = ?
                                                WHERE id = ?;
                                            ''', (
                                                edit_name, edit_sku, edit_desc, new_cat_id, new_sup_id,
                                                edit_purchase_price, edit_selling_price, edit_quantity, edit_min_stock,
                                                selected_prod_id
                                            ))
                                            st.success(f"Product '{edit_name}' updated successfully!")
                                            st.rerun()
                                except Exception as e:
                                    st.error(f"Error updating product: {e}")

                        if delete_submitted:
                            try:
                                with get_db_connection() as conn:
                                    cursor = conn.cursor()
                                    # Requirement check: Preserve stock movement history. 
                                    # We ensure stock movement records are unaffected, but check if any constraint blocks deletion.
                                    cursor.execute("DELETE FROM products WHERE id = ?;", (selected_prod_id,))
                                    st.success("Product deleted successfully!")
                                    st.rerun()
                            except Exception as e:
                                st.error(f"Cannot delete product: {e}. It may have associated historical stock movements.")
