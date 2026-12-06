"""Low-frequency, system-wide usage sampling (never blocks for a CPU interval)."""
import time

try:
    import psutil
except ImportError:
    psutil = None


def rate_text(value):
    for suffix in ("B/s", "K/s", "M/s", "G/s"):
        if value < 1024 or suffix == "G/s":
            precision = 0 if value >= 10 or suffix == "B/s" else 1
            return f"{value:.{precision}f}{suffix}"
        value /= 1024


class SystemStats:
    def __init__(self):
        self.previous = None
        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
                self.previous = (time.monotonic(), psutil.net_io_counters())
            except (OSError, psutil.Error):
                pass

    def sample(self):
        if psutil is None:
            return "Stats need psutil", "Run start.bat to install"
        try:
            cpu = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory().percent
            now, counters = time.monotonic(), psutil.net_io_counters()
            down = up = 0
            if self.previous and counters is not None and self.previous[1] is not None:
                before, old = self.previous
                elapsed = max(now - before, 0.001)
                down = max(0, counters.bytes_recv - old.bytes_recv) / elapsed
                up = max(0, counters.bytes_sent - old.bytes_sent) / elapsed
            self.previous = (now, counters)
            return f"CPU {cpu:.0f}% · RAM {memory:.0f}%", f"↓ {rate_text(down)}  ↑ {rate_text(up)}"
        except (OSError, psutil.Error):
            self.previous = None
            return "Stats unavailable", ""
