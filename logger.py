import datetime
import os
from pathlib import Path
import html
import config

class ChatLogger:
    def __init__(self):
        self.session_time = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.txt_filename = config.LOGS_DIR / f"chat_log_{self.session_time}.txt"
        self.html_filename = config.LOGS_DIR / f"chat_log_{self.session_time}.html"
        self.history = []
        
        # Initialize files with headers
        self._init_txt_file()
        self._init_html_file()

    def _init_txt_file(self):
        header = (
            f"==================================================\n"
            f"CHATBOT SESSION LOG\n"
            f"Started At: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"==================================================\n\n"
        )
        with open(self.txt_filename, "w", encoding="utf-8") as f:
            f.write(header)

    def _init_html_file(self):
        title = f"Chat Session - {self.session_time}"
        header_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        :root {{
            --bg-color: #121212;
            --text-color: #e0e0e0;
            --user-bg: #0078d4;
            --user-text: #ffffff;
            --bot-bg: #2d2d30;
            --bot-text: #e0e0e0;
            --timestamp-color: #888888;
            --container-bg: #1e1e1e;
        }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-color);
            margin: 0;
            padding: 20px;
            display: flex;
            justify-content: center;
        }}
        .chat-container {{
            width: 100%;
            max-width: 800px;
            background-color: var(--container-bg);
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.5);
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        .session-header {{
            text-align: center;
            border-bottom: 1px solid #333;
            padding-bottom: 15px;
            margin-bottom: 10px;
        }}
        .session-header h2 {{
            margin: 0 0 5px 0;
            color: #0078d4;
        }}
        .session-header p {{
            margin: 0;
            font-size: 0.9rem;
            color: var(--timestamp-color);
        }}
        .message-row {{
            display: flex;
            width: 100%;
            margin-bottom: 5px;
        }}
        .message-row.user {{
            justify-content: flex-end;
        }}
        .message-row.bot {{
            justify-content: flex-start;
        }}
        .message-bubble {{
            max-width: 70%;
            padding: 12px 16px;
            border-radius: 18px;
            font-size: 0.95rem;
            line-height: 1.4;
            position: relative;
            box-shadow: 0 2px 5px rgba(0,0,0,0.2);
        }}
        .message-row.user .message-bubble {{
            background-color: var(--user-bg);
            color: var(--user-text);
            border-bottom-right-radius: 4px;
        }}
        .message-row.bot .message-bubble {{
            background-color: var(--bot-bg);
            color: var(--bot-text);
            border-bottom-left-radius: 4px;
        }}
        .meta-info {{
            font-size: 0.75rem;
            margin-top: 5px;
            display: flex;
            justify-content: space-between;
            gap: 10px;
            color: rgba(255, 255, 255, 0.6);
        }}
        .message-row.bot .meta-info {{
            color: var(--timestamp-color);
        }}
        .source-tag {{
            font-weight: bold;
            text-transform: uppercase;
        }}
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="session-header">
            <h2>AI Assistant Chat Log</h2>
            <p>Session Started: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        <div id="chat-messages">
"""
        with open(self.html_filename, "w", encoding="utf-8") as f:
            f.write(header_html)

    def log_message(self, sender: str, text: str, source: str = "System"):
        """
        Logs a message from the sender (User or Bot) to files.
        source: 'Keyboard', 'Voice', or 'System' (for user), or 'AI' (for bot)
        """
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.history.append({
            "timestamp": timestamp,
            "sender": sender,
            "text": text,
            "source": source
        })

        # Append to TXT file
        txt_line = f"[{timestamp}] [{sender}] ({source}): {text}\n"
        with open(self.txt_filename, "a", encoding="utf-8") as f:
            f.write(txt_line)

        # Append to HTML file (we open it in 'a' mode to append bubbles, we close it properly with body/html tags later or dynamically)
        # Note: HTML browsers can render tags that aren't perfectly closed, but we'll append standard markup and write closing tags when we close the session or update it.
        # To make the HTML log fully valid at any point of abrupt exit, we can write the main div, and rewrite the ending tags.
        # Actually, let's keep an open file approach or read/rewrite the closing tags.
        # A simpler way is to just write the bubble and then overwrite/append the closing tags.
        # Even simpler: write the bubble inside the open chat-messages div, and keep rewriting the HTML ending structure so it is always valid!
        self._update_html_file()

    def _update_html_file(self):
        """Rewrites the HTML file with all messages, ensuring it is always a valid document."""
        with open(self.html_filename, "r", encoding="utf-8") as f:
            content = f.read()

        # Let's find the position of the <div id="chat-messages"> and keep the top part.
        marker = '<div id="chat-messages">\n'
        idx = content.find(marker)
        if idx == -1:
            return # Should not happen

        base_html = content[:idx + len(marker)]

        # Generate chat bubbles html
        bubbles = []
        for msg in self.history:
            sender_class = "user" if msg["sender"].lower() == "user" else "bot"
            escaped_text = html.escape(msg["text"]).replace("\n", "<br>")
            bubble = f"""            <div class="message-row {sender_class}">
                <div class="message-bubble">
                    <div>{escaped_text}</div>
                    <div class="meta-info">
                        <span class="source-tag">{msg['source']}</span>
                        <span>{msg['timestamp']}</span>
                    </div>
                </div>
            </div>\n"""
            bubbles.append(bubble)

        closing_html = """        </div>
    </div>
</body>
</html>"""

        full_html = base_html + "".join(bubbles) + closing_html
        with open(self.html_filename, "w", encoding="utf-8") as f:
            f.write(full_html)

    def get_log_paths(self):
        return {
            "txt": str(self.txt_filename),
            "html": str(self.html_filename)
        }
