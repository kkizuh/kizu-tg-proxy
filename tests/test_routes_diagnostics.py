"""Offline tests of bounded verified Telegram routes and safe diagnostics."""
import asyncio
import socket
import ssl
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import tgbridge
from proxy import tg_ws_proxy as core
from proxy.utils import _wss_routes
from proxy.raw_websocket import WsHandshakeError
from proxy.stats import stats


class Routes(unittest.TestCase):
    def test_only_documented_and_pinned_production_routes(self):
        names = {1:'pluto', 2:'venus', 3:'aurora', 4:'vesta', 5:'flora', 203:'venus'}
        for dc,name in names.items():
            for media in (False,True):
                with self.subTest(dc=dc, media=media):
                    routes = _wss_routes(dc, media)
                    self.assertLessEqual(len(routes),6)
                    self.assertIn((f'{name}.web.telegram.org',f'{name}.web.telegram.org'),routes)
                    if media:
                        self.assertIn((f'{name}-1.web.telegram.org',f'{name}-1.web.telegram.org'),routes)
                    for address, hostname in routes:
                        self.assertTrue(hostname.endswith('.web.telegram.org'))
                        if address != hostname:
                            self.assertIn(dc,(2,4))
                            self.assertEqual(address,'149.154.167.220')
        for dc in (0,-1,6,204,10002,32767):
            self.assertEqual(_wss_routes(dc,False),())


class Outcomes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        stats.__init__()

    async def test_pinned_then_dns_fallback_and_short_circuit(self):
        connected = object()
        errors = [ssl.SSLCertVerificationError('private-certificate'),
                  socket.gaierror('private-host'), connected]
        with patch.object(core.RawWebSocket,'connect',new_callable=AsyncMock) as connect:
            connect.side_effect=errors
            self.assertIs(await core._connect_wss(2,False),connected)
        self.assertEqual([call.args for call in connect.await_args_list],
                         list(_wss_routes(2,False)))
        self.assertTrue(all(0 < call.kwargs['timeout'] <= 5 for call in connect.await_args_list))
        self.assertEqual((stats.wss_ip_attempts,stats.wss_dns_attempts,stats.connections_ws),(1,2,1))
        self.assertEqual((stats.wss_tls_errors,stats.wss_dns_errors),(1,1))
        snapshot=tgbridge.diagnostics()
        self.assertIn('IP 1, DNS 2',snapshot)
        self.assertIn('TLS 1, DNS 1',snapshot)
        self.assertNotIn('private-',snapshot)
        self.assertNotIn('149.154',snapshot)
        self.assertNotIn('telegram.org',snapshot)

    async def test_all_failures_classified_and_bounded(self):
        errors = [ssl.SSLError('private-tls'), socket.gaierror('private-host'),
                  asyncio.TimeoutError(), OSError('private-address'),
                  WsHandshakeError(403,'private-http'), RuntimeError('private-other')]
        with patch.object(core.RawWebSocket,'connect',new_callable=AsyncMock) as connect:
            connect.side_effect=errors
            self.assertIsNone(await core._connect_wss(2,True))
        self.assertEqual(connect.await_count,6)
        self.assertEqual(tuple(getattr(stats,'wss_'+k) for k in
                         ('tls_errors','dns_errors','timeouts','socket_errors','http_errors','other_errors','failed')),
                         (1,1,1,1,1,1,1))
        self.assertIn('последний код ошибки 403',tgbridge.diagnostics())
        self.assertNotIn('private-',tgbridge.diagnostics())

    async def test_success_stops_route_search(self):
        connected = object()
        with patch.object(core.RawWebSocket,'connect',new_callable=AsyncMock,return_value=connected) as connect:
            self.assertIs(await core._connect_wss(4,True),connected)
            self.assertEqual(connect.await_count,1)
            self.assertEqual(connect.await_args.args,_wss_routes(4,True)[0])

    async def test_unsupported_dc_does_not_dial(self):
        with patch.object(core.RawWebSocket,'connect',new_callable=AsyncMock) as connect:
            self.assertIsNone(await core._connect_wss(10002,False))
            connect.assert_not_called()

    async def test_counter_rendering_is_bounded_even_for_unrealistically_large_values(self):
        stats.accepted=10**10000
        stats.last_http_status=10**10000
        snapshot=tgbridge.diagnostics()
        self.assertLess(len(snapshot),1000)
        self.assertIn('9223372036854775807',snapshot)
