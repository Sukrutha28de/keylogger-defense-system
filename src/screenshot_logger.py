"""
screenshot_logger.py
--------------------
Takes periodic screenshots using flameshot (Wayland-compatible).

EDUCATIONAL USE ONLY. Press Ctrl+C in terminal to stop.
"""

import datetime
import subprocess
import time
from pathlib import Path


class ScreenshotLogger:
    """Takes periodic screenshots and saves to a directory."""

    def __init__(self, save_dir: Path, interval: float = 10.0,
                 stop_event=None):
        self.save_dir = Path(save_dir)
        self.interval = interval
        self.stop_event = stop_event
        self.save_dir.mkdir(parents=True, exist_ok=True)

    def _now(self) -> str:
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _take_screenshot(self) -> str | None:
        """Take a screenshot using flameshot."""
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = self.save_dir / f"screenshot_{ts}.png"

        try:
            result = subprocess.run(
                ["flameshot", "full", "-p", str(self.save_dir)],
                capture_output=True, timeout=10
            )
            # Flameshot names files its own way, find the newest file
            files = sorted(self.save_dir.glob("*.png"),
                          key=lambda f: f.stat().st_mtime, reverse=True)
            if files and files[0].stat().st_size > 0:
                return str(files[0])
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        return None

    def start(self) -> None:
        print(f"[ScreenshotLogger] Saving to: {self.save_dir}")
        print(f"[ScreenshotLogger] Interval: {self.interval} seconds")
        print("[ScreenshotLogger] Taking screenshots...\n")

        count = 0
        try:
            while True:
                if self.stop_event and self.stop_event.is_set():
                    break

                path = self._take_screenshot()
                if path:
                    count += 1
                    size_kb = Path(path).stat().st_size // 1024
                    print(f"  [{self._now()}] Screenshot #{count}: {size_kb}KB — {path}")
                else:
                    print(f"  [{self._now()}] Screenshot failed")

                time.sleep(self.interval)

        except KeyboardInterrupt:
            pass

        print(f"\n[ScreenshotLogger] Stopped. Total: {count} screenshots.")

    def stop(self):
        if self.stop_event:
            self.stop_event.set()


# Standalone test mode
if __name__ == "__main__":
    save_dir = Path(__file__).parent.parent / "logs" / "screenshots"
    for f in save_dir.glob("*.png"):
        f.unlink()
    logger = ScreenshotLogger(save_dir, interval=5)
    logger.start()
