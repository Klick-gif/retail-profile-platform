import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.lock = threading.RLock()
        for folder in ('raw', 'cleaned', 'profiles', 'segments', 'reports', 'state'):
            (root / folder).mkdir(parents=True, exist_ok=True)

    def read(self, name, default=None):
        with self.lock:
            path = self.root / name
            return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default

    def write(self, name, value, *, private=False):
        with self.lock:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(f'.{uuid4().hex}.tmp')
            contents = json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2)
            mode = 0o600 if private else 0o666
            fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as file:
                    file.write(contents)
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)

    def log(self, action, detail):
        with self.lock:
            logs = self.read('state/logs.json', [])
            logs.append({'time': now(), 'action': action, 'detail': detail})
            self.write('state/logs.json', logs[-1000:])

