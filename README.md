<div align="center">

![Kizu TG Proxy – local Telegram proxy for Android](docs/overview.svg)

# Kizu TG Proxy

**A local MTProto-to-WebSocket bridge for Telegram on Android.**

![Version](https://img.shields.io/badge/version-1.0.0-695f54?style=flat-square)
![Android](https://img.shields.io/badge/Android-8.0%2B-3DDC84?style=flat-square&logo=android)
![ABI](https://img.shields.io/badge/ABI-arm64--v8a-484F58?style=flat-square)
![TLS](https://img.shields.io/badge/TLS-strict-3DDC84?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-695f54?style=flat-square)

[**Download APK (1.0.0)**](https://github.com/kkizuh/kizu-tg-proxy/releases/tag/v1.0.0) · [Architecture](ARCHITECTURE.md) · [Russian README](README.ru.md)

</div>

Kizu TG Proxy runs an MTProto listener on the phone and relays Telegram transport traffic to official Telegram data centers via verified TLS WebSockets (WSS). It does not create a system VPN or require root, a separate server or a Telegram account in the proxy itself.

## Features

- Local-only listener: `127.0.0.1:1443`, never bound to the LAN.
- Allowlisted Telegram WSS destinations, with hostname and certificate verification on every route.
- Native Android interface, foreground service, notification and one-tap proxy setup.
- Instrument panel: separate service state, session TCP and WSS totals, and downstream bytes; expandable details and recent events.
- Copy a full diagnostic report or the local proxy link separately. Reports contain no proxy secret or packet data.
- No accounts, telemetry, automatic proxy list downloads or remote configuration.

## Installation

**Requirements:** Android 8.0 (API 26) or later, ARM64 (`arm64-v8a`), Telegram installed. The interface is in Russian.

1. Download `Kizu-TG-Proxy-1.0.0-arm64.apk` from the [1.0.0 release](https://github.com/kkizuh/kizu-tg-proxy/releases/tag/v1.0.0). Verify its SHA-256 using the accompanying checksum.
2. Install and open the APK. Stop any running instance first. Android only permits an in-place update when package identity, signing certificate and version code are compatible; replacing a differently signed build requires a clean installation. Removing an installation clears its local secret, so set up Telegram with the newly generated link afterward. Allow notifications if Android asks.
3. Tap **Запустить прокси** (Start proxy), then **Открыть Telegram** (Open Telegram) and confirm the local proxy in the Telegram client.
4. Stop the service when finished. Disable the local proxy in Telegram when the service is stopped if you want to restore the normal connection.

## How it works

```mermaid
flowchart LR
    subgraph Android[Android device]
        T[Telegram client] -->|MTProto| L[127.0.0.1:1443]
        UI[Native UI] --> F[Foreground service]
        F --> L
        L --> P[Embedded Python bridge]
        P -. Aggregate diagnostics .-> UI
    end
    P -->|Verified TLS WSS :443| D[Official Telegram data centers]
```

The foreground service hosts the Python bridge using Chaquopy. The bridge validates the local transport handshake, selects a supported production data center and upgrades to WSS using the associated Telegram hostname for TLS and HTTP Host verification. It retains Flowseal's direct-IP routes for DC2/DC4 and uses documented Telegram DNS alternatives. No public relay, unverified domain fronting or plaintext TCP fallback is used.

See [Architecture](ARCHITECTURE.md) and [Upstream provenance](UPSTREAM.md).

## Diagnostics and troubleshooting

The screen separates **local service readiness** from the session's observed TCP, WSS and traffic totals. These totals describe the current or last run; an earlier WSS success does not prove a connection is active now. An absent value is not a failure. The detailed view and copyable report preserve the complete aggregate counters.

If Telegram stays on "Connecting…", return to Kizu TG Proxy and select **Копировать диагностику** (Copy diagnostics). The report distinguishes:

| Stage | What it shows |
| --- | --- |
| Local TCP | Whether the loopback listener was reached |
| MTProto | Valid, invalid or unfinished transport handshakes |
| WSS | IP/DNS route attempts, upgrades, TLS/DNS/TCP/HTTP errors |
| Relay | Initialization and transferred bytes in both directions |

A running service means its local listener is ready, not that Telegram is connected. Test Wi-Fi and mobile data separately and check message delivery in Telegram itself. If the port is busy, stop the other local listener before starting the proxy. Share only sanitized diagnostics, never the proxy link or secret.

## Privacy and limitations

- The app does not request access to contacts, messages, files or location. It processes transport bytes in memory, not account credentials or message storage.
- Loopback restricts exposure to the same device, but does not isolate the listener from other local Android applications.
- Other apps continue using their normal networking configuration. The proxy is not an anonymizer or a system VPN.
- Connectivity depends on the network and availability of Telegram's official WSS endpoints; it is not guaranteed in every network.

See [SECURITY.md](SECURITY.md) for the threat model and reporting guidance.

## Build and verification

Prerequisites: JDK 17/21, Python 3.13, Android SDK Platform 35 and Build Tools 35.0.0. The project pins Gradle 8.13, AGP 8.9.2 and Chaquopy 17.2.0.

```bash
export ANDROID_HOME=/path/to/android-sdk
./gradlew :app:assembleDebug
```

For an unsigned release build: `./gradlew :app:assembleRelease`. Keep your signing key outside the repository. See [BUILD-RELEASE.md](tools/BUILD-RELEASE.md) and [Release process](RELEASE.md) for the documented build and artifact checks.

```bash
python3 -m pip install certifi cryptography
PYTHONPATH=app/src/main/python python3 -m unittest discover -s tests/upstream
python3 -m unittest discover -s tests -p 'test_*.py'
```

All 55 automated host checks passed (39 upstream and 16 integration/regression tests). The signed release APK passed source correspondence, ARM64, signature v2/v3 and 16 KiB native-library alignment checks. Development checks also include official cloud WSS upgrade probes and a synthetic unauthenticated MTProto server response. During interface validation, successful WSS sessions, bidirectional transport traffic and stop/restart were observed on a physical Android 17 device. This does not establish physical-device operation of the exact final release APK, delivery of user messages or connectivity on every network or VPN configuration.

See the [QA report](tests/QA-REPORT.md), [release notes](RELEASE_NOTES.md) and [GitHub Actions](https://github.com/kkizuh/kizu-tg-proxy/actions) for verification scope and source CI status.

## License and credits

Kizu TG Proxy source is licensed under the [MIT License](LICENSE), with separate licenses for bundled third-party components. The Android UI, integration and project-specific changes are developed independently. Its transport is based on [Flowseal/tg-ws-proxy](https://github.com/Flowseal/tg-ws-proxy), pinned to [v1.12.0](https://github.com/Flowseal/tg-ws-proxy/tree/3fc8b9ee984fc36f52d59b2323735dc8d681864d), under MIT. The original copyright and notices are retained. The [Derigava Android implementation](https://github.com/Derigava/tg-ws-proxy-android) served as a compatibility reference; no code or binary from that application's Android wrapper is shipped.

[Third-party notices](THIRD_PARTY_NOTICES.md) · [Changelog](CHANGELOG.md) · [Release process](RELEASE.md)

Independent project. Not affiliated with or endorsed by Telegram or Flowseal.
