import logging
import config

try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False

class STTManager:
    def __init__(self):
        self.recognizer = None
        self.microphone = None
        self.mic_error = None
        
        if HAS_SR:
            self.recognizer = sr.Recognizer()
            self.recognizer.dynamic_energy_threshold = True
            
            # Test microphone availability
            try:
                # Find default microphone
                self.microphone = sr.Microphone()
                # Try to access it briefly to see if it works/throws error
                with self.microphone as source:
                    # Just setting threshold
                    self.recognizer.energy_threshold = config.STT_ENERGY_THRESHOLD
            except Exception as e:
                self.microphone = None
                self.mic_error = str(e)
                print(f"[STT Initialization Warning] Microphone is not available: {e}")
        else:
            self.mic_error = "speech_recognition library is not installed."
            print("[STT Warning] speech_recognition is not installed. Voice input will be disabled.")

    def is_available(self):
        return HAS_SR and self.microphone is not None

    def get_error_message(self):
        if not HAS_SR:
            return "SpeechRecognition library not installed. Run 'pip install SpeechRecognition pyaudio' to enable voice input."
        if self.microphone is None:
            return f"No working microphone found. Details: {self.mic_error}. Please connect a microphone."
        return ""

    def listen_and_transcribe(self, status_callback=None):
        """
        Listens to the microphone and transcribes the speech to text.
        status_callback: Function taking a string message (e.g. status_callback("Listening..."))
        Returns:
            (success: bool, result_text: str, code: str)
            Codes: 'SUCCESS', 'TIMEOUT', 'UNKNOWN_AUDIO', 'REQUEST_FAILED', 'NO_MIC'
        """
        if not self.is_available():
            return False, self.get_error_message(), "NO_MIC"

        def update_status(msg):
            if status_callback:
                try:
                    status_callback(msg)
                except Exception:
                    pass

        try:
            with self.microphone as source:
                # Calibrate for ambient noise
                update_status("Adjusting for ambient noise... Please be quiet.")
                self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
                
                # Listen for speech
                update_status("Listening... Speak now.")
                audio = self.recognizer.listen(
                    source,
                    timeout=config.STT_RECORD_TIMEOUT,
                    phrase_time_limit=config.STT_PHRASE_LIMIT
                )
                
                # Transcribing
                update_status("Transcribing speech...")
                # We use Google's free Web Speech API (no key required)
                transcription = self.recognizer.recognize_google(audio)
                
                update_status("Done!")
                return True, transcription, "SUCCESS"

        except sr.WaitTimeoutError:
            update_status("Timeout.")
            return False, "No speech detected (timeout). Please try again.", "TIMEOUT"
            
        except sr.UnknownValueError:
            update_status("Could not understand.")
            return False, "Could not understand the audio. Please speak clearly.", "UNKNOWN_AUDIO"
            
        except sr.RequestError as e:
            update_status("API request failed.")
            return False, f"Speech recognition service error: {e}. Check your internet connection.", "REQUEST_FAILED"
            
        except Exception as e:
            update_status("Error.")
            return False, f"Voice input error: {str(e)}", "ERROR"
stream = None
