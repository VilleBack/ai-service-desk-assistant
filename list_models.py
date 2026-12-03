import sys

from google import genai
from google.genai import types

from ai_service import GEMINI_API_BASE_URL, GEMINI_REQUEST_TIMEOUT_MS, get_api_key


def main():
    api_key = get_api_key()
    if not api_key:
        print("Error: Gemini API key is not configured.", file=sys.stderr)
        return 1

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=GEMINI_REQUEST_TIMEOUT_MS,
                base_url=GEMINI_API_BASE_URL,
            ),
        )
        for model in client.models.list():
            print(model.name)
    except Exception as error:
        status_code = getattr(error, "code", None)
        if isinstance(status_code, int) and not isinstance(status_code, bool):
            print(
                "Error: Gemini model listing failed with HTTP status code "
                f"{status_code}.",
                file=sys.stderr,
            )
        else:
            print(
                "Error: Gemini model listing failed "
                f"({type(error).__name__}).",
                file=sys.stderr,
            )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
