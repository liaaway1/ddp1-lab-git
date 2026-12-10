"""
Melakukan fungsi dari db.py dan moodle_api.py pada saat-saat 
yang relevan untuk di-display. Merupakan interface untuk user
"""

import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from db import init_db, save_user_token, get_user_token, delete_user_token
from moodle_api import (
    login_and_get_token,
    get_moodle_user_info,
    get_user_deadlines,
    format_wib_and_countdown
)

SESSION_FILE = ".session"

# Objek Aplikasi, menyimpan semua fungsi aplikasi
class MoodleDeadlineApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Luno - Deadline Tracker")
        self.geometry("920x560")
        self.minsize(780, 460)

        # Ambil data user dan token mereka dari database
        init_db()
        self.current_user_id = self._get_active_session()
        self.token = get_user_token(self.current_user_id) if self.current_user_id else None

        self.container = ttk.Frame(self, padding=16)
        self.container.pack(fill="both", expand=True)

        # Display aplikasi jika user ditemukan; jika tidak, prompt user untuk login
        if self.token:
            self.show_dashboard()
        else:
            self.show_login()

    # Fungsi untuk menentukan user yang tokennya dipanggil(.session unik untuk setiap user)
    def _get_active_session(self) -> str | None:
        if os.path.exists(SESSION_FILE):
            with open(SESSION_FILE, "r") as f:
                return f.read().strip()
        return None

    # Fungsi untuk meng-assign user id, jika sebelumnya belum ada
    def _set_active_session(self, user_id: str):
        with open(SESSION_FILE, "w") as f:
            f.write(user_id)

    # Fungsi untuk wipe user id yang memiliki session expired, atau untuk logout
    def _clear_active_session(self):
        if os.path.exists(SESSION_FILE):
            os.remove(SESSION_FILE)

    # Clear window GUI, untuk mendisplay widget lain
    def _clear_container(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    # ---------------- LOGIN VIEW ----------------
    # Display untuk login
    def show_login(self):
        self._clear_container()

        card = ttk.Frame(self.container, padding=30)
        card.place(relx=0.5, rely=0.45, anchor="center")

        ttk.Label(card, text="Luno - Deadline Tracker", font=("Segoe UI", 18, "bold")).pack(pady=(0, 6))
        ttk.Label(card, text="Sign in with your SCeLE credentials", font=("Segoe UI", 10)).pack(pady=(0, 20))

        ttk.Label(card, text="Username").pack(anchor="w")
        self.username_entry = ttk.Entry(card, width=36, font=("Segoe UI", 10))
        self.username_entry.pack(pady=(2, 12))
        self.username_entry.focus()

        ttk.Label(card, text="Password").pack(anchor="w")
        self.password_entry = ttk.Entry(card, width=36, show="•", font=("Segoe UI", 10))
        self.password_entry.pack(pady=(2, 18))
        self.password_entry.bind("<Return>", lambda _: self.handle_login())

        self.login_btn = ttk.Button(card, text="Log In", command=self.handle_login, width=20)
        self.login_btn.pack()

        self.login_status = ttk.Label(card, text="", foreground="red")
        self.login_status.pack(pady=(12, 0))

    # Fungsi untuk verifikasi login
    def handle_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            self.login_status.config(text="Please enter both username and password.")
            return

        self.login_btn.config(state="disabled")
        self.login_status.config(text="Signing in...", foreground="#555")

        # Fungsi yang melakukan verifikasi username  & password untuk memperoleh token
        def worker():
            try:
                token = login_and_get_token(username, password)
                user_info = get_moodle_user_info(token)
                uid = user_info["user_id"]

                save_user_token(uid, token) # Save ke database
                self._set_active_session(uid) # Save ke .session

                self.current_user_id = uid
                self.token = token
                self.after(0, self.show_dashboard)
            except Exception as err: # Jika moodle_api tidak mengenal username/password
                self.after(0, lambda: self._on_login_error(str(err)))

        threading.Thread(target=worker, daemon=True).start() # Meng-run API call  moodle web services untuk login via thread beda

    # Hal yang di-display jika login tidak valid
    def _on_login_error(self, message: str):
        self.login_btn.config(state="normal")
        self.login_status.config(text=message, foreground="red")

    # ---------------- DASHBOARD VIEW ----------------
    # Display jika login sukses
    def show_dashboard(self):
        self._clear_container()

        # Top header bar
        header = ttk.Frame(self.container)
        header.pack(fill="x", pady=(0, 12))

        self.welcome_label = ttk.Label(header, text="Loading deadlines...", font=("Segoe UI", 14, "bold"))
        self.welcome_label.pack(side="left")

        ttk.Button(header, text="Log Out", command=self.handle_logout).pack(side="right", padx=(6, 0))
        self.refresh_btn = ttk.Button(header, text="Refresh", command=self.load_deadlines)
        self.refresh_btn.pack(side="right")

        # Notebook tabs for Unfinished vs Completed
        self.tabs = ttk.Notebook(self.container)
        self.tabs.pack(fill="both", expand=True)

        self.unfinished_tree = self._create_table(self.tabs, "Unfinished (0)")
        self.completed_tree = self._create_table(self.tabs, "Completed (0)")

        self.load_deadlines()

    # Tabel untuk men-display tugas dan tenggatnya
    def _create_table(self, parent: ttk.Notebook, tab_title: str) -> ttk.Treeview:
        frame = ttk.Frame(parent)
        parent.add(frame, text=tab_title)

        columns = ("due_date", "countdown", "course", "title", "status")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")

        tree.heading("due_date", text="Due Date (WIB)")
        tree.heading("countdown", text="Time Remaining")
        tree.heading("course", text="Course")
        tree.heading("title", text="Assignment")
        tree.heading("status", text="Status")

        tree.column("due_date", width=185, anchor="w")
        tree.column("countdown", width=130, anchor="center")
        tree.column("course", width=220, anchor="w")
        tree.column("title", width=260, anchor="w")
        tree.column("status", width=90, anchor="center")

        # Color tags for rows
        tree.tag_configure("overdue", background="#ffd6d6", foreground="#900")
        tree.tag_configure("urgent", background="#fff4cc", foreground="#7a5200")
        tree.tag_configure("normal", background="#ffffff", foreground="#111")
        tree.tag_configure("completed", background="#e6f7ea", foreground="#145a28")

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    # Men-display deadlines pada tabel
    def load_deadlines(self):
        token = self.token
        if not token:
            self.show_login()
            return

        self.refresh_btn.config(state="disabled")
        self.welcome_label.config(text="Syncing with SCeLE...")

        # Call moodle_api dan mengisi tabel
        def worker():
            try:
                user_info = get_moodle_user_info(token)
                completed, unfinished = get_user_deadlines(token)
                self.after(0, lambda: self._populate_tables(user_info["fullname"], completed, unfinished))
            except Exception as err: # Jika moodle_api mengalami error
                self.after(0, lambda: self._on_fetch_error(str(err)))

        threading.Thread(target=worker, daemon=True).start()


        threading.Thread(target=worker, daemon=True).start() # Sebenarnya unnecessary, tapi lebih cepat

    # Fungsi untuk mengisi tabel, dengan parameter dari moodle_api
    def _populate_tables(self, fullname: str, completed: list, unfinished: list):
        self.welcome_label.config(text=f"Deadlines for {fullname}")
        self.refresh_btn.config(state="normal")

        self.tabs.tab(0, text=f"Unfinished ({len(unfinished)})")
        self.tabs.tab(1, text=f"Completed ({len(completed)})")

        for row in self.unfinished_tree.get_children():
            self.unfinished_tree.delete(row)
        for row in self.completed_tree.get_children():
            self.completed_tree.delete(row)

        for item in unfinished:
            date_str, countdown, urgency = format_wib_and_countdown(item["timestamp"])
            status_label = "Draft" if item["status"] == "draft" else "Not Submitted"
            self.unfinished_tree.insert(
                "", "end",
                values=(date_str, countdown, item["course"], item["title"], status_label),
                tags=(urgency,)
            )

        for item in completed:
            date_str, _, _ = format_wib_and_countdown(item["timestamp"])
            self.completed_tree.insert(
                "", "end",
                values=(date_str, "Done", item["course"], item["title"], "Submitted"),
                tags=("completed",)
            )

    # Jika moodle_api mengalami error, biasanya karena token expired
    def _on_fetch_error(self, message: str):
        self.refresh_btn.config(state="normal")
        if "invalidtoken" in message.lower():
            if self.current_user_id:
                delete_user_token(self.current_user_id)
            self._clear_active_session()
            messagebox.showwarning("Session Expired", "Your token expired. Please log in again.")
            self.show_login()
        else:
            messagebox.showerror("Sync Error", message)

    # Fungsi untuk logout; mengwipe data .session, karena sudah tidak ada session aktif
    def handle_logout(self):
        self._clear_active_session()
        self.token = None
        self.current_user_id = None
        self.show_login()

if __name__ == "__main__":
    app = MoodleDeadlineApp()
    app.mainloop()
