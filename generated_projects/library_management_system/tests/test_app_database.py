import unittest
import pandas as pd
import streamlit as st

from app import DatabaseManager

class TestDatabaseManager(unittest.TestCase):
    def setUp(self):
        # Clear session state for isolation
        st.session_state.clear()
        self.db = DatabaseManager()

    def test_init_state(self):
        self.assertIn("categories", st.session_state)
        self.assertIn("books", st.session_state)
        self.assertIn("members", st.session_state)
        self.assertIn("transactions", st.session_state)
        self.assertIsInstance(self.db.get_books(), pd.DataFrame)
        self.assertIsInstance(self.db.get_members(), pd.DataFrame)

    def test_add_and_get_member(self):
        new_member = {
            "member_id": "M002",
            "name": "Bob Jones",
            "email": "bob@example.com",
            "phone": "1234567890",
            "address": "456 Elm St",
            "registration_date": "2023-05-01",
            "status": "Active"
        }
        success = self.db.add_member(new_member)
        self.assertTrue(success)
        members = self.db.get_members()
        self.assertIn("M002", members["member_id"].values)
        self.assertIn("membership_status", members.columns)

    def test_update_member(self):
        updated_data = {
            "name": "Alice Smith-Updated",
            "status": "Suspended"
        }
        success = self.db.update_member("M001", updated_data)
        self.assertTrue(success)
        members = self.db.get_members()
        row = members[members["member_id"] == "M001"].iloc[0]
        self.assertEqual(row["name"], "Alice Smith-Updated")
        self.assertEqual(row["status"], "Suspended")
        self.assertEqual(row["membership_status"], "Suspended")

        # Non-existent member update
        fail_success = self.db.update_member("M999", updated_data)
        self.assertFalse(fail_success)

    def test_issue_and_return_book(self):
        # Ensure book is available
        isbn = "978-0132350884"
        member_id = "M001"
        due_date = "2023-12-31"

        success, msg = self.db.issue_book(isbn, member_id, due_date)
        self.assertTrue(success)
        
        books = self.db.get_books()
        avail = books.loc[books["isbn"] == isbn, "available_quantity"].values[0]
        self.assertEqual(avail, 4)

        txs = self.db.get_transactions()
        self.assertEqual(len(txs), 1)
        tx_id = txs.iloc[0]["transaction_id"]

        # Issue non-existent book
        bad_success, _ = self.db.issue_book("INVALID-ISBN", member_id, due_date)
        self.assertFalse(bad_success)

        # Return book
        ret_success, ret_msg = self.db.return_book(tx_id, "2023-12-25", 0.0)
        self.assertTrue(ret_success)
        
        books_after = self.db.get_books()
        avail_after = books_after.loc[books_after["isbn"] == isbn, "available_quantity"].values[0]
        self.assertEqual(avail_after, 5)

        # Non-existent transaction return
        bad_ret, _ = self.db.return_book("TX999", "2023-12-25", 0.0)
        self.assertFalse(bad_ret)

if __name__ == "__main__":
    unittest.main()