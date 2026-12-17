
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

DB_NAME = "expense_data.db"

PREDEFINED_CATEGORIES = [
    "Food & Groceries", "Transportation", "Healthcare",
    "Education", "Housing & Rent", "Utilities",
    "Shopping", "Entertainment", "Travel", "Others"
]

OVERALL_BUDGET = "Overall Monthly Budget"


def get_connection():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                is_predefined INTEGER NOT NULL DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                UNIQUE(month, category)
            )
        """)

        for category in PREDEFINED_CATEGORIES:
            conn.execute(
                """INSERT OR IGNORE INTO categories
                   (name, is_predefined) VALUES (?, 1)""",
                (category,)
            )

        existing = conn.execute(
            "SELECT DISTINCT category FROM expenses"
        ).fetchall()

        for row in existing:
            conn.execute(
                """INSERT OR IGNORE INTO categories
                   (name, is_predefined) VALUES (?, 0)""",
                (row[0],)
            )


# ---------------- EXPENSE FUNCTIONS ----------------

def add_expense(title, amount, category, expense_date):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO expenses
               (title, amount, category, expense_date)
               VALUES (?, ?, ?, ?)""",
            (title, amount, category, str(expense_date))
        )


def get_expenses():
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT * FROM expenses ORDER BY expense_date DESC",
            conn
        )


def delete_expense(expense_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM expenses WHERE id = ?",
            (expense_id,)
        )


def update_expense(expense_id, title, amount, category, expense_date):
    with get_connection() as conn:
        conn.execute(
            """UPDATE expenses
               SET title = ?, amount = ?, category = ?, expense_date = ?
               WHERE id = ?""",
            (title, amount, category, str(expense_date), expense_id)
        )


# ---------------- CATEGORY FUNCTIONS ----------------

def get_categories():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM categories ORDER BY name"
        ).fetchall()
    return [row[0] for row in rows]


def get_custom_categories():
    with get_connection() as conn:
        return conn.execute(
            """SELECT id, name FROM categories
               WHERE is_predefined = 0 ORDER BY name"""
        ).fetchall()


def add_category(name):
    name = name.strip()

    if not name:
        return False, "Enter a category name."

    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO categories (name, is_predefined)
                   VALUES (?, 0)""",
                (name,)
            )
        return True, "Category added successfully!"
    except sqlite3.IntegrityError:
        return False, "This category already exists."


def rename_category(category_id, new_name):
    new_name = new_name.strip()

    if not new_name:
        return False, "Enter a category name."

    try:
        with get_connection() as conn:
            row = conn.execute(
                """SELECT name FROM categories
                   WHERE id = ? AND is_predefined = 0""",
                (category_id,)
            ).fetchone()

            if not row:
                return False, "Only custom categories can be renamed."

            old_name = row[0]

            conn.execute(
                "UPDATE categories SET name = ? WHERE id = ?",
                (new_name, category_id)
            )

            conn.execute(
                "UPDATE expenses SET category = ? WHERE category = ?",
                (new_name, old_name)
            )

            conn.execute(
                "UPDATE budgets SET category = ? WHERE category = ?",
                (new_name, old_name)
            )

        return True, "Category renamed successfully!"

    except sqlite3.IntegrityError:
        return False, "A category with this name already exists."


def delete_category(category_id):
    with get_connection() as conn:
        row = conn.execute(
            """SELECT name FROM categories
               WHERE id = ? AND is_predefined = 0""",
            (category_id,)
        ).fetchone()

        if not row:
            return False, "Only custom categories can be deleted."

        name = row[0]

        count = conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE category = ?",
            (name,)
        ).fetchone()[0]

        if count > 0:
            return False, "Reassign existing expenses before deleting this category."

        conn.execute(
            "DELETE FROM categories WHERE id = ?",
            (category_id,)
        )

        conn.execute(
            "DELETE FROM budgets WHERE category = ?",
            (name,)
        )

    return True, "Category deleted successfully!"


# ---------------- BUDGET FUNCTIONS ----------------

def save_budget(month, category, amount):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO budgets (month, category, amount)
               VALUES (?, ?, ?)
               ON CONFLICT(month, category)
               DO UPDATE SET amount = excluded.amount""",
            (month, category, amount)
        )


def get_budgets(month):
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT * FROM budgets WHERE month = ?",
            conn,
            params=(month,)
        )


def delete_budget(budget_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM budgets WHERE id = ?",
            (budget_id,)
        )

def get_monthly_report(month):
    with get_connection() as conn:
        details = pd.read_sql_query(
            """SELECT title, amount, category, expense_date
               FROM expenses
               WHERE substr(expense_date, 1, 7) = ?
               ORDER BY expense_date""",
            conn,
            params=(month,)
        )

    if details.empty:
        summary = pd.DataFrame(columns=["category", "amount"])
    else:
        summary = (
            details.groupby("category", as_index=False)["amount"]
            .sum()
            .sort_values("amount", ascending=False)
        )

    return details, summary


def create_pdf_report(month, details, summary):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()
    elements = []

    total = float(details["amount"].sum()) if not details.empty else 0
    transaction_count = len(details)

    elements.append(
        Paragraph("Monthly Expense Report", styles["Title"])
    )
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"Report Month: {month}", styles["Normal"]))
    elements.append(Paragraph(
        f"Total Expenses: Rs. {total:,.2f}",
        styles["Normal"]
    ))
    elements.append(Paragraph(
        f"Number of Transactions: {transaction_count}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph("Category-wise Expense Summary", styles["Heading2"])
    )

    category_data = [["Category", "Amount (Rs.)"]]

    for _, row in summary.iterrows():
        category_data.append([
            str(row["category"]),
            f'{float(row["amount"]):,.2f}'
        ])

    if len(category_data) == 1:
        category_data.append(["No expenses", "0.00"])

    category_table = Table(category_data, repeatRows=1)
    category_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 7)
    ]))

    elements.append(category_table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph("Transaction Details", styles["Heading2"])
    )

    transaction_data = [[
        "Date", "Title", "Category", "Amount (Rs.)"
    ]]

    for _, row in details.iterrows():
        transaction_data.append([
            str(row["expense_date"]),
            str(row["title"]),
            str(row["category"]),
            f'{float(row["amount"]):,.2f}'
        ])

    if len(transaction_data) == 1:
        transaction_data.append(["-", "No expenses", "-", "0.00"])

    transaction_table = Table(
        transaction_data,
        repeatRows=1,
        colWidths=[75, 145, 120, 100]
    )

    transaction_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("FONTSIZE", (0, 0), (-1, -1), 8)
    ]))

    elements.append(transaction_table)

    document.build(elements)
    buffer.seek(0)

    return buffer.getvalue()



def get_month_expenses(month):
    with get_connection() as conn:
        return pd.read_sql_query(
            """SELECT category, SUM(amount) AS spent
               FROM expenses
               WHERE substr(expense_date, 1, 7) = ?
               GROUP BY category""",
            conn,
            params=(month,)
        )


def show_budget_alerts(month):
    budgets = get_budgets(month)
    spending = get_month_expenses(month)

    if budgets.empty:
        return

    total_spent = spending["spent"].sum() if not spending.empty else 0

    for _, budget in budgets.iterrows():
        category = budget["category"]
        limit = float(budget["amount"])

        if category == OVERALL_BUDGET:
            spent = float(total_spent)
            label = "Overall monthly budget"
        else:
            matching = spending[spending["category"] == category]
            spent = float(matching["spent"].sum()) if not matching.empty else 0
            label = category

        percentage = (spent / limit * 100) if limit > 0 else 0

        if percentage >= 100:
            st.error(
                f"100% budget alert: {label} — "
                f"₹{spent:,.2f} spent of ₹{limit:,.2f}."
            )
        elif percentage >= 80:
            st.warning(
                f"80% budget alert: {label} — "
                f"₹{spent:,.2f} spent of ₹{limit:,.2f}."
            )


# ---------------- MAIN APPLICATION ----------------

def main():
    initialize_database()

    st.title("Expense Management System")

    current_month = date.today().strftime("%Y-%m")

    menu = st.sidebar.selectbox(
        "Choose Action",
        [
            "Add Expense",
            "View Expenses",
            "Manage Categories",
            "Budget Management",
            "Monthly Reports"
        ]
        
    )

    # Display budget alerts throughout the application.
    show_budget_alerts(current_month)

    categories = get_categories()

    if menu == "Add Expense":
        st.header("Add New Expense")

        with st.form("expense_form", clear_on_submit=True):
            title = st.text_input("Expense Title")
            amount = st.number_input(
                "Amount (₹)", min_value=0.0, step=100.0
            )
            category = st.selectbox("Category", categories)
            expense_date = st.date_input("Date", value=date.today())

            submitted = st.form_submit_button("Add Expense")

            if submitted:
                if not title.strip():
                    st.error("Enter an expense title.")
                elif amount <= 0:
                    st.error("Amount must be greater than zero.")
                else:
                    add_expense(title, amount, category, expense_date)
                    st.success("Expense saved successfully!")
                    st.rerun()

    elif menu == "View Expenses":
        st.header("View and Manage Expenses")

        df = get_expenses()

        if df.empty:
            st.info("No expenses recorded yet.")
        else:
            st.metric("Total Expenses", f"₹{df['amount'].sum():,.2f}")
            st.dataframe(df, use_container_width=True)

            st.subheader("Edit Expense")

            selected_id = st.selectbox(
                "Select Expense ID", df["id"].tolist()
            )

            selected = df[df["id"] == selected_id].iloc[0]

            with st.form("edit_expense_form"):
                title = st.text_input(
                    "Expense Title", value=selected["title"]
                )

                amount = st.number_input(
                    "Amount (₹)",
                    min_value=0.01,
                    value=float(selected["amount"])
                )

                category_options = get_categories()

                category = st.selectbox(
                    "Category",
                    category_options,
                    index=(
                        category_options.index(selected["category"])
                        if selected["category"] in category_options else 0
                    )
                )

                expense_date = st.date_input(
                    "Date",
                    value=date.fromisoformat(selected["expense_date"])
                )

                if st.form_submit_button("Update Expense"):
                    if not title.strip():
                        st.error("Enter an expense title.")
                    else:
                        update_expense(
                            selected_id, title, amount,
                            category, expense_date
                        )
                        st.success("Expense updated successfully!")
                        st.rerun()

            st.subheader("Delete Expense")

            if st.button("Delete Selected Expense"):
                delete_expense(selected_id)
                st.success("Expense deleted.")
                st.rerun()

    elif menu == "Manage Categories":
        st.header("Manage Expense Categories")

        st.subheader("Predefined Categories")
        st.write(", ".join(PREDEFINED_CATEGORIES))
        st.caption("Predefined categories cannot be renamed or deleted.")

        st.divider()
        st.subheader("Add Custom Category")

        with st.form("add_category_form"):
            new_category = st.text_input("New Category Name")

            if st.form_submit_button("Add Category"):
                success, message = add_category(new_category)

                if success:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

        st.divider()
        st.subheader("Edit or Delete Custom Categories")

        custom_categories = get_custom_categories()

        if not custom_categories:
            st.info("No custom categories added yet.")
        else:
            category_options = {
                name: category_id for category_id, name in custom_categories
            }

            selected_name = st.selectbox(
                "Select Custom Category",
                list(category_options.keys())
            )

            selected_category_id = category_options[selected_name]

            with st.form("rename_category_form"):
                updated_name = st.text_input(
                    "Rename Category", value=selected_name
                )

                if st.form_submit_button("Rename Category"):
                    success, message = rename_category(
                        selected_category_id, updated_name
                    )

                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

            if st.button("Delete Selected Category"):
                success, message = delete_category(selected_category_id)

                if success:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

    elif menu == "Budget Management":
        st.header("Monthly Budget Management")
        st.write(f"Budget period: **{current_month}**")

        st.subheader("Set or Update a Budget")

        budget_options = [OVERALL_BUDGET] + categories

        with st.form("budget_form"):
            budget_category = st.selectbox(
                "Choose Budget Type",
                budget_options
            )

            budget_amount = st.number_input(
                "Monthly Budget Amount (₹)",
                min_value=0.0,
                step=500.0
            )

            if st.form_submit_button("Save Budget"):
                if budget_amount <= 0:
                    st.error("Budget must be greater than zero.")
                else:
                    save_budget(
                        current_month,
                        budget_category,
                        budget_amount
                    )
                    st.success("Budget saved successfully!")
                    st.rerun()

        st.divider()
        st.subheader("Current Month Budget Summary")

        budgets = get_budgets(current_month)
        spending = get_month_expenses(current_month)

        if budgets.empty:
            st.info("No budgets set for this month yet.")
        else:
            total_spent = (
                float(spending["spent"].sum())
                if not spending.empty else 0
            )

            for _, budget in budgets.iterrows():
                category = budget["category"]
                limit = float(budget["amount"])

                if category == OVERALL_BUDGET:
                    spent = total_spent
                    label = "Overall Monthly Budget"
                else:
                    matching = spending[spending["category"] == category]
                    spent = (
                        float(matching["spent"].sum())
                        if not matching.empty else 0
                    )
                    label = category

                percentage = spent / limit * 100 if limit else 0

                st.write(f"**{label}**")
                st.write(
                    f"Spent: ₹{spent:,.2f} / Budget: ₹{limit:,.2f}"
                )
                st.progress(min(percentage / 100, 1.0))
                st.caption(f"{percentage:.1f}% used")

            st.divider()
            st.subheader("Delete a Budget")

            budget_ids = budgets["id"].tolist()

            selected_budget_id = st.selectbox(
                "Select Budget ID to Delete",
                budget_ids
            )

            if st.button("Delete Selected Budget"):
                delete_budget(selected_budget_id)
                st.success("Budget deleted.")
                st.rerun()

    elif menu == "Monthly Reports":
        st.header("Monthly Expense Reports")

        df = get_expenses()

        available_months = sorted(
            df["expense_date"].str[:7].dropna().unique().tolist(),
            reverse=True
        ) if not df.empty else []

        if current_month not in available_months:
            available_months.insert(0, current_month)

        selected_month = st.selectbox(
            "Select Report Month",
            available_months
        )

        details, summary = get_monthly_report(selected_month)

        total = (
            float(details["amount"].sum())
            if not details.empty else 0
        )

        st.subheader(f"Report for {selected_month}")

        col1, col2 = st.columns(2)

        col1.metric("Total Expenses", f"₹{total:,.2f}")
        col2.metric("Transactions", len(details))

        st.divider()

        st.subheader("Category-wise Spending")

        if summary.empty:
            st.info("No expenses recorded for this month.")
        else:
            st.dataframe(
                summary.rename(columns={
                    "category": "Category",
                    "amount": "Amount (₹)"
                }),
                use_container_width=True
            )

        st.divider()

        st.subheader("Transaction Details")

        if details.empty:
            st.info("No transactions available.")
        else:
            st.dataframe(details, use_container_width=True)

        csv_data = details.to_csv(index=False).encode("utf-8-sig")

        st.download_button(
            "Download Monthly CSV Report",
            data=csv_data,
            file_name=f"expense_report_{selected_month}.csv",
            mime="text/csv"
        )

        pdf_data = create_pdf_report(
            selected_month, details, summary
        )

        st.download_button(
            "Download Monthly PDF Report",
            data=pdf_data,
            file_name=f"expense_report_{selected_month}.pdf",
            mime="application/pdf"
        )



if __name__ == "__main__":
    main()
