import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if api_key:
    print("API key loaded successfully")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Explain what an IT Service Desk is in one sentence."
    )
    print(f'Response from Gemini: {response.text}')
else:
    print("Error: API key not found")