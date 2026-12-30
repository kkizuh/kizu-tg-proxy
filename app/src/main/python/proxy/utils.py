import ssl
import certifi
from typing import Dict, List

ZERO_64 = b'\x00' * 64
HANDSHAKE_LEN = 64
SKIP_LEN = 8
PREKEY_LEN = 32
KEY_LEN = 32
IV_LEN = 16
PROTO_TAG_POS = 56
DC_IDX_POS = 60

PROTO_TAG_ABRIDGED = b'\xef\xef\xef\xef'
PROTO_TAG_INTERMEDIATE = b'\xee\xee\xee\xee'
PROTO_TAG_SECURE = b'\xdd\xdd\xdd\xdd'

PROTO_ABRIDGED_INT = 0xEFEFEFEF
PROTO_INTERMEDIATE_INT = 0xEEEEEEEE
PROTO_PADDED_INTERMEDIATE_INT = 0xDDDDDDDD

RESERVED_FIRST_BYTES = {0xEF}
RESERVED_STARTS = {b'\x48\x45\x41\x44', b'\x50\x4F\x53\x54',
                    b'\x47\x45\x54\x20', b'\xee\xee\xee\xee',
                    b'\xdd\xdd\xdd\xdd', b'\x16\x03\x01\x02',
                    b'\x4F\x50\x54\x49'}
RESERVED_CONTINUE = b'\x00\x00\x00\x00'

DC_DEFAULT_IPS: Dict[int, str] = {
    1: '149.154.175.50',
    2: '149.154.167.51',
    3: '149.154.175.100',
    4: '149.154.167.91',
    5: '149.154.171.5',
    203: '91.105.192.100'
}

DC_TEST_IPS: Dict[int, str] = {
    1: '149.154.175.10',
    2: '149.154.167.40',
    3: '149.154.175.117',
}

WS_PATH = '/apiws'
WS_PATH_TEST = WS_PATH + '_test'

# Exact redirect table from upstream ProxyConfig at v1.12.0. TLS still
# authenticates the corresponding Telegram hostname, not the socket address.
WS_REDIRECTS = {2: '149.154.167.220', 4: '149.154.167.220'}
# https://core.telegram.org/mtproto/transports (URI format)
WS_OFFICIAL_NAMES = {1: 'pluto', 2: 'venus', 3: 'aurora', 4: 'vesta', 5: 'flora'}


def ws_domains(dc: int, is_media: bool) -> List[str]:
    if dc == 203:
        dc = 2
    if not is_media:
        return [f'kws{dc}.web.telegram.org']
    return [f'kws{dc}-1.web.telegram.org', f'kws{dc}.web.telegram.org']


def _wss_routes(dc: int, is_media: bool):
    """Finite list of (socket address, TLS and HTTP hostname) for production DCs."""
    if dc not in DC_DEFAULT_IPS:
        return ()
    domains = ws_domains(dc, is_media)
    base = WS_OFFICIAL_NAMES[2 if dc == 203 else dc]
    official = [f'{base}.web.telegram.org']
    if is_media:
        official.insert(0, f'{base}-1.web.telegram.org')
    # First retain the known upstream IP route. For warm/cold DNS also offer
    # documented and upstream hostname routes; each is a fully verified WSS dial.
    pinned = tuple((WS_REDIRECTS[dc], d) for d in domains) if dc in WS_REDIRECTS else ()
    dns = tuple((d, d) for pair in zip(official, domains) for d in pair)
    return pinned + dns


def human_bytes(n: int) -> str:
    for unit in ('B', 'KB', 'MB', 'GB'):
        if abs(n) < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024  # type: ignore
    return f"{n:.1f}TB"


def create_ssl_context():
    # An unreadable bundle fails startup; never silently skip validation.
    return ssl.create_default_context(cafile=certifi.where())
