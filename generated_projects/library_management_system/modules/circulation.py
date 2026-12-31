import streamlit as st
import pandas as pd
from datetime import date, datetime

def calculate_late_fee(due_date: str, return_date: str = None) -> tuple:
    """
    Calculates overdue days and late fees at ₹5 per day.
    If return_date is None, uses today's date for calculation.
    """
    if not due_date:
        return 0, 0
    
    try:
        d_date = datetime.strptime(str(due_date), "%Y-%m-%d").date()
    except ValueError:
        return 0, 0
    
    if return_date:
        try:
            r_date = datetime.strptime(str(return_date), "%Y-%m-%d").date()
        except ValueError:
            r_date = date.today()
    else:
        r_date = date.today()
        
    delta = (r_date - d_date).days
    overdue_days = max(0, delta)
    late_fee = overdue_days * 5
    return overdue_days, late_fee

def render_circulation_module(db):
    """
    Renders the Circulation and Fine Module in Streamlit.
    db is an object/manager handling database operations for books, members, and transactions.
    """
    st.title("📚 Book Circulation & Fine Management")
    
    tab1, tab2, tab3 = st.tabs(["Issue Book", "Return Book", "Active Loans & Overdue/Fines"])
    
    # Fetch latest data
    books_df = db.get_books()
    members_df = db.get_members()
    transactions_df = db.get_transactions()
    
    with tab1:
        st.subheader("Issue Book to Member")
        
        # Filter available books
        if not books_df.empty:
            available_books = books_df[books_df['available_quantity'] > 0]
        else:
            available_books = pd.DataFrame()
            
        # Filter active/registered members
        if not members_df.empty:
            active_members = members_df[members_df['membership_status'] == 'Active']
        else:
            active_members = pd.DataFrame()
            
        if available_books.empty:
            st.warning("No books are currently available in inventory for issuing.")
        elif active_members.empty:
            st.warning("No active members found for book issuance. Please register or activate a member first.")
        else:
            with st.form("issue_book_form"):
                # Book selection
                book_options = available_books.set_index('isbn')['title'].to_dict()
                selected_isbn = st.selectbox(
                    "Select Book",
                    options=list(book_options.keys()),
                    format_func=lambda x: f"{book_options[x]} (ISBN: {x}, Available: {available_books.loc[available_books['isbn'] == x, 'available_quantity'].values[0]})"
                )
                
                # Member selection
                member_options = active_members.set_index('member_id')['name'].to_dict()
                selected_member_id = st.selectbox(
                    "Select Member",
                    options=list(member_options.keys()),
                    format_func=lambda x: f"{member_options[x]} (ID: {x})"
                )
                
                # Due date (default 14 days from today)
                default_due = date.today() + pd.Timedelta(days=14)
                due_date = st.date_input("Due Date", value=default_due)
                
                issue_submitted = st.form_submit_button("Issue Book")
                
                if issue_submitted:
                    if not selected_isbn or not selected_member_id:
                        st.error("Please select both a book and a member.")
                    else:
                        success, message = db.issue_book(
                            isbn=selected_isbn,
                            member_id=selected_member_id,
                            due_date=str(due_date)
                        )
                        if success:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)
                            
    with tab2:
        st.subheader("Process Book Return")
        
        # Get active/issued transactions (where return_date is None or empty)
        if not transactions_df.empty:
            active_transactions = transactions_df[transactions_df['return_date'].isna() | (transactions_df['return_date'] == '')]
        else:
            active_transactions = pd.DataFrame()
            
        if active_transactions.empty:
            st.info("No active book loans to return.")
        else:
            # Create a display label for transactions
            tx_display = []
            for idx, row in active_transactions.iterrows():
                tx_display.append({
                    'transaction_id': row.get('transaction_id', idx),
                    'label': f"Tx ID: {row.get('transaction_id', idx)} | Book ISBN: {row['isbn']} | Member ID: {row['member_id']} | Due: {row['due_date']}"
                })
            
            tx_map = {item['label']: item['transaction_id'] for item in tx_display}
            selected_label = st.selectbox("Select Active Loan to Return", options=list(tx_map.keys()))
            
            return_date_val = st.date_input("Return Date", value=date.today())
            
            if st.button("Process Return"):
                selected_tx_id = tx_map[selected_label]
                
                # Find the transaction details to calculate late fees prior to return
                tx_record = active_transactions[active_transactions.get('transaction_id', active_transactions.index) == selected_tx_id]
                if not tx_record.empty:
                    due_date_str = tx_record.iloc[0]['due_date']
                    _, late_fee = calculate_late_fee(due_date_str, str(return_date_val))
                    
                    success, message = db.return_book(
                        transaction_id=selected_tx_id,
                        return_date=str(return_date_val),
                        late_fee=late_fee
                    )
                    if success:
                        st.success(f"{message} Calculated Late Fee: ₹{late_fee}")
                        st.rerun()
                    else:
                        st.error(message)
                else:
                    st.error("Selected transaction could not be found.")
                    
    with tab3:
        st.subheader("Active Loans, Overdues & Late Fees")
        
        if transactions_df.empty:
            st.info("No circulation records found.")
        else:
            # Filter active loans for tracking
            active_loans = transactions_df[transactions_df['return_date'].isna() | (transactions_df['return_date'] == '')].copy()
            
            if active_loans.empty:
                st.info(
                    "No active loans currently tracked."
                )
            else:
                # Calculate current overdue days and dynamic fees for display
                overdue_info = []
                for idx, row in active_loans.iterrows():
                    d_days, l_fee = calculate_late_fee(row['due_date'], None)
                    active_loans.loc[idx, 'calculated_overdue_days'] = d_days
                    active_loans.loc[idx, 'calculated_late_fee'] = l_fee
                
                st.dataframe(active_loans, use_container_width=True)
                
                # Summary metrics
                total_active = len(active_loans)
                overdue_loans = active_loans[active_loans['calculated_overdue_days'] > 0]
                total_potential_fines = active_loans['calculated_late_fee'].sum()
                
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Active Loans", total_active)
                col2.metric("Overdue Loans Count", len(overdue_loans))
                col3.metric("Outstanding/Current Late Fees", f"₹{total_potential_fines}")
