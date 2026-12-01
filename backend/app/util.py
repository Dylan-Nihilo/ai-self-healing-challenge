import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


def now_iso(offset: timedelta | None = None) -> str:
    moment = datetime.now(timezone.utc) + (offset or timedelta())
    return moment.isoformat(timespec='milliseconds')


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()
