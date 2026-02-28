import random
import re
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# ---------------------------
# Configuration
# ---------------------------
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
FLASHCARDS_FILE = DATA_DIR / "flashcards.txt"
SETTINGS_FILE = DATA_DIR / "settings.txt"
SAVED_BG_FILE = DATA_DIR / "saved_setting.txt"
MARKED_FILE = DATA_DIR / "marked_flashcards.txt"
ICON_FILE = APP_DIR / "images" / "favicon.ico"

DEFAULT_BG = "#f5f5ff"

# Matches lines like: Lithuanian: "Aciu"
LINE_RE = re.compile(r'^(Lithuanian|English)\s*:\s*"(.*)"\s*$')
HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}){1,2}$")


# ---------------------------
# Data loading
# ---------------------------
def read_text_with_fallback(filename: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return filename.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return filename.read_text(encoding="utf-8", errors="replace")


def read_flashcards(filename: Path) -> list[tuple[str, str]]:
    """
    Reads flashcards from a file in the format:
      Lithuanian: "Word"
      English: "Translation"
    Ignores blank lines and lines that do not match the format.
    """
    if not filename.exists():
        raise FileNotFoundError(f"Flashcards file not found: {filename}")

    cards: list[tuple[str, str]] = []
    lt_buffer: str | None = None
    raw_text = read_text_with_fallback(filename)

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = LINE_RE.match(line)
        if not match:
            continue

        lang, text = match.group(1), match.group(2).strip()
        if lang == "Lithuanian":
            lt_buffer = text
        elif lang == "English" and lt_buffer is not None:
            cards.append((lt_buffer, text))
            lt_buffer = None

    return cards


def read_color_options(filename: Path) -> list[tuple[str, str]]:
    """
    Reads settings file lines like:
      Sky|#d8eefe
    """
    if not filename.exists():
        return []

    options: list[tuple[str, str]] = []
    raw_text = read_text_with_fallback(filename)
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        name, code = line.split("|", 1)
        name, code = name.strip(), code.strip()
        if HEX_COLOR_RE.match(code):
            options.append((name, code))
    return options


def load_saved_bg() -> str:
    if not SAVED_BG_FILE.exists():
        return DEFAULT_BG
    color = read_text_with_fallback(SAVED_BG_FILE).strip()
    if HEX_COLOR_RE.match(color):
        return color
    return DEFAULT_BG


def save_bg(color_code: str) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SAVED_BG_FILE.write_text(color_code, encoding="utf-8")
    except Exception as exc:
        print(f"Could not save background color: {exc}")


def write_flashcards(filename: Path, cards: list[tuple[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for lithuanian, english in cards:
        lt = lithuanian.replace('"', '\\"')
        en = english.replace('"', '\\"')
        lines.append(f'Lithuanian: "{lt}"')
        lines.append(f'English: "{en}"')
    content = "\n".join(lines).strip()
    if content:
        content += "\n"
    filename.write_text(content, encoding="utf-8")


def read_marked_cards(filename: Path) -> set[tuple[str, str]]:
    if not filename.exists():
        return set()
    return set(read_flashcards(filename))


# ---------------------------
# App class
# ---------------------------
class FlashcardApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Flashcards")
        self.root.geometry(self._center_geometry(920, 620))
        self.root.minsize(760, 520)

        try:
            if ICON_FILE.exists():
                self.root.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        self.flashcards: list[tuple[str, str]] = []
        self.current_question = ""
        self.current_answer = ""
        self.current_card: tuple[str, str] | None = None
        self.last_card: tuple[str, str] | None = None
        self.answer_visible = False
        self.marked: set[tuple[str, str]] = set()
        self.marked_window: tk.Toplevel | None = None
        self.marked_tree: ttk.Treeview | None = None
        self.credits_window: tk.Toplevel | None = None
        self.appearance_window: tk.Toplevel | None = None
        self.add_card_window: tk.Toplevel | None = None
        self.import_help_window: tk.Toplevel | None = None

        self.color_options = read_color_options(SETTINGS_FILE)
        self.bg_color = load_saved_bg()
        self.appearance_color_var = tk.StringVar(value=self.bg_color)

        self.style = ttk.Style()
        self.style.theme_use("clam")

        self._build_styles()
        self._build_menu()
        self._build_ui()
        self._bind_shortcuts()
        self._load_flashcards()
        self._load_marked_cards()
        self._apply_background(self.bg_color, persist=False)
        self._set_idle_state()

        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

    # ---------- Styling ----------
    def _build_styles(self) -> None:
        self.palette = {
            "surface": "#fbfdfd",
            "card": "#ffffff",
            "text_primary": "#0f172a",
            "text_secondary": "#475569",
            "accent": "#0ea5a3",
            "accent_dark": "#0b7f7d",
            "muted": "#dbe2e8",
            "danger": "#b91c1c",
        }

        self.style.configure(
            "App.TFrame",
            background=self.bg_color,
        )
        self.style.configure(
            "Surface.TFrame",
            background=self.palette["surface"],
            relief="flat",
        )
        self.style.configure(
            "Card.TFrame",
            background=self.palette["card"],
            borderwidth=1,
            relief="solid",
        )
        self.style.configure(
            "Header.TLabel",
            background=self.bg_color,
            foreground=self.palette["text_primary"],
            font=("Segoe UI Variable Text", 24, "bold"),
        )
        self.style.configure(
            "Subhead.TLabel",
            background=self.bg_color,
            foreground=self.palette["text_secondary"],
            font=("Segoe UI", 11),
        )
        self.style.configure(
            "Badge.TLabel",
            background=self.palette["surface"],
            foreground=self.palette["accent_dark"],
            font=("Segoe UI", 10, "bold"),
        )
        self.style.configure(
            "Question.TLabel",
            background=self.palette["card"],
            foreground=self.palette["text_primary"],
            font=("Segoe UI Semibold", 34, "bold"),
        )
        self.style.configure(
            "Answer.TLabel",
            background=self.palette["card"],
            foreground=self.palette["accent_dark"],
            font=("Segoe UI", 20),
        )
        self.style.configure(
            "Meta.TLabel",
            background=self.bg_color,
            foreground=self.palette["text_secondary"],
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Primary.TButton",
            font=("Segoe UI Semibold", 11),
            padding=(14, 10),
            foreground="white",
            background=self.palette["accent"],
            borderwidth=0,
        )
        self.style.map(
            "Primary.TButton",
            background=[("active", self.palette["accent_dark"]), ("disabled", "#94a3b8")],
            foreground=[("disabled", "#e2e8f0")],
        )
        self.style.configure(
            "Secondary.TButton",
            font=("Segoe UI", 11),
            padding=(14, 10),
            foreground=self.palette["text_primary"],
            background="#eff4f8",
            borderwidth=0,
        )
        self.style.map(
            "Secondary.TButton",
            background=[("active", "#deebf3"), ("disabled", "#e2e8f0")],
            foreground=[("disabled", "#94a3b8")],
        )

    # ---------- UI ----------
    def _build_menu(self) -> None:
        menu_bar = tk.Menu(self.root)

        settings_menu = tk.Menu(menu_bar, tearoff=0)
        settings_menu.add_command(label="Appearance", command=self.show_appearance_dialog)
        settings_menu.add_separator()
        settings_menu.add_command(label="Exit", command=self.root.destroy)
        menu_bar.add_cascade(label="Settings", menu=settings_menu)

        deck_menu = tk.Menu(menu_bar, tearoff=0)
        deck_menu.add_command(label="Add Card", command=self.show_add_card_dialog)
        deck_menu.add_command(label="Import Flashcards File", command=self.import_flashcards_file)
        menu_bar.add_cascade(label="Deck", menu=deck_menu)

        help_menu = tk.Menu(menu_bar, tearoff=0)
        help_menu.add_command(label="Import Help", command=self.show_import_help)
        help_menu.add_separator()
        help_menu.add_command(label="Credits", command=self.show_credits)
        menu_bar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menu_bar)

    def _build_ui(self) -> None:
        self.root.configure(bg=self.bg_color)
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self.app_frame = ttk.Frame(self.root, style="App.TFrame", padding=(28, 22))
        self.app_frame.grid(row=0, column=0, sticky="nsew")
        self.app_frame.grid_rowconfigure(1, weight=1)
        self.app_frame.grid_columnconfigure(0, weight=1)

        header_frame = ttk.Frame(self.app_frame, style="App.TFrame")
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ttk.Label(header_frame, text="Flashcard Studio", style="Header.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")

        self.subtitle_label = ttk.Label(
            header_frame,
            text="Space: new card, Enter: reveal or hide, M: mark card",
            style="Subhead.TLabel",
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.card_shell = ttk.Frame(self.app_frame, style="Surface.TFrame", padding=14)
        self.card_shell.grid(row=1, column=0, sticky="nsew")
        self.card_shell.grid_rowconfigure(0, weight=1)
        self.card_shell.grid_columnconfigure(0, weight=1)

        self.card_frame = ttk.Frame(self.card_shell, style="Card.TFrame", padding=(24, 22))
        self.card_frame.grid(row=0, column=0, sticky="nsew")
        self.card_frame.grid_columnconfigure(0, weight=1)
        self.card_frame.grid_rowconfigure(2, weight=1)

        self.badge_label = ttk.Label(self.card_frame, text="Lithuanian -> English", style="Badge.TLabel")
        self.badge_label.grid(row=0, column=0, sticky="w")

        self.question_label = ttk.Label(
            self.card_frame,
            text="",
            style="Question.TLabel",
            anchor="center",
            justify="center",
            wraplength=760,
        )
        self.question_label.grid(row=1, column=0, sticky="nsew", pady=(20, 12))

        self.answer_label = ttk.Label(
            self.card_frame,
            text="",
            style="Answer.TLabel",
            anchor="center",
            justify="center",
            wraplength=760,
        )
        self.answer_label.grid(row=2, column=0, sticky="nsew", pady=(0, 12))

        action_row = ttk.Frame(self.app_frame, style="App.TFrame")
        action_row.grid(row=2, column=0, sticky="ew", pady=(16, 0))
        for i in range(7):
            action_row.grid_columnconfigure(i, weight=1)

        self.new_button = ttk.Button(
            action_row,
            text="New Card",
            style="Primary.TButton",
            command=self.show_flashcard,
        )
        self.new_button.grid(row=0, column=0, padx=4, sticky="ew")

        self.reveal_button = ttk.Button(
            action_row,
            text="Reveal",
            style="Secondary.TButton",
            command=self.toggle_answer,
            state="disabled",
        )
        self.reveal_button.grid(row=0, column=1, padx=4, sticky="ew")

        self.mark_button = ttk.Button(
            action_row,
            text="Mark",
            style="Secondary.TButton",
            command=self.toggle_mark,
            state="disabled",
        )
        self.mark_button.grid(row=0, column=2, padx=4, sticky="ew")

        self.marked_button = ttk.Button(
            action_row,
            text="Marked",
            style="Secondary.TButton",
            command=self.show_marked_flashcards,
        )
        self.marked_button.grid(row=0, column=3, padx=4, sticky="ew")

        self.add_button = ttk.Button(
            action_row,
            text="Add Card",
            style="Secondary.TButton",
            command=self.show_add_card_dialog,
        )
        self.add_button.grid(row=0, column=4, padx=4, sticky="ew")

        self.import_button = ttk.Button(
            action_row,
            text="Import",
            style="Secondary.TButton",
            command=self.import_flashcards_file,
        )
        self.import_button.grid(row=0, column=5, padx=4, sticky="ew")

        self.credits_button = ttk.Button(
            action_row,
            text="Credits",
            style="Secondary.TButton",
            command=self.show_credits,
        )
        self.credits_button.grid(row=0, column=6, padx=4, sticky="ew")

        footer = ttk.Frame(self.app_frame, style="App.TFrame")
        footer.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        footer.grid_columnconfigure(1, weight=1)

        self.deck_label = ttk.Label(footer, text="", style="Meta.TLabel")
        self.deck_label.grid(row=0, column=0, sticky="w")

        self.status_label = ttk.Label(footer, text="", style="Meta.TLabel")
        self.status_label.grid(row=0, column=1, sticky="e")

        self.root.bind("<Configure>", self._update_wraplengths)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<space>", lambda _event: self.show_flashcard())
        self.root.bind("<Return>", lambda _event: self.toggle_answer())
        self.root.bind("<m>", lambda _event: self.toggle_mark())
        self.root.bind("<M>", lambda _event: self.toggle_mark())
        self.root.bind("<Control-l>", lambda _event: self.show_marked_flashcards())
        self.root.bind("<Control-L>", lambda _event: self.show_marked_flashcards())
        self.root.bind("<Control-i>", lambda _event: self.import_flashcards_file())
        self.root.bind("<Control-I>", lambda _event: self.import_flashcards_file())
        self.root.bind("<Control-Shift-A>", lambda _event: self.show_add_card_dialog())
        self.root.bind("<F1>", lambda _event: self.show_import_help())

    # ---------- Helpers ----------
    def _center_geometry(self, width: int, height: int) -> str:
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw // 2 - width // 2
        y = sh // 2 - height // 2
        return f"{width}x{height}+{x}+{y}"

    def _update_wraplengths(self, _event: tk.Event) -> None:
        card_width = max(320, self.card_frame.winfo_width() - 48)
        self.question_label.configure(wraplength=card_width)
        self.answer_label.configure(wraplength=card_width)

    def _set_idle_state(self) -> None:
        self.question_label.configure(text="Pick a card to start practicing")
        self.answer_label.configure(text="Your translation will appear here")
        self.answer_visible = False
        self.current_card = None
        self.reveal_button.configure(text="Reveal", state="disabled")
        self.mark_button.configure(text="Mark", state="disabled")
        self._update_meta("Ready")

    def _update_meta(self, status_text: str) -> None:
        deck_size = len(self.flashcards)
        marked_size = len(self.marked)
        self.deck_label.configure(text=f"Deck: {deck_size} cards   Marked: {marked_size}")
        self.status_label.configure(text=status_text)

    def _set_active_state(self) -> None:
        self.reveal_button.configure(state="normal")
        self.mark_button.configure(state="normal")
        self._sync_mark_button()

    def _sync_mark_button(self) -> None:
        if not self.current_card:
            self.mark_button.configure(text="Mark", state="disabled")
            return
        if self.current_card in self.marked:
            self.mark_button.configure(text="Unmark")
        else:
            self.mark_button.configure(text="Mark")

    def _load_flashcards(self) -> None:
        try:
            self.flashcards = read_flashcards(FLASHCARDS_FILE)
            if not self.flashcards:
                messagebox.showwarning("No flashcards", f"No valid flashcards found in:\n{FLASHCARDS_FILE}")
        except FileNotFoundError as exc:
            self.flashcards = []
            messagebox.showerror("Missing file", str(exc))
        except Exception as exc:
            self.flashcards = []
            messagebox.showerror("Error", f"Could not read flashcards:\n{exc}")

    def _normalize_cards(self, cards: list[tuple[str, str]]) -> list[tuple[str, str]]:
        cleaned: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for lithuanian, english in cards:
            lt = lithuanian.strip()
            en = english.strip()
            if not lt or not en:
                continue
            key = (lt, en)
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(key)
        return cleaned

    def _persist_flashcards(self) -> bool:
        try:
            write_flashcards(FLASHCARDS_FILE, self.flashcards)
            return True
        except Exception as exc:
            messagebox.showerror("Save failed", f"Could not save flashcards:\n{exc}")
            return False

    def _persist_marked_cards(self) -> bool:
        try:
            write_flashcards(MARKED_FILE, sorted(self.marked, key=lambda x: (x[0].lower(), x[1].lower())))
            return True
        except Exception as exc:
            messagebox.showerror("Save failed", f"Could not save marked cards:\n{exc}")
            return False

    def _load_marked_cards(self) -> None:
        try:
            loaded_marked = read_marked_cards(MARKED_FILE)
        except Exception as exc:
            loaded_marked = set()
            messagebox.showerror("Error", f"Could not read marked cards:\n{exc}")

        if not self.flashcards:
            self.marked = set()
            return

        deck_set = set(self.flashcards)
        self.marked = {card for card in loaded_marked if card in deck_set}
        if loaded_marked != self.marked:
            self._persist_marked_cards()

    def _choose_random_card(self) -> tuple[str, str]:
        if len(self.flashcards) <= 1:
            return self.flashcards[0]
        options = [card for card in self.flashcards if card != self.last_card]
        return random.choice(options or self.flashcards)

    def _apply_background(self, color_code: str, persist: bool = True) -> None:
        self.bg_color = color_code
        self.root.configure(bg=color_code)

        self.style.configure("App.TFrame", background=color_code)
        self.style.configure("Header.TLabel", background=color_code)
        self.style.configure("Subhead.TLabel", background=color_code)
        self.style.configure("Meta.TLabel", background=color_code)

        if self.appearance_window and self.appearance_window.winfo_exists():
            self.appearance_window.configure(bg=color_code)

        if self.credits_window and self.credits_window.winfo_exists():
            self.credits_window.configure(bg=color_code)
            for child in self.credits_window.winfo_children():
                try:
                    child.configure(bg=color_code)
                except tk.TclError:
                    pass

        if self.marked_window and self.marked_window.winfo_exists():
            self.marked_window.configure(bg=color_code)

        if persist:
            save_bg(color_code)

    # ---------- Actions ----------
    def show_flashcard(self) -> None:
        if not self.flashcards:
            self._load_flashcards()
            if not self.flashcards:
                self._set_idle_state()
                return

        question, answer = self._choose_random_card()
        self.last_card = (question, answer)
        self.current_card = (question, answer)
        self.current_question = question
        self.current_answer = answer
        self.answer_visible = False

        self.question_label.configure(text=question)
        self.answer_label.configure(text="Answer hidden")
        self.reveal_button.configure(text="Reveal", state="normal")
        self._set_active_state()
        self._update_meta("New card loaded")

    def toggle_answer(self) -> None:
        if not self.current_card:
            return

        self.answer_visible = not self.answer_visible
        if self.answer_visible:
            self.answer_label.configure(text=self.current_answer)
            self.reveal_button.configure(text="Hide")
            self._update_meta("Answer revealed")
        else:
            self.answer_label.configure(text="Answer hidden")
            self.reveal_button.configure(text="Reveal")
            self._update_meta("Answer hidden")

    def toggle_mark(self) -> None:
        if not self.current_card:
            return

        if self.current_card in self.marked:
            self.marked.remove(self.current_card)
            self._update_meta("Card removed from marked list")
        else:
            self.marked.add(self.current_card)
            self._update_meta("Card added to marked list")

        self._persist_marked_cards()
        self._sync_mark_button()
        self._refresh_marked_window()

    def show_add_card_dialog(self) -> None:
        if self.add_card_window is not None and self.add_card_window.winfo_exists():
            self.add_card_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("Add Flashcard")
        win.geometry(self._center_geometry(460, 260))
        win.resizable(False, False)
        win.configure(bg=self.bg_color)

        try:
            if ICON_FILE.exists():
                win.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        title = tk.Label(
            win,
            text="Add a New Card",
            bg=self.bg_color,
            fg=self.palette["text_primary"],
            font=("Segoe UI Semibold", 14, "bold"),
        )
        title.pack(anchor="w", padx=16, pady=(14, 10))

        form = ttk.Frame(win, style="Surface.TFrame", padding=(12, 12))
        form.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        form.grid_columnconfigure(1, weight=1)

        ttk.Label(form, text="Lithuanian").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 8))
        lt_entry = ttk.Entry(form)
        lt_entry.grid(row=0, column=1, sticky="ew", pady=(0, 8))

        ttk.Label(form, text="English").grid(row=1, column=0, sticky="w", padx=(0, 8))
        en_entry = ttk.Entry(form)
        en_entry.grid(row=1, column=1, sticky="ew")

        actions = ttk.Frame(win, style="App.TFrame")
        actions.pack(fill="x", padx=16, pady=(0, 14))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        def on_add() -> None:
            lithuanian = lt_entry.get().strip()
            english = en_entry.get().strip()
            if not lithuanian or not english:
                messagebox.showwarning("Missing text", "Please fill in both Lithuanian and English fields.")
                return

            card = (lithuanian, english)
            if card in self.flashcards:
                messagebox.showinfo("Duplicate card", "That flashcard already exists in your deck.")
                return

            self.flashcards.append(card)
            self.flashcards = self._normalize_cards(self.flashcards)
            if not self._persist_flashcards():
                return

            self.current_card = card
            self.current_question, self.current_answer = card
            self.answer_visible = False
            self.question_label.configure(text=lithuanian)
            self.answer_label.configure(text="Answer hidden")
            self.reveal_button.configure(text="Reveal", state="normal")
            self._set_active_state()
            self._update_meta("Card added to deck")
            self.add_card_window = None
            win.destroy()

        def on_close() -> None:
            self.add_card_window = None
            win.destroy()

        ttk.Button(actions, text="Cancel", style="Secondary.TButton", command=on_close).grid(
            row=0, column=0, padx=(0, 6), sticky="ew"
        )
        ttk.Button(actions, text="Add", style="Primary.TButton", command=on_add).grid(
            row=0, column=1, padx=(6, 0), sticky="ew"
        )

        lt_entry.focus_set()
        win.bind("<Return>", lambda _event: on_add())
        win.protocol("WM_DELETE_WINDOW", on_close)
        self.add_card_window = win

    def import_flashcards_file(self) -> None:
        import_path = filedialog.askopenfilename(
            title="Select flashcards file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not import_path:
            return

        try:
            imported_cards = read_flashcards(Path(import_path))
        except Exception as exc:
            messagebox.showerror("Import failed", f"Could not read flashcards file:\n{exc}")
            return

        imported_cards = self._normalize_cards(imported_cards)
        if not imported_cards:
            messagebox.showwarning(
                "No valid cards",
                (
                    "No valid flashcards found in that file.\n\n"
                    'Use this format:\nLithuanian: "Labas"\nEnglish: "Hello"'
                ),
            )
            return

        mode = messagebox.askyesnocancel(
            "Import mode",
            "Yes = Replace your current deck\nNo = Append to your current deck\nCancel = stop",
        )
        if mode is None:
            return

        previous_size = len(self.flashcards)
        if mode:
            self.flashcards = imported_cards
            self.marked.clear()
            self._persist_marked_cards()
            self.last_card = None
            self.current_card = None
            action = "replaced"
        else:
            self.flashcards = self._normalize_cards(self.flashcards + imported_cards)
            deck_set = set(self.flashcards)
            self.marked = {card for card in self.marked if card in deck_set}
            self._persist_marked_cards()
            action = "updated"

        if not self._persist_flashcards():
            return

        if not self.flashcards:
            self._set_idle_state()
            return

        if mode or (self.current_card not in set(self.flashcards)):
            self._set_idle_state()

        self._refresh_marked_window()
        self._sync_mark_button()
        added = len(self.flashcards) - previous_size if not mode else len(self.flashcards)
        self._update_meta(f"Deck {action}: {added} card(s) imported")
        messagebox.showinfo(
            "Import complete",
            (
                f"Imported cards: {len(imported_cards)}\n"
                f"Deck size: {len(self.flashcards)}"
            ),
        )

    def show_import_help(self) -> None:
        if self.import_help_window is not None and self.import_help_window.winfo_exists():
            self.import_help_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("Import Help")
        win.geometry(self._center_geometry(700, 460))
        win.minsize(640, 380)
        win.configure(bg=self.bg_color)

        try:
            if ICON_FILE.exists():
                win.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        title = tk.Label(
            win,
            text="How to Import Your Own Word Files",
            bg=self.bg_color,
            fg=self.palette["text_primary"],
            font=("Segoe UI Semibold", 16, "bold"),
        )
        title.pack(anchor="w", padx=16, pady=(14, 8))

        body = (
            "1. Create one text file in this exact layout:\n\n"
            '   Lithuanian: "Labas"\n'
            '   English: "Hello"\n'
            '   Lithuanian: "Ačiū"\n'
            '   English: "Thank you"\n\n'
            "2. Open Deck > Import Flashcards File (or press Ctrl+I).\n\n"
            "3. Choose the file.\n\n"
            "4. Choose import mode:\n"
            "   - Replace: overwrite current deck\n"
            "   - Append: keep existing cards and add new ones\n\n"
            "Tip: every Lithuanian line should be followed by its matching English line."
        )

        text = tk.Text(
            win,
            wrap="word",
            height=18,
            bd=0,
            relief="flat",
            bg="#ffffff",
            fg=self.palette["text_primary"],
            font=("Segoe UI", 11),
            padx=12,
            pady=12,
        )
        text.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        text.insert("1.0", body)
        text.configure(state="disabled")

        def on_close() -> None:
            self.import_help_window = None
            win.destroy()

        close_btn = ttk.Button(win, text="Close", style="Primary.TButton", command=on_close)
        close_btn.pack(anchor="e", padx=16, pady=(0, 14))

        win.protocol("WM_DELETE_WINDOW", on_close)
        self.import_help_window = win

    def show_appearance_dialog(self) -> None:
        if self.appearance_window is not None and self.appearance_window.winfo_exists():
            self.appearance_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("Appearance")
        win.configure(bg=self.bg_color)
        win.geometry(self._center_geometry(420, 430))
        win.resizable(False, False)

        try:
            if ICON_FILE.exists():
                win.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        title = tk.Label(
            win,
            text="Background theme",
            bg=self.bg_color,
            fg=self.palette["text_primary"],
            font=("Segoe UI Semibold", 14, "bold"),
        )
        title.pack(anchor="w", padx=16, pady=(14, 6))

        desc = tk.Label(
            win,
            text="Choose a theme color for the app surface.",
            bg=self.bg_color,
            fg=self.palette["text_secondary"],
            font=("Segoe UI", 10),
        )
        desc.pack(anchor="w", padx=16, pady=(0, 10))

        options_frame = ttk.Frame(win, style="Surface.TFrame", padding=(12, 12))
        options_frame.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        colors = self.color_options if self.color_options else [("Default", DEFAULT_BG)]
        for name, code in colors:
            swatch = tk.Frame(options_frame, bg=code, width=26, height=16, relief="solid", bd=1)
            swatch.pack_propagate(False)

            row = ttk.Frame(options_frame, style="Surface.TFrame")
            row.pack(fill="x", pady=4)
            row.grid_columnconfigure(1, weight=1)

            swatch.grid(in_=row, row=0, column=0, padx=(0, 8), sticky="w")
            rb = ttk.Radiobutton(
                row,
                text=f"{name} ({code})",
                value=code,
                variable=self.appearance_color_var,
                command=lambda c=code: self._apply_background(c, persist=False),
            )
            rb.grid(row=0, column=1, sticky="w")

        buttons = ttk.Frame(win, style="App.TFrame")
        buttons.pack(fill="x", padx=16, pady=(0, 14))
        buttons.grid_columnconfigure(0, weight=1)
        buttons.grid_columnconfigure(1, weight=1)

        ttk.Button(
            buttons,
            text="Cancel",
            style="Secondary.TButton",
            command=lambda: self._cancel_appearance(win),
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ttk.Button(
            buttons,
            text="Save",
            style="Primary.TButton",
            command=lambda: self._save_appearance(win),
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        def on_close() -> None:
            self._cancel_appearance(win)

        win.protocol("WM_DELETE_WINDOW", on_close)
        self.appearance_window = win

    def _cancel_appearance(self, window: tk.Toplevel) -> None:
        saved_color = load_saved_bg()
        self.appearance_color_var.set(saved_color)
        self._apply_background(saved_color, persist=False)
        self.appearance_window = None
        window.destroy()

    def _save_appearance(self, window: tk.Toplevel) -> None:
        selected = self.appearance_color_var.get()
        if not HEX_COLOR_RE.match(selected):
            messagebox.showerror("Invalid color", "Selected color is not valid.")
            return
        self._apply_background(selected, persist=True)
        self.appearance_window = None
        window.destroy()
        self._update_meta("Appearance updated")

    def show_marked_flashcards(self) -> None:
        if self.marked_window is not None and self.marked_window.winfo_exists():
            self.marked_window.lift()
            self._refresh_marked_window()
            return

        win = tk.Toplevel(self.root)
        win.title("Marked Flashcards")
        win.geometry("560x420")
        win.minsize(420, 300)
        win.configure(bg=self.bg_color)

        try:
            if ICON_FILE.exists():
                win.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        top = ttk.Frame(win, style="App.TFrame", padding=(14, 12))
        top.pack(fill="both", expand=True)
        top.grid_columnconfigure(0, weight=1)
        top.grid_rowconfigure(1, weight=1)

        title = ttk.Label(top, text="Marked Cards", style="Header.TLabel")
        title.grid(row=0, column=0, sticky="w", pady=(0, 8))

        table_frame = ttk.Frame(top, style="Surface.TFrame", padding=8)
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        columns = ("source", "target")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        tree.heading("source", text="Lithuanian")
        tree.heading("target", text="English")
        tree.column("source", anchor="w", width=220)
        tree.column("target", anchor="w", width=280)
        tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")

        actions = ttk.Frame(top, style="App.TFrame")
        actions.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        def remove_selected() -> None:
            selected_items = tree.selection()
            removed = 0
            for item_id in selected_items:
                values = tree.item(item_id, "values")
                if len(values) == 2 and (values[0], values[1]) in self.marked:
                    self.marked.remove((values[0], values[1]))
                    removed += 1
            if removed:
                self._persist_marked_cards()
                self._update_meta(f"Removed {removed} marked card(s)")
                self._sync_mark_button()
                self._refresh_marked_window()

        def clear_marked() -> None:
            if not self.marked:
                return
            if not messagebox.askyesno("Clear marked cards", "Remove all marked flashcards?"):
                return
            self.marked.clear()
            self._persist_marked_cards()
            self._update_meta("Cleared marked cards")
            self._sync_mark_button()
            self._refresh_marked_window()

        ttk.Button(
            actions,
            text="Remove Selected",
            style="Secondary.TButton",
            command=remove_selected,
        ).grid(row=0, column=0, padx=(0, 5), sticky="ew")

        ttk.Button(
            actions,
            text="Clear All",
            style="Secondary.TButton",
            command=clear_marked,
        ).grid(row=0, column=1, padx=(5, 0), sticky="ew")

        self.marked_tree = tree
        self._refresh_marked_window()

        def on_close() -> None:
            self.marked_window = None
            self.marked_tree = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)
        self.marked_window = win

    def _refresh_marked_window(self) -> None:
        if not (self.marked_window and self.marked_window.winfo_exists()):
            self._update_meta(self.status_label.cget("text") or "Ready")
            return

        tree = getattr(self, "marked_tree", None)
        if tree is None:
            return

        for item_id in tree.get_children():
            tree.delete(item_id)

        for question, answer in sorted(self.marked, key=lambda x: (x[0].lower(), x[1].lower())):
            tree.insert("", "end", values=(question, answer))

        self._update_meta(self.status_label.cget("text") or "Ready")

    def show_credits(self) -> None:
        if self.credits_window is not None and self.credits_window.winfo_exists():
            self.credits_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("Credits")
        win.geometry(self._center_geometry(640, 280))
        win.resizable(False, False)
        win.configure(bg=self.bg_color)

        try:
            if ICON_FILE.exists():
                win.iconbitmap(str(ICON_FILE))
        except Exception:
            pass

        title = tk.Label(
            win,
            text="About This App",
            bg=self.bg_color,
            fg=self.palette["text_primary"],
            font=("Segoe UI Semibold", 18, "bold"),
        )
        title.pack(anchor="w", padx=18, pady=(16, 8))

        text = (
            "Created by Joshua to practice Lithuanian in a practical, repeatable way.\n\n"
            "The app is designed for quick study sessions, easy card management,\n"
            "and a clean interface that stays focused on learning."
        )
        body = tk.Label(
            win,
            text=text,
            bg=self.bg_color,
            fg=self.palette["text_secondary"],
            justify="left",
            font=("Segoe UI", 11),
        )
        body.pack(anchor="w", padx=18, pady=(0, 14))

        def on_close() -> None:
            self.credits_window = None
            win.destroy()

        close_btn = ttk.Button(win, text="Close", style="Primary.TButton", command=on_close)
        close_btn.pack(anchor="e", padx=18, pady=(0, 16))

        win.protocol("WM_DELETE_WINDOW", on_close)
        self.credits_window = win

    def run(self) -> None:
        self.root.mainloop()


# ---------------------------
# Run
# ---------------------------
if __name__ == "__main__":
    app = FlashcardApp()
    app.run()
