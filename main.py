import argparse
import json
import logging
import sys
from pathlib import Path

from ai_service import analyze_ticket

APP_DIR = Path(__file__).resolve().parent
TICKETS_FILE = APP_DIR / "tickets.json"
LOG_FILE = APP_DIR / "app.log"

def get_action(priority):
    if priority == "High":
        return "Escalate immediately"
    elif priority == "Medium":
        return "Assign to support team"
    elif priority == "Low":
        return "Add to backlog"
    raise ValueError(f"Unsupported priority: {priority}")

def get_category(issue):
    issue = issue.lower()

    if "vpn" in issue:
        return "Network"
    elif "outlook" in issue:
        return "Software"
    elif "laptop" in issue or "mouse" in issue:
        return "Hardware"
    else:
        return "Other"

def get_priority(issue):
    issue = issue.lower()

    if "server is down" in issue or "won't start" in issue:
        return "High"
    elif "crashing" in issue or "slow" in issue:
        return "Medium"
    elif "mouse" in issue:
        return "Low"
    else:
        return "Medium"

def validate_ticket(ticket):
    required_fields = ["id", "issue", "priority", "status"]
    allowed_priorities = ["High", "Medium", "Low"]
    allowed_statuses = ["Open", "In Progress", "Closed"]

    if not isinstance(ticket, dict):
        return False

    for field in required_fields:
        if field not in ticket:
            return False
    if (
        not isinstance(ticket["id"], int)
        or isinstance(ticket["id"], bool)
        or ticket["id"] <= 0
    ):
        return False

    if not isinstance(ticket["issue"], str):
        return False

    if ticket["issue"].strip() == "":
        return False

    if ticket["priority"] not in allowed_priorities:
        return False

    if ticket["status"] not in allowed_statuses:
        return False

    return True

def display_ticket(ticket, ai_mode=False):
    print(f'Ticket ID: {ticket["id"]}')
    print(f'Issue: {ticket["issue"]}')
    print(f'Priority: {ticket["priority"]}')
    suggested_priority = get_priority(ticket["issue"])
    if suggested_priority != ticket["priority"]:
        logging.warning(f'Ticket {ticket["id"]}: Original priority {ticket["priority"]}, suggested priority {suggested_priority}')
    category = get_category(ticket["issue"])

    if not ai_mode:
        print(f'Suggested Priority: {suggested_priority}')
        print(f'Category: {category}')
        action = get_action(ticket["priority"])
        print(f'Action: {action}')
        print('-------------------------')
        return None

    print(f'Rule-based Category: {category}')
    print(f'Rule-based Suggested Priority: {suggested_priority}')
    ai_result = analyze_ticket(ticket["issue"])
    if ai_result is None:
        logging.warning("AI analysis unavailable; using rule-based fallback")
        print('AI Category: Unavailable')
        print('AI Suggested Priority: Unavailable')
        print('Analysis Source: Rule-based fallback')
        print('AI and rule-based results disagree: Not applicable')
        final_category = category
        final_priority = suggested_priority
        if ticket["priority"] == "High" and suggested_priority != "High":
            logging.warning(
                "Ticket %s: Preserving original High priority over lower "
                "rule-based suggestion %s",
                ticket["id"],
                suggested_priority,
            )
            final_priority = ticket["priority"]
        analysis_succeeded = False
        disagrees = False
    else:
        ai_category = ai_result["category"]
        ai_priority = ai_result["priority"]
        disagrees = (
            ai_category != category or ai_priority != suggested_priority
        )
        print(f'AI Category: {ai_category}')
        print(f'AI Suggested Priority: {ai_priority}')
        print('Analysis Source: AI')
        print(f'AI and rule-based results disagree: {"Yes" if disagrees else "No"}')
        final_category = ai_category
        final_priority = ai_priority
        analysis_succeeded = True

    print(f'Final Category: {final_category}')
    print(f'Final Suggested Priority: {final_priority}')
    action = get_action(final_priority)
    print(f'Recommended Action: {action}')
    print('-------------------------')
    return analysis_succeeded, disagrees


def display_summary(tickets, ai_metrics=None):
    high_count = 0
    medium_count = 0
    low_count = 0
    mismatch_count = 0
    for ticket in tickets:
        if ticket["priority"] == "High":
            high_count += 1
        elif ticket["priority"] == "Medium":
            medium_count += 1
        elif ticket["priority"] == "Low":
            low_count += 1

        if get_priority(ticket["issue"]) != ticket["priority"]:
            mismatch_count += 1
    if len(tickets) > 0:
        rate = (mismatch_count / len(tickets)) * 100
    else:
        rate = 0.0

    print("--- Ticket Summary ---")
    print(f'Total tickets: {len(tickets)}')
    print(f'High priority: {high_count}')
    print(f'Medium priority: {medium_count}')
    print(f'Low priority: {low_count}')
    print(f'Priority mismatches: {mismatch_count}')
    print(f'Mismatch rate: {rate:.1f}%')
    if ai_metrics is not None:
        print(f'Successful AI analyses: {ai_metrics["successful"]}')
        print(f'Rule-based fallbacks: {ai_metrics["fallback"]}')
        print(
            'Disagreements among successful AI analyses: '
            f'{ai_metrics["disagreements"]}'
        )
    print('----------------------')


def main(ai_mode=False) -> int:
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    try:
        with TICKETS_FILE.open("r", encoding="utf-8") as file:
            tickets = json.load(file)
            logging.info("Tickets loaded successfully")
    except FileNotFoundError:
        print("Error: tickets.json file not found", file=sys.stderr)
        logging.error("tickets.json file not found")
        return 1
    except OSError as error:
        print("Error: Unable to read tickets.json", file=sys.stderr)
        logging.error("Unable to read tickets.json: %s", error)
        return 1
    except UnicodeDecodeError:
        print("Error: tickets.json is not valid UTF-8", file=sys.stderr)
        logging.error("tickets.json is not valid UTF-8")
        return 1
    except json.JSONDecodeError:
        print("Error: Invalid JSON format", file=sys.stderr)
        logging.error("Invalid JSON format")
        return 1

    if not isinstance(tickets, list):
        print("Error: Expected a list of tickets", file=sys.stderr)
        logging.error("Expected a list of tickets")
        return 1
    
    valid_tickets = []
    ai_metrics = {"successful": 0, "fallback": 0, "disagreements": 0}

    for position, ticket in enumerate(tickets, start=1):
        if validate_ticket(ticket):
            valid_tickets.append(ticket)
            result = display_ticket(ticket, ai_mode=ai_mode)
            if ai_mode:
                analysis_succeeded, disagrees = result
                if analysis_succeeded:
                    ai_metrics["successful"] += 1
                    if disagrees:
                        ai_metrics["disagreements"] += 1
                else:
                    ai_metrics["fallback"] += 1
        else:
            logging.warning("Invalid ticket skipped at position %s", position)
    
    display_summary(valid_tickets, ai_metrics if ai_mode else None)
    return 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Analyze service desk tickets")
    parser.add_argument(
        "--ai",
        action="store_true",
        help="include Gemini AI analysis",
    )
    return parser.parse_args(argv)

if __name__ == "__main__":
    raise SystemExit(main(ai_mode=parse_args().ai))
    
    
   


