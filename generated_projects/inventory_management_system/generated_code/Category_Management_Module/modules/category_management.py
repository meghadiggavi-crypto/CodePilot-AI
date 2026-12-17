import streamlit as st
import sqlite3
import pandas as pd

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect('inventory.db')
    conn.row_factory = sqlite3.Row
    return conn

def fetch_categories():
    """Fetches all categories from the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, description, is_predefined FROM categories ORDER BY name ASC;")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    except sqlite3.Error as e:
        st.error(f"Database error while fetching categories: {e}")
        return []

def add_category(name, description):
    """Adds a new custom category to the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO categories (name, description, is_predefined) VALUES (?, ?, 0);",
            (name.strip(), description.strip())
        )
        conn.commit()
        conn.close()
        return True, "Category added successfully!"
    except sqlite3.IntegrityError:
        return False, "A category with this name already exists."
    except sqlite3.Error as e:
        return False, f"Database error: {e}"

def update_category(category_id, name, description):
    """Updates an existing custom category."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Check if it's predefined
        cursor.execute("SELECT is_predefined FROM categories WHERE id = ?;", (category_id,))
        row = cursor.fetchone()
        if row and row['is_predefined'] == 1:
            conn.close()
            return False, "Predefined categories cannot be edited."
        
        cursor.execute(
            "UPDATE categories SET name = ?, description = ? WHERE id = ? AND is_predefined = 0;",
            (name.strip(), description.strip(), category_id)
        )
        conn.commit()
        conn.close()
        return True, "Category updated successfully!"
    except sqlite3.IntegrityError:
        return False, "A category with this name already exists."
    except sqlite3.Error as e:
        return False, f"Database error: {e}"

def delete_category(category_id):
    """Deletes a custom category if no products are associated with it."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if predefined
        cursor.execute("SELECT is_predefined, name FROM categories WHERE id = ?;", (category_id,))
        cat = cursor.fetchone()
        if not cat:
            conn.close()
            return False, "Category not found."
        if cat['is_predefined'] == 1:
            conn.close()
            return False, "Predefined categories cannot be deleted."
        
        # Check if any products are associated
        cursor.execute("SELECT COUNT(*) as count FROM products WHERE category_id = ?;", (category_id,))
        res = cursor.fetchone()
        if res['count'] > 0:
            conn.close()
            return False, f"Cannot delete category '{cat['name']}' because it is associated with existing products."
        
        cursor.execute("DELETE FROM categories WHERE id = ?;", (category_id,))
        conn.commit()
        conn.close()
        return True, "Category deleted successfully!"
    except sqlite3.Error as e:
        return False, f"Database error: {e}"

def render_category_management():
    """Renders the Category Management interface in Streamlit."""
    st.title("📁 Category Management")
    st.markdown("Manage product categories. Predefined categories are read-only, while Admin users can add, edit, and delete custom categories.")
    
    # Role check
    user_role = st.session_state.get('user_role', 'Staff')
    is_admin = (user_role == 'Admin')

    tabs = st.tabs(["View Categories", "Add Custom Category", "Manage Custom Categories"])

    # Tab 1: View Categories
    with tabs[0]:
        st.subheader("All Categories")
        categories = fetch_categories()
        if categories:
            df = pd.DataFrame(categories)
            df.columns = ["ID", "Category Name", "Description", "Type"]
            df["Type"] = df["Type"].apply(lambda x: "Predefined" if x == 1 else "Custom")
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No categories found.")

    # Tab 2: Add Custom Category
    with tabs[1]:
        st.subheader("Add New Custom Category")
        if not is_admin:
            st.warning("Access Denied: Only Admin users can add custom categories.")
        else:
            with st.form("add_category_form"):
                cat_name = st.text_input("Category Name *")
                cat_desc = st.text_area("Description")
                submitted = st.form_submit_button("Add Category")
                
                if submitted:
                    if not cat_name:
                        st.error("Category Name is required.")
                    else:
                        success, msg = add_category(cat_name, cat_desc)
                        if success:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

    # Tab 3: Edit / Delete Custom Categories
    with tabs[2]:
        st.subheader("Manage Custom Categories")
        if not is_admin:
            st.warning("Access Denied: Only Admin users can edit or delete custom categories.")
        else:
            categories = fetch_categories()
            custom_categories = [c for c in categories if c['is_predefined'] == 0]
            
            if not custom_categories:
                st.info("No custom categories available to manage.")
            else:
                selected_cat_id = st.selectbox(
                    "Select Custom Category",
                    options=[c['id'] for c in custom_categories],
                    format_func=lambda x: next(c['name'] for c in custom_categories if c['id'] == x)
                )
                
                selected_cat = next(c for c in custom_categories if c['id'] == selected_cat_id)
                
                with st.form("edit_category_form"):
                    new_name = st.text_input("Category Name", value=selected_cat['name'])
                    new_desc = st.text_area("Description", value=selected_cat['description'] or "")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        update_btn = st.form_submit_button("Update Category")
                    with col2:
                        delete_btn = st.form_submit_button("Delete Category", type="primary")
                        
                    if update_btn:
                        if not new_name:
                            st.error("Category name cannot be empty.")
                        else:
                            success, msg = update_category(selected_cat_id, new_name, new_desc)
                            if success:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                                
                    if delete_btn:
                        success, msg = delete_category(selected_cat_id)
                        if success:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
