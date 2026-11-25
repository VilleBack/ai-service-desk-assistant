from main import get_action, get_category, get_priority, validate_ticket

def test_high_priority():
    assert get_action("High") == "Escalate immediately"

def test_medium_priority():
    assert get_action("Medium") == "Assign to support team"

def test_low_priority():
    assert get_action("Low") == "Add to backlog"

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