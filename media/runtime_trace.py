"""Optional local diagnostics. Only pass controlled metadata, never user text."""
import json
import os
import re
import stat
import time
from contextlib import contextmanager
from contextvars import ContextVar

_context = ContextVar('trace_context', default={})


def enabled():
    return bool(os.getenv('VIDEOMIND_TRACE'))


def emit(event, **fields):
    path = os.getenv('VIDEOMIND_TRACE')
    if not path:
        return
    run = os.getenv('VIDEOMIND_RUN_ID', '')
    record = dict(v=1, ts_ms=time.time_ns() // 1_000_000, pid=os.getpid(),
                  run_id=run if re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', run) else None,
                  event=event, **_context.get(), **fields)
    if 'batch' in record and not re.fullmatch(r'[0-9]{8}-[0-9]{6}-[0-9]{6}', str(record['batch'])):
        record['batch'] = None
    try:
        line = json.dumps(record, allow_nan=False) + '\n'
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(path, flags, 0o600)
        try:
            if stat.S_ISREG(os.fstat(fd).st_mode):
                os.write(fd, line.encode())
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError):
        pass  # Diagnostics must never block delivery.


@contextmanager
def span(name, **context):
    if not enabled():
        yield
        return
    token = _context.set({**_context.get(), **context})
    start = time.monotonic()
    emit(name + '.start')
    try:
        yield
    except (Exception, SystemExit) as exc:
        emit(name + '.error', error=type(exc).__name__,
             elapsed_ms=round((time.monotonic()-start)*1000))
        raise
    else:
        emit(name + '.ok', elapsed_ms=round((time.monotonic()-start)*1000))
    finally:
        _context.reset(token)
