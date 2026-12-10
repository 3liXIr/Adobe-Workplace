import json
import os
import re
import shutil
import subprocess
import sys
import tkinter as tk
import time
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime
from threading import Thread
from tkinter import filedialog, messagebox, ttk

import requests
from tkcalendar import DateEntry


def hide_console_window():
    """Masque la console créée par python.exe lors d'un double-clic sous Windows."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        console = ctypes.windll.kernel32.GetConsoleWindow()
        if console:
            ctypes.windll.user32.ShowWindow(console, 0)
    except (AttributeError, OSError):
        pass


hide_console_window()


ACCESS_TOKEN = "132ee806-6cf8-45e9-ad26-463fa8655179"
USER_ID = 23704
PREMIERE_PATH = r"A:\Program Files\Adobe Premiere Pro 2025\Adobe Premiere Pro.exe"
LOCAL_WEB_APP_URL = "http://127.0.0.1:8708/"
INSTA360_PATH = r"A:\Program Files\Insta360 Studio\Insta360 Studio.exe"
MODEL_PRPROJ = r"A:\Mathis\Documents\Adobe Workplace\Kitesurf.prproj"
DESTINATION_ROOT = r"A:\Mathis\Documents\Adobe Workplace"

BG = "#111827"
PANEL = "#1f2937"
INPUT = "#374151"
TEXT = "#f9fafb"
MUTED = "#9ca3af"
ACCENT = "#38bdf8"
manual_only = False
INVALID_WINDOWS_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4", "COM5",
    "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2", "LPT3", "LPT4", "LPT5",
    "LPT6", "LPT7", "LPT8", "LPT9",
}


@dataclass
class ImportResult:
    cancelled: bool = False
    imported: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def configure_style(root):
    """Applique une palette moderne sans dépendance supplémentaire."""
    style = ttk.Style(root)
    style.theme_use("clam")
    # Les accolades indiquent à Tcl que « Segoe UI » est un seul nom de police.
    root.option_add("*Font", "{Segoe UI} 10")
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)

    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=PANEL)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Segoe UI Semibold", 18))
    style.configure("Section.TLabel", background=PANEL, foreground=TEXT, font=("Segoe UI Semibold", 11))
    style.configure("TButton", background=INPUT, foreground=TEXT, borderwidth=0, padding=(16, 9))
    style.map("TButton", background=[("active", "#4b5563")])
    style.configure("Accent.TButton", background=ACCENT, foreground="#082f49", font=("Segoe UI Semibold", 10))
    style.map("Accent.TButton", background=[("active", "#7dd3fc")])
    style.configure("TEntry", fieldbackground=INPUT, foreground=TEXT, insertcolor=TEXT, bordercolor=INPUT)
    style.configure("TProgressbar", troughcolor=INPUT, background=ACCENT, bordercolor=INPUT, lightcolor=ACCENT, darkcolor=ACCENT)


def fetch_sessions():
    global manual_only
    url = f"https://kiter-271715.appspot.com/sessions/list/0?brodown=false&userid={USER_ID}&accesstoken={ACCESS_TOKEN}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception:
        manual_only = True
        return []


def fetch_session_details(session_id):
    url = f"https://kiter-271715.appspot.com/sessions/{ACCESS_TOKEN}/{session_id}?loadGps=false"
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return response.json()


def load_sessions_gui(root):
    """Charge les sessions sans bloquer la fenêtre principale."""
    state = {"sessions": None, "cancelled": False, "finished": False}
    for child in root.winfo_children():
        child.destroy()
    root.title("Nouveau projet kitesurf")
    root.configure(bg=BG)
    root.resizable(False, False)
    root.geometry("430x225")

    panel = ttk.Frame(root, padding=28)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Préparation du projet", style="Title.TLabel").pack(anchor="w")
    ttk.Label(panel, text="Chargement des sessions Surfr…", foreground=MUTED).pack(anchor="w", pady=(8, 18))
    progress = ttk.Progressbar(panel, mode="indeterminate", length=370)
    progress.pack(fill="x")
    progress.start(12)

    def cancel():
        state["cancelled"] = True
        root.quit()

    def continue_manually():
        global manual_only
        manual_only = True
        complete([])

    def complete(sessions):
        if not root.winfo_exists() or state["cancelled"] or state["finished"]:
            return
        progress.stop()
        state["sessions"] = sessions
        state["finished"] = True
        root.quit()

    def load():
        try:
            sessions = fetch_sessions()
        except Exception:
            sessions = []
        try:
            root.after(0, lambda: complete(sessions))
        except tk.TclError:
            pass

    ttk.Button(panel, text="Continuer en saisie manuelle", command=continue_manually).pack(anchor="e", pady=(16, 0))
    root.protocol("WM_DELETE_WINDOW", cancel)
    root.deiconify()
    root.lift()
    Thread(target=load, daemon=True).start()
    root.mainloop()
    root.withdraw()
    return None if state["cancelled"] else state["sessions"]


def sanitize_folder_name(name):
    cleaned = INVALID_WINDOWS_NAME.sub("-", name).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return "Sans nom"
    if cleaned.upper() in RESERVED_WINDOWS_NAMES:
        return f"{cleaned}-projet"
    return cleaned[:120]


def unique_directory(base_path, folder_name):
    candidate = os.path.join(base_path, folder_name)
    suffix = 2
    while os.path.exists(candidate):
        candidate = os.path.join(base_path, f"{folder_name} ({suffix})")
        suffix += 1
    return candidate


def create_project_structure(base_path, date_str, spot_name):
    folder_name = f"{date_str} - {spot_name}" if spot_name and spot_name.lower() != "spot" else date_str
    full_path = unique_directory(base_path, sanitize_folder_name(folder_name))
    os.makedirs(full_path)
    for subfolder in ["01 - Projet", "02 - Rushes", "03 - Audio", "04 - Illustrations", "05 - Export"]:
        os.makedirs(os.path.join(full_path, subfolder), exist_ok=True)
    return full_path


def copy_prproj(destination_folder, date_str):
    destination = os.path.join(destination_folder, "01 - Projet", f"Kitesurf_{date_str}.prproj")
    shutil.copy2(MODEL_PRPROJ, destination)
    return destination


def save_session_details(session_data, illustration_path):
    with open(os.path.join(illustration_path, "session_details.json"), "w", encoding="utf-8") as file:
        json.dump(session_data, file, indent=2, ensure_ascii=False)
    summary = build_session_summary(session_data)
    with open(os.path.join(illustration_path, "fiche_session.json"), "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2, ensure_ascii=False)
    with open(os.path.join(illustration_path, "fiche_session.txt"), "w", encoding="utf-8") as file:
        file.write(format_session_summary(summary))


def build_session_summary(session_data):
    epoch = session_data.get("startepoch")
    try:
        started_at = datetime.fromtimestamp(epoch // 1000).strftime("%d/%m/%Y à %H:%M") if epoch else None
    except (TypeError, ValueError, OSError):
        started_at = None
    return {
        "session_id": session_data.get("ID") or session_data.get("id"),
        "date": started_at,
        "spot": session_data.get("spot", {}).get("name") or None,
        "jumps": session_data.get("jumps"),
        "time_on_water_seconds": session_data.get("timeonwater"),
        "total_airtime_seconds": session_data.get("totalairtime"),
        "total_jump_height_m": session_data.get("totalheight"),
        "airborne_jump_distance_m": session_data.get("totaldistance"),
        "water_distance_m": session_data.get("totaldistancekitesurfing"),
        "max_jump_height_m": session_data.get("maxheight"),
        "max_jump_distance_m": session_data.get("maxdistance"),
        "max_jump_airtime_seconds": session_data.get("maxairtime"),
        "max_speed_kmh": session_data.get("maxspeed"),
    }


def format_session_value(value, suffix=""):
    if value is None:
        return "Non disponible"
    if isinstance(value, (int, float)):
        return f"{value:.1f}{suffix}" if isinstance(value, float) else f"{value}{suffix}"
    return f"{value}{suffix}"


def format_session_summary(summary):
    lines = ["FICHE DE SESSION", ""]
    time_on_water = summary["time_on_water_seconds"]
    fields = [
        ("Date", summary["date"]),
        ("Spot", summary["spot"]),
        ("Sauts", format_session_value(summary["jumps"])),
        ("Temps sur l'eau", format_duration(time_on_water) if time_on_water is not None else "Non disponible"),
        ("Temps en l'air cumulé", format_session_value(summary["total_airtime_seconds"], " s")),
        ("Hauteur cumulée", format_session_value(summary["total_jump_height_m"], " m")),
        ("Distance en l'air (sauts)", format_session_value(summary["airborne_jump_distance_m"], " m")),
        ("Distance sur l'eau", format_session_value(summary["water_distance_m"], " m")),
        ("Meilleure hauteur", format_session_value(summary["max_jump_height_m"], " m")),
        ("Meilleure distance de saut", format_session_value(summary["max_jump_distance_m"], " m")),
        ("Meilleur temps en l'air", format_session_value(summary["max_jump_airtime_seconds"], " s")),
        ("Vitesse maximale", format_session_value(summary["max_speed_kmh"], " km/h")),
    ]
    lines.extend(f"{label} : {value or 'Non disponible'}" for label, value in fields)
    return "\n".join(lines) + "\n"


def validate_configuration():
    if not os.path.isfile(MODEL_PRPROJ):
        raise FileNotFoundError(f"Modèle Premiere introuvable :\n{MODEL_PRPROJ}")
    if not os.path.isdir(DESTINATION_ROOT):
        raise FileNotFoundError(f"Dossier de destination introuvable :\n{DESTINATION_ROOT}")


def validate_application(path, application_name):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"{application_name} est introuvable :\n{path}")


def session_label(session):
    name = session.get("spot", {}).get("name", "Spot")
    epoch = session.get("startepoch")
    try:
        date = datetime.fromtimestamp(epoch // 1000).strftime("%d/%m/%Y") if epoch else "Date inconnue"
    except (TypeError, ValueError, OSError):
        date = "Date inconnue"
    return f"{name}  •  {date}"


def choose_session_gui(root, sessions):
    selected = {"date_str": None, "spot": None, "session_data": None}
    # Utiliser la fenêtre principale évite qu'une fenêtre enfant reste cachée
    # lorsque le script est lancé par double-clic.
    window = root
    for child in window.winfo_children():
        child.destroy()
    window.title("Nouveau projet kitesurf")
    window.configure(bg=BG)
    window.resizable(False, False)
    window.geometry("620x520")
    window.protocol("WM_DELETE_WINDOW", window.quit)
    window.deiconify()

    container = ttk.Frame(window, padding=28)
    container.pack(fill="both", expand=True)
    ttk.Label(container, text="Créer un nouveau projet", style="Title.TLabel").pack(anchor="w")
    ttk.Label(container, text="Choisissez une session ou renseignez les informations manuellement.", foreground=MUTED).pack(anchor="w", pady=(4, 20))

    card = ttk.Frame(container, style="Card.TFrame", padding=20)
    card.pack(fill="x")
    mode = tk.StringVar(value="session" if not manual_only else "manual")

    ttk.Radiobutton(card, text="Utiliser une session enregistrée", variable=mode, value="session").pack(anchor="w")
    session_list = tk.Listbox(card, height=7, activestyle="none", bg=INPUT, fg=TEXT, selectbackground=ACCENT,
                              selectforeground="#082f49", highlightthickness=0, relief="flat", font=("Segoe UI", 10))
    for session in sessions:
        session_list.insert(tk.END, session_label(session))
    session_list.pack(fill="x", pady=(8, 16))

    ttk.Separator(card).pack(fill="x", pady=(0, 16))
    ttk.Radiobutton(card, text="Saisie manuelle", variable=mode, value="manual").pack(anchor="w")
    manual_frame = ttk.Frame(card, style="Card.TFrame")
    manual_frame.pack(fill="x", pady=(10, 0))
    ttk.Label(manual_frame, text="Date", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(manual_frame, text="Spot", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
    date_entry = DateEntry(manual_frame, width=14, background=ACCENT, foreground="#082f49", borderwidth=0,
                           date_pattern="dd/mm/y", font=("Segoe UI", 10))
    date_entry.set_date(datetime.today())
    date_entry.grid(row=1, column=0, sticky="ew", pady=(5, 0))
    spot_entry = ttk.Entry(manual_frame)
    spot_entry.grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(5, 0))
    manual_frame.columnconfigure(0, weight=1)
    manual_frame.columnconfigure(1, weight=2)

    warning = ttk.Label(container, text="Connexion indisponible : saisie manuelle uniquement.", foreground="#fbbf24")
    if manual_only:
        warning.pack(anchor="w", pady=(12, 0))

    def refresh_inputs(*_):
        use_session = mode.get() == "session" and not manual_only
        session_list.configure(state="normal" if use_session else "disabled")
        state = "disabled" if use_session else "normal"
        date_entry.configure(state=state)
        spot_entry.configure(state=state)

    def validate():
        if mode.get() == "session" and not manual_only:
            chosen = session_list.curselection()
            if not chosen:
                messagebox.showwarning("Session manquante", "Sélectionnez une session ou choisissez la saisie manuelle.", parent=window)
                return
            data = sessions[chosen[0]]
            epoch = data.get("startepoch")
            try:
                date = datetime.fromtimestamp(epoch // 1000).strftime("%Y-%m-%d") if epoch else datetime.now().strftime("%Y-%m-%d")
            except (TypeError, ValueError, OSError):
                date = datetime.now().strftime("%Y-%m-%d")
            selected["date_str"] = date
            selected["spot"] = data.get("spot", {}).get("name", "")
            selected["session_data"] = data
        else:
            selected["date_str"] = date_entry.get_date().strftime("%Y-%m-%d")
            selected["spot"] = spot_entry.get().strip()
        window.quit()

    mode.trace_add("write", refresh_inputs)
    actions = ttk.Frame(container)
    actions.pack(fill="x", pady=(20, 0))
    ttk.Button(actions, text="Annuler", command=window.quit).pack(side="right")
    continue_button = ttk.Button(actions, text="Continuer", style="Accent.TButton", command=validate)
    continue_button.pack(side="right", padx=(0, 8))
    refresh_inputs()
    # Mise au premier plan au lancement, puis comportement normal de la fenêtre.
    window.update_idletasks()
    window.lift()
    window.attributes("-topmost", True)
    window.after(300, lambda: window.attributes("-topmost", False) if window.winfo_exists() else None)
    window.focus_force()
    root.mainloop()
    root.withdraw()
    return selected["date_str"], selected["spot"], selected["session_data"]


def select_files(root):
    selected_files = list(root.tk.splitlist(filedialog.askopenfilenames(
        parent=root,
        title="Sélectionner les rushes à importer",
    )))
    return review_files_gui(root, selected_files)


def format_size(size):
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if size < 1024 or unit == "To":
            return f"{size:.1f} {unit}" if unit != "o" else f"{size} {unit}"
        size /= 1024


def format_duration(seconds):
    seconds = max(0, int(seconds))
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    if minutes:
        return f"{minutes} min {seconds:02d} s"
    return f"{seconds} s"


def review_files_gui(root, selected_files):
    """Permet de vérifier et modifier la sélection avant de lancer l'import."""
    files = list(dict.fromkeys(selected_files))
    confirmed = {"value": False}
    window = root
    for child in window.winfo_children():
        child.destroy()
    window.title("Vérifier les rushes")
    window.configure(bg=BG)
    window.resizable(False, False)
    window.geometry("680x490")
    window.deiconify()
    window.lift()

    panel = ttk.Frame(window, padding=28)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Vérifier les rushes", style="Title.TLabel").pack(anchor="w")
    summary_label = ttk.Label(panel, foreground=MUTED)
    summary_label.pack(anchor="w", pady=(5, 18))

    listbox = tk.Listbox(panel, height=13, activestyle="none", selectmode=tk.EXTENDED, bg=INPUT, fg=TEXT, selectbackground=ACCENT,
                         selectforeground="#082f49", highlightthickness=0, relief="flat", font=("Segoe UI", 10))
    listbox.pack(fill="both", expand=True)

    def refresh_list():
        listbox.delete(0, tk.END)
        total_size = 0
        for path in files:
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            total_size += size
            listbox.insert(tk.END, f"{os.path.basename(path)}   •   {format_size(size)}")
        plural = "s" if len(files) != 1 else ""
        summary_label.configure(text=f"{len(files)} fichier{plural} sélectionné{plural}  •  {format_size(total_size)} au total")

    def add_files():
        added = root.tk.splitlist(filedialog.askopenfilenames(parent=window, title="Ajouter des rushes"))
        known_files = {os.path.normcase(path) for path in files}
        for path in added:
            if os.path.normcase(path) not in known_files:
                files.append(path)
                known_files.add(os.path.normcase(path))
        refresh_list()

    def remove_selected():
        indexes = listbox.curselection()
        for index in reversed(indexes):
            del files[index]
        refresh_list()

    def confirm():
        confirmed["value"] = True
        window.quit()

    def cancel():
        window.quit()

    list_actions = ttk.Frame(panel)
    list_actions.pack(fill="x", pady=(12, 0))
    ttk.Button(list_actions, text="Ajouter des fichiers", command=add_files).pack(side="left")
    ttk.Button(list_actions, text="Retirer la sélection", command=remove_selected).pack(side="left", padx=(8, 0))
    ttk.Button(list_actions, text="Continuer", style="Accent.TButton", command=confirm).pack(side="right")
    ttk.Button(list_actions, text="Annuler", command=cancel).pack(side="right", padx=(0, 8))

    window.protocol("WM_DELETE_WINDOW", cancel)
    refresh_list()
    window.update_idletasks()
    window.focus_force()
    root.mainloop()
    root.withdraw()
    return files if confirmed["value"] else None


class ImportCancelled(Exception):
    pass


def choose_duplicate_action(parent, filename):
    """Retourne replace, rename ou skip pour un rush déjà présent."""
    choice = messagebox.askyesnocancel(
        "Fichier déjà présent",
        f"« {filename} » existe déjà dans les rushes.\n\n"
        "Oui : remplacer le fichier existant\n"
        "Non : importer une copie renommée\n"
        "Annuler : ignorer ce fichier",
        parent=parent,
    )
    if choice is True:
        return "replace"
    if choice is False:
        return "rename"
    return "skip"


def unique_filename(path):
    base, extension = os.path.splitext(path)
    suffix = 2
    candidate = f"{base} ({suffix}){extension}"
    while os.path.exists(candidate):
        suffix += 1
        candidate = f"{base} ({suffix}){extension}"
    return candidate


def copy_files_with_progress(root, files, destination):
    """Copie les rushes par blocs afin de rendre la progression visible et exacte."""
    if not files:
        return ImportResult()

    result = ImportResult()
    available_files = []
    for source in files:
        try:
            available_files.append((source, os.path.getsize(source)))
        except OSError:
            result.errors.append(f"{os.path.basename(source)} (fichier introuvable ou inaccessible)")
    if not available_files:
        return result

    total_bytes = sum(size for _, size in available_files)
    available_space = shutil.disk_usage(destination).free
    if total_bytes > available_space:
        result.errors.append(
            f"Espace disque insuffisant : {format_size(total_bytes)} requis, {format_size(available_space)} disponibles."
        )
        return result

    copied_bytes = 0
    started_at = time.monotonic()
    cancel_requested = {"value": False}
    # Réutiliser la fenêtre principale : une Toplevel peut rester invisible
    # lorsque le script a été lancé par double-clic et que root est masqué.
    window = root
    for child in window.winfo_children():
        child.destroy()
    window.title("Import des rushes")
    window.configure(bg=BG)
    window.resizable(False, False)
    window.geometry("520x365")
    window.protocol("WM_DELETE_WINDOW", lambda: None)
    window.deiconify()
    window.lift()

    panel = ttk.Frame(window, padding=28)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Import des rushes", style="Title.TLabel").pack(anchor="w")
    count_label = ttk.Label(panel, text=f"0 / {len(available_files)} fichiers", foreground=MUTED)
    count_label.pack(anchor="w", pady=(5, 18))
    ttk.Label(panel, text="Progression totale", style="Section.TLabel").pack(anchor="w")
    progress = ttk.Progressbar(panel, length=460, mode="determinate", maximum=max(total_bytes, 1))
    progress.pack(fill="x", pady=(8, 5))
    details_label = ttk.Label(panel, text=f"0 %  •  0 o / {format_size(total_bytes)}", foreground=MUTED)
    details_label.pack(anchor="w", pady=(0, 14))

    current_label = ttk.Label(panel, text="Préparation…", style="Section.TLabel", wraplength=460)
    current_label.pack(anchor="w")
    file_progress = ttk.Progressbar(panel, length=460, mode="determinate", maximum=1)
    file_progress.pack(fill="x", pady=(8, 5))
    file_details_label = ttk.Label(panel, text="0 %", foreground=MUTED)
    file_details_label.pack(anchor="w")
    eta_label = ttk.Label(panel, text="Estimation du temps restant : calcul en cours…", foreground=MUTED)
    eta_label.pack(anchor="w", pady=(4, 12))

    def request_cancel():
        cancel_requested["value"] = True
        cancel_button.configure(text="Annulation en cours…", state="disabled")

    cancel_button = ttk.Button(panel, text="Annuler l’import", command=request_cancel)
    cancel_button.pack(anchor="e")

    def update_progress(file_copied=0, file_total=1):
        progress["value"] = copied_bytes
        percent = copied_bytes / total_bytes * 100 if total_bytes else 100
        details_label.configure(text=f"{percent:.0f} %  •  {format_size(copied_bytes)} / {format_size(total_bytes)}")
        file_progress.configure(maximum=max(file_total, 1), value=file_copied)
        file_percent = file_copied / file_total * 100 if file_total else 100
        file_details_label.configure(text=f"Fichier actuel : {file_percent:.0f} %  •  {format_size(file_copied)} / {format_size(file_total)}")
        elapsed = time.monotonic() - started_at
        if copied_bytes and elapsed >= 0.5:
            remaining_seconds = (total_bytes - copied_bytes) / (copied_bytes / elapsed)
            eta_label.configure(text=f"Temps restant estimé : {format_duration(remaining_seconds)}")
        root.update()

    root.update()

    try:
        for index, (source, source_size) in enumerate(available_files, start=1):
            if cancel_requested["value"]:
                raise ImportCancelled
            filename = os.path.basename(source)
            target = os.path.join(destination, filename)
            if os.path.exists(target):
                action = choose_duplicate_action(window, filename)
                if action == "skip":
                    copied_bytes += source_size
                    result.skipped.append(filename)
                    current_label.configure(text=f"{filename} (ignoré)")
                    update_progress(source_size, source_size)
                    continue
                if action == "rename":
                    target = unique_filename(target)
            current_label.configure(text=filename)
            count_label.configure(text=f"Fichier {index} sur {len(available_files)}")
            temporary_target = f"{target}.importing"
            if os.path.exists(temporary_target):
                temporary_target = unique_filename(temporary_target)
            current_file_bytes = 0
            try:
                with open(source, "rb") as input_file, open(temporary_target, "wb") as output_file:
                    while True:
                        if cancel_requested["value"]:
                            raise ImportCancelled
                        chunk = input_file.read(4 * 1024 * 1024)
                        if not chunk:
                            break
                        output_file.write(chunk)
                        copied_bytes += len(chunk)
                        current_file_bytes += len(chunk)
                        update_progress(current_file_bytes, source_size)
                os.replace(temporary_target, target)
                shutil.copystat(source, target)
                result.imported.append(target)
            except ImportCancelled:
                if os.path.exists(temporary_target):
                    os.remove(temporary_target)
                raise
            except OSError as error:
                if os.path.exists(temporary_target):
                    os.remove(temporary_target)
                result.errors.append(f"{filename} ({error})")
                current_label.configure(text=f"{filename} (erreur, import poursuivi)")
                root.update()
    except ImportCancelled:
        result.cancelled = True
    finally:
        window.withdraw()
    return result


def open_premiere(project_file):
    validate_application(PREMIERE_PATH, "Adobe Premiere Pro")
    subprocess.Popen([PREMIERE_PATH, os.path.normpath(project_file)])


def open_insta360(files):
    validate_application(INSTA360_PATH, "Insta360 Studio")
    subprocess.Popen([INSTA360_PATH, *files])


def choose_application(parent, has_insta360_files, import_cancelled):
    choice = {"value": None}
    window = parent
    for child in window.winfo_children():
        child.destroy()
    window.title("Projet prêt")
    window.configure(bg=BG)
    window.resizable(False, False)
    window.geometry("470x280" if has_insta360_files else "470x230")
    window.deiconify()

    panel = ttk.Frame(window, padding=28)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Projet prêt", style="Title.TLabel").pack(anchor="w")

    if import_cancelled:
        description = "L’import a été annulé. Les fichiers déjà copiés sont conservés."
    elif has_insta360_files:
        description = "Choisissez l’application à utiliser pour ces rushes 360."
    else:
        description = "Choisissez l’application à ouvrir."
    ttk.Label(panel, text=description, foreground=MUTED, wraplength=390).pack(anchor="w", pady=(6, 22))

    def select(application):
        choice["value"] = application
        window.quit()

    if has_insta360_files:
        ttk.Button(
            panel,
            text="Ouvrir dans Insta360 Studio",
            style="Accent.TButton",
            command=lambda: select("insta360"),
        ).pack(fill="x")
        ttk.Button(
            panel,
            text="Ouvrir dans Premiere Pro",
            command=lambda: select("premiere"),
        ).pack(fill="x", pady=(8, 0))
    else:
        ttk.Button(
            panel,
            text="Ouvrir dans Premiere Pro",
            style="Accent.TButton",
            command=lambda: select("premiere"),
        ).pack(fill="x")
    ttk.Button(panel, text="Ne rien ouvrir", command=lambda: select(None)).pack(anchor="e", pady=(16, 0))

    window.protocol("WM_DELETE_WINDOW", lambda: select(None))
    window.update_idletasks()
    window.lift()
    window.attributes("-topmost", True)
    window.after(300, lambda: window.attributes("-topmost", False) if window.winfo_exists() else None)
    window.focus_force()
    window.mainloop()
    window.withdraw()
    return choice["value"]


def main():
    root = tk.Tk()
    configure_style(root)
    root.withdraw()
    try:
        validate_configuration()
        sessions = load_sessions_gui(root)
        if sessions is None:
            return
        date_str, spot_name, session = choose_session_gui(root, sessions)
        if not date_str:
            return

        # La liste des sessions ne contient que le résumé et n'inclut pas les sauts.
        # Récupérer le détail complet avant de l'enregistrer dans le nouveau projet.
        if session:
            session_id = session.get("ID") or session.get("id")
            try:
                full_session = fetch_session_details(session_id) if session_id else None
                if full_session and full_session.get("jumps"):
                    session = full_session
                else:
                    messagebox.showwarning(
                        "Données de sauts indisponibles",
                        "Le détail Surfr ne contient pas la liste des sauts. Le projet sera créé, "
                        "mais le script de marqueurs ne pourra pas placer les sauts automatiquement.",
                        parent=root,
                    )
            except Exception as error:
                messagebox.showwarning(
                    "Session Surfr incomplète",
                    "Impossible de télécharger les détails avec les sauts :\n" + str(error) +
                    "\n\nLe projet sera créé avec le résumé disponible.",
                    parent=root,
                )

        selected_files = select_files(root)
        if selected_files is None:
            return
        if not selected_files and not messagebox.askyesno(
            "Aucun rush sélectionné",
            "Créer le projet sans importer de rushes ?",
            parent=root,
        ):
            return

        project_folder = create_project_structure(DESTINATION_ROOT, date_str, spot_name)
        prproj_path = copy_prproj(project_folder, date_str)
        if session:
            save_session_details(session, os.path.join(project_folder, "04 - Illustrations"))

        import_result = copy_files_with_progress(root, selected_files, os.path.join(project_folder, "02 - Rushes"))

        if import_result.errors or import_result.skipped:
            details = []
            if import_result.skipped:
                details.append(f"{len(import_result.skipped)} fichier(s) ignoré(s)")
            if import_result.errors:
                details.append(f"{len(import_result.errors)} erreur(s) d’import")
            messagebox.showwarning(
                "Import terminé avec avertissements",
                "\n".join(details + import_result.errors[:3]),
                parent=root,
            )
        insta360_files = [path for path in import_result.imported if os.path.splitext(path)[1].lower() == ".insv"]
        application = choose_application(root, bool(insta360_files), import_result.cancelled)
        if application == "insta360":
            open_insta360(insta360_files)
        elif application == "premiere":
            open_premiere(prproj_path)
            webbrowser.open_new_tab(LOCAL_WEB_APP_URL)
    except Exception as error:
        messagebox.showerror("Erreur", f"{type(error).__name__} : {error}", parent=root)
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
