# Moodle Deadline Tracker

A lightweight Python CLI tool that fetches personal Moodle assignment deadlines via the Moodle REST Web Services API, separates unfinished and completed tasks, and highlights overdue/urgent work.

## Features
- **SSO-Compatible Authentication:** Uses Moodle Mobile security tokens (`wstoken`), bypassing interactive university SSO login screens.
- **Encrypted Multi-User Storage:** Encrypts user API tokens at rest using `Fernet` symmetric encryption and stores them locally in SQLite (`users.db`).
- **Session Persistence:** Automatically remembers the active user via `.session` and allows switching accounts cleanly.
- **Fast Concurrent Fetching:** Checks submission statuses across courses in parallel using `ThreadPoolExecutor` and persistent HTTP sessions.
- **Color-Coded Countdowns:** Highlights overdue tasks in red, tasks due within 48 hours in yellow, and completed tasks in green.

---

## Project Structure

```text
├── get_deadlines.py             # Core CLI application and Moodle API logic
├── token_database.py               # Encrypted SQLite token storage module
├── requirements.txt    # Python dependencies
├── .env.example        # Template for environment variables
└── .gitignore          # Excludes .venv, .env, users.db, and .session
```

---

## Setup Instructions

### 1. Clone the Repository & Create a Virtual Environment

**Windows (PowerShell):**
```powershell
git clone https://github.com/liaaway1/ddp1-lab-git.git
cd ddp-lab-git
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

**macOS / Linux:**
```bash
git clone https://github.com/liaaway1/ddp1-lab-git.git
cd ddp1-lab-git
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 2. Generate Your Encryption Key
Create a `.env` file in the project root directory (you can copy `.env.example` and rename it to `.env`) and generate a `Fernet` secret key:

**Windows (PowerShell):**
```powershell
.venv\Scripts\python -c "from cryptography.fernet import Fernet; print('MOODLE_SECRET_KEY=' + Fernet.generate_key().decode())" > .env
```

**macOS / Linux:**
```bash
.venv/bin/python -c "from cryptography.fernet import Fernet; print('MOODLE_SECRET_KEY=' + Fernet.generate_key().decode())" > .env
```

### 3. (If Prompted)Copy Your Moodle Security Token Into The Terminal
1. Log in to your Moodle account in a web browser.
2. Click your profile icon and go to **Preferences** > **Security keys**.
3. Copy the token listed next to **Moodle mobile web service**.

---

## Usage

Run the application using your virtual environment's Python interpreter:

**Windows (PowerShell):**
```powershell
.venv\Scripts\python get_deadlines.py
```

**macOS / Linux:**
```bash
.venv/bin/python get_deadlines.py
```

- **First Run:** If prompted, paste your Moodle Security Key when prompted. The script verifies your account, encrypts your token into `users.db`, and saves your session.
- **Subsequent Runs:** Your deadlines load automatically without re-entering your token.
- **Log Out / Switch Accounts:** Press `L` when prompted at the end of the output, or run:
  ```powershell
  .venv\Scripts\python get_deadlines.py --logout
  ```

---

## Security Notes
- Never commit `.env`, `users.db`, or `.session` to version control.
- If your institution rotates mobile security tokens periodically, log out and paste your refreshed key from Moodle Preferences.
