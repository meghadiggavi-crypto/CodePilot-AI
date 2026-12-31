import unittest
import pandas as pd
from datetime import date, timedelta
import streamlit as st

from app import DatabaseManager

class TestDatabaseManager(unittest.TestCase):
    def setUp(self):
        # Reset streamlit session state for clean test runs
        st.session_state.clear()
        self.db = DatabaseManager()

    def test_initial_state(self):
        books = self.db.get_books()
        members = self.db.get_members()
        transactions = self.db.get_transactions()

        self.assertIsInstance(books, pd.DataFrame)
        self.assertFalse(books.empty)
        self.assertIsInstance(members, pd.DataFrame)
        self.assertFalse(members.empty)
        self.assertIsInstance(transactions, pd.DataFrame)

    def test_add_member_positive(self):
        new_member = {
            "member_id": "M999",
            "name": "Test User",
            "email": "test@example.com",
            "phone": "1234567890",
            "address": "Test Address",
            "registration_date": "2023-01-01",
            "status": "Active"
        }
        success = self.db.add_member(new_member)
        self.assertTrue(success)

        members = self.db.get_members()
        self.assertIn("M999", members['member_id'].values)

    def test_update_member_positive(self):
        updated_data = {
            "name": "Alice Smith Updated",
            "status": "Inactive"
        }
        success = self.db.update_member("M001", updated_data)
        self.assertTrue(success)

        members = self.db.get_members()
        row = members[members['member_id'] == "M001"].iloc[0]
        self.assertEqual(row['name'], "Alice Smith Updated")
        self.assertEqual(row['status'], "Inactive")
        self.assertEqual(row['membership_status'], "Inactive")

    def test_update_member_negative(self):
        success = self.db.update_member("NONEXISTENT", {"name": "Ghost"})
        self.assertFalse(success)

    def test_issue_book_positive(self):
        # Ensure book M001 and valid ISBN exist
        isbn = self.db.get_books().iloc[0]['isbn']
        due_date = str(date.today() + timedelta(days=14))
        
        success, msg = self.db.issue_book(isbn, "M001", due_date)
        self.assertTrue(success, msg)

        # Check available quantity decremented
        book_row = self.db.get_books()[self.db.get_books()['isbn'] == isbn].iloc[0]
        self.assertLess(book_row['available_quantity'], book_row['total_quantity'])

    def test_issue_book_negative_invalid_isbn(self):
        due_date = str(date.today() + timedelta(days=14))
        success, msg = self.db.issue_book("INVALID-ISBN", "M001", due_date)
        self.assertFalse(success)
        self.assertIn("not found", msg.lower())

    def test_issue_book_negative_no_copies(self):
        # Force available quantity to 0
        isbn = self.db.get_books().iloc[0]['isbn']
        idx = self.db.get_books()[self.db.get_books()['isbn'] == isbn].index[0]
        st.session_state.books.at[idx, 'available_quantity'] = 0

        due_date = str(date.today() + timedelta(days=14))
        success, msg = self.db.issue_book(isbn, "M001", due_date)
        self.assertFalse(success)
        self.assertIn("no copies available", msg.lower())

    def test_return_book_positive(self):
        isbn = self.db.get_books().iloc[0]['isbn']
        due_date = str(date.today() + timedelta(days=14))
        success, msg = self.db.issue_book(isbn, "M001", due_date)
        self.assertTrue(success)

        txs = self.db.get_transactions()
        tx_id = txs.iloc[0]['transaction_id']

        return_success, return_msg = self.db.return_book(tx_id, str(date.today()), 0)
        self.assertTrue(return_success, return_msg)

        updated_txs = self.db.get_transactions()
        tx_row = updated_txs[updated_txs['transaction_id'] == tx_id].iloc[0]
        self.assertEqual(tx_row['status'], "Returned")

    def test_return_book_negative_invalid_tx(self):
        success, msg = self.db.return_book("INVALID-TX", str(date.today()), 0)
        self.assertFalse(success)
        self.assertIn("transaction not found", msg.lower())

if __name__ == "__main__":
    unittest.main()
