# DARK COAX v1.0.0 - Assistant local Ollama
# Compatible Python 3.12+ / Windows 10-11

import json
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from datetime import datetime

APP_NAME = "DARK COAX"
APP_VERSION = "v1.0.0"
OLLAMA_URL = "http://localhost:11434"

# Q5_K_M : compromis vitesse/précision
DEFAULT_MODEL = "hf.co/bartowski/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF:Qwen2.5-Coder-7B-Instruct-abliterated-Q5_K_M.gguf"

# Réglages de génération
NUM_CTX = 8192       # mémoire de contexte (baisser à 4096 si c'est trop lent)
NUM_PREDICT = 4096   # longueur maximale d'une réponse
TEMPERATURE = 0.2    # bas = réponses de code plus rigoureuses

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DARK-COAX")
HISTORY_FILE = os.path.join(APP_DIR, "conversations.json")

BG            = "#000000"
SIDEBAR       = "#0a0a0a"
PANEL         = "#0f0f0f"
INPUT_BG      = "#1a0000"
BORDER        = "#3a0000"
TEXT          = "#ff2b2b"
MUTED         = "#a01818"
ACCENT        = "#ff0000"
ACCENT_HOVER  = "#ff4444"
USER_BG       = "#1a0000"
ASSISTANT_BG  = "#0d0000"
USER_BORDER   = "#ff0000"
ASSIST_BORDER = "#4a0000"


class DarkCoax:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} {APP_VERSION}")
        self.root.geometry("1120x760")
        self.root.minsize(820, 580)
        self.root.configure(bg=BG)

        self.events = queue.Queue()
        self.busy = False
        self.job_id = 0
        self.stop_event = None
        self.partial = []
        self.assistant_widget = None
        self.conversations = []
        self.active = None          # conversation ouverte (dictionnaire)
        self.model_var = tk.StringVar(value=DEFAULT_MODEL)
        self.status_var = tk.StringVar(value="Vérification d'Ollama…")

        self._load_history()
        self._build_ui()
        self._refresh_history()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.after(50, self._process_events)
        self.root.after(400, self.check_ollama)

    # ---------- Interface ----------

    def _build_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        side = tk.Frame(self.root, bg=SIDEBAR, width=245)
        side.grid(row=0, column=0, sticky="nsew")
        side.pack_propagate(False)

        brand = tk.Frame(side, bg=SIDEBAR)
        brand.pack(fill="x", padx=18, pady=(22, 18))
        tk.Label(brand, text="DARK", bg=SIDEBAR, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Label(brand, text=" COAX", bg=SIDEBAR, fg=ACCENT,
                 font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Label(side, text=f"ASSISTANT LOCAL  •  {APP_VERSION}", bg=SIDEBAR, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(0, 15))

        self._button(side, "+  Nouvelle conversation", self.new_chat).pack(
            fill="x", padx=14, pady=(0, 20))

        tk.Label(side, text="HISTORIQUE", bg=SIDEBAR, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(0, 8))

        # Le statut est placé avant l'historique pour rester toujours visible
        bottom = tk.Frame(side, bg=SIDEBAR)
        bottom.pack(side="bottom", fill="x", padx=16, pady=16)
        tk.Label(bottom, text="●", fg=ACCENT, bg=SIDEBAR,
                 font=("Segoe UI", 11)).pack(side="left")
        tk.Label(bottom, textvariable=self.status_var, fg=MUTED, bg=SIDEBAR,
                 font=("Segoe UI", 9), wraplength=185, justify="left").pack(side="left", padx=7)

        self.history_frame = tk.Frame(side, bg=SIDEBAR)
        self.history_frame.pack(fill="both", expand=True, padx=10)

        main = tk.Frame(self.root, bg=BG)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        top = tk.Frame(main, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=26)
        top.grid_columnconfigure(0, weight=1)
        tk.Label(top, text=f"{APP_NAME}  {APP_VERSION}", bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w", pady=17)
        tk.Label(top, text="OLLAMA  •  LOCAL", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1, sticky="e", padx=5)

        chat_wrap = tk.Frame(main, bg=BG)
        chat_wrap.grid(row=1, column=0, sticky="nsew", padx=26)
        chat_wrap.grid_rowconfigure(0, weight=1)
        chat_wrap.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(chat_wrap, bg=BG, highlightthickness=0, height=100)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(chat_wrap, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)

        self.messages_frame = tk.Frame(self.canvas, bg=BG)
        self.messages_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.messages_frame, anchor="nw")
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        composer = tk.Frame(main, bg=PANEL, highlightbackground=BORDER,
                            highlightthickness=1)
        composer.grid(row=2, column=0, sticky="ew", padx=26, pady=(14, 12))
        composer.grid_columnconfigure(0, weight=1)

        self.prompt = tk.Text(composer, height=3, bg=PANEL, fg=TEXT,
                              insertbackground=ACCENT, relief="flat", wrap="word",
                              font=("Segoe UI", 11), padx=14, pady=12, undo=True)
        self.prompt.grid(row=0, column=0, sticky="ew")
        self.prompt.bind("<Return>", self._enter_send)
        self.prompt.focus_set()

        controls = tk.Frame(composer, bg=PANEL)
        controls.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 9))
        tk.Label(controls, text="Entrée pour envoyer • Maj+Entrée pour une ligne",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        self.send_button = self._button(controls, "Envoyer  ➤", self._send_or_stop)
        self.send_button.pack(side="right")

        model_bar = tk.Frame(main, bg=BG)
        model_bar.grid(row=3, column=0, sticky="ew", padx=28, pady=(0, 12))
        tk.Label(model_bar, text="Modèle :", bg=BG, fg=MUTED,
                 font=("Segoe UI", 8)).pack(side="left")
        entry = tk.Entry(model_bar, textvariable=self.model_var, bg=BG, fg=TEXT,
                         insertbackground=ACCENT, relief="flat", font=("Segoe UI", 8))
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<Return>", lambda e: self.check_ollama())
        entry.bind("<FocusOut>", lambda e: self.check_ollama())

        self._show_welcome()

    def _button(self, parent, label, command):
        b = tk.Button(parent, text=label, command=command, bg=ACCENT, fg="#000000",
                      activebackground=ACCENT_HOVER, activeforeground="#000000",
                      relief="flat", bd=0, padx=13, pady=9,
                      font=("Segoe UI", 9, "bold"), cursor="hand2")
        b.bind("<Enter>", lambda e: b.configure(bg=ACCENT_HOVER))
        b.bind("<Leave>", lambda e: b.configure(bg=ACCENT))
        return b

    def _on_canvas_resize(self, event):
        self.canvas.itemconfigure(self.canvas_window, width=event.width)

    def _on_mousewheel(self, event):
        if not str(event.widget).startswith(str(self.canvas)):
            return
        if self.canvas.yview() == (0.0, 1.0):
            return
        self.canvas.yview_scroll(-3 if event.delta > 0 else 3, "units")

    def _clear_messages(self):
        for w in self.messages_frame.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0.0)

    def _show_welcome(self):
        self._clear_messages()
        wrap = tk.Frame(self.messages_frame, bg=BG)
        wrap.pack(fill="both", expand=True, pady=80)
        tk.Label(wrap, text=f"{APP_NAME}  {APP_VERSION}", bg=BG, fg=TEXT,
                 font=("Segoe UI", 24, "bold")).pack()
        tk.Label(wrap, text="Assistant IA local • Ollama\nÉcris un message pour commencer.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11), justify="center").pack(pady=10)

    def _make_bubble(self, role, text=""):
        is_user = role == "user"
        bubble_bg = USER_BG if is_user else ASSISTANT_BG

        outer = tk.Frame(self.messages_frame, bg=BG)
        outer.pack(fill="x", padx=4, pady=6)
        card = tk.Frame(outer, bg=bubble_bg, highlightthickness=1,
                        highlightbackground=USER_BORDER if is_user else ASSIST_BORDER)
        card.pack(fill="x", expand=True)

        header = tk.Frame(card, bg=bubble_bg)
        header.pack(fill="x", padx=12, pady=(8, 0))
        tk.Label(header, text="VOUS" if is_user else APP_NAME, bg=bubble_bg,
                 fg=ACCENT if is_user else TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left")

        txt = tk.Text(card, bg=bubble_bg, fg=TEXT, relief="flat", wrap="word",
                      font=("Segoe UI", 11), padx=12, pady=6, height=1,
                      borderwidth=0, highlightthickness=0,
                      selectbackground=BORDER, inactiveselectbackground=BORDER)
        tk.Button(header, text="Copier", command=lambda: self._copy(txt),
                  bg=bubble_bg, fg=MUTED, activebackground=BORDER,
                  activeforeground=TEXT, relief="flat", bd=0,
                  font=("Segoe UI", 8), cursor="hand2").pack(side="right")
        txt.pack(fill="x", expand=True, padx=2, pady=(0, 6))
        txt.insert("1.0", text)
        txt.configure(state="disabled")
        txt.bind("<Button-1>", lambda e: txt.focus_set())
        txt.bind("<Configure>", lambda e: self._fit_height(txt))
        self._fit_height(txt)
        return txt

    def _fit_height(self, txt):
        # Compte les lignes affichées, renvois automatiques compris
        count = txt.count("1.0", "end", "displaylines")
        if isinstance(count, tuple):
            count = count[0]
        height = max(1, count or 1)
        if int(txt.cget("height")) != height:
            txt.configure(height=height)
        txt.yview_moveto(0.0)

    def _copy(self, txt):
        self.root.clipboard_clear()
        self.root.clipboard_append(txt.get("1.0", "end-1c"))

    def _append_to_bubble(self, txt, chunk):
        follow = self.canvas.yview()[1] >= 0.98
        txt.configure(state="normal")
        txt.insert("end", chunk)
        txt.configure(state="disabled")
        self._fit_height(txt)
        if follow:
            self._scroll_bottom()

    def _scroll_bottom(self):
        self.root.update_idletasks()
        if self.messages_frame.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.yview_moveto(1.0)

    # ---------- Envoi et réception ----------

    def _enter_send(self, event):
        if event.state & 0x0001:      # Maj enfoncée : nouvelle ligne
            return None
        if not self.busy:
            self.send_message()
        return "break"

    def _send_or_stop(self):
        if self.busy:
            self.stop_generation()
        else:
            self.send_message()

    def send_message(self):
        if self.busy:
            return
        prompt = self.prompt.get("1.0", "end-1c").strip()
        if not prompt:
            return
        model = self.model_var.get().strip()
        if not model:
            messagebox.showwarning(APP_NAME, "Indique le nom du modèle Ollama.")
            return

        if self.active is None:
            self._clear_messages()
            self.active = {"title": prompt[:42].replace("\n", " "), "messages": []}
        self.active["messages"].append({"role": "user", "content": prompt})
        self.prompt.delete("1.0", "end")
        self.prompt.edit_reset()

        self.busy = True
        self.job_id += 1
        self.partial = []
        self.stop_event = threading.Event()
        self._save_active()

        self._make_bubble("user", prompt)
        self.assistant_widget = self._make_bubble("assistant")
        self._scroll_bottom()
        self.send_button.configure(text="Arrêter  ■")
        self.status_var.set("Génération en cours…")

        messages = [dict(m) for m in self.active["messages"]]
        threading.Thread(target=self._chat_worker,
                         args=(self.job_id, self.stop_event, model, messages),
                         daemon=True).start()

    def _chat_worker(self, job, stop, model, messages):
        payload = json.dumps({
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {
                "num_ctx": NUM_CTX,
                "num_predict": NUM_PREDICT,
                "temperature": TEMPERATURE,
            },
        }).encode("utf-8")
        req = Request(OLLAMA_URL + "/api/chat", data=payload,
                      headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(req, timeout=600) as response:
                for raw in response:
                    if stop.is_set():
                        return
                    if not raw.strip():
                        continue
                    item = json.loads(raw.decode("utf-8"))
                    if item.get("error"):
                        self.events.put((job, "error", f"Erreur Ollama : {item['error']}"))
                        return
                    part = item.get("message", {}).get("content", "")
                    if part:
                        self.events.put((job, "chunk", part))
                    if item.get("done"):
                        self.events.put((job, "done", item.get("done_reason", "")))
                        return
            self.events.put((job, "error", "La réponse a été interrompue par Ollama."))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self.events.put((job, "error", f"Erreur Ollama ({exc.code}) : {detail}"))
        except (URLError, TimeoutError, OSError) as exc:
            self.events.put((job, "error",
                             "Impossible de joindre Ollama.\n"
                             "Vérifie qu'Ollama est lancé et que l'adresse "
                             f"{OLLAMA_URL} est accessible.\n\nDétail : {exc}"))
        except Exception as exc:
            self.events.put((job, "error", f"Erreur inattendue : {exc}"))

    def stop_generation(self):
        if not self.busy:
            return
        self.stop_event.set()
        self._append_to_bubble(self.assistant_widget, "\n\n[Réponse arrêtée]")
        self._finish("Génération arrêtée")

    def _finish(self, status):
        """Termine une génération (réussie, arrêtée ou en erreur)."""
        answer = "".join(self.partial)
        messages = self.active["messages"]
        if answer:
            messages.append({"role": "assistant", "content": answer})
        else:
            # Aucune réponse : on retire la question et on la remet dans la saisie
            question = messages.pop()["content"]
            if not self.prompt.get("1.0", "end-1c").strip():
                self.prompt.delete("1.0", "end")
                self.prompt.insert("1.0", question)
        self.busy = False
        self.job_id += 1          # ignore les messages tardifs de l'ancien thread
        self.partial = []
        self.send_button.configure(text="Envoyer  ➤")
        self.status_var.set(status)
        if messages:
            self._save_active()
        else:
            self._remove(self.active)
            self.active = None
            self._write_history()
            self._refresh_history()

    def _process_events(self):
        try:
            while True:
                job, kind, data = self.events.get_nowait()
                if kind == "status":
                    if not self.busy:
                        self.status_var.set(data)
                elif job != self.job_id or not self.busy:
                    continue
                elif kind == "chunk":
                    self.partial.append(data)
                    self._append_to_bubble(self.assistant_widget, data)
                elif kind == "done":
                    if data == "length":
                        self._append_to_bubble(
                            self.assistant_widget,
                            "\n\n[Limite de longueur atteinte : écris « continue »]")
                    self._finish("Connecté à Ollama")
                elif kind == "error":
                    self._append_to_bubble(self.assistant_widget, "\n\n" + data)
                    self._finish("Erreur : voir le message")
        except queue.Empty:
            pass
        finally:
            self.root.after(50, self._process_events)

    def check_ollama(self):
        model = self.model_var.get().strip()

        def worker():
            try:
                with urlopen(OLLAMA_URL + "/api/tags", timeout=3) as response:
                    data = json.loads(response.read().decode("utf-8"))
                names = {m.get("name", "").lower() for m in data.get("models", [])}
                wanted = model.lower()
                if wanted in names or wanted + ":latest" in names:
                    status = "Ollama connecté"
                else:
                    status = "Ollama connecté, mais modèle non trouvé (voir « ollama list »)"
            except Exception:
                status = "Ollama non détecté"
            self.events.put((0, "status", status))

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Conversations ----------

    def _refuse_if_busy(self):
        if self.busy:
            messagebox.showinfo(APP_NAME, "Attends la fin de la réponse ou clique sur Arrêter.")
        return self.busy

    def new_chat(self):
        if self._refuse_if_busy():
            return
        self.active = None
        self._show_welcome()
        self._refresh_history()
        self.prompt.focus_set()

    def open_conversation(self, item):
        if self._refuse_if_busy() or item is self.active:
            return
        self.active = item
        self._clear_messages()
        for msg in item["messages"]:
            self._make_bubble(msg["role"], msg["content"])
        self._refresh_history()
        self._scroll_bottom()

    def delete_conversation(self, item):
        if self._refuse_if_busy():
            return
        title = item.get("title", "Conversation")
        if not messagebox.askyesno(APP_NAME, f"Supprimer « {title[:40]} » ?"):
            return
        self._remove(item)
        if item is self.active:
            self.active = None
            self._show_welcome()
        self._write_history()
        self._refresh_history()

    def _remove(self, item):
        # Comparaison par identité : deux conversations peuvent avoir le même contenu
        self.conversations = [c for c in self.conversations if c is not item]

    def _save_active(self):
        """Place la conversation active en tête de l'historique et l'enregistre."""
        if self.active is None:
            return
        self.active["updated"] = datetime.now().isoformat(timespec="seconds")
        self._remove(self.active)
        self.conversations.insert(0, self.active)
        del self.conversations[50:]
        self._write_history()
        self._refresh_history()

    def _load_history(self):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("format inattendu")
            self.conversations = [
                c for c in data
                if isinstance(c, dict) and isinstance(c.get("messages"), list)
                and all(isinstance(m, dict) and "role" in m and "content" in m
                        for m in c["messages"])
            ]
        except FileNotFoundError:
            self.conversations = []
        except (OSError, ValueError):
            self.conversations = []
            backup = f"{HISTORY_FILE}.{datetime.now():%Y%m%d-%H%M%S}.bak"
            try:
                os.replace(HISTORY_FILE, backup)
                messagebox.showwarning(
                    APP_NAME, f"Historique illisible. Une copie a été gardée :\n{backup}")
            except OSError:
                messagebox.showwarning(APP_NAME, "Historique illisible.")

    def _write_history(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            temp = HISTORY_FILE + ".tmp"
            with open(temp, "w", encoding="utf-8") as f:
                json.dump(self.conversations, f, ensure_ascii=False, indent=2)
            os.replace(temp, HISTORY_FILE)
        except OSError as exc:
            self.status_var.set(f"Historique non enregistré : {exc}")

    def _refresh_history(self):
        for widget in self.history_frame.winfo_children():
            widget.destroy()
        for item in self.conversations[:30]:
            bg = INPUT_BG if item is self.active else SIDEBAR
            row = tk.Frame(self.history_frame, bg=bg)
            row.pack(fill="x", pady=1)
            x = tk.Button(row, text="✕",
                          command=lambda c=item: self.delete_conversation(c),
                          bg=bg, fg=MUTED, activebackground=ACCENT,
                          activeforeground="#000000", relief="flat", bd=0,
                          font=("Segoe UI", 9, "bold"), padx=6, pady=8, cursor="hand2")
            x.pack(side="right")
            b = tk.Button(row, text="  " + item.get("title", "Conversation")[:26],
                          command=lambda c=item: self.open_conversation(c),
                          anchor="w", bg=bg, fg=TEXT, activebackground=INPUT_BG,
                          activeforeground=TEXT, relief="flat", bd=0,
                          font=("Segoe UI", 9), padx=8, pady=8, cursor="hand2")
            b.pack(side="left", fill="x", expand=True)
            b.bind("<Button-3>", lambda e, c=item: self._history_context_menu(e, c))

    def _history_context_menu(self, event, item):
        menu = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=TEXT,
                       activebackground=ACCENT, activeforeground="#000000")
        menu.add_command(label="Ouvrir", command=lambda: self.open_conversation(item))
        menu.add_separator()
        menu.add_command(label="Supprimer", command=lambda: self.delete_conversation(item))
        menu.tk_popup(event.x_root, event.y_root)

    def _on_close(self):
        if self.busy:
            self.stop_event.set()
            self._finish("Fermeture")
        self.root.destroy()


def main():
    root = tk.Tk()
    DarkCoax(root)
    root.mainloop()


if __name__ == "__main__":
    main()
