import sys
import argparse
import datetime
import threading
import time

# Import configuration
import config
from logger import ChatLogger
from tts import TTSManager
from stt import STTManager
from brain import ChatbotBrain

# Try importing rich for gorgeous CLI formatting
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.live import Live
    from rich.align import Align
    HAS_RICH = True
    console = Console()
except ImportError:
    HAS_RICH = False

def run_gui_mode(brain, stt_manager, tts_manager, logger):
    """Launches the Tkinter GUI application."""
    try:
        import tkinter as tk
        from app_gui import ChatbotGUI
        
        root = tk.Tk()
        app = ChatbotGUI(root, brain, stt_manager, tts_manager, logger)
        root.mainloop()
    except Exception as e:
        print(f"Error launching GUI: {e}")
        print("Falling back to CLI mode...")
        run_cli_mode(brain, stt_manager, tts_manager, logger)

def run_cli_mode(brain, stt_manager, tts_manager, logger):
    """Launches the Console-based Terminal UI (TUI/CLI) application."""
    # Print beautiful greeting
    welcome_text = (
        "#  Voice & Text Chatbot\n"
        "**Dual Input Mode Active**\n\n"
        "Instructions:\n"
        "- **To Type**: Just enter your message and press Enter.\n"
        "- **To Speak**: Press **Enter** on an empty line to start voice recognition.\n"
        "- **To Exit**: Type 'exit' or press Ctrl+C.\n"
        "- **Settings**: Say/type 'mute' or 'unmute' to control voice output.\n"
    )
    
    if HAS_RICH:
        console.print(Panel(Markdown(welcome_text), title="Welcome", border_style="cyan"))
        if brain.use_gemini:
            console.print("[green]●[/green] Connected to Gemini AI (Online Mode)\n")
        elif brain.use_groq:
            console.print("[green]●[/green] Connected to Groq AI (Fallback Online Mode)\n")
        else:
            console.print("[yellow]●[/yellow] No online APIs configured. Using Local Offline Mode.\n")
            console.print(f"[dim]Gemini: {brain.api_status_msg}[/dim]")
            console.print(f"[dim]Groq: {brain.groq_status_msg}[/dim]\n")
    else:
        print("="*50)
        print(" Voice & Text Chatbot")
        print("="*50)
        print("Instructions:")
        print("- To Type: Just enter your message and press Enter.")
        print("- To Speak: Press Enter on an empty line to start voice recognition.")
        print("- To Exit: Type 'exit' or press Ctrl+C.")
        mode_str = "Offline Fallback"
        if brain.use_gemini:
            mode_str = "Online (Gemini)"
        elif brain.use_groq:
            mode_str = f"Online (Groq: {config.GROQ_DEFAULT_MODEL})"
        print(f"Mode: {mode_str}\n")

    # Initial bot greeting
    greeting = "Hello! I am ready. How can I assist you today?"
    print_bot_response(greeting, logger, tts_manager)

    while True:
        try:
            # Dual Input Prompt
            prompt_str = "You [Type text, or press Enter to Speak]: "
            if HAS_RICH:
                user_input = console.input(f"[bold cyan]{prompt_str}[/bold cyan]")
            else:
                user_input = input(prompt_str)

            user_input = user_input.strip()

            if user_input == "":
                # Voice Input Triggered
                if not stt_manager.is_available():
                    err_msg = stt_manager.get_error_message()
                    if HAS_RICH:
                        console.print(f"[bold red]STT Unavailable:[/bold red] {err_msg}")
                    else:
                        print(f"STT Unavailable: {err_msg}")
                    continue

                if HAS_RICH:
                    console.print("[yellow]Microphone active...[/yellow]")
                else:
                    print("Microphone active...")

                def print_status(status_msg):
                    if HAS_RICH:
                        console.print(f"  [dim]🎙️ {status_msg}[/dim]")
                    else:
                        print(f"  🎙️ {status_msg}")

                success, result_text, code = stt_manager.listen_and_transcribe(status_callback=print_status)

                if success:
                    if HAS_RICH:
                        console.print(f"[bold cyan]Transcribed voice: [/bold cyan]\"{result_text}\"")
                    else:
                        print(f"Transcribed voice: \"{result_text}\"")
                    
                    # Log user voice input
                    logger.log_message("User", result_text, "Voice")
                    user_query = result_text
                else:
                    if code == "TIMEOUT":
                        msg = "No speech detected (timeout)."
                    else:
                        msg = f"Speech recognition failed: {result_text}"
                    
                    if HAS_RICH:
                        console.print(f"[bold red]Error:[/bold red] {msg}")
                    else:
                        print(f"Error: {msg}")
                    continue
            else:
                # Text Input Triggered
                user_query = user_input
                logger.log_message("User", user_query, "Keyboard")

            # Check for quick exit
            if user_query.lower().strip(".?! ") in ["exit", "quit", "bye", "goodbye"]:
                bye_msg = "Goodbye! Have a great day!"
                print_bot_response(bye_msg, logger, tts_manager)
                # Small wait to let TTS speak
                time.sleep(2.5)
                break

            # 2. Process query via brain
            if HAS_RICH:
                console.print("[dim]Thinking...[/dim]")
            else:
                print("Thinking...")
                
            response, mode, actions = brain.get_response(user_query)

            # 3. Output Response (Print & Speak)
            print_bot_response(response, logger, tts_manager, mode)

            # Process system action commands
            if "exit" in actions:
                time.sleep(2.5)
                break
            if "mute" in actions:
                tts_manager.enabled = False
            if "unmute" in actions:
                tts_manager.enabled = True
            if "reset" in actions:
                if HAS_RICH:
                    console.print("[yellow]Conversation history cleared.[/yellow]")
                else:
                    print("Conversation history cleared.")

        except (KeyboardInterrupt, EOFError):
            print("\nExiting session. Goodbye!")
            break
        except Exception as e:
            if HAS_RICH:
                console.print(f"[bold red]Unexpected Error:[/bold red] {e}")
            else:
                print(f"Unexpected Error: {e}")
            break

def print_bot_response(text, logger, tts_manager, mode=None):
    """Helper to display the response on the console and speak it aloud."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Display in console
    if HAS_RICH:
        meta_label = f" ({mode})" if mode else ""
        console.print(Panel(text, title=f"AI Assistant{meta_label}", border_style="green"))
    else:
        prefix = f"[{timestamp}] [AI Assistant]"
        if mode:
            prefix += f" ({mode})"
        print(f"{prefix}: {text}\n")

    # Log response
    logger.log_message("AI Assistant", text, "System")

    # Speak response aloud (Synchronous in CLI mode to ensure speech finishes before next prompt)
    tts_manager.speak(text, wait=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Antigravity Voice and Text Chatbot")
    parser.add_argument(
        "--cli", "-c",
        action="store_true",
        help="Run the chatbot in Command Line / Console mode instead of GUI mode"
    )
    args = parser.parse_args()

    # Initialize components
    logger = ChatLogger()
    tts = TTSManager()
    stt = STTManager()
    brain = ChatbotBrain(tts_manager=tts)

    # Launch based on mode
    if args.cli:
        run_cli_mode(brain, stt, tts, logger)
    else:
        run_gui_mode(brain, stt, tts, logger)
