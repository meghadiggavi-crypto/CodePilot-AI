import streamlit as st
import pandas as pd
from datetime import date

def calculate_late_fee(due_date_str, return_date_str=None):
    """Calculates late fee at ₹5 per day for overdue books."""
    try:
        due_date = pd.to_datetime(due_date_str).date()
        current_date = pd.to_datetime(return_date_str).date() if return_date_str else date.today()
        if current_date > due_date:
            days_late = (current_date - due_date).days
            return days_late * 5
        return 0
    except Exception:
        return 0

def render_reports_module(db_manager):
    """Renders the Reporting and Export administrative interface."""
    st.title("📊 Operational & Financial Reports")
    st.write("Generate and export comprehensive reports for books, members, circulation, and late fees.")

    # Fetch core data from database manager
    books_df = db_manager.get_books()
    members_df = db_manager.get_members()
    circulation_df = db_manager.get_circulation()

    report_type = st.selectbox(
        "Select Report to Generate",
        [
            "Currently Issued Books",
            "Overdue Books & Late Fees",
            "Available Book Inventory",
            "Registered Members",
            "Member Borrowing History",
            "Financial Summary (Late Fees)"
        ]
    )

    st.markdown("---")

    if report_type == "Currently Issued Books":
        st.subheader("📚 Currently Issued Books Report")
        if not circulation_df.empty:
            issued_df = circulation_df[circulation_df['status'] == 'Issued'].copy()
            if not issued_df.empty:
                st.dataframe(issued_df, use_container_width=True)
                csv_data = issued_df.to_csv(index=False).encode('utf-8')
                st.download_button(
                    label="Download Issued Books CSV",
                    data=csv_data,
                    file_name=f"issued_books_{date.today()}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No books are currently issued.")
        else:
            st.info("No circulation records found.")

    elif report_type == "Overdue Books & Late Fees":
        st.subheader("⏰ Overdue Books Report")
        if not circulation_df.empty:
            issued_df = circulation_df[circulation_df['status'] == 'Issued'].copy()
            if not issued_df.empty:
                issued_df['calculated_late_fee'] = issued_df['due_date'].apply(lambda d: calculate_late_fee(d))
                overdue_df = issued_df[issued_df['calculated_late_fee'] > 0].copy()
                
                if not overdue_df.empty:
                    st.dataframe(overdue_df, use_container_width=True)
                    total_outstanding = overdue_df['calculated_late_fee'].sum()
                    st.metric(label="Total Outstanding Late Fees", value=f"₹{total_outstanding}")

                    csv_data = overdue_df.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="Download Overdue Books CSV",
                        data=csv_data,
                        file_name=f"overdue_books_{date.today()}.csv",
                        mime="text/csv"
                    )
                else:
                    st.success("No overdue books at the moment!")
            else:
                st.info("No active book issues found.")
        else:
            st.info("No circulation records found.")

    elif report_type == "Available Book Inventory":
        st.subheader("📚 Available Book Inventory Report")
        if not books_df.empty:
            available_df = books_df[books_df['available_quantity'] > 0].copy()
            if not available_df.empty:
                st.dataframe(available_df, use_container_width=True)
                csv_data = available_df.to_csv(index=False).encode('utf-8')
                st.download_button(
                    label="Download Available Inventory CSV",
                    data=csv_data,
                    file_name=f"available_inventory_{date.today()}.csv",
                    mime="text/csv"
                )
            else:
                st.warning("No books are currently available in inventory.")
        else:
            st.info("No books registered in the system.")

    elif report_type == "Registered Members":
        st.subheader("👥 Registered Members Report")
        if not members_df.empty:
            st.dataframe(members_df, use_container_width=True)
            csv_data = members_df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download Registered Members CSV",
                data=csv_data,
                file_name=f"registered_members_{date.today()}.csv",
                mime="text/csv"
            )
        else:
            st.info("No registered members found.")

    elif report_type == "Member Borrowing History":
        st.subheader("📂 Member Borrowing History")
        if not members_df.empty and not circulation_df.empty:
            member_options = members_df['member_id'].astype(str) + " - " + members_df['name']
            selected_member_str = st.selectbox("Select Member", member_options)
            
            if selected_member_str:
                selected_member_id = selected_member_str.split(" - ")[0]
                member_history = circulation_df[circulation_df['member_id'].astype(str) == selected_member_id].copy()
                
                if not member_history.empty:
                    st.dataframe(member_history, use_container_width=True)
                    csv_data = member_history.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="Download Member History CSV",
                        data=csv_data,
                        file_name=f"member_history_{selected_member_id}_{date.today()}.csv",
                        mime="text/csv"
                    )
                else:
                    st.info("No borrowing history found for this member.")
        else:
            st.info("Insufficient member or circulation records available.")

    elif report_type == "Financial Summary (Late Fees)":
        st.subheader("💰 Financial Summary: Late Fees")
        if not circulation_df.empty:
            # Calculate late fees for all records (returned or active)
            circ_copy = circulation_df.copy()
            circ_copy['fee_assessed'] = circ_copy.apply(
                lambda row: calculate_late_fee(row['due_date'], row['return_date'] if pd.notnull(row['return_date']) else None),
                axis=1
            )
            
            total_assessed = circ_copy['fee_assessed'].sum()
            active_issued = circ_copy[circ_copy['status'] == 'Issued']
            outstanding_fees = active_issued.apply(
                lambda row: calculate_late_fee(row['due_date']),
                axis=1
            ).sum()
            collected_fees = total_assessed - outstanding_fees

            col1, col2, col3 = st.columns(3)
            col1.metric("Total Late Fees Assessed", f"₹{total_assessed}")
            col2.metric("Outstanding Late Fees", f"₹{outstanding_fees}")
            col3.metric("Collected / Settled Fees", f"₹{max(0, collected_fees)}")

            st.markdown("### Detailed Financial Log")
            st.dataframe(circ_copy[['transaction_id', 'member_id', 'book_isbn', 'issue_date', 'due_date', 'return_date', 'status', 'fee_assessed']], use_container_width=True)

            csv_data = circ_copy.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download Financial Summary CSV",
                data=csv_data,
                file_name=f"financial_summary_{date.today()}.csv",
                mime="text/csv"
            )
        else:
            st.info(
                "No circulation financial data available.")
