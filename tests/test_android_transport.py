"""Tests of the strict mobile WSS profile. No remote connections are opened."""
import base64
import hashlib
import ssl
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
from proxy import raw_websocket as ws


class UpgradeTest(unittest.IsolatedAsyncioTestCase):
    async def simulate(self, bad=None):
        headers = {
            'Upgrade': 'WebSocket', 'Connection': 'keep-alive, UpGrAdE',
            'Sec-WebSocket-Protocol': 'binary'
        }
        writer = MagicMock()
        writer.drain = AsyncMock()
        records = []
        def accept(req):
            key = next(x.split(': ', 1)[1] for x in req.decode().split('\r\n') if x.startswith('Sec-WebSocket-Key:'))
            headers['Sec-WebSocket-Accept'] = base64.b64encode(
                hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()
            ).decode()
            if bad:
                headers[bad[0]] = bad[1]
            records.extend(['HTTP/1.1 101 Switching Protocols', *[f'{k}: {v}' for k,v in headers.items()], ''])
        writer.write = accept
        async def readline(): return (records.pop(0) + '\r\n').encode()
        reader = MagicMock()
        reader.readline = readline
        with patch.object(ws.asyncio, 'open_connection', new_callable=AsyncMock, return_value=(reader, writer)) as connect:
            args = ('kws2.web.telegram.org', 'kws2.web.telegram.org')
            if bad:
                with self.assertRaises(ws.WsHandshakeError):
                    await ws.RawWebSocket.connect(*args)
                writer.transport.abort.assert_called_once()
            else:
                self.assertIsInstance(await ws.RawWebSocket.connect(*args), ws.RawWebSocket)
            tls = connect.await_args.kwargs
            self.assertEqual(tls['server_hostname'], args[1])
            self.assertTrue(tls['ssl'].check_hostname)
            self.assertEqual(tls['ssl'].verify_mode, ssl.CERT_REQUIRED)
            self.assertEqual(connect.await_args.args, (args[0], 443))

    async def test_valid(self):
        await self.simulate()

    async def test_reject_invalid_or_surplus_headers(self):
        for bad in [('Sec-WebSocket-Accept','wrong'), ('Upgrade', 'other'), ('Connection', 'close'),
                    ('Sec-WebSocket-Protocol','unsupported'), ('Sec-WebSocket-Extensions','unsupported'),
                    ('X-Oversized','x' * 17000)]:
            with self.subTest(field=bad[0]):
                await self.simulate(bad)


class OpenSSLAdapterTest(unittest.TestCase):
    def test_upstream_ctypes_openssl_matches_published_ctr_vector(self):
        # NIST SP 800-38A F.5.1, encrypt first block using the exact EVP path used in the APK.
        import importlib.util
        spec = importlib.util.spec_from_file_location('aes_fallback', Path(__file__).resolve().parents[1]
            / 'app/src/main/python/proxy/_aes.py')
        adapter = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'cryptography.hazmat.primitives.ciphers': None}):
            spec.loader.exec_module(adapter)
        h = bytes.fromhex
        cipher = adapter.Cipher(adapter.algorithms.AES(h('2b7e151628aed2a6abf7158809cf4f3c')),
            adapter.modes.CTR(h('f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff'))).encryptor()
        self.assertEqual(cipher.update(h('6bc1bee22e409f96e93d7e117393172a')), h('874d6191b620e3261bef6864990db6ce'))
