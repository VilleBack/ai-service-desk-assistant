import json
import logging

import httpx2
import pytest
from google.genai import errors as genai_errors

import ai_service


@pytest.mark.parametrize(
    "response",
    [
        {"category": "Hardware", "priority": "High"},
        {"category": "Network", "priority": "Low"},
    ],
)
def test_validate_ai_response_accepts_valid_responses(response):
    assert ai_service.validate_ai_response(response)


@pytest.mark.parametrize(
    "response",
    [
        None,
        [],
        {"priority": "High"},
        {"category": "Hardware"},
        {"category": "Invalid", "priority": "High"},
        {"category": "Hardware", "priority": "Critical"},
        {"category": 1, "priority": "High"},
        {"category": "Hardware", "priority": None},
    ],
)
def test_validate_ai_response_rejects_invalid_responses(response):
    assert not ai_service.validate_ai_response(response)


def test_get_api_key_uses_existing_environment_variable_without_loading_dotenv(
    monkeypatch,
):
    api_key = "test-api-key"

    def unexpected_load_dotenv(**kwargs):
        pytest.fail("load_dotenv should not run when the API key is already set")

    monkeypatch.setenv("GEMINI_API_KEY", f" \t{api_key}\n ")
    monkeypatch.setattr(ai_service, "load_dotenv", unexpected_load_dotenv)

    assert ai_service.get_api_key() == api_key


def test_get_api_key_treats_whitespace_environment_value_as_missing(
    monkeypatch, caplog
):
    monkeypatch.setenv("GEMINI_API_KEY", " \t\n ")
    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)

    with caplog.at_level(logging.WARNING):
        assert ai_service.get_api_key() is None

    assert "API key is not configured" in caplog.text


def test_get_api_key_loads_key_from_mocked_dotenv(monkeypatch):
    api_key = "loaded-test-api-key"
    calls = {}

    def fake_load_dotenv(dotenv_path):
        calls["dotenv_path"] = dotenv_path
        monkeypatch.setenv("GEMINI_API_KEY", f" \t{api_key}\n ")

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "load_dotenv", fake_load_dotenv)

    assert ai_service.get_api_key() == api_key
    assert calls["dotenv_path"] == ai_service.ENV_FILE


def test_get_api_key_treats_whitespace_loaded_from_dotenv_as_missing(
    monkeypatch, caplog
):
    def fake_load_dotenv(dotenv_path):
        assert dotenv_path == ai_service.ENV_FILE
        monkeypatch.setenv("GEMINI_API_KEY", " \t\n ")

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "load_dotenv", fake_load_dotenv)

    with caplog.at_level(logging.WARNING):
        assert ai_service.get_api_key() is None

    assert "API key is not configured" in caplog.text


def test_get_api_key_sanitizes_dotenv_value_error(monkeypatch, caplog):
    sensitive_error = "PRIVATE_API_KEY PRIVATE_CONFIG_CONTENT"

    def raise_value_error(dotenv_path):
        assert dotenv_path == ai_service.ENV_FILE
        raise ValueError(sensitive_error)

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "load_dotenv", raise_value_error)

    with caplog.at_level(logging.ERROR):
        assert ai_service.get_api_key() is None

    assert "exception type ValueError" in caplog.text
    assert sensitive_error not in caplog.text
    assert "PRIVATE_API_KEY" not in caplog.text


def test_analyze_ticket_returns_validated_response(monkeypatch):
    api_key = "test-api-key"
    issue = "Laptop will not start"
    response_text = json.dumps(
        {"category": "Hardware", "priority": "High", "extra": "ignored"}
    )
    calls = {}

    def unexpected_load_dotenv(**kwargs):
        pytest.fail("load_dotenv should not run when the API key is already set")

    class FakeModels:
        def generate_content(self, **kwargs):
            calls["request"] = kwargs

            class Response:
                text = response_text

            return Response()

    class FakeClient:
        def __init__(self, api_key, http_options):
            calls["api_key"] = api_key
            calls["http_options"] = http_options
            self.models = FakeModels()

    monkeypatch.setattr(ai_service, "load_dotenv", unexpected_load_dotenv)
    monkeypatch.setattr(ai_service, "genai", type("FakeGenai", (), {"Client": FakeClient}))
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    monkeypatch.setenv(
        "GOOGLE_GEMINI_BASE_URL", "https://unintended-endpoint.invalid/"
    )

    result = ai_service.analyze_ticket(issue)

    assert result == {"category": "Hardware", "priority": "High"}
    assert calls["api_key"] == api_key
    assert isinstance(calls["http_options"], ai_service.types.HttpOptions)
    assert calls["http_options"].timeout == ai_service.GEMINI_REQUEST_TIMEOUT_MS
    assert calls["http_options"].base_url == ai_service.GEMINI_API_BASE_URL
    assert calls["request"]["model"] == "gemini-3.5-flash-lite"
    assert calls["request"]["config"]["response_schema"] == ai_service.RESPONSE_SCHEMA
    assert issue in calls["request"]["contents"]


def test_explicit_gemini_endpoint_overrides_environment_without_network(
    monkeypatch,
):
    monkeypatch.setenv(
        "GOOGLE_GEMINI_BASE_URL", "https://unintended-endpoint.invalid/"
    )
    client = ai_service.genai.Client(
        api_key="mock-api-key",
        http_options=ai_service.types.HttpOptions(
            base_url=ai_service.GEMINI_API_BASE_URL,
            timeout=ai_service.GEMINI_REQUEST_TIMEOUT_MS,
        ),
    )

    try:
        assert (
            client._api_client._http_options.base_url
            == ai_service.GEMINI_API_BASE_URL
        )
        assert (
            client._api_client._http_options.timeout
            == ai_service.GEMINI_REQUEST_TIMEOUT_MS
        )
    finally:
        client.close()


def test_analyze_ticket_returns_none_when_api_key_is_missing(monkeypatch, caplog):
    client_called = False

    def unexpected_client_call(**kwargs):
        nonlocal client_called
        client_called = True
        raise AssertionError("Gemini client should not be created without an API key")

    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)
    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": unexpected_client_call})
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with caplog.at_level(logging.WARNING):
        result = ai_service.analyze_ticket("Laptop will not start")

    assert result is None
    assert not client_called
    assert "API key is not configured" in caplog.text


@pytest.mark.parametrize(
    ("load_error", "error_type"),
    [
        (
            PermissionError("PRIVATE_API_KEY PRIVATE_FILE_CONTENT"),
            "PermissionError",
        ),
        (
            UnicodeDecodeError(
                "utf-8", b"PRIVATE_FILE_CONTENT", 0, 1, "PRIVATE_FILE_CONTENT"
            ),
            "UnicodeDecodeError",
        ),
    ],
)
def test_analyze_ticket_returns_none_when_configuration_cannot_be_loaded(
    monkeypatch, caplog, load_error, error_type
):
    client_called = False

    def raise_load_error(dotenv_path):
        assert dotenv_path == ai_service.ENV_FILE
        raise load_error

    def unexpected_client_call(**kwargs):
        nonlocal client_called
        client_called = True
        raise AssertionError("Gemini client should not be created")

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "load_dotenv", raise_load_error)
    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": unexpected_client_call})
    )

    with caplog.at_level(logging.ERROR):
        result = ai_service.analyze_ticket("Laptop will not start")

    assert result is None
    assert not client_called
    assert f"exception type {error_type}" in caplog.text
    assert str(load_error) not in caplog.text
    assert "PRIVATE_API_KEY" not in caplog.text
    assert "PRIVATE_FILE_CONTENT" not in caplog.text


def test_analyze_ticket_returns_none_when_api_request_fails(
    monkeypatch, caplog
):
    api_key = "PRIVATE_API_KEY"
    issue = "PRIVATE_TICKET_CONTENT"
    exception_message = (
        f"request failed with {api_key}, {issue}, private prompt, and request headers"
    )

    class FakeModels:
        def generate_content(self, **kwargs):
            raise RuntimeError(exception_message)

    class FakeClient:
        def __init__(self, api_key, http_options):
            self.models = FakeModels()

    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)
    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": FakeClient})
    )
    monkeypatch.setenv("GEMINI_API_KEY", api_key)

    with caplog.at_level(logging.ERROR):
        result = ai_service.analyze_ticket(issue)

    assert result is None
    assert "exception type RuntimeError" in caplog.text
    assert exception_message not in caplog.text
    assert api_key not in caplog.text
    assert issue not in caplog.text
    assert "private prompt" not in caplog.text
    assert "request headers" not in caplog.text


def test_analyze_ticket_returns_none_on_timeout_without_logging_sensitive_details(
    monkeypatch, caplog
):
    api_key = "PRIVATE_API_KEY"
    issue = "PRIVATE_TICKET_CONTENT"
    timeout_message = f"timeout with {api_key}, {issue}, and private headers"

    class FakeModels:
        def generate_content(self, **kwargs):
            raise httpx2.TimeoutException(timeout_message)

    class FakeClient:
        def __init__(self, api_key, http_options):
            self.models = FakeModels()

    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)
    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": FakeClient})
    )
    monkeypatch.setenv("GEMINI_API_KEY", api_key)

    with caplog.at_level(logging.ERROR):
        result = ai_service.analyze_ticket(issue)

    assert result is None
    assert "exception type TimeoutException" in caplog.text
    assert timeout_message not in caplog.text
    assert api_key not in caplog.text
    assert issue not in caplog.text
    assert "private headers" not in caplog.text


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (429, genai_errors.ClientError),
        (503, genai_errors.ServerError),
    ],
)
def test_analyze_ticket_logs_http_status_without_sensitive_details(
    monkeypatch, caplog, status_code, error_type
):
    api_key = "PRIVATE_API_KEY"
    issue = "PRIVATE_TICKET_CONTENT"
    exception_message = (
        f"{api_key}; {issue}; private prompt; response body; request headers"
    )
    api_error = error_type(
        status_code,
        {"message": exception_message, "status": "PRIVATE_ERROR_DETAILS"},
    )

    class FakeModels:
        def generate_content(self, **kwargs):
            raise api_error

    class FakeClient:
        def __init__(self, api_key, http_options):
            self.models = FakeModels()

    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)
    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": FakeClient})
    )
    monkeypatch.setenv("GEMINI_API_KEY", api_key)

    with caplog.at_level(logging.ERROR):
        result = ai_service.analyze_ticket(issue)

    assert result is None
    assert f"HTTP status code {status_code}" in caplog.text
    assert exception_message not in caplog.text
    assert "PRIVATE_API_KEY" not in caplog.text
    assert "PRIVATE_TICKET_CONTENT" not in caplog.text
    assert "PRIVATE_ERROR_DETAILS" not in caplog.text


@pytest.mark.parametrize(
    "response_text",
    [
        "not JSON",
        '{"category": "Hardware", "priority": "Critical"}',
        '{"category": "Hardware"}',
    ],
)
def test_analyze_ticket_returns_none_for_invalid_ai_response(
    monkeypatch, caplog, response_text
):
    class FakeModels:
        def generate_content(self, **kwargs):
            return type("Response", (), {"text": response_text})()

    class FakeClient:
        def __init__(self, api_key, http_options):
            self.models = FakeModels()

    monkeypatch.setattr(ai_service, "load_dotenv", lambda dotenv_path: None)
    monkeypatch.setattr(ai_service, "genai", type("FakeGenai", (), {"Client": FakeClient}))
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")

    with caplog.at_level(logging.WARNING):
        result = ai_service.analyze_ticket("Laptop will not start")

    assert result is None
    assert response_text not in caplog.text


def test_analyze_ticket_rejects_empty_issue_without_calling_api(monkeypatch):
    client_called = False

    def unexpected_client_call(**kwargs):
        nonlocal client_called
        client_called = True

    monkeypatch.setattr(
        ai_service, "genai", type("FakeGenai", (), {"Client": unexpected_client_call})
    )

    assert ai_service.analyze_ticket("  ") is None
    assert not client_called
