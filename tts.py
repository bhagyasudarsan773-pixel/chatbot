import threading
import sys
import logging
import config

# Try importing pyttsx3
try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    HAS_PYTTSX3 = False

class TTSManager:
    def __init__(self):
        self.engine = None
        self.enabled = True
        self.speaking_thread = None
        self.voice_details = []
        
        # State variables for background threads
        self.rate = config.TTS_DEFAULT_RATE
        self.volume = config.TTS_DEFAULT_VOLUME
        self.active_voice_id = None
        
        if HAS_PYTTSX3:
            try:
                # Initialize pyttsx3 engine on main thread to scan voices
                self.engine = pyttsx3.init()
                
                # Fetch available voices
                self.voices = self.engine.getProperty("voices")
                for i, v in enumerate(self.voices):
                    # Guess gender from voice name if not set
                    gender = getattr(v, "gender", "unknown")
                    if gender == "unknown":
                        if "zira" in v.name.lower() or "hazel" in v.name.lower() or "heera" in v.name.lower():
                            gender = "female"
                        elif "david" in v.name.lower() or "ravi" in v.name.lower():
                            gender = "male"
                    
                    self.voice_details.append({
                        "index": i,
                        "id": v.id,
                        "name": v.name,
                        "gender": gender,
                        "languages": getattr(v, "languages", [])
                    })
                
                # Set default gender voice
                self.set_voice_by_gender(config.TTS_DEFAULT_GENDER)
            except Exception as e:
                print(f"[TTS Initialization Warning] Failed to initialize pyttsx3: {e}")
                self.engine = None
        else:
            print("[TTS Warning] pyttsx3 is not installed. Speech output will be simulated.")

    def get_voices(self):
        return self.voice_details

    def set_rate(self, rate):
        self.rate = int(rate)
        if self.engine:
            try:
                self.engine.setProperty("rate", int(rate))
            except Exception as e:
                print(f"[TTS Warning] Failed to set speech rate: {e}")

    def set_volume(self, volume):
        self.volume = float(volume)
        if self.engine:
            try:
                self.engine.setProperty("volume", float(volume))
            except Exception as e:
                print(f"[TTS Warning] Failed to set volume: {e}")

    def set_voice_by_gender(self, gender):
        if not self.engine:
            return False
        
        for v in self.voice_details:
            if v["gender"].lower() == gender.lower():
                try:
                    self.engine.setProperty("voice", v["id"])
                    self.active_voice_id = v["id"]
                    return True
                except Exception:
                    pass
        
        # Fallback to first voice
        if self.voices:
            try:
                self.engine.setProperty("voice", self.voices[0].id)
                self.active_voice_id = self.voices[0].id
                return True
            except Exception:
                pass
        return False

    def set_voice_by_id(self, voice_id):
        self.active_voice_id = voice_id
        if not self.engine:
            return False
        try:
            self.engine.setProperty("voice", voice_id)
            return True
        except Exception as e:
            print(f"[TTS Warning] Failed to set voice by ID: {e}")
            return False

    def _speak_via_powershell(self, text, wait=False):
        if not self.enabled:
            return
        try:
            import subprocess
            # Sanitize for PowerShell (double single quotes to escape)
            escaped_text = text.replace("'", "''")
            
            # Map rate (WPM 100-300) to PowerShell Rate (-10 to 10)
            ps_rate = int((self.rate - 175) / 10)
            ps_rate = max(-10, min(10, ps_rate))
            
            # Map volume (0.0 to 1.0) to PowerShell Volume (0 to 100)
            ps_vol = int(self.volume * 100)
            
            # Check gender hint from selected voice
            gender_clause = ""
            if self.active_voice_id is not None:
                try:
                    selected_voice = None
                    for v in self.voice_details:
                        if v["id"] == self.active_voice_id or v["index"] == self.active_voice_id:
                            selected_voice = v
                            break
                    if selected_voice:
                        gender = selected_voice["gender"].lower()
                        if gender == "female":
                            gender_clause = "$synth.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female);"
                        elif gender == "male":
                            gender_clause = "$synth.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Male);"
                except Exception:
                    pass

            ps_cmd = (
                f"Add-Type -AssemblyName System.Speech; "
                f"$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$synth.Rate = {ps_rate}; "
                f"$synth.Volume = {ps_vol}; "
                f"{gender_clause} "
                f"$synth.Speak('{escaped_text}')"
            )
            if wait:
                subprocess.run(["powershell", "-Command", ps_cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                subprocess.Popen(["powershell", "-Command", ps_cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except Exception as e:
            print(f"[PowerShell TTS Error] Speech generation failed: {e}")

    def _speak_sync(self, text):
        if not self.enabled:
            return
        # Instantiating engine inside the target thread solves Windows COM multi-thread issues
        if HAS_PYTTSX3:
            try:
                temp_engine = pyttsx3.init()
                temp_engine.setProperty("rate", self.rate)
                temp_engine.setProperty("volume", self.volume)
                if self.active_voice_id:
                    temp_engine.setProperty("voice", self.active_voice_id)
                
                temp_engine.say(text)
                temp_engine.runAndWait()
                del temp_engine
            except Exception as e:
                print(f"\n[TTS Error] pyttsx3 playback failed: {e}")
                print("Switching to Windows PowerShell Speech Synthesizer fallback...")
                sys.stdout.flush()
                self._speak_via_powershell(text, wait=True)
        else:
            self._speak_via_powershell(text, wait=True)

    def speak(self, text, wait=False):
        """
        Speaks the text.
        If wait is True, this blocks until speaking is finished.
        If wait is False, it runs speech in a background thread to prevent UI freezing.
        """
        if not self.enabled:
            return

        import sys
        if sys.platform == "win32":
            # On Windows, we default to the ultra-reliable native PowerShell synthesizer
            # since it is guaranteed to work and bypasses Python COM threading/dll bugs
            self._speak_via_powershell(text, wait=wait)
            return

        if not HAS_PYTTSX3:
            return

        if wait:
            self._speak_sync(text)
        else:
            if self.speaking_thread and self.speaking_thread.is_alive():
                pass
            
            self.speaking_thread = threading.Thread(target=self._speak_sync, args=(text,), daemon=True)
            self.speaking_thread.start()

    def stop(self):
        if self.engine:
            try:
                self.engine.stop()
            except Exception:
                pass
