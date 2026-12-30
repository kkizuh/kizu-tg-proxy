"""Blocking Java worker boundary: run(raw_hex_secret, callbacks), stop(), status()."""
import asyncio
import errno
import logging
import re
import socket
import threading

from proxy.event_loop import ClientStreamProtocol
from proxy.tg_ws_proxy import _handle_client
from proxy.stats import stats

_HOST = "127.0.0.1"
_PORT = 1443
_MAX_CLIENTS = 64
_lock = threading.Lock()
_state = "stopped"
_loop = None
_signal = None


def status():
    with _lock:
        return _state


def diagnostics():
    """Read-only aggregate counters. No per-connection logs or credentials."""
    return stats.diagnostics()


def stop():
    """Never blocks the caller. The thread executing run owns all network resources."""
    global _state
    with _lock:
        if _state == "stopped":
            return
        _state = "stopping"
        if _loop is not None:
            try:
                _loop.call_soon_threadsafe(_signal.set)
            except RuntimeError:
                # The worker may already be between asyncio.run and its finalizer.
                pass


async def _serve(secret, callbacks):
    global _loop, _signal, _state
    loop = asyncio.get_running_loop()
    signal = asyncio.Event()
    with _lock:
        _loop, _signal = loop, signal
        if _state == "stopping":
            signal.set()
    if signal.is_set() or callbacks.cancelled():
        return
    clients = {}
    server = None

    def accepted(reader, writer):
        stats.accepted += 1
        if signal.is_set() or len(clients) >= _MAX_CLIENTS:
            stats.rejected_limit += 1
            writer.transport.abort()
            return
        task = loop.create_task(_handle_client(reader, writer, secret))
        clients[task] = writer
        task.add_done_callback(lambda done: clients.pop(done, None))

    try:
        try:
            server = await loop.create_server(
                lambda: ClientStreamProtocol(accepted), _HOST, _PORT,
                family=socket.AF_INET, reuse_port=False,
            )
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE:
                raise RuntimeError("PORT_BUSY") from None
            raise RuntimeError("BIND_FAILED") from None
        with _lock:
            if _state == "stopping":
                return
            _state = "running"
        if callbacks.cancelled():
            return
        callbacks.ready()
        await signal.wait()
    finally:
        signal.set()
        if server is not None:
            # CPython dispatches accept and protocol registration in separate loop turns.
            # Reject queued clients first, then close; do not orphan a just-accepted fd.
            await asyncio.sleep(0)
            server.close()
            await asyncio.sleep(0)
            if hasattr(server, "abort_clients"):  # Python 3.13+
                server.abort_clients()
        # Abort accepted sockets before wait_closed (needed by Python 3.13).
        peers = list(clients.items())
        for task, writer in peers:
            writer.transport.abort()
            task.cancel()
        if peers:
            await asyncio.gather(*(task for task, _ in peers), return_exceptions=True)
        if server is not None:
            await server.wait_closed()
        with _lock:
            _state = "stopping"
            _loop = _signal = None


def run(raw_hex_secret, callbacks):
    """Report local readiness only; never prints session secrets or network data."""
    global _state, _loop, _signal
    if not isinstance(raw_hex_secret, str) or re.fullmatch(r"[a-fA-F0-9]{32}", raw_hex_secret) is None:
        raise ValueError("INVALID_SECRET")
    with _lock:
        if _state != "stopped":
            raise RuntimeError("ALREADY_RUNNING")
        stats.__init__()
        _state = "starting"
    logger = logging.getLogger("tg-mtproto-proxy")
    old_disabled = logger.disabled
    logger.disabled = True
    try:
        asyncio.run(_serve(bytes.fromhex(raw_hex_secret), callbacks))
    except RuntimeError as exc:
        if exc.args in (("PORT_BUSY",), ("BIND_FAILED",)):
            raise
        raise RuntimeError("BRIDGE_FAILED") from None
    except Exception:
        raise RuntimeError("BRIDGE_FAILED") from None
    finally:
        with _lock:
            _loop = _signal = None
            _state = "stopped"
            logger.disabled = old_disabled
