import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

PROJECT_DIR = Path(__file__).resolve().parent
ENV_FILE = PROJECT_DIR / ".env"
MODEL_NAME = "gemini-3.5-flash-lite"
logger = logging.getLogger(__name__)

RESPONSE_SCHEMA = {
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


def validate_ai_response(result):
    allowed_categories = ["Network", "Software", "Hardware", "Other"]
    allowed_priorities = ["High", "Medium", "Low"]

    if not isinstance(result, dict):
        return False

    if "category" not in result or "priority" not in result:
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


def analyze_ticket(issue):
    if not isinstance(issue, str) or not issue.strip():
        logger.warning("Ticket analysis skipped because the issue is invalid")
        return None

    load_dotenv(dotenv_path=ENV_FILE)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.warning("Gemini API key is not configured")
        return None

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

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=MODEL_NAME,
            config={
                "response_mime_type": "application/json",
                "response_schema": RESPONSE_SCHEMA,
            },
            contents=prompt,
        )
    except Exception as error:
        status_code = getattr(error, "code", None)
        if isinstance(status_code, int) and not isinstance(status_code, bool):
            logger.error(
                "Gemini API request failed with HTTP status code %s",
                status_code,
            )
        else:
            logger.error(
                "Gemini API request failed with exception type %s",
                type(error).__name__,
            )
        return None

    try:
        result = json.loads(response.text)
    except (AttributeError, TypeError, json.JSONDecodeError):
        logger.warning("Gemini returned invalid JSON")
        return None

    if not validate_ai_response(result):
        logger.warning("Gemini returned an invalid ticket analysis")
        return None

    return {
        "category": result["category"],
        "priority": result["priority"],
    }
