import streamlit as st
import pandas as pd
from datetime import datetime

def render_member_management(db):
    """
    Renders the Member Management module for registering, viewing, and editing members.
    
    Args:
        db: Database manager instance handling data storage and retrieval.
    """
    st.header("👥 Member Management")

    if "member_success_message" in st.session_state:
        st.success(st.session_state.pop("member_success_message"))

    tabs = st.tabs(["View Members", "Register New Member", "Manage Profiles"])
    
    # Tab 1: View Members
    with tabs[0]:
        st.subheader("Registered Members Directory")
        members = db.get_members()
        
        if not members.empty:
            # Search and filter options
            search_query = st.text_input("Search by Name, Member ID, or Email")
            status_filter = st.selectbox("Filter by Status", ["All", "Active", "Suspended", "Inactive"])
            
            filtered_df = members.copy()
            if search_query:
                query = search_query.lower()
                filtered_df = filtered_df[
                    filtered_df['member_id'].str.lower().str.contains(query) |
                    filtered_df['name'].str.lower().str.contains(query) |
                    filtered_df['email'].str.lower().str.contains(query)
                ]
            
            if status_filter != "All":
                filtered_df = filtered_df[filtered_df['status'] == status_filter]
                
            st.dataframe(filtered_df, use_container_width=True)
            st.info(f"Total members matching filter: {len(filtered_df)}")
        else:
            st.info("No members registered in the system yet.")
            
    # Tab 2: Register New Member
    with tabs[1]:
        st.subheader("Register a New Library Member")
        
        with st.form("member_registration_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                member_id = st.text_input("Unique Member ID *")
                name = st.text_input("Full Name *")
                email = st.text_input("Email Address *")
                phone = st.text_input("Phone Number *")
                
            with col2:
                address = st.text_area("Physical Address")
                registration_date = st.date_input("Registration Date", value=datetime.today())
                status = st.selectbox("Membership Status", ["Active", "Suspended", "Inactive"])
                
            submitted = st.form_submit_button("Register Member")
            
            if submitted:
                if not member_id or not name or not email or not phone:
                    st.error("Please fill in all required fields (marked with *).")
                else:
                    # Check for unique member ID
                    existing_members = db.get_members()
                    if not existing_members.empty and member_id in existing_members['member_id'].values:
                        st.error(f"Member ID '{member_id}' already exists. Please use a unique ID.")
                    else:
                        new_member = {
                            "member_id": member_id.strip(),
                            "name": name.strip(),
                            "email": email.strip(),
                            "phone": phone.strip(),
                            "address": address.strip(),
                            "registration_date": registration_date.strftime("%Y-%m-%d"),
                            "status": status
                        }
                        success = db.add_member(new_member)
                        if success:
                            st.session_state["member_success_message"] = (
                                f"Member '{name}' registered successfully with ID: {member_id}"
                )
                            st.rerun()
                        else:
                            st.error("Failed to register member. Please try again.")
                            
    # Tab 3: Manage Profiles (Edit / Status Update)
    with tabs[2]:
        st.subheader("Update Member Profile or Status")
        members = db.get_members()
        
        if not members.empty:
            selected_member_id = st.selectbox("Select Member by ID", members['member_id'].tolist())
            
            member_record = members[members['member_id'] == selected_member_id].iloc[0]
            
            with st.form("edit_member_form"):
                col1, col2 = st.columns(2)
                
                with col1:
                    edit_name = st.text_input("Full Name", value=member_record['name'])
                    edit_email = st.text_input("Email Address", value=member_record['email'])
                    edit_phone = st.text_input("Phone Number", value=member_record['phone'])
                    
                with col2:
                    edit_address = st.text_area("Physical Address", value=member_record['address'])
                    current_status_index = ["Active", "Suspended", "Inactive"].index(member_record['status']) if member_record['status'] in ["Active", "Suspended", "Inactive"] else 0
                    edit_status = st.selectbox("Membership Status", ["Active", "Suspended", "Inactive"], index=current_status_index)
                    
                update_submitted = st.form_submit_button("Update Member Profile")
                
                if update_submitted:
                    updated_data = {
                        "member_id": selected_member_id,
                        "name": edit_name.strip(),
                        "email": edit_email.strip(),
                        "phone": edit_phone.strip(),
                        "address": edit_address.strip(),
                        "registration_date": member_record['registration_date'],
                        "status": edit_status
                    }
                    success = db.update_member(selected_member_id, updated_data)
                    if success:
                        st.success(f"Profile for member ID {selected_member_id} updated successfully!")
                        st.rerun()
                    else:
                        st.error("Failed to update profile. Please try again.")
        else:
            st.info("No member profiles available to manage.")
