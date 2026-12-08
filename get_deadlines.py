import os
import sys
import requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from token_database import init_db, save_user_token, get_user_token, delete_user_token

BASE_URL = "https://scele.cs.ui.ac.id"
WS_URL = f"{BASE_URL}/webservice/rest/server.php"
SESSION_FILE = ".session"

session = requests.Session()

# ANSI terminal colors
RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
RESET = "\033[0m"

def call_moodle(token: str, wsfunction: str, extra_params: dict | None = None) -> dict:
    params = {
        "wstoken": token,
        "wsfunction": wsfunction,
        "moodlewsrestformat": "json"
    }
    if extra_params:
        params.update(extra_params)

    data = session.get(WS_URL, params=params).json()
    if isinstance(data, dict) and "exception" in data:
        raise Exception(f"Moodle API Error: {data.get('message')}")
    return data

def get_moodle_user_info(token: str) -> dict:
    info = call_moodle(token, "core_webservice_get_site_info")
    return {
        "user_id": str(info.get("userid")),
        "username": info.get("username"),
        "fullname": info.get("fullname")
    }

def get_user_deadlines(user_token: str, max_overdue_days: int = 14) -> tuple[list, list]:
    print("Fetching assignments...", end="\r")
    data = call_moodle(user_token, "mod_assign_get_assignments")
    cutoff_timestamp = int((datetime.now(timezone.utc) - timedelta(days=max_overdue_days)).timestamp())

    # 1. Gather all valid assignments first
    candidates = []
    for course in data.get("courses", []):
        course_name = course.get("fullname")
        for assign in course.get("assignments", []):
            due_timestamp = assign.get("duedate", 0)
            if due_timestamp == 0 or due_timestamp < cutoff_timestamp:
                continue
            candidates.append({
                "id": assign.get("id"),
                "course": course_name,
                "title": assign.get("name"),
                "timestamp": due_timestamp
            })

    # 2. Helper to check one assignment's submission status
    def check_status(task: dict) -> dict:
        status_data = call_moodle(user_token, "mod_assign_get_submission_status", {
            "assignid": task["id"]
        })
        task["status"] = (
            status_data.get("lastattempt", {})
            .get("submission", {})
            .get("status", "new")
        )
        return task

    # 3. Fetch all submission statuses concurrently (up to 10 at once)
    completed, unfinished = [], []
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(check_status, candidates))

    for task in results:
        if task["status"] == "submitted":
            completed.append(task)
        else:
            unfinished.append(task)

    completed.sort(key=lambda x: x["timestamp"])
    unfinished.sort(key=lambda x: x["timestamp"])
    return completed, unfinished

def format_wib_and_countdown(timestamp: int) -> tuple[str, str, bool]:
    tz = ZoneInfo("Asia/Jakarta")
    now = datetime.now(tz)
    due_dt = datetime.fromtimestamp(timestamp, tz=tz)
    date_str = due_dt.strftime("%a, %d %b %Y - %H:%M WIB")

    diff = due_dt - now
    total_seconds = int(diff.total_seconds())
    is_overdue = total_seconds < 0
    abs_seconds = abs(total_seconds)

    days = abs_seconds // 86400
    hours = (abs_seconds % 86400) // 3600
    minutes = (abs_seconds % 3600) // 60

    if days > 0:
        time_part = f"{days}d {hours}h"
    elif hours > 0:
        time_part = f"{hours}h {minutes}m"
    else:
        time_part = f"{minutes}m"

    countdown = f"OVERDUE by {time_part}" if is_overdue else f"due in {time_part}"
    return date_str, countdown, is_overdue

def get_active_session() -> str | None:
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r") as f:
            return f.read().strip()
    return None

def set_active_session(user_id: str):
    with open(SESSION_FILE, "w") as f:
        f.write(user_id)

def clear_active_session():
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)

if __name__ == "__main__":
    init_db()

    if "--logout" in sys.argv:
        clear_active_session()
        print("Logged out. Run again to sign in as another user.")
        sys.exit(0)

    current_user_id = get_active_session()
    token = get_user_token(current_user_id) if current_user_id else None

    if not token:
        print("Find your token in Moodle: Profile > Preferences > Security keys")
        token = input("Paste your Moodle Security Key: ").strip()

        user_info = get_moodle_user_info(token)
        current_user_id = user_info["user_id"]

        save_user_token(current_user_id, token)
        set_active_session(current_user_id)
        print(f"Logged in as {user_info['fullname']}.")

    try:
        completed, unfinished = get_user_deadlines(token)

        print(f"\n=== UNFINISHED ASSIGNMENTS ({len(unfinished)}) ===")
        if not unfinished:
            print("No unfinished assignments!")
        for item in unfinished:
            due_str, countdown, is_overdue = format_wib_and_countdown(item["timestamp"])
            status_tag = " [DRAFT]" if item["status"] == "draft" else ""
            line = f"• [{due_str}] ({countdown}) {item['course']} — {item['title']}{status_tag}"

            if is_overdue:
                print(f"{RED}{line}{RESET}")
            elif "due in 0d" in countdown or "due in 1d" in countdown or "due in " in countdown and "d" not in countdown:
                print(f"{YELLOW}{line}{RESET}")
            else:
                print(line)

        print(f"\n=== COMPLETED ASSIGNMENTS ({len(completed)}) ===")
        if not completed:
            print("No completed assignments in this window.")
        for item in completed:
            due_str, _, _ = format_wib_and_countdown(item["timestamp"])
            print(f"{GREEN}✓ [{due_str}] {item['course']} — {item['title']}{RESET}")

        choice = input("\nPress [L] to log out, or [Enter] to exit: ").strip().lower()
        if choice == "l":
            clear_active_session()
            print("Logged out successfully.")

    except Exception as e:
        if "invalidtoken" in str(e).lower():
            if current_user_id:
                delete_user_token(current_user_id)
            clear_active_session()
            print("Session expired. Please run again to log in.")
        else:
            raise
