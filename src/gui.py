from pathlib import Path
import zipfile
import json
import sys
import re
import threading
import queue
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

try:
    import webview

    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False

try:
    from lxml import html as lxml_html

    HAS_LXML = True
except ImportError:
    HAS_LXML = False


def resource_path(relative_path):
    try:
        base_path = Path(sys._MEIPASS)
    except Exception:
        base_path = Path.cwd()
    return str(base_path / relative_path)


def determine_icon():
    if sys.platform == "win32":
        return resource_path("icons/icon.ico")
    elif sys.platform == "darwin":
        return resource_path("icons/icon.icns")
    else:
        return resource_path("resources/app/icon.png")


def determine_gui_icon():
    if sys.platform == "win32":
        return resource_path("icons/gui/icon.ico")
    else:
        return resource_path("icons/gui/icon.png")


def ensure_index_html(log):
    root = Path.cwd()
    main_dir = root / "resources" / "app"
    index_file = main_dir / "index.html"

    if index_file.exists():
        return True

    html_files = sorted(main_dir.glob("*.html"))
    if not html_files:
        log("Error: No HTML file found in resources/app directory.")
        return False

    source_file = html_files[0]
    try:
        source_file.rename(index_file)
        log(f"Renamed '{source_file.name}' to 'index.html'.")
        return True
    except OSError as e:
        log(f"Error: Could not rename '{source_file.name}' to 'index.html': {e}")
        return False


def extract_title_from_html(html_file):
    if not HAS_LXML:
        content = Path(html_file).read_text(encoding="utf-8")
        m = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
        return m.group(1).strip() if m else None

    with open(html_file, "r", encoding="utf-8") as f:
        content = f.read()
    tree = lxml_html.fromstring(content)
    title_elements = tree.xpath("//title/text()")
    if not title_elements:
        return None
    return title_elements[0].strip()


def sanitize_name(title):
    name = re.sub(r"[^\-a-zA-Z ]", "", title)
    name = name.strip()
    name = name.replace(" ", "-")
    return name.lower()


def preview_game(name_game, log):
    if not HAS_WEBVIEW:
        log("Error: 'webview' module not installed. Run: pip install pywebview")
        return

    html_file = resource_path("resources/app/index.html")
    icon_app = determine_icon()

    width, height = 482, 440

    try:
        screen = webview.screens[0]
        x = (screen.width - width) // 2
        y = (screen.height - height) // 2
    except Exception:
        x, y = None, None

    log(f"Launching preview window: {name_game}")
    webview.create_window(name_game, html_file, width=width, height=height, x=x, y=y)
    webview.start(icon=icon_app, http_server=True)
    log("Preview window closed.")


def run_build(log):
    log("Starting build...")
    if sys.platform == "win32":
        proc = subprocess.run(["build.bat"], shell=True, capture_output=True, text=True)
    else:
        proc = subprocess.run(["build.sh"], capture_output=True, text=True)

    if proc.stdout:
        log(proc.stdout.strip())
    if proc.stderr:
        log(proc.stderr.strip())

    if proc.returncode == 0:
        log("Build finished successfully.")
    else:
        log(f"Build failed with exit code {proc.returncode}.")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Turbowarp Packager Lite Revival")
        self.geometry("520x520")
        self.minsize(460, 460)
        self.configure(bg="#f4f4f4")

        try:
            icon_path = determine_gui_icon()
            if Path(icon_path).exists() and sys.platform == "win32":
                self.iconbitmap(icon_path)
            elif Path(icon_path).exists():
                self.iconphoto(True, tk.PhotoImage(file=icon_path))
        except Exception:
            pass

        self._log_queue = queue.Queue()
        self._worker = None
        self._build_ui()
        self._poll_log()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        zip_frame = tk.Frame(self, bg="#f4f4f4")
        zip_frame.pack(fill="x", **pad)

        tk.Label(
            zip_frame, text="Zip file:", bg="#f4f4f4", font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        row = tk.Frame(zip_frame, bg="#f4f4f4")
        row.pack(fill="x", pady=(4, 0))

        self.zip_var = tk.StringVar()
        self.zip_entry = ttk.Entry(
            row, textvariable=self.zip_var, font=("Segoe UI", 10)
        )
        self.zip_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.browse_btn = ttk.Button(row, text="Browse", command=self._browse_zip)
        self.browse_btn.pack(side="right")

        btn_frame = tk.Frame(self, bg="#f4f4f4")
        btn_frame.pack(fill="x", **pad)

        self.test_btn = ttk.Button(btn_frame, text="Test", command=self._on_test)
        self.test_btn.pack(side="left", expand=True, fill="x", padx=(0, 6), ipady=6)

        self.compile_btn = ttk.Button(
            btn_frame, text="Compile", command=self._on_compile
        )
        self.compile_btn.pack(side="right", expand=True, fill="x", padx=(6, 0), ipady=6)

        log_frame = tk.Frame(self, bg="#f4f4f4")
        log_frame.pack(fill="both", expand=True, **pad)

        tk.Label(
            log_frame, text="Output", bg="#f4f4f4", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")

        self.log_box = scrolledtext.ScrolledText(
            log_frame,
            height=10,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
            bg="#ffffff",
            relief="sunken",
            bd=1,
        )
        self.log_box.pack(fill="both", expand=True, pady=(4, 0))

    def log(self, msg):
        self._log_queue.put(str(msg))

    def _poll_log(self):
        try:
            while True:
                msg = self._log_queue.get_nowait()
                self.log_box.configure(state="normal")
                self.log_box.insert("end", msg + "\n")
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._poll_log)

    def _browse_zip(self):
        path = filedialog.askopenfilename(
            title="Select project zip",
            filetypes=[("Zip archive", "*.zip"), ("All files", "*.*")],
        )
        if path:
            self.zip_var.set(path)

    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        for w in (self.test_btn, self.compile_btn, self.browse_btn, self.zip_entry):
            try:
                w.configure(state=state)
            except tk.TclError:
                pass
        self.config(cursor="watch" if busy else "")

    def _run_worker(self, target, *args):
        if self._worker and self._worker.is_alive():
            self.log("A task is already running, please wait...")
            return
        self._set_busy(True)

        def wrapper():
            try:
                target(*args)
            except Exception as e:
                self.log(f"Unexpected error: {e}")
            finally:
                self.after(0, lambda: self._set_busy(False))

        self._worker = threading.Thread(target=wrapper, daemon=True)
        self._worker.start()

    def _prepare_project(self):
        pa = Path("resources/app/assets")

        if pa.exists():
            self.log("The project assets exists, ignoring zip input.")
        else:
            zip_input = self.zip_var.get().strip()
            if not zip_input:
                self.log("Error: The zip file path is invalid.")
                return False, None
            if not Path(zip_input).exists():
                self.log(f"Error: File not found: {zip_input}")
                return False, None

            self.log(f"Extracting '{zip_input}' to resources/app")
            try:
                with zipfile.ZipFile(zip_input) as zip_file:
                    zip_file.extractall("resources/app")
            except (zipfile.BadZipFile, OSError) as e:
                self.log(f"Error extracting zip: {e}")
                return False, None
            self.log("Extraction complete.")

        if not ensure_index_html(self.log):
            return False, None

        html_file = resource_path("resources/app/index.html")

        title = extract_title_from_html(html_file)
        if not title:
            self.log("Error: Could not find a <title> in index.html")
            return False, None

        project_name = sanitize_name(title)
        if not project_name:
            self.log("Error: Project name is empty after sanitization.")
            return False, None

        Path("temp").mkdir(exist_ok=True)
        name_app = resource_path("temp/name-project.txt")
        name_app_alt = resource_path("temp/name-project-page.txt")

        with open(name_app, "w", encoding="utf-8") as f:
            f.write(project_name)
        with open(name_app_alt, "w", encoding="utf-8") as f:
            f.write(title)

        data = {"name": title, "version": "1.0.0"}
        Path("resources/app").mkdir(parents=True, exist_ok=True)
        with open("resources/app/package.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

        self.log(f"Project name: {title}")
        return True, title

    def _on_test(self):
        def task():
            ok, title_alt = self._prepare_project()
            if ok:
                self.after(0, lambda: self._launch_preview(title_alt))
            else:
                self.after(0, lambda: self._set_busy(False))

        if self._worker and self._worker.is_alive():
            self.log("A task is already running, please wait...")
            return
        self._set_busy(True)

        def wrapper():
            try:
                task()
            except Exception as e:
                self.log(f"Unexpected error: {e}")
                self.after(0, lambda: self._set_busy(False))

        self._worker = threading.Thread(target=wrapper, daemon=True)
        self._worker.start()

    def _launch_preview(self, name_game):
        self.log("Launching preview...")
        try:
            preview_game(name_game, self.log)
        except Exception as e:
            self.log(f"Preview error: {e}")
        finally:
            self._set_busy(False)

    def _on_compile(self):
        def task():
            ok, _ = self._prepare_project()
            if ok:
                run_build(self.log)

        self._run_worker(task)


if __name__ == "__main__":
    App().mainloop()
