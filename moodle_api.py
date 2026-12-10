"""
Logika utama. File ini mamanggil fungsi-fungsi dari Moodle Web Services
"""

import requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

# Konstanta untuk interaksi dengan Moodle
BASE_URL = "https://scele.cs.ui.ac.id"
LOGIN_URL = f"{BASE_URL}/login/token.php"
WS_URL = f"{BASE_URL}/webservice/rest/server.php"

session = requests.Session()

# Mengambil input username & password dan mengambil token dari response URL
def login_and_get_token(username: str, password: str) -> str:
    payload = {
        "username": username,
        "password": password,
        "service": "moodle_mobile_app"
    }
    res = session.post(LOGIN_URL, data=payload).json()
    if "token" in res:
        return res["token"]
    raise Exception(res.get("error", "Invalid username or password."))

# Memanggil fungsi Moodle web services
def call_moodle(token: str, wsfunction: str, extra_params: dict | None = None) -> dict:
    params = {
        "wstoken": token,
        "wsfunction": wsfunction,
        "moodlewsrestformat": "json"
    }
    if extra_params:
        params.update(extra_params)

    data = session.get(WS_URL, params=params).json() # Mengambil output dari fungsi Moodle web services yang dilakukan
    if isinstance(data, dict) and "exception" in data:
        raise Exception(f"Moodle API Error: {data.get('message')}")
    return data

# Mengambil data user via Moodle web services
def get_moodle_user_info(token: str) -> dict:
    info = call_moodle(token, "core_webservice_get_site_info")
    return {
        "user_id": str(info.get("userid")),
        "username": info.get("username"),
        "fullname": info.get("fullname")
    }

# Mengambil deadline tugas dan mengsortirnya
def get_user_deadlines(user_token: str, max_overdue_days: int = 14) -> tuple[list, list]:
    data = call_moodle(user_token, "mod_assign_get_assignments")
    cutoff_timestamp = int((datetime.now(timezone.utc) - timedelta(days=max_overdue_days)).timestamp())

    # Menggabungkan semua tugas yang memiliki tenggat, dan belum lewat 14 hari pada satu list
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

    # Membedakan tugas selesai dan belum selesai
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

    completed, unfinished = [], []
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(check_status, candidates)) # Melakukan request API 10 kali per requestnya biar output lebih cepat

    for task in results:
        if task["status"] == "submitted":
            completed.append(task)
        else:
            unfinished.append(task)

    completed.sort(key=lambda x: x["timestamp"])
    unfinished.sort(key=lambda x: x["timestamp"])
    return completed, unfinished # Mengembalikan list tugas selesai/belum selesai, disortir berdasarkan tanggal/waktu tenggat 

# Mengformat hari|tanggal|waktu dalam waktu WIB, dan kalkulasi sisa waktu dari tenggat
def format_wib_and_countdown(timestamp: int) -> tuple[str, str, str]:
    tz = ZoneInfo("Asia/Jakarta")
    now = datetime.now(tz)
    due_dt = datetime.fromtimestamp(timestamp, tz=tz)
    date_str = due_dt.strftime("%a, %d %b %Y • %H:%M WIB")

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

    if is_overdue:
        return date_str, f"OVERDUE ({time_part})", "overdue"
    elif total_seconds <= 48 * 3600:
        return date_str, f"Due in {time_part}", "urgent"
    else:
        return date_str, f"Due in {time_part}", "normal"
