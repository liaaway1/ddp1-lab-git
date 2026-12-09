import os
import sys
import subprocess
from pathlib import Path

def main():
    root = Path(__file__).parent.resolve()
    venv_dir = root / ".venv"
    req_file = root / "requirements.txt"
    env_file = root / ".env"

    # Determine OS-specific paths inside .venv
    if os.name == "nt":  # Windows
        venv_python = venv_dir / "Scripts" / "python.exe"
    else:  # macOS / Linux
        venv_python = venv_dir / "bin" / "python"

    # 1. Create virtual environment if missing
    if not venv_dir.exists():
        print("[1/3] Creating virtual environment (.venv)...")
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    else:
        print("[1/3] Virtual environment (.venv) already exists.")

    # 2. Install packages from requirements.txt
    if req_file.exists():
        print("[2/3] Installing dependencies from requirements.txt...")
        subprocess.run([str(venv_python), "-m", "pip", "install", "--upgrade", "pip"], check=True)
        subprocess.run([str(venv_python), "-m", "pip", "install", "-r", str(req_file)], check=True)
    else:
        print("[2/3] Warning: requirements.txt not found. Skipping package install.")

    # 3. Generate .env with a unique Fernet encryption key if missing
    if not env_file.exists():
        print("[3/3] Generating .env with a new MOODLE_SECRET_KEY...")
        key_cmd = "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
        result = subprocess.run([str(venv_python), "-c", key_cmd], capture_output=True, text=True, check=True)
        secret_key = result.stdout.strip()
        env_file.write_text(f"MOODLE_SECRET_KEY={secret_key}\n", encoding="utf-8")
    else:
        print("[3/3] .env file already exists. Keeping existing encryption key.")

    print("\nSetup complete! Launch the app using:")
    if os.name == "nt":
        print(r"  .venv\Scripts\python main.py")
    else:
        print("  .venv/bin/python main.py")

if __name__ == "__main__":
    main()
