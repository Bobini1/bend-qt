"""Record a single Darwin compiler's time and RSS without GNU time or prlimit."""
import json
from pathlib import Path
import resource
import subprocess
import sys
import time


if __name__ == '__main__':
    started = time.monotonic()
    report, *command = sys.argv[1:]
    status = subprocess.run(command).returncode
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    Path(report).write_text(json.dumps(dict(elapsed_seconds=time.monotonic() - started,
                                           peak_rss_kib=usage.ru_maxrss // 1024)) + '\n')
    sys.exit(status if status >= 0 else 128 - status)
