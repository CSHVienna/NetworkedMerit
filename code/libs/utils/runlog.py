import os
import sys
from datetime import datetime
from pathlib import Path

def tee_stdout_stderr_to_file(log_dir: str = "logs") -> str:
    """
    Redirect stdout+stderr to a timestamped logfile, while still printing to console.
    Returns the logfile path.
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    script_name = Path(sys.argv[0]).stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = Path(log_dir) / f"{timestamp}_{script_name}.log"

    class _Tee:
        def __init__(self, *streams):
            self.streams = streams

        def write(self, data):
            for s in self.streams:
                s.write(data)
                s.flush()

        def flush(self):
            for s in self.streams:
                s.flush()

    f = open(log_path, "a", buffering=1, encoding="utf-8")  # line-buffered

    sys.stdout = _Tee(sys.__stdout__, f)
    sys.stderr = _Tee(sys.__stderr__, f)

    # Optional: write a short header
    print(f"[LOG] started_at={timestamp}")
    print(f"[LOG] script={sys.argv[0]}")
    print(f"[LOG] argv={' '.join(sys.argv[1:])}")
    print(f"[LOG] pid={os.getpid()}")
    print(f"[LOG] log_file={log_path}")

    return str(log_path)
