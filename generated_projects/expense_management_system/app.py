import streamlit as st
import pandas as pd
from datetime import date

# Initialize session state for expenses if not already present
if 'expenses' not in st.session_state:
    st.session_state['expenses'] = []

def add_expense(title, amount, category, expense_date):
    """Adds a new expense to the session state."""
    st.session_state['expenses'].append({
        "Title": title,
        "Amount": float(amount),
        "Category": category,
        "Date": str(expense_date)
    })

def delete_expense(index):
    """Deletes an expense by its index."""
    if 0 <= index < len(st.session_state['expenses']):
        st.session_state['expenses'].pop(index)

def main():
    st.title("Expense Management System")
    st.sidebar.header("Navigation")
    
    choice = st.sidebar.selectbox("Choose Action", ["Add Expense", "View Expenses"])
    
    if choice == "Add Expense":
        st.header("Add a New Expense")
        with st.form("expense_form", clear_on_submit=True):
            title = st.text_input("Expense Title")
            amount = st.number_input("Amount ($)", min_value=0.0, format="%.2f")
            category = st.selectbox("Category", ["Food", "Transport", "Utilities", "Entertainment", "Other"])
            expense_date = st.date_input("Date", value=date.today())
            
            submitted = st.form_submit_button("Add Expense")
            if submitted:
                if title.strip() == "":
                    st.error("Expense title cannot be empty.")
                elif amount <= 0.0:
                    st.error("Amount must be greater than zero.")
                else:
                    add_expense(title, amount, category, expense_date)
                    st.success(f"Successfully added expense: {title}")
                    
    elif choice == "View Expenses":
        st.header("View and Delete Expenses")
        
        if not st.session_state['expenses']:
            st.info("No expenses recorded yet.")
        else:
            # Convert list of dicts to DataFrame for better display
            df = pd.DataFrame(st.session_state['expenses'])
            
            # Display summary metrics
            total_spent = df["Amount"].sum()
            st.metric(label="Total Expenses", value=f"${total_spent:.2f}")
            
            st.subheader("Expense List")
            for idx, row in df.iterrows():
                col1, col2, col3, col4, col5 = st.columns([2, 2, 2, 2, 1])
                with col1:
                    st.write(f"**{row['Title']}**")
                with col2:
                    st.write(f"${row['Amount']:.2f}")
                with col3:
                    st.write(f"{row['Category']}")
                with col4:
                    st.write(f"{row['Date']}")
                with col5:
                    if st.button("Delete", key=f"delete_{idx}"):
                        delete_expense(idx)
                        st.experimental_rerun()

if __name__ == '__main__':
    main()