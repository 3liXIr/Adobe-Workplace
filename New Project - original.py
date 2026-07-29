import os
import requests
import json
import shutil
import subprocess
from datetime import datetime
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from tkcalendar import DateEntry

def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

ACCESS_TOKEN = "132ee806-6cf8-45e9-ad26-463fa8655179"
USER_ID = 23704
PREMIERE_PATH = r"A:\Program Files\Adobe Premiere Pro 2020\Adobe Premiere Pro.exe"
MODEL_PRPROJ = r"A:\Mathis\Documents\Adobe Workplace\Kitesurf.prproj"
DESTINATION_ROOT = r"A:\Mathis\Documents\Adobe Workplace"
EXTEND_SCRIPT_PATH = r"C:\Program Files (x86)\Adobe\Adobe ExtendScript Toolkit CC\ExtendScript Toolkit.exe"

manual_only = False

def fetch_sessions():
    global manual_only
    url = f"https://kiter-271715.appspot.com/sessions/list/0?brodown=false&userid={USER_ID}&accesstoken={ACCESS_TOKEN}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, requests.ConnectionError):
        manual_only = True
        return []

def fetch_session_details(session_id):
    url = f"https://kiter-271715.appspot.com/sessions/{ACCESS_TOKEN}/{session_id}?loadGps=false"
    response = requests.get(url)
    response.raise_for_status()
    return response.json()

def create_project_structure(base_path, date_str, spot_name):
    if spot_name and spot_name.lower() != "spot":
        folder_name = f"{date_str} - {spot_name}"
    else:
        folder_name = f"{date_str}"
    safe_folder_name = folder_name.replace("/", "-").replace("\\", "-")
    full_path = os.path.normpath(os.path.join(base_path, safe_folder_name))
    os.makedirs(full_path, exist_ok=True)
    for subfolder in ["01 - Projet", "02 - Rushes", "03 - Audio", "04 - Illustrations", "05 - Export"]:
        os.makedirs(os.path.join(full_path, subfolder), exist_ok=True)
    return full_path

def copy_prproj(destination_folder, date_str):
    project_name = f"Kitesurf_{date_str}.prproj"
    dest = os.path.join(destination_folder, "01 - Projet", project_name)
    shutil.copy2(MODEL_PRPROJ, dest)
    return dest

def save_session_details(session_data, illustration_path):
    dest = os.path.join(illustration_path, "session_details.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(session_data, f, indent=2, ensure_ascii=False)

def prompt_user_to_select_files():
    root = tk.Tk()
    root.withdraw()
    root.wm_attributes('-topmost', 1)
    files = filedialog.askopenfilenames(title="Sélectionnez les fichiers à importer dans 'Rushes'")
    return root.tk.splitlist(files)

def choose_session_gui(sessions):
    selected_session = {"date_str": None, "spot": None, "session_data": None}

    def on_validate():
        if var_choice.get() == 1 and not manual_only:
            index = listbox.curselection()
            if index:
                idx = index[0]
                session = sessions[idx]
                session_data = fetch_session_details(session["ID"])
                epoch = session_data.get("startepoch")
                if epoch:
                    date = datetime.fromtimestamp(epoch // 1000)
                    selected_session["date_str"] = date.strftime("%Y-%m-%d")
                else:
                    selected_session["date_str"] = datetime.now().strftime("%Y-%m-%d")
                selected_session["spot"] = session_data.get("spot", {}).get("name", "")
                selected_session["session_data"] = session_data
        else:
            selected_date = date_entry.get_date()
            selected_session["date_str"] = selected_date.strftime("%Y-%m-%d")
            spot = spot_entry.get()
            selected_session["spot"] = spot if spot and spot != "Nom du spot" else ""
        window.quit()

    def toggle_inputs():
        if var_choice.get() == 1 and not manual_only:
            listbox.config(state="normal")
            date_entry.config(state="disabled")
            spot_entry.config(state="disabled")
        else:
            var_choice.set(2)
            listbox.config(state="disabled")
            date_entry.config(state="normal")
            spot_entry.config(state="normal")

    window = tk.Tk()
    window.title("Sélection de la session")
    window.configure(bg="#2e2e2e")
    window.geometry("640x520")

    var_choice = tk.IntVar(value=1 if not manual_only else 2)

    frame_options = tk.Frame(window, bg="#2e2e2e")
    frame_options.pack(pady=10)

    rb1 = tk.Radiobutton(frame_options, text="Choisir une session existante", variable=var_choice, value=1,
                         command=toggle_inputs, bg="#2e2e2e", fg="white", selectcolor="#2e2e2e")
    rb1.pack(anchor="w")
    rb2 = tk.Radiobutton(frame_options, text="Saisie manuelle", variable=var_choice, value=2,
                         command=toggle_inputs, bg="#2e2e2e", fg="white", selectcolor="#2e2e2e")
    rb2.pack(anchor="w")

    if manual_only:
        rb1.config(state="disabled")
        tk.Label(window, text="⚠️ Connexion impossible. Saisie manuelle uniquement.", fg="orange", bg="#2e2e2e").pack()

    listbox = tk.Listbox(window, width=80, height=10, bg="#1e1e1e", fg="white", selectbackground="#444444")
    for s in sessions:
        name = s.get("spot", {}).get("name", "Spot")
        epoch = s.get("startepoch")
        try:
            date = datetime.fromtimestamp(epoch // 1000).strftime("%Y-%m-%d") if epoch else "(date inconnue)"
        except:
            date = "(date inconnue)"
        listbox.insert(tk.END, f"{name} - {date}")
    listbox.pack(pady=5)

    separator = tk.Frame(window, height=2, bd=1, relief=tk.SUNKEN, bg="#444444")
    separator.pack(fill=tk.X, padx=5, pady=10)

    date_entry = DateEntry(window, width=12, background='darkblue', foreground='white', borderwidth=2)
    date_entry.set_date(datetime.today())
    date_entry.pack(pady=5)

    spot_entry = tk.Entry(window, fg="gray", bg="#1e1e1e", insertbackground="white")
    spot_entry.insert(0, "Nom du spot")
    def clear_placeholder(event):
        if spot_entry.get() == "Nom du spot":
            spot_entry.delete(0, tk.END)
            spot_entry.config(fg="white")
    spot_entry.bind("<FocusIn>", clear_placeholder)
    spot_entry.pack(pady=5)

    tk.Button(window, text="Valider", command=on_validate).pack(pady=15)

    toggle_inputs()
    window.mainloop()
    window.destroy()

    return selected_session["date_str"], selected_session["spot"], selected_session["session_data"]

def open_premiere(project_file):
    subprocess.Popen([PREMIERE_PATH, os.path.normpath(project_file)])

def open_extend_script():
    jsx_path = os.path.normpath("A:\Mathis\Documents\Adobe Scripts\First setup.jsx")
    subprocess.Popen(f'"{EXTEND_SCRIPT_PATH}" "{jsx_path}"', shell=True)

def main():
    try:
        print("🔍 Récupération des sessions...")
        sessions = fetch_sessions()
        date_str, spot_name, session = choose_session_gui(sessions)

        print(f"📂 Création du projet pour {date_str} - {spot_name}...")
        project_folder = create_project_structure(DESTINATION_ROOT, date_str, spot_name)

        print("📄 Copie du modèle .prproj...")
        prproj_path = copy_prproj(project_folder, date_str)

        if session:
            print("📝 Sauvegarde des détails de la session...")
            save_session_details(session, os.path.join(project_folder, "04 - Illustrations"))

        print("📂 Sélection des fichiers à copier dans Rushes...")
        selected_files = prompt_user_to_select_files()
        rushes_folder = os.path.join(project_folder, "02 - Rushes")
        for file in selected_files:
            shutil.copy2(file, rushes_folder)

        if messagebox.askyesno("Ouvrir le projet", "Souhaitez-vous ouvrir le projet dans Premiere Pro ?"):
            print("🚀 Ouverture de Premiere Pro...")
            open_premiere(prproj_path)

            print("▶️ Lancement d'ExtendScript...")
            open_extend_script()

        print("\n✅ Projet initialisé avec succès !")

    except Exception as e:
        print(f"❌ Erreur : {e}")

if __name__ == "__main__":
    main()
