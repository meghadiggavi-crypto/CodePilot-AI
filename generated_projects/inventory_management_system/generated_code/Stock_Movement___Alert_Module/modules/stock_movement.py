import streamlit as st
import pandas as pd
from datetime import datetime
from database import get_db_connection

def record_stock_transaction(product_id: int, transaction_type: str, quantity: int, username: str, notes: str = "") -> tuple[bool, str]:
    """
    Records a stock movement (Received or Issued) atomically, updating product quantity.
    Prevents negative inventory.
    """
    if quantity <= 0:
        return False, "Quantity must be greater than zero."
    
    if transaction_type not in ["Received", "Issued"]:
        return False, "Invalid transaction type."

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Fetch current product details securely
            cursor.execute("SELECT quantity, product_name FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()
            
            if not product:
                return False, "Selected product not found."
            
            current_qty = product["quantity"]
            product_name = product["product_name"]
            
            # Calculate new quantity
            if transaction_type == "Received":
                new_qty = current_qty + quantity
            else:  # Issued
                new_qty = current_qty - quantity
                if new_qty < 0:
                    return False, f"Insufficient stock! Available quantity for '{product_name}' is {current_qty}. Cannot issue {quantity}."
            
            # Update product quantity
            cursor.execute(
                "UPDATE products SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_qty, product_id)
            )
            
            # Insert stock movement record
            cursor.execute(
                """INSERT INTO stock_movements (product_id, transaction_type, quantity, user_responsible, transaction_date, notes)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (product_id, transaction_type, quantity, username, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), notes)
            )
            
            return True, f"Successfully recorded {transaction_type} of {quantity} units for '{product_name}'. New stock level: {new_qty}."
            
    except Exception as e:
        return False, f"Database error during transaction: {str(e)}"



def get_low_stock_products() -> pd.DataFrame:
    """Retrieve products at or below their minimum stock level."""
    try:
        query = """
            SELECT
                p.id,
                p.name AS product_name,
                p.sku,
                c.name AS category,
                p.quantity,
                p.min_stock_level,
                p.purchase_price,
                p.selling_price
            FROM products p
            LEFT JOIN categories c
                ON p.category_id = c.id
            WHERE p.quantity <= p.min_stock_level
            ORDER BY p.quantity ASC
        """

        with get_db_connection() as conn:
            df = pd.read_sql_query(query, conn)

        return df

    except Exception as e:
        st.error(f"Error fetching low-stock products: {e}")
        return pd.DataFrame()


def get_stock_movements_history(limit: int = 100) -> pd.DataFrame:
    """
    Retrieves recent stock movement history.
    """
    try:
        with get_db_connection() as conn:
            query = """
                SELECT sm.id, sm.transaction_date, p.product_name, p.sku, sm.transaction_type, sm.quantity, sm.user_responsible, sm.notes
                FROM stock_movements sm
                JOIN products p ON sm.product_id = p.id
                ORDER BY sm.transaction_date DESC
                LIMIT ?
            """
            df = pd.read_sql_query(query, conn, params=(limit,))
            return df
    except Exception as e:
        st.error(f"Error fetching stock movements history: {e}")
        return pd.DataFrame()


def render_stock_movement_module():
    """
    Renders the Streamlit interface for Stock Movement & Low-Stock Alerts.
    Accessible by both Admin and Staff users.
    """
    st.subheader("📦 Stock Movement & Alerts")
    
    # Display Low Stock Banner / Metrics Alert
    low_stock_df = get_low_stock_products()
    if not low_stock_df.empty:
        st.warning(f"⚠️ **Low Stock Alert!** There are {len(low_stock_df)} product(s) at or below their minimum stock threshold.")
        with st.expander("View Low-Stock Products Detail", expanded=False):
            st.dataframe(low_stock_df, use_container_width=True)
    else:
        st.success("✅ All product inventory levels are healthy.")

    st.divider()

    # Tabs for Stock Operations vs History
    tab1, tab2, tab3 = st.tabs(["Record Stock Transaction", "Low-Stock Items List", "Stock Movement History"])

    with tab1:
        st.markdown("### Record Stock Received or Issued")
        
        # Fetch active products for selection
        try:
            with get_db_connection() as conn:
                products_df = pd.read_sql_query("SELECT id, product_name, sku, quantity, min_stock_level FROM products ORDER BY product_name ASC", conn)
        except Exception as e:
            st.error(f"Error loading products: {e}")
            products_df = pd.DataFrame()

        if products_df.empty:
            st.info("No products found in the system. Please add products first.")
        else:
            # Product selection dictionary map
            product_options = {f"{row['product_name']} (SKU: {row['sku']} | Available: {row['quantity']})": row['id'] for _, row in products_df.iterrows()}
            
            selected_product_label = st.selectbox("Select Product", options=list(product_options.keys()))
            selected_product_id = product_options[selected_product_label]
            
            # Retrieve current selected product details
            current_prod_row = products_df[products_df['id'] == selected_product_id].iloc[0]
            st.info(f"Current Available Quantity: **{current_prod_row['quantity']}** | Minimum Threshold: **{current_prod_row['min_stock_level']}**")

            with st.form("stock_movement_form"):
                col1, col2 = st.columns(2)
                with col1:
                    transaction_type = st.selectbox("Transaction Type", options=["Received", "Issued"])
                with col2:
                    quantity = st.number_input("Quantity", min_value=1, step=1, value=1)
                
                notes = st.text_area("Notes / Reference (Optional)", placeholder="e.g., Supplier delivery invoice #1234 or Customer order #5678")
                
                submit_btn = st.form_submit_button("Submit Transaction")
                
                if submit_btn:
                    current_user = st.session_state.get("username", "system_user")
                    success, message = record_stock_transaction(
                        product_id=selected_product_id,
                        transaction_type=transaction_type,
                        quantity=quantity,
                        username=current_user,
                        notes=notes
                    )
                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

    with tab2:
        st.markdown("### Products Requiring Restock")
        if low_stock_df.empty:
            st.info("No low-stock alerts at this time.")
        else:
            st.dataframe(low_stock_df, use_container_width=True)

    with tab3:
        st.markdown("### Recent Stock Movements History")
        history_df = get_stock_movements_history(limit=100)
        if history_df.empty:
            st.info("No stock movement history recorded yet.")
        else:
            st.dataframe(history_df, use_container_width=True)
