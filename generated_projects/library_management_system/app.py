import streamlit as st
import pandas as pd
from datetime import datetime, date

# Import module render functions
from modules.book_inventory import init_book_inventory_state, run_book_inventory_module
from modules.member_manager import render_member_management
from modules.circulation import render_circulation_module
from modules.reports import render_reports_module

st.set_page_config(
    page_title="Library Management System",
    page_icon="📚",
    layout="wide"
)

class DatabaseManager:
    """
    Unified database manager wrapping session state for Books, Members, and Transactions
    to resolve interface discrepancies across modules.
    """
    def __init__(self):
        # Initialize Book Inventory state
        init_book_inventory_state()
        
        # Initialize Member state
        if "members" not in st.session_state:
            st.session_state.members = pd.DataFrame([
                {
                    "member_id": "M001",
                    "name": "Alice Smith",
                    "email": "alice@example.com",
                    "phone": "9876543210",
                    "address": "123 Library St",
                    "registration_date": "2023-01-15",
                    "status": "Active"
                },
                {
                    "member_id": "M002",
                    "name": "Bob Jones",
                    "email": "bob@example.com",
                    "phone": "9123456789",
                    "address": "456 Book Ave",
                    "registration_date": "2023-02-20",
                    "status": "Active"
                }
            ])
            
        # Initialize Transactions / Circulation state
        if "transactions" not in st.session_state:
            st.session_state.transactions = pd.DataFrame(columns=[
                "transaction_id", "isbn", "book_isbn", "member_id", "issue_date", "due_date", "return_date", "status", "late_fee"
            ])

    def get_books(self):
        return st.session_state.books

    def get_members(self):
        df = st.session_state.members.copy()
        # Ensure compatibility for code checking 'membership_status' vs 'status'
        if 'status' in df.columns and 'membership_status' not in df.columns:
            df['membership_status'] = df['status']
        return df

    def add_member(self, member_dict):
        try:
            members_df = st.session_state.members
            new_row = pd.DataFrame([member_dict])
            st.session_state.members = pd.concat([members_df, new_row], ignore_index=True)
            return True
        except Exception:
            return False

    def update_member(self, member_id, updated_data):
        try:
            df = st.session_state.members
            if member_id in df['member_id'].values:
                idx = df[df['member_id'] == member_id].index[0]
                for key, val in updated_data.items():
                    df.at[idx, key] = val
                return True
            return False
        except Exception:
            return False

    def get_transactions(self):
        df = st.session_state.transactions.copy()
        if not df.empty:
            if 'isbn' in df.columns and 'book_isbn' not in df.columns:
                df['book_isbn'] = df['isbn']
            elif 'book_isbn' in df.columns and 'isbn' not in df.columns:
                df['isbn'] = df['book_isbn']
        return df

    def get_circulation(self):
        return self.get_transactions()

    def issue_book(self, isbn, member_id, due_date):
        books_df = st.session_state.books
        if isbn not in books_df['isbn'].values:
            return False, "Book ISBN not found."
        
        book_idx = books_df[books_df['isbn'] == isbn].index[0]
        avail = int(books_df.at[book_idx, 'available_quantity'])
        if avail <= 0:
            return False, "No copies available to issue."
            
        # Decrement available quantity
        books_df.at[book_idx, 'available_quantity'] = avail - 1
        
        tx_id = f"TX-{int(datetime.now().timestamp())}"
        new_tx = {
            "transaction_id": tx_id,
            "isbn": isbn,
            "book_isbn": isbn,
            "member_id": member_id,
            "issue_date": str(date.today()),
            "due_date": due_date,
            "return_date": None,
            "status": "Issued",
            "late_fee": 0
        }
        
        st.session_state.transactions = pd.concat([st.session_state.transactions, pd.DataFrame([new_tx])], ignore_index=True)
        return True, f"Book successfully issued! Transaction ID: {tx_id}"

    def return_book(self, transaction_id, return_date, late_fee):
        txs = st.session_state.transactions
        match = txs[txs['transaction_id'] == transaction_id]
        if match.empty:
            return False, "Transaction not found."
            
        idx = match.index[0]
        isbn = txs.at[idx, 'isbn']
        
        # Update transaction
        txs.at[idx, 'return_date'] = return_date
        txs.at[idx, 'status'] = 'Returned'
        txs.at[idx, 'late_fee'] = late_fee
        
        # Increment available quantity in books
        books_df = st.session_state.books
        if isbn in books_df['isbn'].values:
            b_idx = books_df[books_df['isbn'] == isbn].index[0]
            curr_avail = int(books_df.at[b_idx, 'available_quantity'])
            total_qty = int(books_df.at[b_idx, 'total_quantity'])
            books_df.at[b_idx, 'available_quantity'] = min(total_qty, curr_avail + 1)
            
        return True, "Book return processed successfully."

def main():
    db = DatabaseManager()
    
    st.sidebar.title("Navigation")
    choice = st.sidebar.radio(
        "Go to",
        [
            "Book Inventory",
            "Member Management",
            "Circulation & Fines",
            "Reports & Export"
        ]
    )
    
    if choice == "Book Inventory":
        run_book_inventory_module()
    elif choice == "Member Management":
        render_member_management(db)
    elif choice == "Circulation & Fines":
        render_circulation_module(db)
    elif choice == "Reports & Export":
        render_reports_module(db)

if __name__ == "__main__":
    main()
