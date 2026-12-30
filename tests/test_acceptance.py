"""Offline host acceptance. Run: python3 -m unittest discover -s tests -p test_acceptance.py -v."""
import contextlib
import io
import logging
import socket
import sys
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / 'app/src/main'
sys.path.insert(0, str(MAIN / 'python'))
ADDR = ('127.0.0.1', 1443)
# Public interoperability fixture using a TEST-ONLY key (00..0f). It is never an app credential.
FIXTURE_KEY = bytes(range(16)); OTHER_KEY = bytes(range(16, 32)).hex()
HELLO = bytes.fromhex('000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f'
                     '202122232425262728292a2b2c2d2e2f30313233343536377fb7a7adbb08ade4')


class AndroidSurface(unittest.TestCase):
    def test_manifest(self):
        root = ET.parse(MAIN / 'AndroidManifest.xml').getroot()
        a = '{http://schemas.android.com/apk/res/android}'
        perms = {p.get(a+'name', '').removeprefix('android.permission.') for p in root.findall('uses-permission')}
        self.assertIn('INTERNET', perms)
        self.assertLessEqual(perms, {'INTERNET', 'FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_SPECIAL_USE', 'POST_NOTIFICATIONS'})
        app = root.find('application'); self.assertEqual(app.get(a+'allowBackup'), 'false')
        self.assertEqual(len(app.findall('service')), 1)
        self.assertEqual(app.find('service').get(a+'exported'), 'false')
        self.assertEqual(app.find('service').get(a+'foregroundServiceType'), 'specialUse')
        self.assertEqual(app.findall('receiver'), [])
        exported = [x.get(a+'name') for x in app if x.get(a+'exported') == 'true']
        self.assertEqual([x.rsplit('.', 1)[-1] for x in exported], ['MainActivity'])


class Events:
    def __init__(self, cancelled=False):
        self.listening = threading.Event(); self._cancelled = cancelled
    def ready(self):
        self.listening.set()
    def cancelled(self):
        return self._cancelled


@contextlib.contextmanager
def local_only():
    """Block outbound sockets/DNS even if the implementation regresses (no remote traffic)."""
    denied = []; binds = []
    def check(host):
        if host not in ('127.0.0.1', '::1', 'localhost', b'127.0.0.1', b'::1', b'localhost'):
            denied.append(str(host)); raise AssertionError('external network forbidden in acceptance test')
    def wrap(f, binding):
        def guard(s, addr, *args, **kwargs):
            if s.family in (socket.AF_INET, socket.AF_INET6):
                check(addr[0]);
                if binding: binds.append(addr)
            return f(s, addr, *args, **kwargs)
        return guard
    gai = socket.getaddrinfo
    def lookup(host,*a,**kw):
        if host is not None: check(host)
        return gai(host,*a,**kw)
    with contextlib.ExitStack() as st:
        for name in ('connect','connect_ex','bind'):
            st.enter_context(patch.object(socket.socket, name, wrap(getattr(socket.socket,name), name=='bind')))
        st.enter_context(patch.object(socket,'getaddrinfo',lookup))
        yield denied,binds


class Loopback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tgbridge
        cls.bridge = tgbridge

    def launch(self, secret=OTHER_KEY, cancel=False):
        events, err = Events(cancel), []
        def run():
            try: self.bridge.run(secret, events)
            except Exception as e: err.append(e)
        t=threading.Thread(target=run, daemon=True); t.start()
        def tidy():
            self.bridge.stop(); t.join(3)
            self.assertFalse(t.is_alive(), 'worker outlived stop')
        self.addCleanup(tidy)
        return events, err, t

    def await_ready(self, e, err, t):
        deadline=time.monotonic()+4
        while time.monotonic()<deadline and t.is_alive() and not e.listening.wait(.03): pass
        self.assertTrue(e.listening.is_set(), f'no ready callback: {[type(x).__name__ for x in err]}')
        self.assertEqual(self.bridge.status(), 'running')

    def test_cycle_wrong_secret_no_network_no_credentials_in_log(self):
        from proxy.tg_ws_proxy import _try_handshake, stats
        self.assertIsNotNone(_try_handshake(HELLO, FIXTURE_KEY), 'fixture must be a valid normal Telegram handshake')
        self.assertIsNone(_try_handshake(HELLO, bytes.fromhex(OTHER_KEY)))
        log=io.StringIO(); handler=logging.StreamHandler(log)
        logger=logging.getLogger(); old=logger.level; logger.addHandler(handler); logger.setLevel(logging.DEBUG)
        try:
            with local_only() as (denied, binds), contextlib.redirect_stderr(log), contextlib.redirect_stdout(log):
                for _ in range(2):
                    e, err, t = self.launch(); self.await_ready(e,err,t)
                    before=stats.connections_bad
                    with socket.create_connection(ADDR, timeout=2) as s:
                        s.sendall(HELLO); s.shutdown(socket.SHUT_WR)
                        self.assertEqual(s.recv(1), b'')
                    self.assertEqual(stats.connections_bad, before+1)
                    self.bridge.stop(); self.bridge.stop(); t.join(3)
                    self.assertFalse(t.is_alive()); self.assertFalse(err)
                    self.assertEqual(self.bridge.status(),'stopped')
                    with self.assertRaises(ConnectionRefusedError): socket.create_connection(ADDR, timeout=1)
                self.assertEqual(binds,[ADDR,ADDR]); self.assertEqual(denied,[])
        finally:
            logger.removeHandler(handler); logger.setLevel(old)
        self.assertNotIn(OTHER_KEY,log.getvalue()); self.assertNotIn('tg://proxy',log.getvalue())

    def test_stop_disconnects_existing_peer_and_duplicate_start_does_not_replace_server(self):
        with local_only() as (denied, binds):
            e, err, t = self.launch(); self.await_ready(e, err, t)
            with socket.create_connection(ADDR, timeout=1) as peer:
                peer.sendall(b'x')  # Ordinary partial open: the service is waiting for its client.
                with self.assertRaisesRegex(RuntimeError,'ALREADY_RUNNING'):
                    self.bridge.run(OTHER_KEY,Events())
                self.assertEqual(self.bridge.status(), 'running')
                self.bridge.stop(); t.join(3)
                self.assertFalse(t.is_alive()); self.assertFalse(err)
                try: self.assertEqual(peer.recv(1), b'')
                except ConnectionResetError: pass  # Both FIN and RST release the client.
            self.assertEqual(binds,[ADDR]); self.assertFalse(denied)

    def test_occupied_port_fails_without_ready_or_hijacking(self):
        with local_only() as (denied, _), socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            other.bind(ADDR); other.listen(); other.settimeout(1)
            e, err, t=self.launch(); t.join(3)
            self.assertFalse(t.is_alive()); self.assertFalse(e.listening.is_set()); self.assertTrue(err)
            self.assertEqual(self.bridge.status(), 'stopped')
            with socket.create_connection(ADDR,timeout=1) as mine, other.accept()[0] as peer:
                self.assertEqual(peer.getpeername()[1],mine.getsockname()[1]); self.assertEqual(denied,[])

    def test_cancel_before_python_entry(self):
        with local_only() as (denied, binds):
            e, err, t=self.launch(cancel=True); t.join(3)
            self.assertFalse(t.is_alive()); self.assertFalse(e.listening.is_set())
            self.assertEqual(self.bridge.status(),'stopped'); self.assertFalse(binds); self.assertFalse(denied)


if __name__ == '__main__': unittest.main()
