import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import requests
from tkcalendar import DateEntry


ACCESS_TOKEN = "132ee806-6cf8-45e9-ad26-463fa8655179"
USER_ID = 23704
PREMIERE_PATH = r"A:\Program Files\Adobe Premiere Pro 2020\Adobe Premiere Pro.exe"
MODEL_PRPROJ = r"A:\Mathis\Documents\Adobe Workplace\Kitesurf.prproj"
DESTINATION_ROOT = r"A:\Mathis\Documents\Adobe Workplace"
EXTEND_SCRIPT_PATH = r"C:\Program Files (x86)\Adobe\Adobe ExtendScript Toolkit CC\ExtendScript Toolkit.exe"

BG = "#111827"
PANEL = "#1f2937"
INPUT = "#374151"
TEXT = "#f9fafb"
MUTED = "#9ca3af"
ACCENT = "#38bdf8"
SUCCESS = "#34d399"

manual_only = False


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
    except requests.RequestException:
        manual_only = True
        return []


def fetch_session_details(session_id):
    url = f"https://kiter-271715.appspot.com/sessions/{ACCESS_TOKEN}/{session_id}?loadGps=false"
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return response.json()


def create_project_structure(base_path, date_str, spot_name):
    folder_name = f"{date_str} - {spot_name}" if spot_name and spot_name.lower() != "spot" else date_str
    full_path = os.path.normpath(os.path.join(base_path, folder_name.replace("/", "-").replace("\\", "-")))
    os.makedirs(full_path, exist_ok=True)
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
            try:
                data = fetch_session_details(sessions[chosen[0]]["ID"])
            except requests.RequestException as error:
                messagebox.showerror("Impossible de charger la session", str(error), parent=window)
                return
            epoch = data.get("startepoch")
            selected["date_str"] = datetime.fromtimestamp(epoch // 1000).strftime("%Y-%m-%d") if epoch else datetime.now().strftime("%Y-%m-%d")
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
    ttk.Button(actions, text="Continuer", style="Accent.TButton", command=validate).pack(side="right", padx=(0, 8))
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
    return root.tk.splitlist(filedialog.askopenfilenames(parent=root, title="Sélectionner les rushes à importer"))


def format_size(size):
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if size < 1024 or unit == "To":
            return f"{size:.1f} {unit}" if unit != "o" else f"{size} {unit}"
        size /= 1024


def copy_files_with_progress(root, files, destination):
    """Copie les rushes par blocs afin de rendre la progression visible et exacte."""
    if not files:
        return
    total_bytes = sum(os.path.getsize(file) for file in files)
    copied_bytes = 0
    window = tk.Toplevel(root)
    window.title("Import des rushes")
    window.configure(bg=BG)
    window.resizable(False, False)
    window.transient(root)
    window.grab_set()
    window.protocol("WM_DELETE_WINDOW", lambda: None)

    panel = ttk.Frame(window, padding=28)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Import des rushes", style="Title.TLabel").pack(anchor="w")
    count_label = ttk.Label(panel, text=f"0 / {len(files)} fichiers", foreground=MUTED)
    count_label.pack(anchor="w", pady=(5, 18))
    current_label = ttk.Label(panel, text="Préparation…", style="Section.TLabel", wraplength=460)
    current_label.pack(anchor="w")
    progress = ttk.Progressbar(panel, length=460, mode="determinate", maximum=max(total_bytes, 1))
    progress.pack(fill="x", pady=(12, 6))
    details_label = ttk.Label(panel, text=f"0 %  •  0 o / {format_size(total_bytes)}", foreground=MUTED)
    details_label.pack(anchor="w")
    root.update_idletasks()

    try:
        for index, source in enumerate(files, start=1):
            filename = os.path.basename(source)
            target = os.path.join(destination, filename)
            current_label.configure(text=filename)
            count_label.configure(text=f"Fichier {index} sur {len(files)}")
            with open(source, "rb") as input_file, open(target, "wb") as output_file:
                while True:
                    chunk = input_file.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    output_file.write(chunk)
                    copied_bytes += len(chunk)
                    progress["value"] = copied_bytes
                    percent = copied_bytes / total_bytes * 100 if total_bytes else 100
                    details_label.configure(text=f"{percent:.0f} %  •  {format_size(copied_bytes)} / {format_size(total_bytes)}")
                    root.update_idletasks()
            shutil.copystat(source, target)
    finally:
        window.grab_release()
        window.destroy()


def open_premiere(project_file):
    subprocess.Popen([PREMIERE_PATH, os.path.normpath(project_file)])


def open_extend_script():
    jsx_path = r"A:\Mathis\Documents\Adobe Scripts\First setup.jsx"
    subprocess.Popen([EXTEND_SCRIPT_PATH, jsx_path])


def main():
    root = tk.Tk()
    configure_style(root)
    root.withdraw()
    try:
        sessions = fetch_sessions()
        date_str, spot_name, session = choose_session_gui(root, sessions)
        if not date_str:
            return

        project_folder = create_project_structure(DESTINATION_ROOT, date_str, spot_name)
        prproj_path = copy_prproj(project_folder, date_str)
        if session:
            save_session_details(session, os.path.join(project_folder, "04 - Illustrations"))

        selected_files = select_files(root)
        copy_files_with_progress(root, selected_files, os.path.join(project_folder, "02 - Rushes"))

        if messagebox.askyesno("Projet prêt", "Le projet a été créé. Voulez-vous l’ouvrir dans Premiere Pro ?", parent=root):
            open_premiere(prproj_path)
            open_extend_script()
        else:
            messagebox.showinfo("Projet prêt", f"Projet créé dans :\n{project_folder}", parent=root)
    except Exception as error:
        messagebox.showerror("Erreur", str(error), parent=root)
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
