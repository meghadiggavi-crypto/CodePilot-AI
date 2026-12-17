import streamlit as st
import bcrypt
from database import get_db_connection

def hash_password(password: str) -> str:
    """Hashes a plain text password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """Verifies a plain text password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False

def authenticate_user(username: str, password: str) -> dict:
    """Authenticates a user against the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, username, password_hash, role, must_change_password 
            FROM users WHERE username = ?
        """, (username,))
        user = cursor.fetchone()
        
        if user and verify_password(password, user['password_hash']):
            return {
                "id": user['id'],
                "username": user['username'],
                "role": user['role'],
                "must_change_password": user['must_change_password']
            }
    return None

def update_password(user_id: int, new_password: str):
    """Updates user password and clears the must_change_password flag."""
    new_hash = hash_password(new_password)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE users 
            SET password_hash = ?, must_change_password = 0 
            WHERE id = ?
        """, (new_hash, user_id))

def init_session_state():
    """Initializes authentication state variables in Streamlit session state."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "user" not in st.session_state:
        st.session_state.user = None

def render_login_page():
    """Renders the secure login interface and handles authentication submission."""
    st.subheader("🔐 Inventory Management System - Login")
    
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submit = st.form_submit_button("Login")
        
        if submit:
            if not username or not password:
                st.error("Please enter both username and password.")
            else:
                user_data = authenticate_user(username, password)
                if user_data:
                    st.session_state.authenticated = True
                    st.session_state.user = user_data
                    st.success("Login successful!")
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

def render_password_change_page():
    """Renders a mandatory password change form for first-time logins."""
    st.subheader("🔒 Security Notice: Password Change Required")
    st.info("You are logging in with a temporary or initial password. Please update your password to continue.")
    
    with st.form("password_change_form"):
        new_password = st.text_input("New Password", type="password")
        confirm_password = st.text_input("Confirm New Password", type="password")
        submit = st.form_submit_button("Update Password")
        
        if submit:
            if not new_password or not confirm_password:
                st.error("Please fill out both password fields.")
            elif new_password != confirm_password:
                st.error("New passwords do not match.")
            elif len(new_password) < 6:
                st.error("Password must be at least 6 characters long.")
            else:
                update_password(st.session_state.user['id'], new_password)
                st.session_state.user['must_change_password'] = 0
                st.success("Password updated successfully! Please proceed.")
                st.rerun()

def check_auth():
    """Main entry point to check authentication and direct user flow."""
    init_session_state()
    
    if not st.session_state.authenticated:
        render_login_page()
        return False
    
    if st.session_state.user and st.session_state.user.get('must_change_password') == 1:
        render_password_change_page()
        return False
        
    return True

def require_role(allowed_roles: list):
    """Enforces role-based access control for specific UI sections."""
    if not st.session_state.authenticated or not st.session_state.user:
        st.error("Access Denied. Please log in.")
        return False
        
    current_role = st.session_state.user.get('role')
    if current_role not in allowed_roles:
        st.error(f"Access Denied. Role '{current_role}' does not have permission to view this section.")
        return False
        
    return True
