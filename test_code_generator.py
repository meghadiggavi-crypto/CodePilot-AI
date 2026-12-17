
import os
import json
from dotenv import load_dotenv
from google import genai

from agents.code_generator import (
    generate_module_code,
    save_generated_files
)


# Load environment variables
load_dotenv()

# Initialize Gemini client
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


# Sample approved requirements for testing
approved_requirements = {
    "project_summary": "A simple Expense Management System",
    "technology_recommendations": [
        "Python",
        "Streamlit"
    ],
    "functional_requirements": [
        "Users can add expenses",
        "Users can view expenses",
        "Users can delete expenses"
    ]
}


# Generate code for one module
result = generate_module_code(
    client=client,
    approved_requirements=approved_requirements,
    module_name="Expense Tracking Module"
)


# Display generated result
print("\nCODE GENERATION RESULT\n")
print(json.dumps(result, indent=4))
# Save generated files in a separate project folder
saved_files = save_generated_files(
    generated_result=result,
    project_name="expense_management_system"
)

print("\nSAVED FILES:")
for file_path in saved_files:
    print(file_path)