import os
import sqlite3
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

# Load the master key from your environment variables
SECRET_KEY = os.environ.get("MOODLE_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("MOODLE_SECRET_KEY environment variable is missing.")

cipher = Fernet(SECRET_KEY.encode())
DB_PATH = "users.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_tokens (
                app_user_id TEXT PRIMARY KEY,
                encrypted_token BLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

def save_user_token(app_user_id: str, raw_moodle_token: str):
    encrypted = cipher.encrypt(raw_moodle_token.encode("utf-8"))
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO user_tokens (app_user_id, encrypted_token, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(app_user_id) DO UPDATE SET
                encrypted_token = excluded.encrypted_token,
                updated_at = CURRENT_TIMESTAMP
        """, (app_user_id, encrypted))

def get_user_token(app_user_id: str) -> str | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT encrypted_token FROM user_tokens WHERE app_user_id = ?",
            (app_user_id,)
        ).fetchone()
    if not row:
        return None
    return cipher.decrypt(row[0]).decode("utf-8")

def delete_user_token(app_user_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM user_tokens WHERE app_user_id = ?", (app_user_id,))
