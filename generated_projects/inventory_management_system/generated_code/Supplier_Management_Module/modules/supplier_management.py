import streamlit as st
import pandas as pd
from typing import Optional

def render_supplier_management(db_conn, current_user: dict):
    """
    Renders the Supplier Management interface supporting adding, viewing, editing,
    deleting suppliers, managing status and payment terms, and associating products.
    """
    st.subheader("Supplier Management")

    # Check permissions (Only Admin can add/edit/delete suppliers, Staff can view)
    is_admin = current_user.get('role') == 'Admin'

    tabs = ["View Suppliers"]
    if is_admin:
        tabs.extend(["Add Supplier", "Manage Associations"])
    
    selected_tab = st.tabs(tabs)

    # Fetch existing suppliers and products
    suppliers_df = get_all_suppliers(db_conn)
    products_df = get_all_products(db_conn)

    with selected_tab[0]:
        st.markdown("### Supplier Directory")
        if suppliers_df.empty:
            st.info("No suppliers found in the system.")
        else:
            # Filter by status
            status_filter = st.selectbox("Filter by Status", ["All", "Active", "Inactive"], key="supplier_status_filter")
            filtered_df = suppliers_df
            if status_filter != "All":
                filtered_df = suppliers_df[suppliers_df['status'] == status_filter]

            st.dataframe(filtered_df, use_container_width=True)

            # Detailed View & Edit (if Admin)
            if not filtered_df.empty:
                st.markdown("### Supplier Details & Actions")
                supplier_options = {row['name']: row['supplier_id'] for _, row in filtered_df.iterrows()}
                selected_supplier_name = st.selectbox("Select Supplier for Details/Edit", list(supplier_options.keys()), key="select_supplier_detail")
                selected_supplier_id = supplier_options[selected_supplier_name]

                supplier_record = filtered_df[filtered_df['supplier_id'] == selected_supplier_id].iloc[0]

                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Contact Person:** {supplier_record['contact_person']}")
                    st.write(f"**Email:** {supplier_record['email']}")
                    st.write(f"**Phone:** {supplier_record['phone']}")
                    st.write(f"**Address:** {supplier_record['business_address']}, {supplier_record['city']}, {supplier_record['state']}")
                with col2:
                    st.write(f"**GSTIN:** {supplier_record['gstin']}")
                    st.write(f"**Payment Terms:** {supplier_record['payment_terms']}")
                    st.write(f"**Status:** {supplier_record['status']}")
                    st.write(f"**Notes:** {supplier_record['notes']}")

                # Display associated products
                st.markdown("#### Associated Products")
                assoc_products = get_supplier_products(db_conn, selected_supplier_id)
                if assoc_products.empty:
                    st.info("No products currently associated with this supplier.")
                else:
                    st.dataframe(assoc_products[['sku', 'name', 'category', 'purchase_price', 'selling_price', 'available_quantity']], use_container_width=True)

                if is_admin:
                    with st.expander("Edit Supplier Details"):
                        with st.form(f"edit_supplier_form_{selected_supplier_id}"):
                            edit_name = st.text_input("Supplier Name", value=supplier_record['name'])
                            edit_contact = st.text_input("Contact Person", value=supplier_record['contact_person'])
                            edit_email = st.text_input("Email", value=supplier_record['email'])
                            edit_phone = st.text_input("Phone Number", value=supplier_record['phone'])
                            edit_address = st.text_input("Business Address", value=supplier_record['business_address'])
                            edit_city = st.text_input("City", value=supplier_record['city'])
                            edit_state = st.text_input("State", value=supplier_record['state'])
                            edit_gstin = st.text_input("GSTIN", value=supplier_record['gstin'])
                            edit_terms = st.text_input("Payment Terms", value=supplier_record['payment_terms'])
                            edit_status = st.selectbox("Status", ["Active", "Inactive"], index=0 if supplier_record['status'] == 'Active' else 1)
                            edit_notes = st.text_area("Notes", value=supplier_record['notes'])

                            submitted_edit = st.form_submit_button("Update Supplier")
                            if submitted_edit:
                                if not edit_name:
                                    st.error("Supplier name is required.")
                                else:
                                    try:
                                        cursor = db_conn.cursor()
                                        cursor.execute("""
                                            UPDATE suppliers 
                                            SET name = ?, contact_person = ?, email = ?, phone = ?, 
                                                business_address = ?, city = ?, state = ?, gstin = ?, 
                                                payment_terms = ?, status = ?, notes = ?
                                            WHERE supplier_id = ?
                                        """, (
                                            edit_name, edit_contact, edit_email, edit_phone,
                                            edit_address, edit_city, edit_state, edit_gstin,
                                            edit_terms, edit_status, edit_notes, selected_supplier_id
                                        ))
                                        db_conn.commit()
                                        st.success("Supplier updated successfully!")
                                        st.rerun()
                                    except Exception as e:
                                        db_conn.rollback()
                                        st.error(f"Error updating supplier: {e}")

                    if st.button("Delete Supplier", type="secondary", key=f"del_sup_{selected_supplier_id}"):
                        try:
                            cursor = db_conn.cursor()
                            # Check if products are associated
                            cursor.execute("SELECT COUNT(*) FROM product_suppliers WHERE supplier_id = ?", (selected_supplier_id,))
                            count = cursor.fetchone()[0]
                            if count > 0:
                                st.warning("Cannot delete supplier with active product associations. Remove associations first.")
                            else:
                                cursor.execute("DELETE FROM suppliers WHERE supplier_id = ?", (selected_supplier_id,))
                                db_conn.commit()
                                st.success("Supplier deleted successfully!")
                                st.rerun()
                        except Exception as e:
                            db_conn.rollback()
                            st.error(f"Error deleting supplier: {e}")

    if is_admin:
        with selected_tab[1]:
            st.markdown("### Add New Supplier")
            with st.form("add_supplier_form"):
                new_name = st.text_input("Supplier Name *")
                new_contact = st.text_input("Contact Person")
                new_email = st.text_input("Email")
                new_phone = st.text_input("Phone Number")
                new_address = st.text_input("Business Address")
                new_city = st.text_input("City")
                new_state = st.text_input("State")
                new_gstin = st.text_input("GSTIN")
                new_terms = st.text_input("Payment Terms (e.g., Net 30)")
                new_status = st.selectbox("Status", ["Active", "Inactive"])
                new_notes = st.text_area("Notes")

                submitted_add = st.form_submit_button("Save Supplier")
                if submitted_add:
                    if not new_name:
                        st.error("Supplier Name is required.")
                    else:
                        try:
                            cursor = db_conn.cursor()
                            cursor.execute("""
                                INSERT INTO suppliers (
                                    name, contact_person, email, phone, business_address, 
                                    city, state, gstin, payment_terms, status, notes
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                new_name, new_contact, new_email, new_phone, new_address,
                                new_city, new_state, new_gstin, new_terms, new_status, new_notes
                            ))
                            db_conn.commit()
                            st.success("Supplier added successfully!")
                            st.rerun()
                        except Exception as e:
                            db_conn.rollback()
                            st.error(f"Error adding supplier: {e}")

        with selected_tab[2]:
            st.markdown("### Manage Supplier-Product Associations")
            if suppliers_df.empty or products_df.empty:
                st.info("Both suppliers and products must exist to manage associations.")
            else:
                supplier_map = {row['name']: row['supplier_id'] for _, row in suppliers_df.iterrows()}
                product_map = {f"{row['sku']} - {row['name']}": row['product_id'] for _, row in products_df.iterrows()}

                selected_sup_name = st.selectbox("Select Supplier", list(supplier_map.keys()), key="assoc_sup")
                selected_prod_desc = st.selectbox("Select Product", list(product_map.keys()), key="assoc_prod")

                sup_id = supplier_map[selected_sup_name]
                prod_id = product_map[selected_prod_desc]

                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button("Associate Product"):
                        try:
                            cursor = db_conn.cursor()
                            cursor.execute("""
                                INSERT OR IGNORE INTO product_suppliers (product_id, supplier_id)
                                VALUES (?, ?)
                            """, (prod_id, sup_id))
                            db_conn.commit()
                            st.success("Product associated with supplier successfully!")
                            st.rerun()
                        except Exception as e:
                            db_conn.rollback()
                            st.error(f"Error associating product: {e}")
                with col_b:
                    if st.button("Remove Association"):
                        try:
                            cursor = db_conn.cursor()
                            cursor.execute("""
                                DELETE FROM product_suppliers 
                                WHERE product_id = ? AND supplier_id = ?
                            """, (prod_id, sup_id))
                            db_conn.commit()
                            st.success("Product association removed successfully!")
                            st.rerun()
                        except Exception as e:
                            db_conn.rollback()
                            st.error(f"Error removing association: {e}")

def get_all_suppliers(db_conn) -> pd.DataFrame:
    query = "SELECT * FROM suppliers"
    return pd.read_sql(query, db_conn)

def get_all_products(db_conn) -> pd.DataFrame:
    query = "SELECT * FROM products"
    return pd.read_sql(query, db_conn)

def get_supplier_products(db_conn, supplier_id: int) -> pd.DataFrame:
    query = """
        SELECT p.* FROM products p
        JOIN product_suppliers ps ON p.product_id = ps.product_id
        WHERE ps.supplier_id = ?
    """
    return pd.read_sql(query, db_conn, params=(supplier_id,))
