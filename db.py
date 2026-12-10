"""
Database utk menyimpan data user, biar setiap 
penggunaan program tidak selalu perlu login lagi
"""


import os
import sqlite3
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

SECRET_KEY = os.environ.get("MOODLE_SECRET_KEY") # Ambil Fernet key dari environment
if not SECRET_KEY:
    raise RuntimeError("MOODLE_SECRET_KEY environment variable is missing.")

cipher = Fernet(SECRET_KEY.encode()) # Membuat objek class Fernet dengan key dari environment
DB_PATH = "users.db"

def init_db(): # Bikin database buat ngestore user dan tokennya
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_tokens (
                app_user_id TEXT PRIMARY KEY,
                encrypted_token BLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

def save_user_token(app_user_id: str, raw_moodle_token: str): # Masukkin data user ke database
    encrypted = cipher.encrypt(raw_moodle_token.encode("utf-8")) # Enkripsi token biar aman
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO user_tokens (app_user_id, encrypted_token, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(app_user_id) DO UPDATE SET
                encrypted_token = excluded.encrypted_token,
                updated_at = CURRENT_TIMESTAMP
        """, (app_user_id, encrypted))

def get_user_token(app_user_id: str) -> str | None: # Dekripsi token dari user aktif biar dapat digunakan main.py
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT encrypted_token FROM user_tokens WHERE app_user_id = ?",
            (app_user_id,)
        ).fetchone()
    if not row: # Kalo database tidak memiliki token
        return None
    return cipher.decrypt(row[0]).decode("utf-8")

def delete_user_token(app_user_id: str): # Wipe database, dipanggil jika token sudah expired
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM user_tokens WHERE app_user_id = ?", (app_user_id,))
