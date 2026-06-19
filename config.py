import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Workspace paths
BASE_DIR = Path(__file__).resolve().parent
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DEFAULT_MODEL = "gemini-3.5-flash"  # Latest standard model in 2026

# Groq API Configuration (Alternative Online Fallback)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_DEFAULT_MODEL = "llama-3.1-8b-instant"  # Blazing fast, free Llama 3.1 model on Groq

# Text-to-Speech (TTS) Default Configuration
TTS_DEFAULT_RATE = 175       # Speed of speech (words per minute)
TTS_DEFAULT_VOLUME = 1.0     # Volume level (0.0 to 1.0)
TTS_DEFAULT_GENDER = "female"  # "male" or "female" if available on the host OS

# Speech-to-Text (STT) Default Configuration
STT_ENERGY_THRESHOLD = 300   # Minimum audio energy to register as speech (auto-adjusts dynamically)
STT_RECORD_TIMEOUT = 10      # Stop recording if user doesn't say anything for N seconds
STT_PHRASE_LIMIT = 15        # Maximum length of spoken phrase in seconds

# General Settings
CONVERSATION_HISTORY_LIMIT = 10  # Number of turns of history to keep for chat context
HTML_LOG_THEME = "dark"          # Visual theme for the saved HTML transcript
