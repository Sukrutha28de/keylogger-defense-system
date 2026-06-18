"""
clipboard_logger.py
-------------------
Monitors the system clipboard for changes and logs copied text
with timestamps. Uses subprocess to call xclip/xsel since
pyperclip has limited Wayland support.

EDUCATIONAL USE ONLY. Press Ctrl+C in terminal to stop.
"""

import datetime
import subprocess
import time
from pathlib import Path


class ClipboardLogger:
    """Polls the clipboard and logs new content."""

    def __init__(self, log_path: Path, poll_interval: float = 1.0,
                 stop_event=None):
        self.log_path = Path(log_path)
        self.poll_interval = poll_interval
        self.stop_event = stop_event
        self.last_content = ""
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._write(f"\n{'=' * 60}\n[CLIPBOARD SESSION START] {self._now()}\n{'=' * 60}\n")

    def _now(self) -> str:
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _write(self, text: str) -> None:
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(text)

    def _get_clipboard(self) -> str:
        """Read clipboard content using xclip."""
        try:
            result = subprocess.run(
                ["xclip", "-selection", "clipboard", "-o"],
                capture_output=True, text=True, timeout=2
            )
            return result.stdout if result.returncode == 0 else ""
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return ""

    def start(self) -> None:
        print(f"[ClipboardLogger] Logging to: {self.log_path}")
        print("[ClipboardLogger] Monitoring clipboard changes...")
        print("[ClipboardLogger] Copy some text (Ctrl+C) to see it captured.\n")

        try:
            while True:
                if self.stop_event and self.stop_event.is_set():
                    break

                current = self._get_clipboard()
                if current and current != self.last_content:
                    self.last_content = current
                    ts = self._now()
                    # Truncate long content for display
                    preview = current[:80] + "..." if len(current) > 80 else current
                    self._write(f"[{ts}] CLIPBOARD:\n{current}\n{'-' * 40}\n")
                    print(f"  captured clipboard: {preview}")

                time.sleep(self.poll_interval)

        except KeyboardInterrupt:
            pass

        self._write(f"\n[CLIPBOARD SESSION END] {self._now()}\n")
        print("[ClipboardLogger] Stopped.")

    def stop(self):
        if self.stop_event:
            self.stop_event.set()


# Standalone test mode
if __name__ == "__main__":
    log_file = Path(__file__).parent.parent / "logs" / "clipboard.log"
    logger = ClipboardLogger(log_file)
    logger.start()
    print(f"\n[ClipboardLogger] Done. Check: {log_file}")
