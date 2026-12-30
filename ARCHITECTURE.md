# Architecture

Kizu TG Proxy is a personal, Telegram-only Android transport bridge. It does not implement a VPN, a Telegram client, or a remote proxy server.

## Components and trust boundaries

```mermaid
flowchart TD
    U[Activity / local controls] --> F[Android foreground service]
    F -->|starts worker, passes local secret| P[Chaquopy / CPython]
    P --> L[MTProto listener<br/>127.0.0.1:1443]
    T[Telegram client on the same phone] <-->|local MTProto transport| L
    L --> H[Validate transport handshake and permitted DC]
    H --> R[Bounded route selector]
    R <-->|binary WebSocket over verified TLS| D[Telegram data center]
    P -->|aggregate counters only| F
    F --> U
```

- **Android UI and service** – Java, user-initiated foreground service. The UI controls the lifecycle and renders a read-only cached diagnostic snapshot: local service state, session TCP/WSS/downstream traffic totals, and expandable detailed counters and recent events. The summary distinguishes mixed route outcomes and unknown values; copying diagnostics retains the complete snapshot instead of abbreviated numbers. No Python network calls run on Android's main thread.
- **Embedded Python** – Chaquopy 17.2.0, CPython 3.13, ARM64. `tgbridge.py` owns the lifecycle, binds IPv4 loopback, and caps concurrent local handlers at 64. Each run has an independent set of counters and a single asyncio event loop.
- **Transport** – a reduced profile of Flowseal v1.12.0. Its MTProto transport handshake, stream contexts, packet framing and bidirectional WebSocket relay are used; OpenSSL EVP supplies AES-CTR. Re-encryption only applies to the transport layer. Telegram continues to manage its own account sessions, protocol and application-layer encryption.
- **Remote endpoint** – production Telegram DCs from a finite routing table. The first path for DC2/DC4 retains the original upstream IP destination, with a matching Telegram TLS hostname and HTTP Host header. Official Telegram DNS and upstream KWS DNS names are additional WSS paths. TLS certificate and hostname verification are required; there is no raw TCP or third-party relay fallback.
- **Local state** – a random 128-bit transport secret in private Android preferences; service state and aggregate diagnostics in memory. Credentials are not sent as part of diagnostic reports.

## Connection sequence

1. The user starts the service. Listener readiness is reported only after the bind succeeds.
2. The Telegram client connects to the loopback address specified in the local MTProto configuration.
3. The bridge validates the transport handshake against the local secret, rejects unsupported DC identifiers and selects an allowed route.
4. The bridge negotiates WSS with an authenticated Telegram TLS endpoint, validates the WebSocket HTTP upgrade, then relays the binary MTProto stream. If preparation fails, the bridge tries the remaining permitted routes within its dial budget.
5. The event loop handles cancellation, closes accepted sockets and releases the listener when stopped. No service is scheduled to restart at boot.

## Diagnostics

Listener readiness, accepted MTProto handshakes, WSS establishment, transport initialization and returned bytes are distinct measurements. None alone implies that Telegram delivered an application message. WSS and byte totals are cumulative for one run and are not a live-connectivity indicator. The interface marks whether the snapshot relates to the current or last run, and does not present previous counters as current during startup.

Counters distinguish incomplete or invalid local handshakes from remote TLS, DNS, HTTP/Upgrade, connection and timeout failures. Diagnostics are deliberately aggregate and memory-only, and reset on a new start. They do not include client addresses, remote hostnames, raw exceptions, packet contents or the transport secret.

## Explicit non-goals

- System-wide routing, authentication to Telegram, custom destinations, local-network access, root access, a server deployment, traffic inspection or automatic remote updates.
- Guaranteed connectivity on restricted networks, work networks or every Android version.
- Treating loopback as equivalent to Android process isolation: other local processes can reach a loopback port. The local secret is required, and this is not a hardened public server.

See [UPSTREAM.md](UPSTREAM.md) for source provenance and [QA report](tests/QA-REPORT.md) and [Release notes](RELEASE_NOTES.md) for verification scope.
