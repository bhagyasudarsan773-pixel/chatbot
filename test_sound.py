import sys
import subprocess
import os

print("=== AUDIO AND TTS DIAGNOSTICS ===")

# 1. Check Python version and platform
print(f"OS Platform: {sys.platform}")
print(f"Python Executable: {sys.executable}")
print(f"Python Version: {sys.version}")

# 2. Check pyttsx3 installation
try:
    import pyttsx3
    print("[OK] pyttsx3 is installed.")
    
    try:
        engine = pyttsx3.init()
        print("[OK] pyttsx3 initialized SAPI5 engine successfully.")
        
        # List voices
        voices = engine.getProperty("voices")
        print(f"[OK] Found {len(voices)} voices:")
        for v in voices:
            print(f"     - {v.name} (Gender: {getattr(v, 'gender', 'unknown')})")
            
        print("--> Trying to speak via pyttsx3...")
        engine.say("Testing voice engine output")
        engine.runAndWait()
        print("[OK] pyttsx3 command completed (check if you heard 'Testing voice engine output').")
    except Exception as e:
        print(f"[FAIL] pyttsx3 failed during runtime: {e}")
except ImportError:
    print("[FAIL] pyttsx3 is NOT installed.")

# 3. Check PowerShell TTS (Windows native speech synthesizer)
if sys.platform == "win32":
    print("\n--> Trying to speak via native Windows PowerShell...")
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.Speak('Testing Windows PowerShell voice output')"
    )
    try:
        result = subprocess.run(
            ["powershell", "-Command", ps_cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        if result.returncode == 0:
            print("[OK] PowerShell TTS command completed successfully (check if you heard 'Testing Windows PowerShell voice output').")
        else:
            print(f"[FAIL] PowerShell TTS returned code {result.returncode}. Error: {result.stderr}")
    except Exception as e:
        print(f"[FAIL] PowerShell TTS execution failed: {e}")
else:
    print("\n[INFO] PowerShell is not checked because you are not on Windows.")

# 4. Check if we are running in a remote environment
is_ssh = "SSH_CONNECTION" in os.environ or "SSH_CLIENT" in os.environ
is_container = os.path.exists("/.dockerenv")
print(f"\nEnvironment checks:")
print(f"  - Is SSH Session: {is_ssh} (If True, sound plays on the remote server, not your local speakers!)")
print(f"  - Is Docker Container: {is_container} (If True, audio hardware is typically blocked/missing)")

print("\n=== DIAGNOSTICS COMPLETED ===")
