import json
from pathlib import Path

import pytest

import evaluate


def make_ticket(
    ticket_id=1,
    issue="VPN connection is slow",
    category="Network",
    priority="Medium",
):
    return {
        "id": ticket_id,
        "issue": issue,
        "expected_category": category,
        "expected_priority": priority,
    }


@pytest.fixture
def dataset_file(tmp_path, monkeypatch):
    path = tmp_path / "evaluation_tickets.json"
    monkeypatch.setattr(evaluate, "DATASET_PATH", path)
    return path


def test_calculate_accuracy_ignores_failed_predictions():
    result = evaluate.calculate_accuracy(
        ["Network", "Hardware", "Software"],
        ["Network", None, "Other"],
    )

    assert result == {"correct": 1, "total": 2, "percentage": 50.0}


def test_calculate_accuracy_with_no_successful_predictions():
    result = evaluate.calculate_accuracy(["Network"], [None])

    assert result == {"correct": 0, "total": 0, "percentage": None}


def test_calculate_accuracy_requires_matching_list_lengths():
    with pytest.raises(ValueError, match="same length"):
        evaluate.calculate_accuracy(["Network"], [])


def test_ai_metrics_and_output_use_expected_denominators(monkeypatch, capsys):
    tickets = [
        make_ticket(ticket_id=1, category="Network", priority="High"),
        make_ticket(ticket_id=2, category="Network", priority="Medium"),
        make_ticket(ticket_id=3, category="Software", priority="High"),
        make_ticket(ticket_id=4, category="Hardware", priority="Low"),
    ]
    predictions = [
        {"category": "Network", "priority": "High"},
        {"category": "Network", "priority": "Low"},
        {"category": "Other", "priority": "High"},
        None,
    ]
    responses = iter(predictions)
    monkeypatch.setattr(evaluate, "analyze_ticket", lambda issue: next(responses))
    monkeypatch.setattr(evaluate.time, "sleep", lambda delay: None)

    results = evaluate.evaluate_ai(tickets, delay=0)

    assert results["exact_match_accuracy"] == {
        "correct": 1,
        "total": 3,
        "percentage": pytest.approx(100 / 3),
    }
    assert results["priority_recall"] == {
        "High": {"correct": 2, "total": 2, "percentage": 100.0},
        "Medium": {"correct": 0, "total": 1, "percentage": 0.0},
        "Low": {"correct": 0, "total": 1, "percentage": 0.0},
    }
    assert results["ai_coverage"] == {
        "successful": 3,
        "attempted": 4,
        "percentage": 75.0,
    }

    evaluate.display_results(tickets, results, "AI")
    output = capsys.readouterr().out
    assert "Exact-match accuracy: 1/3 (33.3%)" in output
    assert "High priority recall: 2/2 (100.0%)" in output
    assert "Medium priority recall: 0/1 (0.0%)" in output
    assert "Low priority recall: 0/1 (0.0%)" in output
    assert "valid predictions; priority recall uses all tickets" in output
    assert "AI coverage (valid predictions / attempts): 3/4 (75.0%)" in output
    assert "AI coverage denominator: all attempted AI analyses." in output


def test_build_results_reports_missing_expected_priorities_as_na():
    results = evaluate._build_results(
        [make_ticket(priority="High")],
        [{"category": "Network", "priority": "High"}],
        0.0,
    )

    assert results["priority_recall"]["High"] == {
        "correct": 1,
        "total": 1,
        "percentage": 100.0,
    }
    assert results["priority_recall"]["Medium"] == {
        "correct": 0,
        "total": 0,
        "percentage": None,
    }
    assert results["priority_recall"]["Low"] == {
        "correct": 0,
        "total": 0,
        "percentage": None,
    }


def test_validate_dataset_accepts_valid_tickets():
    dataset = [make_ticket()]

    assert evaluate.validate_dataset(dataset) is dataset


@pytest.mark.parametrize(
    ("dataset", "message"),
    [
        ([], "empty"),
        ([make_ticket(), make_ticket()], "Duplicate ticket ID"),
        ([make_ticket(category="Unknown")], "invalid expected category"),
        ([make_ticket(category=["Network"])], "invalid expected category"),
        ([make_ticket(priority="Critical")], "invalid expected priority"),
        ([make_ticket(priority=["High"])], "invalid expected priority"),
        ([make_ticket(issue="  ")], "non-empty issue"),
        ([make_ticket(ticket_id=True)], "invalid ID"),
        ([{"id": 1}], "non-empty issue"),
        ([None], "must be an object"),
        ({"ticket": make_ticket()}, "must be a list"),
    ],
)
def test_validate_dataset_rejects_invalid_data(dataset, message):
    with pytest.raises(evaluate.DatasetError, match=message):
        evaluate.validate_dataset(dataset)


def test_load_dataset_reports_missing_file(tmp_path):
    with pytest.raises(evaluate.DatasetError, match="not found"):
        evaluate.load_dataset(tmp_path / "missing.json")


def test_load_dataset_reports_invalid_json(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(evaluate.DatasetError, match="invalid JSON"):
        evaluate.load_dataset(path)


def test_dataset_path_is_relative_to_evaluate_module():
    assert evaluate.DATASET_PATH == (
        Path(evaluate.__file__).resolve().parent / "evaluation_tickets.json"
    )


def test_default_mode_does_not_call_ai(dataset_file, monkeypatch, capsys):
    dataset_file.write_text(json.dumps([make_ticket()]), encoding="utf-8")

    def unexpected_ai_call(issue):
        pytest.fail("AI analysis should not run in default mode")

    monkeypatch.setattr(evaluate, "analyze_ticket", unexpected_ai_call)
    monkeypatch.setattr(
        evaluate,
        "get_api_key",
        lambda: pytest.fail("API key should not be checked in default mode"),
    )

    assert evaluate.main([]) == 0
    output = capsys.readouterr().out
    assert "Rule-based evaluation" in output
    assert "AI evaluation" not in output


def test_missing_api_key_skips_ai_evaluation_and_sleep(
    dataset_file, monkeypatch, capsys
):
    dataset_file.write_text(
        json.dumps([make_ticket(), make_ticket(ticket_id=2)]), encoding="utf-8"
    )

    def unexpected_ai_call(issue):
        pytest.fail("AI analysis should not run without an API key")

    def unexpected_sleep(delay):
        pytest.fail("AI evaluation should not sleep without an API key")

    monkeypatch.setattr(evaluate, "get_api_key", lambda: None)
    monkeypatch.setattr(evaluate, "analyze_ticket", unexpected_ai_call)
    monkeypatch.setattr(evaluate.time, "sleep", unexpected_sleep)

    assert evaluate.main(["--ai", "--delay", "1.5"]) == 1
    captured = capsys.readouterr()
    assert "Rule-based evaluation" in captured.out
    assert "Category accuracy:" in captured.out
    assert "AI evaluation" not in captured.out
    assert "API key" in captured.err


@pytest.mark.parametrize(
    ("responses", "successful", "expected_exit_code"),
    [
        (
            [
                {"category": "Network", "priority": "Medium"},
                {"category": "Network", "priority": "Medium"},
            ],
            2,
            0,
        ),
        (
            [{"category": "Network", "priority": "Medium"}, None],
            1,
            0,
        ),
        ([None, None], 0, 1),
    ],
)
def test_ai_evaluation_exit_code_uses_successful_analyses(
    dataset_file, monkeypatch, capsys, responses, successful, expected_exit_code
):
    dataset_file.write_text(
        json.dumps([make_ticket(), make_ticket(ticket_id=2)]), encoding="utf-8"
    )
    requests = []
    sleeps = []
    response_iter = iter(responses)

    def fake_analyze_ticket(issue):
        requests.append(issue)
        return next(response_iter)

    monkeypatch.setattr(evaluate, "get_api_key", lambda: "configured")
    monkeypatch.setattr(evaluate, "analyze_ticket", fake_analyze_ticket)
    monkeypatch.setattr(evaluate.time, "sleep", sleeps.append)

    assert evaluate.main(["--ai", "--delay", "0.25"]) == expected_exit_code
    captured = capsys.readouterr()
    assert "Rule-based evaluation" in captured.out
    assert "Category accuracy:" in captured.out
    assert "AI evaluation" in captured.out
    assert f"Successful AI responses: {successful} / 2" in captured.out
    assert len(requests) == 2
    assert sleeps == [0.25]
    if successful:
        assert captured.err == ""
    else:
        assert "All AI analyses failed" in captured.err
        assert "Failed AI ticket analyses:" in captured.out


def test_ai_receives_only_issue_text(monkeypatch):
    ticket = make_ticket(
        ticket_id=42,
        issue="The VPN connection is unavailable.",
        category="Network",
        priority="High",
    )
    received = []

    def fake_analyze_ticket(issue):
        received.append(issue)
        return {"category": "Network", "priority": "High"}

    monkeypatch.setattr(evaluate, "analyze_ticket", fake_analyze_ticket)

    evaluate.evaluate_ai([ticket])

    assert received == ["The VPN connection is unavailable."]


def test_ai_delay_applies_between_successful_and_failed_requests_and_not_in_latency(
    monkeypatch,
):
    tickets = [
        make_ticket(ticket_id=1),
        make_ticket(ticket_id=2),
        make_ticket(ticket_id=3),
    ]
    events = []
    clock = {"time": 0.0}
    responses = iter(
        [
            {"category": "Network", "priority": "Medium"},
            None,
            {"category": "Network", "priority": "Medium"},
        ]
    )

    def fake_analyze_ticket(issue):
        events.append(("request", issue))
        clock["time"] += 0.25
        return next(responses)

    def fake_sleep(delay):
        events.append(("sleep", delay))
        clock["time"] += delay

    monkeypatch.setattr(evaluate, "analyze_ticket", fake_analyze_ticket)
    monkeypatch.setattr(evaluate.time, "sleep", fake_sleep)
    monkeypatch.setattr(evaluate.time, "perf_counter", lambda: clock["time"])

    results = evaluate.evaluate_ai(tickets, delay=1.5)

    assert events == [
        ("request", tickets[0]["issue"]),
        ("sleep", 1.5),
        ("request", tickets[1]["issue"]),
        ("sleep", 1.5),
        ("request", tickets[2]["issue"]),
    ]
    assert results["average_latency_ms"] == pytest.approx(250.0)
    assert results["successful"] == 2
    assert results["failed"] == 1


def test_rule_based_evaluation_does_not_sleep(monkeypatch):
    def unexpected_sleep(delay):
        pytest.fail("Rule-based evaluation should not sleep")

    monkeypatch.setattr(evaluate.time, "sleep", unexpected_sleep)

    evaluate.evaluate_rules([make_ticket(), make_ticket(ticket_id=2)])


def test_delay_argument_defaults_to_five_seconds_and_accepts_zero():
    assert evaluate.parse_args([]).delay == 5.0
    assert evaluate.parse_args(["--delay", "0"]).delay == 0.0
    assert evaluate.parse_args(["--delay", "0.25"]).delay == 0.25


@pytest.mark.parametrize(
    "value",
    ["-0.1", "nan", "inf", "-inf", "1e309", "not-a-number"],
)
def test_delay_argument_rejects_negative_non_finite_and_invalid_values(value):
    with pytest.raises(SystemExit):
        evaluate.parse_args(["--delay", value])


def test_failed_ai_analyses_are_counted_and_included_in_latency(monkeypatch):
    tickets = [make_ticket(ticket_id=1), make_ticket(ticket_id=2)]
    clock_values = iter([1.0, 1.1, 2.0, 2.5])
    monkeypatch.setattr(evaluate.time, "perf_counter", lambda: next(clock_values))
    monkeypatch.setattr(evaluate.time, "sleep", lambda delay: None)
    monkeypatch.setattr(evaluate, "analyze_ticket", lambda issue: None)

    results = evaluate.evaluate_ai(tickets)

    assert results["successful"] == 0
    assert results["failed"] == 2
    assert results["attempted"] == 2
    assert results["average_latency_ms"] == pytest.approx(300.0)
    assert results["category_accuracy"] == {
        "correct": 0,
        "total": 0,
        "percentage": None,
    }
    assert results["priority_accuracy"]["percentage"] is None


def test_ai_accuracy_uses_successful_responses_and_lists_incorrect_predictions(
    monkeypatch, capsys
):
    tickets = [
        make_ticket(ticket_id=1),
        make_ticket(ticket_id=2),
        make_ticket(ticket_id=3),
    ]
    responses = iter(
        [
            {"category": "Network", "priority": "Medium"},
            {"category": "Software", "priority": "High"},
            None,
        ]
    )
    monkeypatch.setattr(evaluate, "analyze_ticket", lambda issue: next(responses))
    monkeypatch.setattr(evaluate.time, "sleep", lambda delay: None)

    results = evaluate.evaluate_ai(tickets)
    evaluate.display_results(tickets, results, "AI")

    output = capsys.readouterr().out
    assert results["successful"] == 2
    assert results["failed"] == 1
    assert results["category_accuracy"] == {
        "correct": 1,
        "total": 2,
        "percentage": 50.0,
    }
    assert "Successful AI responses: 2 / 3" in output
    assert "ID 2: expected Network/Medium, predicted Software/High" in output
    assert "ID 3: expected Network/Medium, predicted N/A/N/A" in output


def test_zero_successful_ai_responses_display_accuracy_as_na(monkeypatch, capsys):
    tickets = [make_ticket(), make_ticket(ticket_id=2, priority="High")]
    monkeypatch.setattr(evaluate, "analyze_ticket", lambda issue: None)
    monkeypatch.setattr(evaluate.time, "sleep", lambda delay: None)

    results = evaluate.evaluate_ai(tickets, delay=0)

    evaluate.display_results(tickets, results, "AI")

    output = capsys.readouterr().out
    assert "Category accuracy: N/A (0/0)" in output
    assert "Priority accuracy: N/A (0/0)" in output
    assert "Exact-match accuracy: N/A (0/0)" in output
    assert "High priority recall: 0/1 (0.0%)" in output
    assert "Medium priority recall: 0/1 (0.0%)" in output
    assert "Low priority recall: N/A (0/0)" in output
    assert "Successful AI responses: 0 / 2" in output
    assert "AI success rate: 0.0%" in output
    assert "Failed AI analyses: 2" in output
    assert "AI coverage (valid predictions / attempts): 0/2 (0.0%)" in output
    assert "AI coverage denominator: all attempted AI analyses." in output
