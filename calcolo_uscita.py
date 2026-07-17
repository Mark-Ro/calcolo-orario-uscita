"""Calcola l'orario di uscita dopo otto ore effettive di lavoro."""

from __future__ import annotations

import ctypes
import json
import os
import re
import sys
import tkinter as tk
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from tkinter import ttk


APP_NAME = "CalcoloUscita"
AUTHOR_CREDIT = "Realizzato da Marco Romano"
DEFAULT_BREAK_START = "13:00"
DEFAULT_BREAK_END = "13:45"
WORK_DURATION = timedelta(hours=8)
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")


@dataclass(frozen=True)
class ExitResult:
    """Risultato del calcolo, incluso l'eventuale cambio di giorno."""

    exit_time: time
    day_offset: int


def parse_time(value: str, field_name: str = "orario") -> time:
    """Converte un testo HH:mm in un orario, producendo errori leggibili."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Inserisci l'orario di {field_name}.")

    normalized = value.strip()
    if not TIME_PATTERN.fullmatch(normalized):
        raise ValueError(
            f"L'orario di {field_name} deve essere nel formato HH:mm."
        )

    try:
        return datetime.strptime(normalized, "%H:%M").time()
    except ValueError:
        raise ValueError(
            f"L'orario di {field_name} non è valido (usa 00:00–23:59)."
        ) from None


def validate_break(break_start: time, break_end: time) -> None:
    """Verifica che la pausa sia un intervallo non vuoto nello stesso giorno."""

    if break_end <= break_start:
        raise ValueError(
            "La fine pausa deve essere successiva all'inizio pausa nello stesso giorno."
        )


def calculate_exit(
    entry_time: time,
    break_start: time,
    break_end: time,
) -> ExitResult:
    """Somma otto ore lavorative, saltando la pausa giornaliera configurata."""

    if not all(
        isinstance(item, time) for item in (entry_time, break_start, break_end)
    ):
        raise TypeError("Ingresso e pausa devono essere valori datetime.time.")

    validate_break(break_start, break_end)

    anchor_date = date(2000, 1, 1)
    current = datetime.combine(anchor_date, entry_time)
    remaining = WORK_DURATION

    while remaining > timedelta(0):
        today_break_start = datetime.combine(current.date(), break_start)
        today_break_end = datetime.combine(current.date(), break_end)

        if today_break_start <= current < today_break_end:
            current = today_break_end
            continue

        if current < today_break_start:
            next_break_start = today_break_start
            next_break_end = today_break_end
        else:
            next_date = current.date() + timedelta(days=1)
            next_break_start = datetime.combine(next_date, break_start)
            next_break_end = datetime.combine(next_date, break_end)

        work_until_break = next_break_start - current
        if remaining <= work_until_break:
            current += remaining
            remaining = timedelta(0)
        else:
            remaining -= work_until_break
            current = next_break_end

    return ExitResult(
        exit_time=current.time().replace(second=0, microsecond=0),
        day_offset=(current.date() - anchor_date).days,
    )


def get_settings_path() -> Path:
    """Restituisce il percorso delle impostazioni locali dell'utente."""

    local_app_data = os.environ.get("LOCALAPPDATA")
    base_path = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base_path / APP_NAME / "settings.json"


def load_settings(settings_path: Path | None = None) -> tuple[str, str]:
    """Carica una pausa valida o usa i valori predefiniti in caso di problemi."""

    path = settings_path or get_settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        start_text = data["break_start"]
        end_text = data["break_end"]
        start = parse_time(start_text, "inizio pausa")
        end = parse_time(end_text, "fine pausa")
        validate_break(start, end)
        return start.strftime("%H:%M"), end.strftime("%H:%M")
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return DEFAULT_BREAK_START, DEFAULT_BREAK_END


def save_settings(
    break_start_text: str,
    break_end_text: str,
    settings_path: Path | None = None,
) -> None:
    """Salva atomicamente gli ultimi orari di pausa validi."""

    start = parse_time(break_start_text, "inizio pausa")
    end = parse_time(break_end_text, "fine pausa")
    validate_break(start, end)

    path = settings_path or get_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    payload = {
        "break_start": start.strftime("%H:%M"),
        "break_end": end.strftime("%H:%M"),
    }

    try:
        temporary_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_path, path)
    except OSError:
        temporary_path.unlink(missing_ok=True)
        raise


def format_result(result: ExitResult) -> str:
    """Prepara il risultato per la visualizzazione nella GUI."""

    formatted_time = result.exit_time.strftime("%H:%M")
    if result.day_offset == 0:
        return formatted_time
    if result.day_offset == 1:
        return f"{formatted_time} (giorno successivo)"
    return f"{formatted_time} (+{result.day_offset} giorni)"


class TimeSelector(ttk.Frame):
    """Selettore non editabile per ore e minuti, in due varianti dimensionali."""

    HOURS = tuple(f"{hour:02d}" for hour in range(24))
    MINUTES = tuple(f"{minute:02d}" for minute in range(60))

    def __init__(
        self,
        master: tk.Misc,
        initial_value: str = "",
        *,
        prominent: bool = False,
    ) -> None:
        super().__init__(master, style="CardSurface.TFrame")
        self.hour_var = tk.StringVar()
        self.minute_var = tk.StringVar()

        combobox_style = (
            "Primary.Time.TCombobox" if prominent else "Time.TCombobox"
        )
        separator_style = (
            "Primary.TimeSeparator.TLabel"
            if prominent
            else "TimeSeparator.TLabel"
        )
        font_size = 15 if prominent else 12
        width = 4 if prominent else 3

        self.hour_box = ttk.Combobox(
            self,
            textvariable=self.hour_var,
            values=self.HOURS,
            state="readonly",
            width=width,
            height=12,
            justify="center",
            font=("Segoe UI Semibold", font_size),
            style=combobox_style,
        )
        self.hour_box.grid(row=0, column=0)

        ttk.Label(self, text=":", style=separator_style).grid(
            row=0, column=1, padx=5
        )

        self.minute_box = ttk.Combobox(
            self,
            textvariable=self.minute_var,
            values=self.MINUTES,
            state="readonly",
            width=width,
            height=12,
            justify="center",
            font=("Segoe UI Semibold", font_size),
            style=combobox_style,
        )
        self.minute_box.grid(row=0, column=2)

        self.hour_box.bind("<<ComboboxSelected>>", self._hour_selected)
        self.set(initial_value)

    def _hour_selected(self, _event: tk.Event) -> None:
        if self.minute_var.get() in ("", "--"):
            self.minute_var.set("00")
        self.minute_box.focus_set()

    def get(self) -> str:
        hour = self.hour_var.get()
        minute = self.minute_var.get()
        if hour == "--" and minute == "--":
            return ""
        display_hour = "" if hour == "--" else hour
        display_minute = "" if minute == "--" else minute
        return f"{display_hour}:{display_minute}"

    def set(self, value: str) -> None:
        if not value:
            self.hour_var.set("--")
            self.minute_var.set("--")
            return

        parsed = parse_time(value)
        self.hour_var.set(parsed.strftime("%H"))
        self.minute_var.set(parsed.strftime("%M"))

    def focus_time(self) -> None:
        self.hour_box.focus_set()


class WorkTimeApp(tk.Tk):
    """Interfaccia grafica del calcolatore."""

    PAGE_BACKGROUND = "#F4F7FB"
    CARD_BACKGROUND = "#FFFFFF"
    RESULT_BACKGROUND = "#ECFDF5"
    PRIMARY = "#2563EB"
    TEXT = "#172033"
    SECONDARY_TEXT = "#64748B"
    RESULT_TEXT = "#047857"
    ERROR_TEXT = "#B42318"

    def __init__(self) -> None:
        super().__init__()
        self.title("Calcolo orario di uscita")
        self.resizable(False, False)
        self.configure(background=self.PAGE_BACKGROUND)

        break_start, break_end = load_settings()
        self.initial_break_start = break_start
        self.initial_break_end = break_end
        self.result_time_var = tk.StringVar(value="--:--")
        self.result_day_var = tk.StringVar(value=" ")
        self.error_var = tk.StringVar()
        self.notice_var = tk.StringVar()

        self._configure_styles()
        self._build_interface()
        self.bind("<Return>", self._calculate_from_event)
        self.after_idle(self.entry_selector.focus_time)
        self.after_idle(self._center_window)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 11))

        style.configure("Page.TFrame", background=self.PAGE_BACKGROUND)
        style.configure(
            "Card.TFrame",
            background=self.CARD_BACKGROUND,
            bordercolor="#DCE4EE",
            lightcolor="#DCE4EE",
            darkcolor="#DCE4EE",
            borderwidth=1,
            relief="solid",
        )
        style.configure(
            "CardSurface.TFrame",
            background=self.CARD_BACKGROUND,
            borderwidth=0,
            relief="flat",
        )
        style.configure(
            "ResultCard.TFrame",
            background=self.RESULT_BACKGROUND,
            bordercolor="#A7F3D0",
            lightcolor="#A7F3D0",
            darkcolor="#A7F3D0",
            borderwidth=1,
            relief="solid",
        )
        style.configure(
            "Title.TLabel",
            background=self.PAGE_BACKGROUND,
            foreground=self.TEXT,
            font=("Segoe UI Semibold", 19),
        )
        style.configure(
            "Subtitle.TLabel",
            background=self.PAGE_BACKGROUND,
            foreground=self.SECONDARY_TEXT,
            font=("Segoe UI", 9),
        )
        style.configure(
            "CardTitle.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.TEXT,
            font=("Segoe UI Semibold", 11),
        )
        style.configure(
            "CardSubtitle.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.SECONDARY_TEXT,
            font=("Segoe UI", 8),
        )
        style.configure(
            "CardField.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.SECONDARY_TEXT,
            font=("Segoe UI Semibold", 8),
        )
        style.configure(
            "TimeSeparator.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.TEXT,
            font=("Segoe UI Semibold", 13),
        )
        style.configure(
            "Primary.TimeSeparator.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.TEXT,
            font=("Segoe UI Semibold", 17),
        )
        style.configure(
            "PauseArrow.TLabel",
            background=self.CARD_BACKGROUND,
            foreground=self.SECONDARY_TEXT,
            font=("Segoe UI", 14),
        )

        for style_name, padding in (
            ("Time.TCombobox", (7, 6)),
            ("Primary.Time.TCombobox", (9, 8)),
        ):
            style.configure(
                style_name,
                padding=padding,
                foreground=self.TEXT,
                fieldbackground=self.CARD_BACKGROUND,
                background="#E8EEF5",
                arrowcolor=self.SECONDARY_TEXT,
                bordercolor="#CBD5E1",
                lightcolor="#CBD5E1",
                darkcolor="#CBD5E1",
            )
            style.map(
                style_name,
                fieldbackground=[("readonly", self.CARD_BACKGROUND)],
                foreground=[("readonly", self.TEXT)],
                selectbackground=[("readonly", self.CARD_BACKGROUND)],
                selectforeground=[("readonly", self.TEXT)],
                background=[("active", "#DCE6F1"), ("pressed", "#CBD8E6")],
            )

        style.configure(
            "Accent.TButton",
            padding=(14, 12),
            background=self.PRIMARY,
            foreground="#FFFFFF",
            bordercolor=self.PRIMARY,
            lightcolor=self.PRIMARY,
            darkcolor=self.PRIMARY,
            borderwidth=0,
            relief="flat",
            font=("Segoe UI Semibold", 11),
        )
        style.map(
            "Accent.TButton",
            background=[("pressed", "#1E40AF"), ("active", "#1D4ED8")],
            foreground=[("disabled", "#DCE6F1"), ("!disabled", "#FFFFFF")],
        )
        style.configure(
            "ResultCaption.TLabel",
            background=self.RESULT_BACKGROUND,
            foreground=self.RESULT_TEXT,
            font=("Segoe UI Semibold", 9),
        )
        style.configure(
            "ResultTime.TLabel",
            background=self.RESULT_BACKGROUND,
            foreground=self.RESULT_TEXT,
            font=("Segoe UI Semibold", 24),
        )
        style.configure(
            "ResultDay.TLabel",
            background=self.RESULT_BACKGROUND,
            foreground=self.RESULT_TEXT,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Error.TLabel",
            background=self.PAGE_BACKGROUND,
            foreground=self.ERROR_TEXT,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Notice.TLabel",
            background=self.PAGE_BACKGROUND,
            foreground="#8A6500",
            font=("Segoe UI", 8),
        )
        style.configure(
            "Author.TLabel",
            background=self.PAGE_BACKGROUND,
            foreground="#94A3B8",
            font=("Segoe UI", 8),
        )

    def _build_interface(self) -> None:
        page = ttk.Frame(self, padding=(24, 24, 24, 22), style="Page.TFrame")
        page.grid(row=0, column=0, sticky="nsew")
        page.columnconfigure(0, weight=1, minsize=372)

        ttk.Label(
            page,
            text="A che ora posso uscire?",
            style="Title.TLabel",
            anchor="center",
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            page,
            text="8 ore di lavoro, pausa esclusa",
            style="Subtitle.TLabel",
            anchor="center",
        ).grid(row=1, column=0, sticky="ew", pady=(3, 20))

        self.entry_card = ttk.Frame(
            page, padding=(20, 16, 20, 18), style="Card.TFrame"
        )
        self.entry_card.grid(row=2, column=0, sticky="ew")
        self.entry_card.columnconfigure(0, weight=1)
        ttk.Label(
            self.entry_card,
            text="Orario di ingresso",
            style="CardTitle.TLabel",
            anchor="center",
        ).grid(row=0, column=0, sticky="ew")
        self.entry_selector = TimeSelector(self.entry_card, prominent=True)
        self.entry_selector.grid(row=1, column=0, pady=(11, 0))

        self.pause_card = ttk.Frame(
            page, padding=(18, 15, 18, 17), style="Card.TFrame"
        )
        self.pause_card.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        self.pause_card.columnconfigure(0, weight=1)
        ttk.Label(
            self.pause_card,
            text="Pausa pranzo",
            style="CardTitle.TLabel",
            anchor="center",
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            self.pause_card,
            text="Intervallo escluso dal conteggio",
            style="CardSubtitle.TLabel",
            anchor="center",
        ).grid(row=1, column=0, sticky="ew", pady=(2, 12))

        pause_controls = ttk.Frame(self.pause_card, style="CardSurface.TFrame")
        pause_controls.grid(row=2, column=0)
        ttk.Label(pause_controls, text="Dalle", style="CardField.TLabel").grid(
            row=0, column=0, pady=(0, 4)
        )
        ttk.Label(pause_controls, text="Alle", style="CardField.TLabel").grid(
            row=0, column=2, pady=(0, 4)
        )

        self.break_start_selector = TimeSelector(
            pause_controls, self.initial_break_start
        )
        self.break_start_selector.grid(row=1, column=0)
        ttk.Label(pause_controls, text="→", style="PauseArrow.TLabel").grid(
            row=1, column=1, padx=10
        )
        self.break_end_selector = TimeSelector(
            pause_controls, self.initial_break_end
        )
        self.break_end_selector.grid(row=1, column=2)

        self.calculate_button = ttk.Button(
            page,
            text="Calcola orario di uscita",
            command=self.calculate,
            style="Accent.TButton",
            cursor="hand2",
        )
        self.calculate_button.grid(row=4, column=0, sticky="ew", pady=(16, 0))

        message_area = ttk.Frame(
            page, width=372, height=42, style="Page.TFrame"
        )
        message_area.grid(row=5, column=0, sticky="ew")
        message_area.grid_propagate(False)
        message_area.columnconfigure(0, weight=1)
        message_area.rowconfigure(0, weight=1)
        ttk.Label(
            message_area,
            textvariable=self.error_var,
            style="Error.TLabel",
            anchor="center",
            justify="center",
            wraplength=350,
        ).grid(row=0, column=0, sticky="nsew")
        ttk.Label(
            message_area,
            textvariable=self.notice_var,
            style="Notice.TLabel",
            anchor="center",
            justify="center",
            wraplength=350,
        ).grid(row=0, column=0, sticky="nsew")

        self.result_card = ttk.Frame(
            page, padding=(20, 15, 20, 13), style="ResultCard.TFrame"
        )
        self.result_card.grid(row=6, column=0, sticky="ew")
        self.result_card.columnconfigure(0, weight=1)
        ttk.Label(
            self.result_card,
            text="Orario di uscita",
            style="ResultCaption.TLabel",
            anchor="center",
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            self.result_card,
            textvariable=self.result_time_var,
            style="ResultTime.TLabel",
            anchor="center",
        ).grid(row=1, column=0, sticky="ew", pady=(3, 0))
        ttk.Label(
            self.result_card,
            textvariable=self.result_day_var,
            style="ResultDay.TLabel",
            anchor="center",
        ).grid(row=2, column=0, sticky="ew", pady=(1, 0))

        self.author_label = ttk.Label(
            page,
            text=AUTHOR_CREDIT,
            style="Author.TLabel",
            anchor="center",
        )
        self.author_label.grid(row=7, column=0, sticky="ew", pady=(12, 0))

    def _calculate_from_event(self, _event: tk.Event) -> str:
        self.calculate()
        return "break"

    def calculate(self) -> None:
        self.error_var.set("")
        self.notice_var.set("")

        try:
            entry = parse_time(self.entry_selector.get(), "ingresso")
            break_start = parse_time(
                self.break_start_selector.get(), "inizio pausa"
            )
            break_end = parse_time(self.break_end_selector.get(), "fine pausa")
            result = calculate_exit(entry, break_start, break_end)
        except ValueError as error:
            self.result_time_var.set("--:--")
            self.result_day_var.set(" ")
            self.error_var.set(str(error))
            return

        normalized_start = break_start.strftime("%H:%M")
        normalized_end = break_end.strftime("%H:%M")
        self.break_start_selector.set(normalized_start)
        self.break_end_selector.set(normalized_end)
        self.result_time_var.set(result.exit_time.strftime("%H:%M"))
        if result.day_offset == 0:
            self.result_day_var.set(" ")
        elif result.day_offset == 1:
            self.result_day_var.set("giorno successivo")
        else:
            self.result_day_var.set(f"+{result.day_offset} giorni")

        try:
            save_settings(normalized_start, normalized_end)
        except OSError:
            self.notice_var.set(
                "Risultato calcolato, ma non è stato possibile salvare la pausa."
            )

    def _center_window(self) -> None:
        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        x = max((self.winfo_screenwidth() - width) // 2, 0)
        y = max((self.winfo_screenheight() - height) // 2, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")


def enable_high_dpi_on_windows() -> None:
    """Migliora la nitidezza dell'interfaccia sui monitor Windows ad alta densità."""

    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def main() -> None:
    enable_high_dpi_on_windows()
    app = WorkTimeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
