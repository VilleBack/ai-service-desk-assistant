import json
import logging
from pathlib import Path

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

def display_ticket(ticket):
    print(f'Ticket ID: {ticket["id"]}')
    print(f'Issue: {ticket["issue"]}')
    print(f'Priority: {ticket["priority"]}')
    suggested_priority = get_priority(ticket["issue"])
    print(f'Suggested Priority: {suggested_priority}')
    if suggested_priority != ticket["priority"]:
        logging.warning(f'Ticket {ticket["id"]}: Original priority {ticket["priority"]}, suggested priority {suggested_priority}')
    category = get_category(ticket["issue"])
    print(f'Category: {category}')
    action = get_action(ticket["priority"])
    print(f'Action: {action}')
    print('-------------------------')

def display_summary(tickets):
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
    print('----------------------')

def main():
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
        print("Error: tickets.json file not found")
        logging.error("tickets.json file not found")
        return
    except OSError as error:
        print("Error: Unable to read tickets.json")
        logging.error("Unable to read tickets.json: %s", error)
        return
    except UnicodeDecodeError:
        print("Error: tickets.json is not valid UTF-8")
        logging.error("tickets.json is not valid UTF-8")
        return
    except json.JSONDecodeError:
        print("Error: Invalid JSON format")
        logging.error("Invalid JSON format")
        return

    if not isinstance(tickets, list):
        print("Error: Expected a list of tickets")
        logging.error("Expected a list of tickets")
        return
    
    valid_tickets = []

    for position, ticket in enumerate(tickets, start=1):
        if validate_ticket(ticket):
            valid_tickets.append(ticket)
            display_ticket(ticket)
        else:
            logging.warning("Invalid ticket skipped at position %s", position)
    
    display_summary(valid_tickets)

if __name__ == "__main__":
    main()
    
    
   


