
# ============================================
# PROJECT: CodePilot AI
# PURPOSE: First Gemini API connection
# ============================================

import os
from dotenv import load_dotenv
from google import genai

# Step 1: Load environment variables from .env
load_dotenv()

# Step 2: Retrieve the Gemini API key
api_key = os.getenv("GEMINI_API_KEY")

# Step 3: Check whether the API key exists
if not api_key:
    raise ValueError("Gemini API key not found. Check your .env file.")

# Step 4: Initialize the Gemini client
client = genai.Client(api_key=api_key)

# Step 5: Send a test prompt to Gemini
print("\nConnecting to Gemini AI...")
print("Sending your first prompt...\n")

try:
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents="Introduce yourself and explain in simple terms how an AI assistant works."
    )

    # Step 6: Display Gemini's response
    print("====================================")
    print("CODEPILOT AI - GEMINI RESPONSE")
    print("====================================")
    print(response.text)

except Exception as error:
    print("An error occurred while communicating with Gemini:")
    print(error)

finally:
    client.close()
