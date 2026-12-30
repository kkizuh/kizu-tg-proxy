import unittest, socket, ssl, asyncio
from unittest.mock import AsyncMock, patch
import test_acceptance as qa
from proxy import tg_ws_proxy as core
from proxy.utils import _wss_routes
from proxy.stats import stats
from proxy.raw_websocket import WsHandshakeError
import tgbridge

class Diagnostics(unittest.TestCase):
    launch=qa.Loopback.launch
    await_ready=qa.Loopback.await_ready
    bridge=tgbridge
    def test_connections_and_reset(self):
        with qa.local_only() as (denied, binds):
            e, err, t=self.launch(secret=qa.FIXTURE_KEY.hex());self.await_ready(e,err,t)
            self.assertEqual(stats.accepted,0)
            with socket.create_connection(qa.ADDR,timeout=1) as peer:
                peer.shutdown(socket.SHUT_WR)
                self.assertEqual(peer.recv(1),b'')
            self.assertEqual(stats.handshake_unfinished,1)
            bad=bytes(64)
            self.assertIsNone(core._try_handshake(bad,qa.FIXTURE_KEY))
            with socket.create_connection(qa.ADDR,timeout=1) as peer:
                peer.sendall(bad);peer.shutdown(socket.SHUT_WR)
                self.assertEqual(peer.recv(1),b'')
            self.assertEqual(stats.connections_bad,1)
            marker=qa.FIXTURE_KEY.hex()+' 192.0.2.9:1234'
            with patch.object(core.RawWebSocket,'connect',new_callable=AsyncMock) as dial:
                dial.side_effect=[ssl.SSLError(marker),socket.gaierror(marker),WsHandshakeError(403,marker)]
                with socket.create_connection(qa.ADDR,timeout=2) as peer:
                    peer.sendall(qa.HELLO)
                    self.assertEqual(peer.recv(1),b'')
                self.assertEqual([x.args for x in dial.await_args_list],list(_wss_routes(2,False)))
                self.assertEqual(stats.handshake_valid,1)
                self.assertEqual(stats.wss_ip_attempts,1)
                self.assertEqual(stats.wss_dns_attempts,2)
                self.assertEqual(stats.wss_failed,1)
            with patch.object(core,'_read_client_init',new_callable=AsyncMock,side_effect=asyncio.TimeoutError(marker)):
                with socket.create_connection(qa.ADDR,timeout=1) as peer:self.assertEqual(peer.recv(1),b'')
            self.assertEqual(stats.handshake_timeout,1)
            snap=tgbridge.diagnostics()
            self.assertEqual(stats.accepted,4)
            self.assertEqual(stats.connections_active,0)
            self.assertIn('MTProto: верных 1, неверных 1',snap)
            self.assertIn('обрывы 1, тайм-ауты 1',snap)
            self.assertIn('TLS 1, DNS 1',snap)
            self.assertIn('последний код ошибки 403',snap)
            for x in (qa.FIXTURE_KEY.hex(),'192.0.2.9','1234','149.154.','telegram.org','127.0.0.1','tg://'):
                self.assertNotIn(x,snap)
            tgbridge.stop();t.join(3);self.assertFalse(t.is_alive());self.assertEqual(err,[])
            self.assertEqual(tgbridge.diagnostics(),snap)
            e, err,t=self.launch(secret=qa.FIXTURE_KEY.hex());self.await_ready(e,err,t)
            self.assertEqual(stats.accepted,0)
            self.assertEqual(stats.handshake_valid,0)
            self.assertEqual(stats.wss_failed,0)
            self.assertIn('MTProto: верных 0, неверных 0',tgbridge.diagnostics())
            tgbridge.stop();t.join(3);self.assertFalse(t.is_alive());self.assertEqual(err,[])
            self.assertEqual(binds,[qa.ADDR,qa.ADDR]);self.assertEqual(denied,[])
