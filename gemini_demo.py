import json
import sys

from google import genai
from google.genai import types

from ai_service import GEMINI_API_BASE_URL, GEMINI_REQUEST_TIMEOUT_MS, get_api_key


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


def main():
    api_key = get_api_key()
    if not api_key:
        print("Error: Gemini API key is not configured.", file=sys.stderr)
        return 1

    print("API key loaded successfully")
    issue = "Laptop will not start"
    prompt = f"""Act as an IT service desk assistant and analyse the support ticket.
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

Your response should be a JSON object containing the keys category and priority"""

    schema = {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "enum": ["Network", "Software", "Hardware", "Other"],
            },
            "priority": {
                "type": "string",
                "enum": ["High", "Medium", "Low"],
            },
        },
        "required": ["category", "priority"],
    }

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=GEMINI_REQUEST_TIMEOUT_MS,
                base_url=GEMINI_API_BASE_URL,
            ),
        )
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            config={
                "response_mime_type": "application/json",
                "response_schema": schema,
            },
            contents=prompt,
        )
    except Exception as error:
        status_code = getattr(error, "code", None)
        if isinstance(status_code, int) and not isinstance(status_code, bool):
            print(
                "Error: Gemini API request failed with HTTP status code "
                f"{status_code}.",
                file=sys.stderr,
            )
        else:
            print(
                "Error: Gemini API request failed "
                f"({type(error).__name__}).",
                file=sys.stderr,
            )
        return 1

    try:
        result = json.loads(response.text)
    except (AttributeError, TypeError, json.JSONDecodeError):
        print("Error: Gemini returned invalid JSON.", file=sys.stderr)
        return 1

    if not validate_ai_response(result):
        print("Error: Gemini returned an invalid ticket analysis.", file=sys.stderr)
        return 1

    print("AI response validated successfully")
    print(type(result))
    print(f"Category: {result['category']}")
    print(f"Priority: {result['priority']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
