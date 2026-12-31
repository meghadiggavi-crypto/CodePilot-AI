import streamlit as st
import pandas as pd

def init_book_inventory_state():
    """Initializes the session state for books and categories if they do not exist."""
    if "categories" not in st.session_state:
        st.session_state.categories = ["Fiction", "Non-Fiction", "Science", "Technology", "History", "Biography"]
    
    if "books" not in st.session_state:
        # Sample initial book data
        st.session_state.books = pd.DataFrame([
            {
                "isbn": "978-0132350884",
                "title": "Clean Code",
                "author": "Robert C. Martin",
                "publisher": "Prentice Hall",
                "publication_year": 2008,
                "category": "Technology",
                "total_quantity": 5,
                "available_quantity": 5
            },
            {
                "isbn": "978-0201633610",
                "title": "Design Patterns",
                "author": "Erich Gamma et al.",
                "publisher": "Addison-Wesley Professional",
                "publication_year": 1994,
                "category": "Technology",
                "total_quantity": 3,
                "available_quantity": 3
            }
        ])

def render_category_management():
    """Allows administrators to view, add, and manage custom book categories."""
    st.subheader("Manage Categories")
    
    col1, col2 = st.columns(2)
    with col1:
        new_category = st.text_input("New Category Name")
        if st.button("Add Category"):
            if new_category.strip():
                if new_category in st.session_state.categories:
                    st.warning("Category already exists.")
                else:
                    st.session_state.categories.append(new_category.strip())
                    st.success(f"Category '{new_category}' added successfully!")
                    st.rerun()
            else:
                st.error("Category name cannot be empty.")
                
    with col2:
        st.write("**Existing Categories:**")
        for cat in st.session_state.categories:
            st.text(f"- {cat}")

def render_add_book_form():
    """Renders the form to add a new book with unique ISBN validation."""
    st.subheader("Add New Book")
    
    with st.form("add_book_form"):
        isbn = st.text_input("ISBN (Unique Identifier)*")
        title = st.text_input("Book Title*")
        author = st.text_input("Author*")
        publisher = st.text_input("Publisher")
        publication_year = st.number_input("Publication Year", min_value=1000, max_value=2100, value=2023, step=1)
        category = st.selectbox("Category", st.session_state.categories)
        total_quantity = st.number_input("Total Quantity", min_value=1, value=1, step=1)
        
        submitted = st.form_submit_button("Add Book")
        if submitted:
            if not isbn or not title or not author:
                st.error("Please fill in all mandatory fields (ISBN, Title, Author).")
                return
                
            # Check unique ISBN
            books_df = st.session_state.books
            if not books_df.empty and isbn in books_df["isbn"].values:
                st.error(f"A book with ISBN '{isbn}' already exists in the inventory.")
                return
                
            new_row = {
                "isbn": isbn.strip(),
                "title": title.strip(),
                "author": author.strip(),
                "publisher": publisher.strip(),
                "publication_year": int(publication_year),
                "category": category,
                "total_quantity": int(total_quantity),
                "available_quantity": int(total_quantity)
            }
            
            st.session_state.books = pd.concat([books_df, pd.DataFrame([new_row])], ignore_index=True)
            st.success(f"Book '{title}' added successfully!")
            st.rerun()

def render_view_and_edit_books():
    """Renders book inventory table with search, edit, and delete capabilities."""
    st.subheader("Book Catalog & Inventory")
    
    books_df = st.session_state.books
    if books_df.empty:
        st.info("No books available in the inventory.")
        return
        
    search_query = st.text_input("Search by Title, Author, or ISBN", "")
    
    if search_query:
        filtered_df = books_df[
            books_df["title"].str.contains(search_query, case=False, na=False) |
            books_df["author"].str.contains(search_query, case=False, na=False) |
            books_df["isbn"].str.contains(search_query, case=False, na=False)
        ]
    else:
        filtered_df = books_df
        
    st.dataframe(filtered_df, use_container_width=True)
    
    st.markdown("---")
    st.subheader("Edit or Delete Book")
    
    selected_isbn = st.selectbox("Select Book by ISBN to Edit/Delete", options=books_df["isbn"].tolist())
    
    if selected_isbn:
        book_row = books_df[books_df["isbn"] == selected_isbn].iloc[0]
        
        with st.form("edit_book_form"):
            edit_title = st.text_input("Title", value=book_row["title"])
            edit_author = st.text_input("Author", value=book_row["author"])
            edit_publisher = st.text_input("Publisher", value=book_row["publisher"])
            edit_year = st.number_input("Publication Year", min_value=1000, max_value=2100, value=int(book_row["publication_year"]))
            edit_category = st.selectbox("Category", st.session_state.categories, index=st.session_state.categories.index(book_row["category"]) if book_row["category"] in st.session_state.categories else 0)
            
            current_total = int(book_row["total_quantity"])
            current_available = int(book_row["available_quantity"])
            borrowed_count = current_total - current_available
            
            edit_total = st.number_input("Total Quantity", min_value=borrowed_count, value=current_total, step=1, help="Total quantity cannot be less than currently borrowed copies.")
            
            col1, col2 = st.columns(2)
            with col1:
                update_submitted = st.form_submit_button("Update Book")
            with col2:
                delete_submitted = st.form_submit_button("Delete Book", type="primary")
                
            if update_submitted:
                idx = st.session_state.books[st.session_state.books["isbn"] == selected_isbn].index[0]
                new_available = edit_total - borrowed_count
                
                st.session_state.books.at[idx, "title"] = edit_title
                st.session_state.books.at[idx, "author"] = edit_author
                st.session_state.books.at[idx, "publisher"] = edit_publisher
                st.session_state.books.at[idx, "publication_year"] = int(edit_year)
                st.session_state.books.at[idx, "category"] = edit_category
                st.session_state.books.at[idx, "total_quantity"] = int(edit_total)
                st.session_state.books.at[idx, "available_quantity"] = int(new_available)
                
                st.success("Book details updated successfully!")
                st.rerun()
                
            if delete_submitted:
                if borrowed_count > 0:
                    st.error("Cannot delete book. Some copies are currently issued to members.")
                else:
                    st.session_state.books = st.session_state.books[st.session_state.books["isbn"] != selected_isbn].reset_index(drop=True)
                    st.success("Book deleted successfully from inventory!")
                    st.rerun()

def run_book_inventory_module():
    """Main entry point for the Book Inventory Module UI."""
    init_book_inventory_state()
    
    st.title("📚 Book Inventory Management")
    st.markdown("Manage book catalog, detailed attributes, stock quantities, and categories.")
    
    tab1, tab2, tab3 = st.tabs(["View Catalog", "Add Book", "Manage Categories"])
    
    with tab1:
        render_view_and_edit_books()
    with tab2:
        render_add_book_form()
    with tab3:
        render_category_management()

if __name__ == "__main__":
    run_book_inventory_module()
