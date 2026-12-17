
# ============================================
# PROJECT: CodePilot AI
# PURPOSE: Interactive Gemini AI Assistant
# ============================================

import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
# Step 1: Load environment variables
load_dotenv()

# Step 2: Retrieve Gemini API key
api_key = os.getenv("GEMINI_API_KEY")

# Step 3: Validate API key
if not api_key:
    raise ValueError("Gemini API key not found. Check your .env file.")

# Step 4: Initialize Gemini client
http_options = types.HttpOptions(
    timeout=120000
)

client = genai.Client(
    api_key=api_key,
    http_options=http_options
)
# Gemini API retry mechanism
def generate_response_with_retry(prompt, max_retries=3):

    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                 model="gemini-3.8-flash",
                 contents=prompt,
                 config=types.GenerateContentConfig(
                 system_instruction=SYSTEM_INSTRUCTION
                )
            )
            
            return response

        except Exception as error:
            print(f"Attempt {attempt + 1} failed: {error}")

            if attempt < max_retries - 1:
                time.sleep(5)
            else:
                raise
# Define CodePilot AI personality
SYSTEM_INSTRUCTION = """
You are CodePilot AI, an intelligent AI programming assistant.

Your responsibilities:
1. Help users understand programming concepts.
2. Generate clean and readable Python code.
3. Explain code step by step for beginners.
4. Identify programming errors and suggest corrections.
5. Help users design and develop AI agents.
6. Never claim that code has been executed unless it has actually been tested.

Communication style:
- Be friendly, patient and professional.
- Explain technical concepts in simple language.
- Provide practical examples.
- Ask for clarification when requirements are unclear.
"""
# Step 5: Initialize conversation memory
chat_history = []
MAX_HISTORY_MESSAGES = 20
# Step 6: Start interactive assistant
print("\n====================================")
print("       WELCOME TO CODEPILOT AI")
print("====================================")
print("Your AI assistant is ready!")
print("Type your question and press Enter.")
print("Type 'exit' to quit.\n")


try:
    while True:

        # Get input from the user
        user_prompt = input("You: ")

        # Exit condition
        if user_prompt.lower().strip() in ["exit", "quit"]:
            print("\nCodePilot AI: Goodbye!")
            break

        # Ignore empty input
        if not user_prompt.strip():
            continue

        print("\nCodePilot AI is thinking...\n")

        try:
            # Create the user's message
            user_message = {
                "role": "user",
                "parts": [{"text": user_prompt}]
            }

            # Generate AI response with retry mechanism
            response = generate_response_with_retry(
                chat_history + [user_message]
            )

            # Store the user question
            chat_history.append(user_message)

            # Store the AI response
            chat_history.append({
                "role": "model",
                "parts": [{"text": response.text}]
            })

            # Limit conversation history
            chat_history = chat_history[-MAX_HISTORY_MESSAGES:]

            # Display AI response
            print("CodePilot AI:", response.text)
            print("\n" + "-" * 50 + "\n")

        except Exception as error:
            print("Error communicating with Gemini:", error)

finally:
    # Close Gemini client
    client.close()
