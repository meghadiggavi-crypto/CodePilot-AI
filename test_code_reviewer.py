
import os
import json
from dotenv import load_dotenv
from google import genai

from agents.code_reviewer import review_generated_code


load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

# Sample approved requirements
approved_requirements = {
    "project_summary": "Expense Management System",
    "technology_recommendations": ["Python", "Streamlit"],
    "functional_requirements": [
        "Add expenses",
        "View expenses",
        "Delete expenses"
    ]
}

# Sample generated code
generated_result = {
    "module_name": "Expense Tracking Module",
    "files": [
        {
            "file_name": "expense_tracker.py",
            "code": """
import streamlit as st

if "expenses" not in st.session_state:
    st.session_state.expenses = []

st.title("Expense Tracker")
st.write("Manage your expenses")
"""
        }
    ]
}

# Review generated code
result = review_generated_code(
    client=client,
    approved_requirements=approved_requirements,
    generated_result=generated_result
)

print("\nCODE REVIEW RESULT\n")
print(json.dumps(result, indent=4))
