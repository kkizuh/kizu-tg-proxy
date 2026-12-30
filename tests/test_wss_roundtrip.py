"""A normal MTProto client and a TLS+RFC6455 endpoint, both on loopback. No Telegram account."""
import asyncio
import base64
import hashlib
import socket
import ssl
import struct
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from test_acceptance import ADDR, Events, FIXTURE_KEY, HELLO, local_only
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def cipher(fields, secret=None, skip=0):
    key=fields[:32] if secret is None else hashlib.sha256(fields[:32]+secret).digest()
    c=Cipher(algorithms.AES(key),modes.CTR(fields[32:48])).encryptor()
    c.update(bytes(skip));return c


def readn(stream, n):
    data=bytearray()
    while len(data)<n:
        part=stream.read(n-len(data))
        if not part: raise EOFError('peer closed before complete test frame')
        data.extend(part)
    return bytes(data)


def read_binary(stream):
    op, size=readn(stream,2)
    if op != 0x82 or size&128 == 0: raise ValueError('masked client binary frame required')
    n=size&127
    if n==126: n=struct.unpack('!H',readn(stream,2))[0]
    if n>1024: raise ValueError('test expects tiny frames')
    mask=readn(stream,4); return bytes(x^mask[i%4] for i,x in enumerate(readn(stream,n)))


class LocalWss(unittest.TestCase):
    def test_end_to_end_with_local_tls_and_bidirectional_bytes(self):
        import tgbridge
        from proxy import raw_websocket as ws
        host='kws2.web.telegram.org'
        request=b'\x08\x00\x00\x00TEST-PAY'; reply=b'\x08\x00\x00\x00REPLY-OK'
        errors=[]; e=Events(); first=threading.Event()
        with tempfile.TemporaryDirectory() as td, local_only() as (denied, binds), socket.socket() as ls:
            cert=Path(td)/'cert.pem'; key=Path(td)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','1','-subj','/CN='+host,
                            '-addext','subjectAltName=DNS:'+host,'-keyout',str(key),'-out',str(cert)],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=10)
            srv=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);srv.load_cert_chain(cert,key)
            observed=[];srv.set_servername_callback(lambda sock, name, ctx: observed.append(name))
            client=ssl.create_default_context(cafile=str(cert));self.assertTrue(client.check_hostname)
            ls.bind(('127.0.0.1',0));ls.listen();ls.settimeout(4)
            def endpoint():
                try:
                    with ls.accept()[0] as raw, srv.wrap_socket(raw,server_side=True) as ss, ss.makefile('rb') as f:
                        ss.settimeout(4)
                        self.assertEqual(f.readline(),b'GET /apiws HTTP/1.1\r\n')
                        hdr={}
                        while True:
                            line=f.readline(8192)
                            if line==b'\r\n': break
                            k,v=line.decode().split(':',1);hdr[k.lower()]=v.strip()
                        self.assertEqual(hdr['host'],host)
                        accept=base64.b64encode(hashlib.sha1((hdr['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
                        ss.sendall(b'HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Protocol: binary\r\nSec-WebSocket-Accept: '+accept+b'\r\n\r\n')
                        init=read_binary(f);self.assertEqual(len(init),64)
                        fields=init[8:56]; up=cipher(fields,skip=64);down=cipher(fields[::-1]); first.set()
                        self.assertEqual(up.update(read_binary(f)),request)
                        msg=down.update(reply);ss.sendall(bytes([0x82,len(msg)])+msg)
                except Exception as x: errors.append(x);first.set()
            local_thread=threading.Thread(target=endpoint,daemon=True);local_thread.start()
            orig=asyncio.open_connection
            async def dial(remote,port,**kw):
                # Override upstream's pinned destination only. SNI, hostname checks,
                # HTTP upgrade and frames stay real.
                self.assertEqual((remote,port),('149.154.167.220',443));self.assertEqual(kw['server_hostname'],host)
                self.assertIs(kw['ssl'],client)
                return await orig('127.0.0.1',ls.getsockname()[1],**kw)
            def run():
                try: tgbridge.run(FIXTURE_KEY.hex(),e)
                except Exception as x: errors.append(x)
            with patch.object(ws,'_ssl_ctx',client), patch.object(asyncio,'open_connection',dial):
                engine=threading.Thread(target=run,daemon=True);engine.start()
                try:
                    self.assertTrue(e.listening.wait(3))
                    with socket.create_connection(ADDR, timeout=4) as mobile, mobile.makefile('rb') as f:
                        mobile.sendall(HELLO);self.assertTrue(first.wait(4));self.assertEqual(errors,[])
                        fields=HELLO[8:56];up=cipher(fields,FIXTURE_KEY,64);down=cipher(fields[::-1],FIXTURE_KEY)
                        mobile.sendall(up.update(request));self.assertEqual(down.update(readn(f,len(reply))),reply)
                finally:
                    tgbridge.stop();engine.join(3);local_thread.join(5)
            self.assertFalse(engine.is_alive());self.assertFalse(local_thread.is_alive());self.assertEqual(errors,[])
            self.assertEqual(observed,[host]);self.assertEqual(denied,[])
            snapshot=tgbridge.diagnostics()
            self.assertIn('IP 1, DNS 0',snapshot)
            self.assertIn('MTProto: верных 1, неверных 0',snapshot)
            self.assertIn('WSS: открыто 1',snapshot)
            self.assertNotIn(FIXTURE_KEY.hex(),snapshot)
