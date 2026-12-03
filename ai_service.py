import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

PROJECT_DIR = Path(__file__).resolve().parent
ENV_FILE = PROJECT_DIR / ".env"
MODEL_NAME = "gemini-3.5-flash-lite"
GEMINI_REQUEST_TIMEOUT_MS = 10_000
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/"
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


def get_api_key():
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        api_key = api_key.strip()
    if api_key:
        return api_key

    try:
        load_dotenv(dotenv_path=ENV_FILE)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        logger.error(
            "Gemini API configuration could not be loaded "
            "(exception type %s)",
            type(error).__name__,
        )
        return None

    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        api_key = api_key.strip()
    if not api_key:
        logger.warning("Gemini API key is not configured")
        return None

    return api_key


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

    api_key = get_api_key()
    if not api_key:
        return None

    prompt = f"""Act as an IT service desk assistant and analyse the support ticket.
Ticket: {issue}

Determine the category and priority using these definitions.

Categories:
- Network: Network connectivity, VPN, Wi-Fi and network communication issues.
- Software: Application functionality, software errors and application performance issues.
- Hardware: Physical computer equipment, components and peripheral issues.
- Other: Account management, authentication, access permissions, administrative requests and issues outside the other categories.

Priorities:
- High: The employee cannot perform essential work, a critical service is unavailable, or a significant issue prevents multiple users from working.
- Medium: The issue significantly affects productivity, but work can continue.
- Low: The issue causes minor inconvenience or has an effective workaround without significant impact on productivity.

Assess priority based on business impact rather than technical severity alone.
Consider whether the user can continue working and whether a workaround exists.
Avoid assigning High priority unless the ticket provides sufficient evidence that
one of the High priority conditions applies.

Return only the required JSON response with the keys category and priority."""

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=GEMINI_REQUEST_TIMEOUT_MS,
                base_url=GEMINI_API_BASE_URL,
            ),
        )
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
