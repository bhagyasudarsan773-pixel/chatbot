import tkinter as tk
from tkinter import ttk, messagebox
import threading
import os
import sys
import subprocess
import datetime
import config

class ChatbotGUI:
    def __init__(self, root, brain, stt_manager, tts_manager, logger):
        self.root = root
        self.brain = brain
        self.stt = stt_manager
        self.tts = tts_manager
        self.logger = logger
        
        self.root.title("Antigravity Interactive Chatbot (Text & Voice)")
        self.root.geometry("850x650")
        self.root.minsize(700, 500)
        
        # UI Styling Colors
        self.color_bg = "#121212"
        self.color_panel = "#1e1e1e"
        self.color_accent = "#0078d4"
        self.color_accent_hover = "#1084e3"
        self.color_text = "#e0e0e0"
        self.color_text_muted = "#888888"
        self.color_user_msg = "#2b5a8f"
        self.color_bot_msg = "#2d2d30"
        self.color_status_ok = "#107c41"
        self.color_status_warning = "#d83b01"
        
        self.root.configure(bg=self.color_bg)
        
        # Configure Styles
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        # Apply dark mode styles to ttk widgets
        self.style.configure(".", background=self.color_bg, foreground=self.color_text)
        self.style.configure("TFrame", background=self.color_bg)
        self.style.configure("Panel.TFrame", background=self.color_panel)
        
        self.style.configure("TLabel", background=self.color_bg, foreground=self.color_text, font=("Segoe UI", 10))
        self.style.configure("Panel.TLabel", background=self.color_panel, foreground=self.color_text)
        self.style.configure("Header.TLabel", background=self.color_panel, foreground=self.color_text, font=("Segoe UI", 12, "bold"))
        self.style.configure("Status.TLabel", background=self.color_panel, foreground=self.color_text_muted, font=("Segoe UI", 9, "italic"))
        
        self.style.configure("TButton", background=self.color_accent, foreground="white", borderwidth=0, font=("Segoe UI", 10, "bold"))
        self.style.map("TButton",
            background=[("active", self.color_accent_hover), ("disabled", "#333333")],
            foreground=[("disabled", "#777777")]
        )
        
        self.style.configure("Action.TButton", background="#333333", foreground=self.color_text, borderwidth=0)
        self.style.map("Action.TButton", background=[("active", "#444444")])
        
        self.style.configure("Mic.TButton", background="#c8102e", foreground="white", font=("Segoe UI", 10, "bold"))
        self.style.map("Mic.TButton", background=[("active", "#e81123"), ("disabled", "#333333")])

        # Track UI States
        self.is_recording = False
        self.tts_enabled_var = tk.BooleanVar(value=self.tts.enabled)
        
        self.build_ui()
        self.check_system_status()
        
        # Speak greeting
        greeting = "Hello! I am ready. How can I help you today?"
        self.insert_chat_message("System", greeting, "System")
        self.tts.speak(greeting)

    def build_ui(self):
        # Master Grid Layout
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        
        # 1. HEADER PANEL
        header_frame = ttk.Frame(self.root, style="Panel.TFrame", padding=10)
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        header_frame.columnconfigure(1, weight=1)
        
        # Status Light Canvas
        self.status_canvas = tk.Canvas(header_frame, width=16, height=16, bg=self.color_panel, bd=0, highlightthickness=0)
        self.status_canvas.grid(row=0, column=0, padx=(5, 10))
        self.status_dot = self.status_canvas.create_oval(2, 2, 14, 14, fill=self.color_status_warning)
        
        self.status_label = ttk.Label(header_frame, text="Initializing...", style="Header.TLabel")
        self.status_label.grid(row=0, column=1, sticky="w")
        
        self.api_label = ttk.Label(header_frame, text="Gemini Status", style="Status.TLabel")
        self.api_label.grid(row=0, column=2, padx=10)

        # 2. MAIN CONTENT (CHAT HISTORY & SIDEBAR)
        main_content = ttk.Frame(self.root)
        main_content.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        main_content.columnconfigure(0, weight=4) # Chat Area
        main_content.columnconfigure(1, weight=1) # Settings Sidebar
        main_content.rowconfigure(0, weight=1)
        
        # Chat History Container
        chat_container = ttk.Frame(main_content)
        chat_container.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        chat_container.columnconfigure(0, weight=1)
        chat_container.rowconfigure(0, weight=1)
        
        # Chat Display Text Box
        self.chat_display = tk.Text(
            chat_container, 
            bg="#1a1a1a", 
            fg=self.color_text, 
            font=("Consolas", 10.5), 
            wrap="word", 
            state="disabled",
            bd=0, 
            padx=15, 
            pady=15,
            highlightbackground="#2d2d2d",
            highlightthickness=1
        )
        self.chat_display.grid(row=0, column=0, sticky="nsew")
        
        # Tags for text styling
        self.chat_display.tag_configure("system_header", foreground=self.color_accent, font=("Consolas", 10, "bold"))
        self.chat_display.tag_configure("user_header", foreground="#57a6ff", font=("Consolas", 10, "bold"))
        self.chat_display.tag_configure("bot_header", foreground="#34c759", font=("Consolas", 10, "bold"))
        self.chat_display.tag_configure("timestamp", foreground=self.color_text_muted, font=("Consolas", 9))
        self.chat_display.tag_configure("message_text", font=("Segoe UI", 11))
        
        scrollbar = ttk.Scrollbar(chat_container, orient="vertical", command=self.chat_display.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.chat_display.configure(yscrollcommand=scrollbar.set)
        
        # SIDEBAR PANEL (SETTINGS & UTILITIES)
        sidebar = ttk.Frame(main_content, style="Panel.TFrame", padding=12)
        sidebar.grid(row=0, column=1, sticky="nsew")
        
        # TTS Title
        tts_title = ttk.Label(sidebar, text="Voice Settings", style="Panel.TLabel", font=("Segoe UI", 11, "bold"))
        tts_title.pack(anchor="w", pady=(0, 10))
        
        # TTS Mute Toggle
        tts_chk = ttk.Checkbutton(
            sidebar, 
            text="Enable Speech Output", 
            variable=self.tts_enabled_var, 
            command=self.toggle_tts
        )
        tts_chk.pack(anchor="w", pady=5)
        
        # Voice Dropdown
        ttk.Label(sidebar, text="Select Voice:", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.voice_var = tk.StringVar()
        self.voice_dropdown = ttk.Combobox(sidebar, textvariable=self.voice_var, state="readonly")
        self.voice_dropdown.pack(fill="x", pady=2)
        self.voice_dropdown.bind("<<ComboboxSelected>>", self.on_voice_changed)
        
        # Speed Slider
        ttk.Label(sidebar, text="Speech Speed (WPM):", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.speed_scale = ttk.Scale(sidebar, from_=100, to_=300, value=config.TTS_DEFAULT_RATE, command=self.on_speed_changed)
        self.speed_scale.pack(fill="x", pady=2)
        self.speed_label = ttk.Label(sidebar, text=f"{config.TTS_DEFAULT_RATE} wpm", style="Panel.TLabel", font=("Segoe UI", 8, "italic"))
        self.speed_label.pack(anchor="e")
        
        # Volume Slider
        ttk.Label(sidebar, text="Speech Volume:", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.volume_scale = ttk.Scale(sidebar, from_=0.0, to_=1.0, value=config.TTS_DEFAULT_VOLUME, command=self.on_volume_changed)
        self.volume_scale.pack(fill="x", pady=2)
        self.volume_label = ttk.Label(sidebar, text="100%", style="Panel.TLabel", font=("Segoe UI", 8, "italic"))
        self.volume_label.pack(anchor="e")
        
        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=15)
        
        # Utilities Section
        util_title = ttk.Label(sidebar, text="Session Controls", style="Panel.TLabel", font=("Segoe UI", 11, "bold"))
        util_title.pack(anchor="w", pady=(0, 10))
        
        btn_clear = ttk.Button(sidebar, text="Clear Chat History", style="Action.TButton", command=self.clear_chat)
        btn_clear.pack(fill="x", pady=5)
        
        btn_open_logs = ttk.Button(sidebar, text="Open Logs Folder", style="Action.TButton", command=self.open_logs_folder)
        btn_open_logs.pack(fill="x", pady=5)
        
        # Info Box
        self.info_box = ttk.Label(
            sidebar, 
            text="Voice command triggers:\n- 'mute' / 'unmute'\n- 'clear history'\n- 'tell me a joke'\n- 'what time is it'\n- 'exit'",
            style="Panel.TLabel", 
            font=("Segoe UI", 9),
            foreground=self.color_text_muted,
            justify="left"
        )
        self.info_box.pack(anchor="w", side="bottom", pady=10)

        # 3. INPUT PANEL (TEXT & VOICE)
        input_frame = ttk.Frame(self.root, style="Panel.TFrame", padding=10)
        input_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
        input_frame.columnconfigure(0, weight=1)
        
        # Input row
        input_row = ttk.Frame(input_frame, style="Panel.TFrame")
        input_row.grid(row=0, column=0, sticky="ew")
        input_row.columnconfigure(0, weight=1)
        
        self.text_input = ttk.Entry(input_row, font=("Segoe UI", 11))
        self.text_input.grid(row=0, column=0, sticky="ew", ipady=6, padx=(0, 10))
        self.text_input.bind("<Return>", lambda e: self.send_text_message())
        
        self.btn_send = ttk.Button(input_row, text="SEND", command=self.send_text_message)
        self.btn_send.grid(row=0, column=1, sticky="ns", ipadx=10)
        
        # Microphone Button Frame
        mic_frame = ttk.Frame(input_frame, style="Panel.TFrame")
        mic_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        mic_frame.columnconfigure(0, weight=1)
        
        # Mic action button
        self.btn_mic = ttk.Button(mic_frame, text="🎙️ CLICK TO SPEAK", style="Mic.TButton", command=self.start_voice_input)
        self.btn_mic.grid(row=0, column=0, sticky="ew", ipady=8)
        
        # Live Speech Status Indicator
        self.speech_status = ttk.Label(mic_frame, text="Speech Engine: Idle", style="Status.TLabel")
        self.speech_status.grid(row=1, column=0, pady=(5, 0))

    def check_system_status(self):
        # 1. Check API Statuses
        if self.brain.use_gemini:
            self.status_canvas.itemconfig(self.status_dot, fill=self.color_status_ok)
            self.status_label.config(text="Online Mode (Gemini active)")
            self.api_label.config(text="API: Gemini Connected", foreground=self.color_status_ok)
        elif self.brain.use_groq:
            self.status_canvas.itemconfig(self.status_dot, fill=self.color_status_ok)
            self.status_label.config(text="Online Mode (Groq active)")
            self.api_label.config(text="API: Groq Connected", foreground=self.color_status_ok)
            self.insert_chat_message("System", f"Notice: Using Groq ({config.GROQ_DEFAULT_MODEL}) as fallback.", "System")
        else:
            self.status_canvas.itemconfig(self.status_dot, fill="#d97706") # Yellow warning
            self.status_label.config(text="Offline Mode (Rule-based Engine)")
            self.api_label.config(text="API Keys Missing", foreground="#d97706")
            self.insert_chat_message("System", "Notice: Running in local offline fallback mode.", "System")
        
        # 2. Populate TTS Voices
        voices = self.tts.get_voices()
        if voices:
            voice_options = [f"{v['index']}: {v['name']}" for v in voices]
            self.voice_dropdown['values'] = voice_options
            
            # Select current voice in dropdown
            current_voice = self.tts.engine.getProperty("voice") if self.tts.engine else None
            if current_voice:
                for idx, v in enumerate(voices):
                    if v['id'] == current_voice:
                        self.voice_dropdown.current(idx)
                        break
            else:
                self.voice_dropdown.current(0)
        else:
            self.voice_dropdown.config(state="disabled")
            self.voice_var.set("No voices found")

        # 3. Check STT Microphone Availability
        if not self.stt.is_available():
            self.btn_mic.config(state="disabled", text="🎙️ VOICE INPUT UNAVAILABLE")
            self.speech_status.config(text=f"Mic Status: {self.stt.get_error_message()}", foreground=self.color_status_warning)
            self.insert_chat_message("System", f"Voice input is disabled. Reason: {self.stt.get_error_message()}", "System")

    def insert_chat_message(self, sender, text, source):
        self.chat_display.configure(state="normal")
        
        # Formatting headers
        timestamp = datetime.datetime.now().strftime("%I:%M:%S %p")
        header_tag = "system_header"
        if sender == "User":
            header_tag = "user_header"
        elif sender == "AI Assistant":
            header_tag = "bot_header"
            
        source_lbl = f" via {source}" if source else ""
        
        # Append Header
        self.chat_display.insert(tk.END, f"\n[{timestamp}] ", "timestamp")
        self.chat_display.insert(tk.END, f"{sender}{source_lbl}", header_tag)
        self.chat_display.insert(tk.END, f"\n")
        
        # Append message body
        self.chat_display.insert(tk.END, f"{text}\n", "message_text")
        
        self.chat_display.configure(state="disabled")
        self.chat_display.see(tk.END)
        
        # Log to logger module
        if sender != "System":
            self.logger.log_message(sender, text, source)

    def toggle_tts(self):
        self.tts.enabled = self.tts_enabled_var.get()
        if not self.tts.enabled:
            self.tts.stop()
            self.update_speech_status("Speech output muted.")
        else:
            self.update_speech_status("Speech output unmuted.")

    def on_voice_changed(self, event):
        selection = self.voice_var.get()
        if selection:
            try:
                voice_idx = int(selection.split(":")[0])
                voices = self.tts.get_voices()
                voice_id = voices[voice_idx]["id"]
                self.tts.set_voice_by_id(voice_id)
                self.tts.speak("Voice setting updated.")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to change voice: {e}")

    def on_speed_changed(self, val):
        speed = int(float(val))
        self.tts.set_rate(speed)
        self.speed_label.config(text=f"{speed} wpm")

    def on_volume_changed(self, val):
        vol = float(val)
        self.tts.set_volume(vol)
        self.volume_label.config(text=f"{int(vol * 100)}%")

    def clear_chat(self):
        self.chat_display.configure(state="normal")
        self.chat_display.delete("1.0", tk.END)
        self.chat_display.configure(state="disabled")
        self.brain.reset_history()
        self.insert_chat_message("System", "Chat history and brain memory have been cleared.", "System")
        self.tts.speak("Chat history cleared.")

    def open_logs_folder(self):
        try:
            log_dir = str(config.LOGS_DIR)
            if sys.platform == "win32":
                os.startfile(log_dir)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", log_dir])
            else:
                subprocess.Popen(["xdg-open", log_dir])
        except Exception as e:
            messagebox.showerror("Error", f"Could not open logs directory: {e}")

    def update_speech_status(self, msg, is_error=False):
        color = self.color_status_warning if is_error else self.color_text_muted
        self.speech_status.config(text=f"Speech Engine: {msg}", foreground=color)

    def send_text_message(self):
        msg = self.text_input.get().strip()
        if not msg:
            return
        
        self.text_input.delete(0, tk.END)
        self.btn_send.config(state="disabled")
        self.btn_mic.config(state="disabled")
        
        # Insert user message into log/UI
        self.insert_chat_message("User", msg, "Keyboard")
        
        # Process brain response in a background thread to prevent UI stutter/hang on API requests
        threading.Thread(target=self._process_brain_response, args=(msg,), daemon=True).start()

    def start_voice_input(self):
        if self.is_recording:
            return
        
        self.is_recording = True
        self.btn_mic.config(state="disabled", text="🎙️ LISTENING...")
        self.btn_send.config(state="disabled")
        self.text_input.config(state="disabled")
        
        # Stop active TTS before listening
        self.tts.stop()
        
        # Run STT in background thread so window doesn't freeze!
        threading.Thread(target=self._run_voice_input_thread, daemon=True).start()

    def _run_voice_input_thread(self):
        def status_cb(msg):
            self.root.after(0, lambda: self.update_speech_status(msg))

        success, transcription_or_err, code = self.stt.listen_and_transcribe(status_callback=status_cb)
        
        # Call back to main thread to update UI
        self.root.after(0, lambda: self._handle_voice_input_result(success, transcription_or_err, code))

    def _handle_voice_input_result(self, success, result, code):
        self.is_recording = False
        self.btn_mic.config(state="normal", text="🎙️ CLICK TO SPEAK")
        self.btn_send.config(state="normal")
        self.text_input.config(state="normal")
        self.update_speech_status("Idle")
        
        if success:
            # Display transcription
            self.insert_chat_message("User", result, "Voice")
            
            # Start response generation
            self.btn_send.config(state="disabled")
            self.btn_mic.config(state="disabled")
            threading.Thread(target=self._process_brain_response, args=(result,), daemon=True).start()
        else:
            # Report failure
            if code == "TIMEOUT":
                self.update_speech_status("No speech detected.", is_error=True)
            elif code in ["UNKNOWN_AUDIO", "REQUEST_FAILED", "ERROR"]:
                self.update_speech_status(result, is_error=True)
                self.insert_chat_message("System", f"Speech recognition failed: {result}", "System")

    def _process_brain_response(self, text):
        # Generate response
        response, mode, actions = self.brain.get_response(text)
        
        # Re-enable inputs and print response on the main thread
        self.root.after(0, lambda: self._handle_brain_response_result(response, mode, actions))

    def _handle_brain_response_result(self, response, mode, actions):
        self.btn_send.config(state="normal")
        self.btn_mic.config(state="normal")
        
        # Display response
        self.insert_chat_message("AI Assistant", response, None)
        
        # Also print to terminal console (Requirement 3: "Display the response on the console")
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [AI Assistant] ({mode}): {response}")
        sys.stdout.flush()

        # Speak response (Requirement 3: "Speak the response aloud using text-to-speech")
        # TTS blocks the thread, so run non-blocking or in thread.
        # TTSManager is already configured to speak in a background thread if wait=False.
        self.tts.speak(response, wait=False)
        
        # Perform action side effects
        if "exit" in actions:
            # Wait 3 seconds, then exit the application
            self.root.after(3000, self.root.quit)
        if "mute" in actions:
            self.tts_enabled_var.set(False)
        if "unmute" in actions:
            self.tts_enabled_var.set(True)
        if "reset" in actions:
            # Clear UI chat except the system logs
            self.chat_display.configure(state="normal")
            self.chat_display.delete("1.0", tk.END)
            self.chat_display.configure(state="disabled")
            self.insert_chat_message("System", "Chat cleared by system command.", "System")
        if "list_voices" in actions:
            # Ensure details are also printed to terminal
            print("\nAvailable Voices on this System:")
            for v in self.tts.get_voices():
                print(f"- Voice {v['index']}: {v['name']} ({v['gender']})")
            sys.stdout.flush()
