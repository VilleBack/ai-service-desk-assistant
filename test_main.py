import logging
from pathlib import Path

import pytest

import main
from main import get_action, get_category, get_priority, validate_ticket


@pytest.fixture
def tickets_file(tmp_path, monkeypatch):
    path = tmp_path / "tickets.json"
    monkeypatch.setattr(main, "TICKETS_FILE", path)
    monkeypatch.setattr(main.logging, "basicConfig", lambda **kwargs: None)
    return path


def test_high_priority():
    assert get_action("High") == "Escalate immediately"

def test_medium_priority():
    assert get_action("Medium") == "Assign to support team"

def test_low_priority():
    assert get_action("Low") == "Add to backlog"

def test_unsupported_priority_raises_value_error():
    with pytest.raises(ValueError, match="Unsupported priority"):
        get_action("Critical")

def test_network_category():
    assert get_category("VPN connection issue") == "Network"

def test_software_category():
    assert get_category("Outlook keeps crashing") == "Software"

def test_laptop_category():
    assert get_category("Laptop won't start") == "Hardware"

def test_mouse_category():
    assert get_category("Mouse not working") == "Hardware"

def test_other_category():
    assert get_category("Unknown issue") == "Other"

def test_case_insensitivity():
    assert get_category("VPN CONNECTION ISSUE") == "Network"

def test_server_priority():
    assert get_priority("Server is down") == "High"

def test_laptop_priority():
    assert get_priority("Laptop won't start") == "High"

def test_crashing_priority():
    assert get_priority("Outlook keeps crashing") == "Medium"

def test_slow_priority():
    assert get_priority("Application is slow") == "Medium"

def test_mouse_priority():
    assert get_priority("Mouse not working") == "Low"

def test_default_priority():
    assert get_priority("Unknown issue") == "Medium"

def test_priority_case_insensitivity():
    assert get_priority("SERVER IS DOWN") == "High"

def test_priority_order():
    assert get_priority("Server is down and mouse not working") == "High"

def test_valid_ticket():
    ticket = {
        "id": 1001,
        "issue": "VPN connection not working",
        "priority": "High",
        "status": "Open"
    }

    assert validate_ticket(ticket) == True

def test_boolean_ticket_id():
    ticket = {
        "id": True,
        "issue": "VPN connection not working",
        "priority": "High",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_zero_ticket_id():
    ticket = {
        "id": 0,
        "issue": "VPN connection not working",
        "priority": "High",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_negative_ticket_id():
    ticket = {
        "id": -1,
        "issue": "VPN connection not working",
        "priority": "High",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_missing_priority():
    ticket = {
        "id": 1001,
        "issue": "VPN connection not working",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_missing_issue():
    ticket = {
        "id": 1002,
        "priority": "High",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_invalid_id_type():
    ticket = {
        "id": "1003",
        "issue": "Outlook keeps crashing",
        "priority": "Medium",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_invalid_issue_type():
    ticket = {
        "id": 1004,
        "issue": 12345,
        "priority": "Low",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_empty_issue():
    ticket = {
        "id": 1005,
        "issue": "   ",
        "priority": "Low",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_invalid_priority():
    ticket = {
        "id": 1006,
        "issue": "Mouse not working",
        "priority": "Critical",
        "status": "Open"
    }

    assert validate_ticket(ticket) == False

def test_invalid_status():
    ticket = {
        "id": 1007,
        "issue": "Mouse not working",
        "priority": "Low",
        "status": "Unknown"
    }

    assert validate_ticket(ticket) == False

def test_invalid_ticket_type():
    ticket = ["id", 1008, "issue", "Mouse not working", "priority", "Low", "status", "Open"]

    assert validate_ticket(ticket) == False


def test_main_uses_paths_relative_to_module_when_working_directory_changes(
    tmp_path, monkeypatch, capsys
):
    assert main.TICKETS_FILE == main.APP_DIR / "tickets.json"
    assert main.LOG_FILE == main.APP_DIR / "app.log"

    module_dir = tmp_path / "application"
    module_dir.mkdir()
    tickets_file = module_dir / "tickets.json"
    tickets_file.write_text(
        '[{"id": 1, "issue": "VPN issue", "priority": "High", "status": "Open"}]',
        encoding="utf-8",
    )
    log_file = module_dir / "app.log"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    logging_config = {}
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(main, "TICKETS_FILE", tickets_file)
    monkeypatch.setattr(main, "LOG_FILE", log_file)
    monkeypatch.setattr(
        main.logging, "basicConfig", lambda **kwargs: logging_config.update(kwargs)
    )

    main.main()

    assert "Total tickets: 1" in capsys.readouterr().out
    assert logging_config["filename"] == log_file
    assert main.APP_DIR == Path(main.__file__).resolve().parent


def test_main_stops_after_os_error(tmp_path, monkeypatch, capsys, caplog):
    monkeypatch.setattr(main, "TICKETS_FILE", tmp_path / "tickets.json")
    monkeypatch.setattr(main.logging, "basicConfig", lambda **kwargs: None)

    def raise_os_error(self, *args, **kwargs):
        raise OSError("read failure")

    monkeypatch.setattr(Path, "open", raise_os_error)

    main.main()

    output = capsys.readouterr().out
    assert "Unable to read tickets.json" in output
    assert "Ticket Summary" not in output
    assert "Unable to read tickets.json" in caplog.text


@pytest.mark.parametrize(
    ("file_contents", "expected_error"),
    [
        (b"\xff", "not valid UTF-8"),
        (b"{", "Invalid JSON format"),
    ],
)
def test_main_stops_after_decode_or_json_error(
    tmp_path, monkeypatch, capsys, file_contents, expected_error
):
    tickets_file = tmp_path / "tickets.json"
    tickets_file.write_bytes(file_contents)
    monkeypatch.setattr(main, "TICKETS_FILE", tickets_file)
    monkeypatch.setattr(main.logging, "basicConfig", lambda **kwargs: None)

    main.main()

    output = capsys.readouterr().out
    assert expected_error in output
    assert "Ticket Summary" not in output


def test_invalid_ticket_warning_does_not_log_ticket_contents(
    tmp_path, monkeypatch, caplog
):
    tickets_file = tmp_path / "tickets.json"
    tickets_file.write_text(
        '[{"id": 1, "issue": "sensitive issue details", '
        '"priority": "Invalid", "status": "Open"}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "TICKETS_FILE", tickets_file)
    monkeypatch.setattr(main.logging, "basicConfig", lambda **kwargs: None)

    with caplog.at_level(logging.WARNING):
        main.main()

    assert "Invalid ticket skipped at position 1" in caplog.text
    assert "sensitive issue details" not in caplog.text


def test_default_mode_preserves_rule_based_output_and_skips_ai(
    tickets_file, monkeypatch, capsys
):
    tickets_file.write_text(
        '[{"id": 1, "issue": "VPN connection is slow", '
        '"priority": "Medium", "status": "Open"}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        main,
        "analyze_ticket",
        lambda issue: pytest.fail("AI analysis should not run in default mode"),
    )
    monkeypatch.setattr("sys.argv", ["main.py", "--ai"])

    main.main()

    assert capsys.readouterr().out == (
        "Ticket ID: 1\n"
        "Issue: VPN connection is slow\n"
        "Priority: Medium\n"
        "Suggested Priority: Medium\n"
        "Category: Network\n"
        "Action: Assign to support team\n"
        "-------------------------\n"
        "--- Ticket Summary ---\n"
        "Total tickets: 1\n"
        "High priority: 0\n"
        "Medium priority: 1\n"
        "Low priority: 0\n"
        "Priority mismatches: 0\n"
        "Mismatch rate: 0.0%\n"
        "----------------------\n"
    )


def test_ai_success_uses_ai_priority_for_recommended_action(
    tickets_file, monkeypatch, capsys
):
    tickets_file.write_text(
        '[{"id": 1, "issue": "VPN connection is slow", '
        '"priority": "Low", "status": "Open"}]',
        encoding="utf-8",
    )
    calls = []

    def fake_analyze_ticket(issue):
        calls.append(issue)
        return {"category": "Software", "priority": "High"}

    monkeypatch.setattr(main, "analyze_ticket", fake_analyze_ticket)

    main.main(ai_mode=True)

    output = capsys.readouterr().out
    assert calls == ["VPN connection is slow"]
    assert "Priority: Low" in output
    assert "Rule-based Category: Network" in output
    assert "Rule-based Suggested Priority: Medium" in output
    assert "AI Category: Software" in output
    assert "AI Suggested Priority: High" in output
    assert "Analysis Source: AI" in output
    assert "AI and rule-based results disagree: Yes" in output
    assert "Final Category: Software" in output
    assert "Final Suggested Priority: High" in output
    assert "Recommended Action: Escalate immediately" in output


def test_ai_fallback_is_labeled_and_does_not_log_ticket_details(
    tickets_file, monkeypatch, capsys, caplog
):
    issue = "Sensitive issue details"
    tickets_file.write_text(
        '[{"id": 1, "issue": "Sensitive issue details", '
        '"priority": "High", "status": "Open"}]',
        encoding="utf-8",
    )
    calls = []
    monkeypatch.setattr(
        main, "analyze_ticket", lambda ticket_issue: calls.append(ticket_issue)
    )

    with caplog.at_level(logging.WARNING):
        main.main(ai_mode=True)

    output = capsys.readouterr().out
    assert calls == [issue]
    assert "AI Category: Unavailable" in output
    assert "AI Suggested Priority: Unavailable" in output
    assert "Analysis Source: Rule-based fallback" in output
    assert "AI and rule-based results disagree: Not applicable" in output
    assert "Final Category: Other" in output
    assert "Final Suggested Priority: Medium" in output
    assert "Recommended Action: Assign to support team" in output
    assert "AI analysis unavailable; using rule-based fallback" in caplog.text
    assert issue not in caplog.text


def test_ai_mode_skips_invalid_tickets(tickets_file, monkeypatch, caplog):
    tickets_file.write_text(
        '[{"id": 1, "issue": "Sensitive issue details", '
        '"priority": "Invalid", "status": "Open"}]',
        encoding="utf-8",
    )
    calls = []
    monkeypatch.setattr(
        main, "analyze_ticket", lambda issue: calls.append(issue)
    )

    with caplog.at_level(logging.WARNING):
        main.main(ai_mode=True)

    assert calls == []
    assert "Invalid ticket skipped at position 1" in caplog.text
    assert "Sensitive issue details" not in caplog.text


def test_ai_summary_counts_only_successes_and_successful_disagreements(
    tickets_file, monkeypatch, capsys
):
    tickets_file.write_text(
        '[{"id": 1, "issue": "VPN connection is slow", '
        '"priority": "Medium", "status": "Open"}, '
        '{"id": 2, "issue": "Mouse not working", '
        '"priority": "Low", "status": "Open"}, '
        '{"id": 3, "issue": "Outlook keeps crashing", '
        '"priority": "Medium", "status": "Open"}]',
        encoding="utf-8",
    )
    results = iter(
        [
            {"category": "Network", "priority": "High"},
            {"category": "Hardware", "priority": "Low"},
            None,
        ]
    )
    calls = []

    def fake_analyze_ticket(issue):
        calls.append(issue)
        return next(results)

    monkeypatch.setattr(main, "analyze_ticket", fake_analyze_ticket)

    main.main(ai_mode=True)

    output = capsys.readouterr().out
    assert len(calls) == 3
    assert "Successful AI analyses: 2" in output
    assert "Rule-based fallbacks: 1" in output
    assert "Disagreements among successful AI analyses: 1" in output


@pytest.mark.parametrize(
    ("arguments", "expected_ai_mode"),
    [([], False), (["--ai"], True)],
)
def test_cli_argument_handling(arguments, expected_ai_mode):
    assert main.parse_args(arguments).ai is expected_ai_mode