# Moodle Deadline Tracker

A lightweight desktop GUI application built with Python and Tkinter that fetches your personal Moodle assignment deadlines, separates unfinished and completed tasks, highlights overdue or urgent work, and converts due dates to **WIB (Asia/Jakarta)**.

## Features
- **Desktop GUI:** Clean tabbed interface showing **Unfinished** and **Completed** assignments with color-coded urgency rows (red for overdue, yellow for due within 48 hours, green for completed).
- **Direct Moodle Login:** Sign in with your Moodle username and password—no manual API token copying required.
- **Encrypted Multi-User Storage:** Encrypts user session tokens at rest using `Fernet` symmetric encryption and stores them locally in SQLite (`users.db`).
- **Session Persistence:** Automatically remembers your active session via `.session` and lets you switch accounts cleanly with a **Log Out** button.
- **Automated Setup:** Includes `setup.py` so anyone can create the virtual environment, install dependencies, and generate an encryption key in one command.

---

## Project Structure

```text
├── main.py             # Tkinter desktop GUI application
├── moodle_api.py       # Moodle REST API & WIB timezone/countdown helpers
├── db.py               # Encrypted SQLite token storage module
├── setup.py            # Automated environment & encryption key setup script
├── requirements.txt    # Python dependencies
├── .env.example        # Template for environment variables
└── .gitignore          # Excludes .venv, .env, users.db, and .session
```

---

## Quick Setup & Usage

### Prerequisites
- **Python 3.10 or newer** installed on your computer.

### 1. Clone the Repository
```bash
git clone https://github.com/liaaway1/ddp1-lab-git.git
cd ddp-lab-git
```

### 2. Run the Automated Setup
Run `setup.py` once from your project root folder. It automatically creates `.venv`, installs all dependencies from `requirements.txt`, and generates a unique `MOODLE_SECRET_KEY` inside `.env`:

**Windows (PowerShell / CMD):**
```powershell
python setup.py
```

**macOS / Linux:**
```bash
python3 setup.py
```

---

## Launching the App

Run `main.py` from your project root folder using your virtual environment's Python interpreter:

**Windows (PowerShell / CMD):**
```powershell
.venv\Scripts\python main.py
```

**macOS / Linux:**
```bash
.venv/bin/python main.py
```

### Using the App
- **First Launch:** Enter your Moodle username and password and click **Log In**. Your session token is encrypted and stored locally so you won't need to sign in again next time.
- **Refresh:** Click **Refresh** in the top-right corner to sync the latest deadlines and submission statuses.
- **Switch Accounts:** Click **Log Out** to clear your active session and sign in as another user.

---

## Security Notes
- Never commit `.env`, `users.db`, or `.session` to version control—`.gitignore` excludes them automatically.
- Your plain-text password is never saved; it is exchanged once for an encrypted Moodle mobile service token.
