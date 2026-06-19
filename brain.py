import re
import random
import datetime
import sys
import platform
import config

try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False

class ChatbotBrain:
    def __init__(self, tts_manager=None):
        self.tts_manager = tts_manager
        self.use_gemini = False
        self.chat_session = None
        self.model_name = config.DEFAULT_MODEL
        self.system_instruction = (
            "You are a helpful, witty, and intelligent voice-activated AI chatbot assistant. "
            "Keep your responses relatively concise, natural, and punchy (1-3 sentences), "
            "as they will be read aloud to the user. Avoid markdown tables, complex lists, "
            "or code snippets unless the user specifically asks for code or data formatting. "
            "Do not output markdown bold symbols (**), hashtags, or bullet characters if they "
            "might clutter speech, but maintain standard spelling and pronunciation-friendly words."
        )
        
        # Keep manual history for fallback offline mode and tracking
        self.history = [] # list of {"role": "user"|"model", "text": str}
        
        # Initialize Online API Clients
        self.init_gemini()
        
        self.use_groq = False
        self.groq_client = None
        self.init_groq()

    def init_gemini(self):
        if not HAS_GENAI:
            self.use_gemini = False
            self.api_status_msg = "Google Generative AI library is not installed."
            return
            
        if not config.GEMINI_API_KEY:
            self.use_gemini = False
            self.api_status_msg = "GEMINI_API_KEY environment variable not found in .env file."
            return
            
        try:
            genai.configure(api_key=config.GEMINI_API_KEY)
            model = genai.GenerativeModel(
                model_name=self.model_name,
                system_instruction=self.system_instruction
            )
            # Start conversational chat session
            self.chat_session = model.start_chat(history=[])
            self.use_gemini = True
            self.api_status_msg = f"Connected successfully to Gemini model ({self.model_name})."
        except Exception as e:
            self.use_gemini = False
            self.api_status_msg = f"Failed to initialize Gemini Client: {e}"

    def init_groq(self):
        if not HAS_GROQ:
            self.use_groq = False
            self.groq_status_msg = "Groq library is not installed."
            return
            
        if not config.GROQ_API_KEY:
            self.use_groq = False
            self.groq_status_msg = "GROQ_API_KEY environment variable not found in .env file."
            return
            
        try:
            self.groq_client = Groq(api_key=config.GROQ_API_KEY)
            self.use_groq = True
            self.groq_status_msg = f"Connected successfully to Groq model ({config.GROQ_DEFAULT_MODEL})."
        except Exception as e:
            self.use_groq = False
            self.groq_status_msg = f"Failed to initialize Groq Client: {e}"

    def reset_history(self):
        self.history = []
        if self.use_gemini and self.chat_session:
            try:
                # Restart the chat session
                model = genai.GenerativeModel(
                    model_name=self.model_name,
                    system_instruction=self.system_instruction
                )
                self.chat_session = model.start_chat(history=[])
            except Exception:
                pass

    def is_online(self):
        return self.use_gemini or self.use_groq

    def _get_groq_response(self, text: str):
        if not self.use_groq or not self.groq_client:
            raise Exception("Groq is not active or configured.")
            
        # Format history list for OpenAI/Groq messages compatibility
        messages = [{"role": "system", "content": self.system_instruction}]
        for item in self.history:
            role = "user" if item["role"] == "user" else "assistant"
            messages.append({"role": role, "content": item["text"]})
            
        messages.append({"role": "user", "content": text})
        
        response = self.groq_client.chat.completions.create(
            model=config.GROQ_DEFAULT_MODEL,
            messages=messages,
            max_tokens=150
        )
        resp_text = response.choices[0].message.content.strip()
        
        # Append to manual history
        self.history.append({"role": "user", "text": text})
        self.history.append({"role": "model", "text": resp_text})
        
        # Keep history within limit
        if len(self.history) > config.CONVERSATION_HISTORY_LIMIT * 2:
            self.history = self.history[-config.CONVERSATION_HISTORY_LIMIT * 2:]
            
        return resp_text

    def get_response(self, text: str):
        """
        Processes user text and returns the chatbot's response.
        Returns: (response_text, mode_used, actions)
        actions: a list of string commands representing side-effects to perform (like 'exit', 'mute', etc.)
        """
        text_clean = text.strip()
        
        # 1. First, check for system/voice commands that can run in either online or offline mode
        intercept_result = self._check_voice_commands(text_clean)
        if intercept_result:
            resp, actions = intercept_result
            return resp, "command", actions

        # 2. Try Online (Gemini) Mode if enabled
        if self.use_gemini and self.chat_session:
            try:
                response = self.chat_session.send_message(text_clean)
                resp_text = response.text
                
                # Append to manual history
                self.history.append({"role": "user", "text": text_clean})
                self.history.append({"role": "model", "text": resp_text})
                
                # Keep history within limit
                if len(self.history) > config.CONVERSATION_HISTORY_LIMIT * 2:
                    self.history = self.history[-config.CONVERSATION_HISTORY_LIMIT * 2:]
                    
                return resp_text, "gemini", []
            except Exception as e:
                print(f"\n[Gemini Error] Connection failed: {e}")
                sys.stdout.flush()
                # Switch fallback logic continues below

        # 3. Try Online (Groq) Fallback Mode if enabled
        if self.use_groq and self.groq_client:
            try:
                resp_text = self._get_groq_response(text_clean)
                return resp_text, "groq", []
            except Exception as e_groq:
                print(f"\n[Groq Error] Connection failed: {e_groq}")
                sys.stdout.flush()

        # 4. Use Offline Mode
        fallback_msg = ""
        if self.use_gemini or self.use_groq:
            fallback_msg = "[Connection Error. Falling back to offline mode] "
        resp, actions = self._get_offline_response(text_clean)
        return fallback_msg + resp, "offline", actions

    def _check_voice_commands(self, text: str):
        """Checks for direct chatbot configuration or system commands."""
        txt = text.lower().strip(".?! ")
        
        if txt in ["exit", "quit", "goodbye", "bye", "close chatbot"]:
            return "Goodbye! Thank you for chatting. Have a wonderful day!", ["exit"]
            
        if txt in ["mute", "mute voice", "stop speaking", "silence"]:
            if self.tts_manager:
                self.tts_manager.enabled = False
            return "Speech output has been muted. I will respond in text only.", ["mute"]
            
        if txt in ["unmute", "unmute voice", "start speaking", "speak up"]:
            if self.tts_manager:
                self.tts_manager.enabled = True
            return "Speech output has been enabled. I will read responses aloud.", ["unmute"]
            
        if txt in ["clear history", "reset conversation", "restart chat", "clear chat"]:
            self.reset_history()
            return "Conversation history and memory have been cleared.", ["reset"]
            
        if txt in ["list voices", "show voices", "what voices do you have"]:
            if self.tts_manager:
                voices = self.tts_manager.get_voices()
                voice_names = [f"Voice {v['index']}: {v['name']} ({v['gender']})" for v in voices]
                return "Here are the available voices on your system:\n" + "\n".join(voice_names), ["list_voices"]
            return "No text-to-speech engine is available to query voices.", []
            
        # Adjust voice rate
        rate_match = re.search(r"(?:set|change|adjust) (?:speech|voice|talk) (?:speed|rate) to (\d+)", txt)
        if rate_match and self.tts_manager:
            speed = int(rate_match.group(1))
            self.tts_manager.set_rate(speed)
            return f"I have adjusted my speech rate to {speed} words per minute.", []
            
        # Change voice gender
        if txt in ["change voice to female", "use female voice", "female voice"]:
            if self.tts_manager:
                success = self.tts_manager.set_voice_by_gender("female")
                return "Switched to female voice." if success else "Female voice is not available on this system.", []
                
        if txt in ["change voice to male", "use male voice", "male voice"]:
            if self.tts_manager:
                success = self.tts_manager.set_voice_by_gender("male")
                return "Switched to male voice." if success else "Male voice is not available on this system.", []

        return None

    def _get_offline_response(self, text: str):
        """
        Standard rule-based offline chatbot.
        Returns: (response_text, actions)
        """
        txt = text.lower().strip(".?! ")
        
        # 1. Greetings
        greetings = ["hello", "hi", "hey", "good morning", "good afternoon", "good evening", "greetings", "wassup"]
        if any(g in txt for g in greetings) or txt in greetings:
            welcome_responses = [
                "Hello there! I am your AI chatbot. How can I assist you today?",
                "Hi! Great to hear you. What can I do for you today?",
                "Hey! I'm listening. Ask me anything, or type a query.",
                "Good day! How can I help you today?"
            ]
            return random.choice(welcome_responses), []

        # 2. Capabilities & Identity
        if any(x in txt for x in ["who are you", "what is your name", "identify yourself"]):
            return "I am a dual-input interactive voice chatbot. I can respond to your typed text or spoken requests using Speech-to-Text and Text-to-Speech.", []
            
        if any(x in txt for x in ["what can you do", "help", "commands", "how do you work"]):
            help_msg = (
                "Here is what I can do:\n"
                "1. Keyboard/Voice Input: Type or speak to me.\n"
                "2. System Info: Ask for 'system status' or 'cpu info'.\n"
                "3. Calculator: Ask me to calculate expressions, e.g. 'calculate 45 * 2'.\n"
                "4. Utilities: Ask for the 'time', 'date', or 'day'.\n"
                "5. Fun: Ask for a 'joke' or 'quote'.\n"
                "6. Settings: Say 'mute', 'unmute', or 'clear history'."
            )
            return help_msg, []

        # 3. Fun Utilities: Joke
        if "joke" in txt or "laugh" in txt:
            jokes = [
                "Why don't scientists trust atoms? Because they make up everything!",
                "Why did the computer go to the doctor? It had a virus!",
                "Parallel lines have so much in common. It's a shame they'll never meet.",
                "What did the active volcano say to the sleeping volcano? I lava you!",
                "Why did the scarecrow win an award? Because he was outstanding in his field!",
                "Why do Java programmers have to wear glasses? Because they don't C-sharp!"
            ]
            return random.choice(jokes), []

        # 4. Fun Utilities: Inspirational Quote
        if "quote" in txt or "motivation" in txt or "inspiration" in txt:
            quotes = [
                "The only way to do great work is to love what you do. - Steve Jobs",
                "Success is not final, failure is not fatal: it is the courage to continue that counts. - Winston Churchill",
                "Believe you can and you're halfway there. - Theodore Roosevelt",
                "It always seems impossible until it's done. - Nelson Mandela",
                "Act as if what you do makes a difference. It does. - William James"
            ]
            return random.choice(quotes), []

        # 5. Date & Time
        if "time" in txt:
            curr_time = datetime.datetime.now().strftime("%I:%M %p")
            return f"The current local time is {curr_time}.", []
            
        if "date" in txt:
            curr_date = datetime.datetime.now().strftime("%A, %B %d, %Y")
            return f"Today is {curr_date}.", []
            
        if "day" in txt and "week" in txt:
            curr_day = datetime.datetime.now().strftime("%A")
            return f"Today is {curr_day}.", []

        # 6. Basic Calculator
        calc_match = re.search(r"(?:calculate|evaluate|what is|compute)\s+([\d\s\+\-\*\/\(\)\.]+)", txt)
        expr = None
        if calc_match:
            expr = calc_match.group(1).strip()
        elif re.match(r"^[\d\s\+\-\*\/\(\)\.]+$", txt) and any(op in txt for op in ["+", "-", "*", "/"]):
            expr = txt

        if expr:
            # Sanitize expression: only allow digits, spaces, and math operators
            if re.match(r"^[\d\s\+\-\*\/\(\)\.]+$", expr):
                try:
                    # Safe evaluation using simple Python eval (sanitized)
                    result = eval(expr, {"__builtins__": None}, {})
                    return f"The calculation of {expr} equals {result}.", []
                except Exception as e:
                    return f"Sorry, I couldn't evaluate that math expression. Error: {str(e)}", []
            else:
                return "Sorry, I can only calculate simple expressions with numbers and basic math operators.", []

        # 7. System Info
        if any(x in txt for x in ["system status", "system info", "cpu info", "os info", "platform"]):
            py_version = sys.version.split()[0]
            os_name = platform.system()
            os_release = platform.release()
            arch = platform.machine()
            info = (
                f"System Status:\n"
                f"- Operating System: {os_name} {os_release} ({arch})\n"
                f"- Python Version: {py_version}\n"
                f"- Gemini API: {'Online (Ready)' if self.use_gemini else 'Offline (No Key)'}\n"
                f"- Voice Engine: {'Active' if self.tts_manager and self.tts_manager.engine else 'Inactive'}"
            )
            return info, []

        # 8. Dynamic Offline response (fallback to simple echo/chatter)
        default_responses = [
            f"I hear you, but my offline capabilities are limited. To unlock my full conversational intelligence, please add a valid GEMINI_API_KEY to your .env file.",
            f"You said: '{text}'. I am running offline right now. Try asking me for a joke, the time, or a calculation!",
            f"Interesting! As an offline chatbot, I can't look that up, but I can tell you a joke or calculate numbers. Just ask!",
            f"I'm not connected to the internet/Gemini right now, but I recorded your input: '{text}'."
        ]
        return random.choice(default_responses), []
