import argparse
import json
import math
import sys
import time
from pathlib import Path

from ai_service import analyze_ticket, get_api_key
from main import get_category, get_priority


DATASET_PATH = Path(__file__).resolve().parent / "evaluation_tickets.json"
ALLOWED_CATEGORIES = {"Network", "Software", "Hardware", "Other"}
ALLOWED_PRIORITIES = {"High", "Medium", "Low"}
PRIORITY_LEVELS = ("High", "Medium", "Low")


class DatasetError(ValueError):
    """Raised when the evaluation dataset is missing or invalid."""


def validate_dataset(dataset):
    if not isinstance(dataset, list):
        raise DatasetError("The evaluation dataset must be a list.")
    if not dataset:
        raise DatasetError("The evaluation dataset is empty.")

    seen_ids = set()
    for position, ticket in enumerate(dataset, start=1):
        if not isinstance(ticket, dict):
            raise DatasetError(f"Ticket at position {position} must be an object.")

        ticket_id = ticket.get("id")
        if (
            not isinstance(ticket_id, int)
            or isinstance(ticket_id, bool)
            or ticket_id <= 0
        ):
            raise DatasetError(f"Ticket at position {position} has an invalid ID.")
        if ticket_id in seen_ids:
            raise DatasetError(f"Duplicate ticket ID: {ticket_id}.")
        seen_ids.add(ticket_id)

        issue = ticket.get("issue")
        if not isinstance(issue, str) or not issue.strip():
            raise DatasetError(f"Ticket {ticket_id} must have a non-empty issue.")

        category = ticket.get("expected_category")
        if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
            raise DatasetError(f"Ticket {ticket_id} has an invalid expected category.")

        priority = ticket.get("expected_priority")
        if not isinstance(priority, str) or priority not in ALLOWED_PRIORITIES:
            raise DatasetError(f"Ticket {ticket_id} has an invalid expected priority.")

    return dataset


def load_dataset(path=None):
    if path is None:
        path = DATASET_PATH

    try:
        with Path(path).open("r", encoding="utf-8") as file:
            dataset = json.load(file)
    except FileNotFoundError as error:
        raise DatasetError(f"Evaluation dataset not found: {path}") from error
    except UnicodeDecodeError as error:
        raise DatasetError("Evaluation dataset must use UTF-8 encoding.") from error
    except json.JSONDecodeError as error:
        raise DatasetError(f"Evaluation dataset contains invalid JSON: {error}") from error
    except OSError as error:
        raise DatasetError(f"Unable to read evaluation dataset: {error}") from error

    return validate_dataset(dataset)


def calculate_accuracy(expected_labels, predicted_labels):
    if len(expected_labels) != len(predicted_labels):
        raise ValueError("Expected and predicted labels must have the same length.")

    successful_pairs = [
        (expected, predicted)
        for expected, predicted in zip(expected_labels, predicted_labels)
        if predicted is not None
    ]
    total = len(successful_pairs)
    correct = sum(
        expected == predicted for expected, predicted in successful_pairs
    )
    percentage = (correct / total * 100) if total else None
    return {"correct": correct, "total": total, "percentage": percentage}


def _is_valid_prediction(prediction):
    return (
        isinstance(prediction, dict)
        and isinstance(prediction.get("category"), str)
        and prediction["category"] in ALLOWED_CATEGORIES
        and isinstance(prediction.get("priority"), str)
        and prediction["priority"] in ALLOWED_PRIORITIES
    )


def _build_results(tickets, predictions, elapsed_seconds):
    expected_categories = [ticket["expected_category"] for ticket in tickets]
    expected_priorities = [ticket["expected_priority"] for ticket in tickets]
    predicted_categories = [
        prediction["category"] if prediction is not None else None
        for prediction in predictions
    ]
    predicted_priorities = [
        prediction["priority"] if prediction is not None else None
        for prediction in predictions
    ]
    successful = sum(prediction is not None for prediction in predictions)
    attempted = len(tickets)
    exact_match_accuracy = calculate_accuracy(
        list(zip(expected_categories, expected_priorities)),
        [
            (prediction["category"], prediction["priority"])
            if prediction is not None
            else None
            for prediction in predictions
        ],
    )
    priority_recall = {}
    for priority in PRIORITY_LEVELS:
        total = sum(expected == priority for expected in expected_priorities)
        correct = sum(
            ticket["expected_priority"] == priority
            and prediction is not None
            and prediction["priority"] == priority
            for ticket, prediction in zip(tickets, predictions)
        )
        priority_recall[priority] = {
            "correct": correct,
            "total": total,
            "percentage": correct / total * 100 if total else None,
        }

    return {
        "predictions": predictions,
        "category_accuracy": calculate_accuracy(
            expected_categories, predicted_categories
        ),
        "priority_accuracy": calculate_accuracy(
            expected_priorities, predicted_priorities
        ),
        "exact_match_accuracy": exact_match_accuracy,
        "priority_recall": priority_recall,
        "ai_coverage": {
            "successful": successful,
            "attempted": attempted,
            "percentage": successful / attempted * 100 if attempted else None,
        },
        "average_latency_ms": (
            elapsed_seconds / attempted * 1000 if attempted else None
        ),
        "successful": successful,
        "failed": attempted - successful,
        "attempted": attempted,
    }


def evaluate_rules(tickets):
    predictions = []
    elapsed_seconds = 0.0

    for ticket in tickets:
        start = time.perf_counter()
        prediction = {
            "category": get_category(ticket["issue"]),
            "priority": get_priority(ticket["issue"]),
        }
        elapsed_seconds += time.perf_counter() - start
        predictions.append(prediction)

    return _build_results(tickets, predictions, elapsed_seconds)


def evaluate_ai(tickets, delay=5.0):
    predictions = []
    elapsed_seconds = 0.0

    for position, ticket in enumerate(tickets):
        start = time.perf_counter()
        prediction = analyze_ticket(ticket["issue"])
        elapsed_seconds += time.perf_counter() - start
        if _is_valid_prediction(prediction):
            predictions.append(prediction)
        else:
            predictions.append(None)

        if position < len(tickets) - 1:
            time.sleep(delay)

    return _build_results(tickets, predictions, elapsed_seconds)


def _format_accuracy(metrics):
    if metrics["percentage"] is None:
        return f'N/A ({metrics["correct"]}/{metrics["total"]})'
    return (
        f'{metrics["correct"]}/{metrics["total"]} '
        f'({metrics["percentage"]:.1f}%)'
    )


def display_results(tickets, results, approach):
    print(f"--- {approach} evaluation ---")
    print(f'Category accuracy: {_format_accuracy(results["category_accuracy"])}')
    print(f'Priority accuracy: {_format_accuracy(results["priority_accuracy"])}')
    print(
        "Exact-match accuracy: "
        f'{_format_accuracy(results["exact_match_accuracy"])}'
    )
    print(
        "Metric denominators: category, priority, and exact-match accuracy use "
        "valid predictions; priority recall uses all tickets with that expected "
        "priority."
    )
    for priority, metrics in results["priority_recall"].items():
        print(f"{priority} priority recall: {_format_accuracy(metrics)}")

    latency = results["average_latency_ms"]
    if latency is None:
        print("Average analysis latency: N/A")
    else:
        print(f"Average analysis latency: {latency:.3f} ms")

    if approach == "AI":
        attempted = results["attempted"]
        successful = results["successful"]
        success_rate = successful / attempted * 100 if attempted else 0.0
        print(f"Successful AI responses: {successful} / {attempted}")
        print(f"AI success rate: {success_rate:.1f}%")
        print(f'Failed AI analyses: {results["failed"]}')
        coverage = results["ai_coverage"]
        if coverage["percentage"] is None:
            coverage_display = f'N/A ({coverage["successful"]}/{coverage["attempted"]})'
        else:
            coverage_display = (
                f'{coverage["successful"]}/{coverage["attempted"]} '
                f'({coverage["percentage"]:.1f}%)'
            )
        print(f"AI coverage (valid predictions / attempts): {coverage_display}")
        print("AI coverage denominator: all attempted AI analyses.")

    print("Incorrect predictions:")
    incorrect_count = 0
    for ticket, prediction in zip(tickets, results["predictions"]):
        if prediction is None:
            continue
        if (
            prediction["category"] != ticket["expected_category"]
            or prediction["priority"] != ticket["expected_priority"]
        ):
            incorrect_count += 1
            print(
                f'  ID {ticket["id"]}: expected '
                f'{ticket["expected_category"]}/{ticket["expected_priority"]}, '
                f'predicted {prediction["category"]}/{prediction["priority"]}'
            )
    if incorrect_count == 0:
        print("  None")

    if approach == "AI" and results["failed"]:
        print("Failed AI ticket analyses:")
        for ticket, prediction in zip(tickets, results["predictions"]):
            if prediction is None:
                print(
                    f'  ID {ticket["id"]}: expected '
                    f'{ticket["expected_category"]}/{ticket["expected_priority"]}, '
                    "predicted N/A/N/A"
                )


def parse_delay(value):
    try:
        delay = float(value)
    except (TypeError, ValueError) as error:
        raise argparse.ArgumentTypeError(
            "delay must be a non-negative, finite number of seconds"
        ) from error

    if not math.isfinite(delay) or delay < 0:
        raise argparse.ArgumentTypeError(
            "delay must be a non-negative, finite number of seconds"
        )
    return delay


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate service desk ticket labels")
    parser.add_argument(
        "--ai",
        action="store_true",
        help="also evaluate AI predictions",
    )
    parser.add_argument(
        "--delay",
        type=parse_delay,
        default=5.0,
        help="seconds to wait between AI ticket analyses (default: 5)",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    try:
        tickets = load_dataset()
    except DatasetError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    rule_results = evaluate_rules(tickets)
    display_results(tickets, rule_results, "Rule-based")

    if args.ai:
        if not get_api_key():
            print(
                "Error: AI evaluation requires a configured Gemini API key.",
                file=sys.stderr,
            )
            return 1

        ai_results = evaluate_ai(tickets, delay=args.delay)
        display_results(tickets, ai_results, "AI")
        if ai_results["successful"] == 0:
            print("Error: All AI analyses failed.", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
