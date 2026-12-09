import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from zoneinfo import ZoneInfo

# Reuse logika dari script CLI kamu (blok __main__ nggak ikut jalan saat di-import)
from get_deadlines import (
    get_moodle_user_info,
    get_user_deadlines,
    format_wib_and_countdown,
    get_active_session,
    set_active_session,
    clear_active_session,
)
from token_database import init_db, save_user_token, get_user_token, delete_user_token

COLUMNS = ("deadline", "countdown", "course", "title", "status")
HEADINGS = {
    "deadline": "Deadline",
    "countdown": "Sisa Waktu",
    "course": "Mata Kuliah",
    "title": "Tugas",
    "status": "Status",
}
WIDTHS = {"deadline": 190, "countdown": 130, "course": 260, "title": 320, "status": 80}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        init_db()
        self.title("Luno - Deadline Tracker")
        self.geometry("1100x560")
        self.minsize(800, 400)

        self.user_id = None
        self.token = None
        self.completed, self.unfinished = [], []

        self.login_frame = self._build_login()
        self.main_frame = self._build_main()

        self._start()
        self._tick()  # update countdown tiap menit tanpa request ke server

    # ---------- UI builders ----------
    def _build_login(self):
        f = ttk.Frame(self, padding=30)
        ttk.Label(f, text="Login SCELE", font=("", 16, "bold")).pack(pady=(40, 10))
        ttk.Label(
            f,
            text="Ambil token di Moodle: Profile > Preferences > Security keys",
        ).pack(pady=(0, 15))
        self.token_var = tk.StringVar()
        entry = ttk.Entry(f, textvariable=self.token_var, width=50, show="•")
        entry.pack(pady=5)
        entry.bind("<Return>", lambda e: self.do_login())
        self.login_btn = ttk.Button(f, text="Login", command=self.do_login)
        self.login_btn.pack(pady=10)
        self.login_status = ttk.Label(f, text="")
        self.login_status.pack()
        return f

    def _build_main(self):
        f = ttk.Frame(self, padding=10)

        top = ttk.Frame(f)
        top.pack(fill="x", pady=(0, 8))
        self.user_label = ttk.Label(top, text="", font=("", 11, "bold"))
        self.user_label.pack(side="left")
        ttk.Button(top, text="Logout", command=self.do_logout).pack(side="right")
        self.refresh_btn = ttk.Button(top, text="Refresh", command=self.refresh)
        self.refresh_btn.pack(side="right", padx=6)
        self.status_label = ttk.Label(top, text="")
        self.status_label.pack(side="right", padx=10)

        nb = ttk.Notebook(f)
        nb.pack(fill="both", expand=True)
        self.tree_unfinished = self._make_tree(nb)
        self.tree_completed = self._make_tree(nb)
        nb.add(self.tree_unfinished.master, text="Belum selesai")
        nb.add(self.tree_completed.master, text="Selesai")
        self.nb = nb
        return f

    def _make_tree(self, parent):
        wrap = ttk.Frame(parent)
        tree = ttk.Treeview(wrap, columns=COLUMNS, show="headings")
        for c in COLUMNS:
            tree.heading(c, text=HEADINGS[c])
            tree.column(c, width=WIDTHS[c], anchor="w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        tree.tag_configure("overdue", foreground="#d32f2f")
        tree.tag_configure("soon", foreground="#b26a00")
        tree.tag_configure("done", foreground="#2e7d32")
        return tree

    # ---------- Screen switching ----------
    def show_login(self, msg=""):
        self.main_frame.pack_forget()
        self.login_frame.pack(fill="both", expand=True)
        self.login_status.config(text=msg)
        self.login_btn.config(state="normal")
        self.token_var.set("")

    def show_main(self, fullname=""):
        self.login_frame.pack_forget()
        self.main_frame.pack(fill="both", expand=True)
        self.user_label.config(text=f"Halo, {fullname}" if fullname else "")

    # ---------- Background helper ----------
    def run_bg(self, fn, on_ok, on_err):
        """Jalankan fn di thread biar GUI nggak freeze, hasilnya dikirim balik ke main thread."""
        def worker():
            try:
                result = fn()
            except Exception as e:
                self.after(0, lambda: on_err(e))
            else:
                self.after(0, lambda: on_ok(result))
        threading.Thread(target=worker, daemon=True).start()

    # ---------- Actions ----------
    def _start(self):
        self.user_id = get_active_session()
        self.token = get_user_token(self.user_id) if self.user_id else None
        if self.token:
            self.show_main()
            self.refresh()
        else:
            self.show_login()

    def do_login(self):
        token = self.token_var.get().strip()
        if not token:
            return
        self.login_btn.config(state="disabled")
        self.login_status.config(text="Memeriksa token...")

        def ok(info):
            self.user_id = info["user_id"]
            self.token = token
            save_user_token(self.user_id, token)
            set_active_session(self.user_id)
            self.show_main(info["fullname"])
            self.refresh()

        def err(e):
            self.login_btn.config(state="normal")
            self.login_status.config(text=f"Login gagal: {e}")

        self.run_bg(lambda: get_moodle_user_info(token), ok, err)

    def do_logout(self):
        clear_active_session()
        self.user_id = self.token = None
        self.show_login("Logged out.")

    def refresh(self):
        if not self.token:
            return
        self.refresh_btn.config(state="disabled")
        self.status_label.config(text="Mengambil data...")

        def ok(result):
            self.completed, self.unfinished = result
            self.refresh_btn.config(state="normal")
            self.status_label.config(
                text=f"Update: {datetime.now(ZoneInfo('Asia/Jakarta')):%H:%M:%S}"
            )
            self.render()

        def err(e):
            self.refresh_btn.config(state="normal")
            self.status_label.config(text="")
            if "invalidtoken" in str(e).lower():
                if self.user_id:
                    delete_user_token(self.user_id)
                clear_active_session()
                self.show_login("Session expired. Silakan login lagi.")
            else:
                messagebox.showerror("Error", str(e))

        self.run_bg(lambda: get_user_deadlines(self.token), ok, err)

    # ---------- Rendering ----------
    def render(self):
        self.tree_unfinished.delete(*self.tree_unfinished.get_children())
        self.tree_completed.delete(*self.tree_completed.get_children())

        now = datetime.now().timestamp()
        for item in self.unfinished:
            due_str, countdown, is_overdue = format_wib_and_countdown(item["timestamp"])
            if is_overdue:
                tag = "overdue"
            elif item["timestamp"] - now < 86400:
                tag = "soon"
            else:
                tag = ""
            status = "Draft" if item["status"] == "draft" else "Belum"
            self.tree_unfinished.insert(
                "", "end",
                values=(due_str, countdown, item["course"], item["title"], status),
                tags=(tag,) if tag else (),
            )

        for item in self.completed:
            due_str, _, _ = format_wib_and_countdown(item["timestamp"])
            self.tree_completed.insert(
                "", "end",
                values=(due_str, "", item["course"], item["title"], "✓"),
                tags=("done",),
            )

        self.nb.tab(0, text=f"Belum selesai ({len(self.unfinished)})")
        self.nb.tab(1, text=f"Selesai ({len(self.completed)})")

    def _tick(self):
        if self.token and (self.unfinished or self.completed):
            self.render()
        self.after(60_000, self._tick)


if __name__ == "__main__":
    App().mainloop()
