import os
from dotenv import load_dotenv
from google import genai
import json

def validate_ai_response(result):
    allowed_categories = ["Network", "Software", "Hardware", "Other"]
    allowed_priorities = ["High", "Medium", "Low"]

    if not isinstance(result, dict):
        return False

    if "category" not in result:
        return False

    if "priority" not in result:
        return False    

    if not isinstance(result["category"], str):
        return False

    if not isinstance(result["priority"], str):
        return False
    
    if result["category"] not in allowed_categories:
        return False

    if result["priority"] not in allowed_priorities:
        return False

    return True

issue = "Laptop will not start"
prompt = f'''Act as an IT service desk assistant and analyse the support ticket.
Ticket: {issue}

Analyse these 2 things:
Category
Priority

Constraints:

The allowed categories: 
Network
Software
Hardware
Other

The allowed priorities:
High
Medium
Low

Your response should be a JSON object containing the keys category and priority'''

schema = {
    "type": "object",
    "properties": {
        "category": {
            "type": "string",
            "enum": ["Network", "Software", "Hardware", "Other"]
        },
        "priority": {
            "type": "string",
            "enum": ["High", "Medium", "Low"]
        }
    },
    "required": ["category", "priority"]
}

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if api_key:
    print("API key loaded successfully")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        config={
            "response_mime_type": "application/json",
            "response_schema": schema
        },
        contents=prompt
    )
    result = json.loads(response.text)

    if validate_ai_response(result) == True:
        print("AI response validated successfully")
        print(type(result))
        print(f"Category: {result['category']}")
        print(f"Priority: {result['priority']}")
    else:
        print("Error: Invalid AI response")

else:
    print("Error: API key not found")




