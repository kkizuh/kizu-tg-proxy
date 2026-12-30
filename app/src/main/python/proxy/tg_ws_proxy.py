"""MTProto handshake and relay from Flowseal; restricted to Telegram WSS on Android."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import struct
import socket
import ssl

from typing import Optional, Tuple

from .utils import *
from .utils import _wss_routes
from .config import proxy_config
from .stats import stats
from .bridge import MsgSplitter, CryptoCtx, bridge_ws_reencrypt
from .event_loop import client_setup
from .raw_websocket import RawWebSocket, WsHandshakeError, set_sock_opts
from ._aes import Cipher, algorithms, modes

log = logging.getLogger('tg-mtproto-proxy')
BAD_HANDSHAKE_DRAIN_TIMEOUT = 10.0
BAD_HANDSHAKE_DRAIN_LIMIT = 64 * 1024

def _try_handshake(handshake: bytes, secret: bytes) -> Optional[Tuple[int, bool, bytes, bytes]]:
    dec_prekey_and_iv = handshake[SKIP_LEN:SKIP_LEN + PREKEY_LEN + IV_LEN]
    dec_prekey = dec_prekey_and_iv[:PREKEY_LEN]
    dec_iv = dec_prekey_and_iv[PREKEY_LEN:]

    dec_key = hashlib.sha256(dec_prekey + secret).digest()

    dec_iv_int = int.from_bytes(dec_iv, 'big')
    decryptor = Cipher(
        algorithms.AES(dec_key), modes.CTR(dec_iv_int.to_bytes(16, 'big'))
    ).encryptor()
    decrypted = decryptor.update(handshake)

    proto_tag = decrypted[PROTO_TAG_POS:PROTO_TAG_POS + 4]
    if proto_tag not in (PROTO_TAG_ABRIDGED, PROTO_TAG_INTERMEDIATE,
                         PROTO_TAG_SECURE):
        return None

    dc_idx = int.from_bytes(
        decrypted[DC_IDX_POS:DC_IDX_POS + 2], 'little', signed=True)

    dc_id = abs(dc_idx)
    is_media = dc_idx < 0

    return dc_id, is_media, proto_tag, dec_prekey_and_iv


def _generate_relay_init(proto_tag: bytes, dc_idx: int) -> bytes:
    while True:
        rnd = bytearray(os.urandom(HANDSHAKE_LEN))
        if rnd[0] in RESERVED_FIRST_BYTES:
            continue
        if bytes(rnd[:4]) in RESERVED_STARTS:
            continue
        if rnd[4:8] == RESERVED_CONTINUE:
            continue
        break

    rnd_bytes = bytes(rnd)

    enc_key = rnd_bytes[SKIP_LEN:SKIP_LEN + PREKEY_LEN]
    enc_iv = rnd_bytes[SKIP_LEN + PREKEY_LEN:SKIP_LEN + PREKEY_LEN + IV_LEN]

    encryptor = Cipher(
        algorithms.AES(enc_key), modes.CTR(enc_iv)
    ).encryptor()

    dc_bytes = struct.pack('<h', dc_idx)
    tail_plain = proto_tag + dc_bytes + os.urandom(2)

    encrypted_full = encryptor.update(rnd_bytes)
    keystream_tail = bytes(
        encrypted_full[i] ^ rnd_bytes[i] for i in range(56, 64))
    encrypted_tail = bytes(
        tail_plain[i] ^ keystream_tail[i] for i in range(8))

    result = bytearray(rnd_bytes)
    result[PROTO_TAG_POS:HANDSHAKE_LEN] = encrypted_tail
    return bytes(result)


async def _read_client_init(reader, writer, label):
    try:
        handshake = await asyncio.wait_for(reader.readexactly(HANDSHAKE_LEN), timeout=10)
        return handshake, reader, writer, label
    except asyncio.IncompleteReadError:
        return None


def _build_crypto_ctx(client_dec_prekey_iv, secret, relay_init):
    # key = SHA256(prekey + secret), iv from handshake
    # "dec" = decrypt data from client; "enc" = encrypt data to client
    clt_dec_prekey = client_dec_prekey_iv[:PREKEY_LEN]
    clt_dec_iv = client_dec_prekey_iv[PREKEY_LEN:]
    clt_dec_key = hashlib.sha256(clt_dec_prekey + secret).digest()

    clt_enc_prekey_iv = client_dec_prekey_iv[::-1]
    clt_enc_key = hashlib.sha256(
        clt_enc_prekey_iv[:PREKEY_LEN] + secret).digest()
    clt_enc_iv = clt_enc_prekey_iv[PREKEY_LEN:]

    clt_decryptor = Cipher(
        algorithms.AES(clt_dec_key), modes.CTR(clt_dec_iv)
    ).encryptor()
    clt_encryptor = Cipher(
        algorithms.AES(clt_enc_key), modes.CTR(clt_enc_iv)
    ).encryptor()

    # fast-forward client decryptor past the 64-byte init
    clt_decryptor.update(ZERO_64)

    # relay side: standard obfuscation (no secret hash, raw key)
    relay_enc_key = relay_init[SKIP_LEN:SKIP_LEN + PREKEY_LEN]
    relay_enc_iv = relay_init[SKIP_LEN + PREKEY_LEN:
                              SKIP_LEN + PREKEY_LEN + IV_LEN]

    relay_dec_prekey_iv = relay_init[SKIP_LEN:
                                     SKIP_LEN + PREKEY_LEN + IV_LEN][::-1]
    relay_dec_key = relay_dec_prekey_iv[:KEY_LEN]
    relay_dec_iv = relay_dec_prekey_iv[KEY_LEN:]

    tg_encryptor = Cipher(
        algorithms.AES(relay_enc_key), modes.CTR(relay_enc_iv)
    ).encryptor()
    tg_decryptor = Cipher(
        algorithms.AES(relay_dec_key), modes.CTR(relay_dec_iv)
    ).encryptor()

    tg_encryptor.update(ZERO_64)

    return CryptoCtx(clt_decryptor, clt_encryptor, tg_encryptor, tg_decryptor)


async def _drain_bad_handshake(reader):
    remaining = BAD_HANDSHAKE_DRAIN_LIMIT
    while remaining > 0:
        chunk = await reader.read(min(4096, remaining))
        if not chunk:
            break
        remaining -= len(chunk)


async def _connect_wss(dc, is_media):
    routes = _wss_routes(dc, is_media)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 15.0
    for index, (host, domain) in enumerate(routes):
        remaining = deadline - loop.time()
        if remaining <= 0:
            break
        # Share dial budget so a single unreachable route cannot starve the rest.
        timeout = min(5.0, remaining / (len(routes) - index))
        if host == domain:
            stats.wss_dns_attempts += 1
        else:
            stats.wss_ip_attempts += 1
        try:
            ws = await RawWebSocket.connect(host, domain, timeout=timeout, path=WS_PATH)
        except WsHandshakeError as exc:
            stats.wss_http_errors += 1
            if 100 <= exc.status_code <= 599:
                stats.last_http_status = exc.status_code
        except ssl.SSLError:
            stats.wss_tls_errors += 1
        except socket.gaierror:
            stats.wss_dns_errors += 1
        except asyncio.TimeoutError:
            stats.wss_timeouts += 1
        except OSError:
            stats.wss_socket_errors += 1
        except (ValueError, RuntimeError):
            stats.wss_other_errors += 1
        else:
            stats.connections_ws += 1
            return ws
    stats.wss_failed += 1
    return None


async def _handle_client(reader, writer, secret: bytes):
    stats.connections_total += 1
    stats.connections_active += 1
    peer = writer.get_extra_info('peername')
    label = f"{peer[0]}:{peer[1]}" if peer else "?"

    set_sock_opts(writer.transport, proxy_config.buffer_size)

    try:
        init = await _read_client_init(
            reader, writer, label)
        if init is None:
            stats.handshake_unfinished += 1
            return

        handshake, clt_reader, clt_writer, label = init

        result = _try_handshake(handshake, secret)
        if result is None:
            stats.connections_bad += 1
            log.warning("[%s] bad handshake (wrong secret or proto)", label)
            try:
                await asyncio.wait_for(
                    _drain_bad_handshake(clt_reader),
                    timeout=BAD_HANDSHAKE_DRAIN_TIMEOUT)
            except Exception:
                pass
            return

        stats.handshake_valid += 1
        dc, is_media, proto_tag, client_dec_prekey_iv = result

        # No client-supplied hostname, IP address or port; production DCs only.
        if dc not in DC_DEFAULT_IPS:
            stats.unsupported_dc += 1
            return

        if proto_tag == PROTO_TAG_ABRIDGED:
            proto_int = PROTO_ABRIDGED_INT
        elif proto_tag == PROTO_TAG_INTERMEDIATE:
            proto_int = PROTO_INTERMEDIATE_INT
        else:
            proto_int = PROTO_PADDED_INTERMEDIATE_INT

        dc_idx = -dc if is_media else dc

        log.debug("[%s] handshake ok: DC%d%s proto=0x%08X",
                  label, dc, ' media' if is_media else '', proto_int)

        relay_init = _generate_relay_init(proto_tag, dc_idx)
        ctx = _build_crypto_ctx(client_dec_prekey_iv, secret, relay_init)

        # Demand driven: no prewarming, network lists, external relays or domain fronting.
        with client_setup(reader, writer):
            ws = await _connect_wss(dc, is_media)
        if ws is None:
            return

        splitter = None
        try:
            splitter = MsgSplitter(proto_int)
            log.debug("[%s] MsgSplitter activated for proto 0x%08X",
                      label, proto_int)
        except Exception:
            pass

        try:
            await ws.send_init(relay_init)
        except (OSError, asyncio.TimeoutError):
            # send_init itself aborts the upstream transport on any exception.
            stats.relay_init_failed += 1
            return
        stats.relay_init_ok += 1

        await bridge_ws_reencrypt(clt_reader, clt_writer, ws, label, ctx,
                                   dc=dc, is_media=is_media,
                                   splitter=splitter)

    except asyncio.TimeoutError:
        stats.handshake_timeout += 1
        log.warning("[%s] timeout during handshake", label)
    except asyncio.IncompleteReadError:
        log.debug("[%s] client disconnected", label)
    except asyncio.CancelledError:
        log.debug("[%s] cancelled", label)
    except ConnectionResetError:
        log.debug("[%s] connection reset", label)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1236:
            log.debug("[%s] connection aborted by local system", label)
        else:
            log.error("[%s] unexpected OS error: %s", label, repr(exc))
    except Exception as exc:
        stats.internal_errors += 1
        log.error("[%s] unexpected: %s", label, exc, exc_info=True)
    finally:
        stats.connections_active -= 1
        try:
            writer.close()
            await writer.wait_closed()
        except BaseException:
            pass
