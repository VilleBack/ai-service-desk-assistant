import logging
import shutil
import subprocess
import sys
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

    assert main.main() == 0

    assert "Total tickets: 1" in capsys.readouterr().out
    assert logging_config["filename"] == log_file
    assert main.APP_DIR == Path(main.__file__).resolve().parent


def test_main_stops_after_os_error(tmp_path, monkeypatch, capsys, caplog):
    monkeypatch.setattr(main, "TICKETS_FILE", tmp_path / "tickets.json")
    monkeypatch.setattr(main.logging, "basicConfig", lambda **kwargs: None)

    def raise_os_error(self, *args, **kwargs):
        raise OSError("read failure")

    monkeypatch.setattr(Path, "open", raise_os_error)

    exit_code = main.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Unable to read tickets.json" in captured.err
    assert captured.out == ""
    assert "Unable to read tickets.json" in caplog.text


def test_main_returns_error_when_tickets_file_is_missing(
    tickets_file, capsys, caplog
):
    with caplog.at_level(logging.ERROR):
        exit_code = main.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert "tickets.json file not found" in captured.err
    assert "tickets.json file not found" in caplog.text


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

    exit_code = main.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert expected_error in captured.err
    assert captured.out == ""


def test_main_returns_error_for_invalid_top_level_json(
    tickets_file, capsys, caplog
):
    tickets_file.write_text('{"ticket": 1}', encoding="utf-8")

    with caplog.at_level(logging.ERROR):
        exit_code = main.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Expected a list of tickets" in captured.err
    assert captured.out == ""
    assert "Expected a list of tickets" in caplog.text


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
        assert main.main() == 0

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

    assert main.main() == 0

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

    assert main.main(ai_mode=True) == 0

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
        assert main.main(ai_mode=True) == 0

    output = capsys.readouterr().out
    assert calls == [issue]
    assert "AI Category: Unavailable" in output
    assert "AI Suggested Priority: Unavailable" in output
    assert "Analysis Source: Rule-based fallback" in output
    assert "AI and rule-based results disagree: Not applicable" in output
    assert "Final Category: Other" in output
    assert "Final Suggested Priority: High" in output
    assert "Recommended Action: Escalate immediately" in output
    assert "AI analysis unavailable; using rule-based fallback" in caplog.text
    assert "Ticket 1" in caplog.text
    assert "Preserving original High priority" in caplog.text
    assert issue not in caplog.text


def test_ai_fallback_preserves_high_over_low_rule_suggestion(
    tickets_file, monkeypatch, capsys, caplog
):
    tickets_file.write_text(
        '[{"id": 2, "issue": "Mouse not working", '
        '"priority": "High", "status": "Open"}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "analyze_ticket", lambda issue: None)

    with caplog.at_level(logging.WARNING):
        assert main.main(ai_mode=True) == 0

    output = capsys.readouterr().out
    assert "Rule-based Category: Hardware" in output
    assert "Rule-based Suggested Priority: Low" in output
    assert "Final Category: Hardware" in output
    assert "Final Suggested Priority: High" in output
    assert "Recommended Action: Escalate immediately" in output
    assert "Ticket 2" in caplog.text
    assert "Preserving original High priority" in caplog.text


@pytest.mark.parametrize(
    ("ticket_priority", "issue", "rule_priority", "expected_action"),
    [
        ("Medium", "Mouse not working", "Low", "Add to backlog"),
        ("Low", "VPN connection is slow", "Medium", "Assign to support team"),
    ],
)
def test_ai_fallback_keeps_rule_priority_for_non_high_original_priority(
    tickets_file,
    monkeypatch,
    capsys,
    caplog,
    ticket_priority,
    issue,
    rule_priority,
    expected_action,
):
    tickets_file.write_text(
        f'[{{"id": 3, "issue": "{issue}", '
        f'"priority": "{ticket_priority}", "status": "Open"}}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "analyze_ticket", lambda ticket_issue: None)

    assert main.main(ai_mode=True) == 0

    output = capsys.readouterr().out
    assert f"Rule-based Suggested Priority: {rule_priority}" in output
    assert f"Final Suggested Priority: {rule_priority}" in output
    assert f"Recommended Action: {expected_action}" in output
    assert "Preserving original High priority" not in caplog.text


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
        assert main.main(ai_mode=True) == 0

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

    assert main.main(ai_mode=True) == 0

    output = capsys.readouterr().out
    assert len(calls) == 3
    assert "Successful AI analyses: 2" in output
    assert "Rule-based fallbacks: 1" in output
    assert "Disagreements among successful AI analyses: 1" in output


def test_cli_propagates_fatal_error_exit_code(tmp_path):
    cli_dir = tmp_path / "cli"
    cli_dir.mkdir()
    cli_main = cli_dir / "main.py"
    shutil.copyfile(Path(main.__file__), cli_main)
    shutil.copyfile(
        Path(main.__file__).with_name("ai_service.py"),
        cli_dir / "ai_service.py",
    )
    (cli_dir / "tickets.json").write_text("{", encoding="utf-8")

    completed = subprocess.run(
        [sys.executable, str(cli_main)],
        cwd=cli_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 1
    assert "Invalid JSON format" in completed.stderr
    assert completed.stdout == ""


@pytest.mark.parametrize(
    ("arguments", "expected_ai_mode"),
    [([], False), (["--ai"], True)],
)
def test_cli_argument_handling(arguments, expected_ai_mode):
    assert main.parse_args(arguments).ai is expected_ai_mode