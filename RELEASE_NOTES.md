# Kizu TG Proxy 1.0.0

Initial release of a local MTProto-to-WebSocket bridge for Telegram on Android.

- Graphite and ivory native interface, a focused connection panel and an adaptive row of session metrics.
- Separate local listener status, observed WSS upgrades, traffic and mixed route outcomes; expandable details, recent events and copyable diagnostics.
- Official Telegram WSS destinations with strict TLS hostname/certificate verification. No third-party relays, system VPN, root or plaintext TCP fallback.

**Compatibility:** Android 8.0+ (API 26), ARM64 (`arm64-v8a`). Android requires a compatible signing certificate and version code for an in-place update. Replacing a differently signed build requires a clean installation and a new local proxy link.

## Verification
All 55 automated host tests passed. The signed release APK passed source correspondence, ARM64, signature v2/v3 and 16 KiB native-library alignment checks. The development transport checks and physical Android 17 interface validation are documented in the [QA report](tests/QA-REPORT.md). Successful WSS sessions, bidirectional traffic, stop and restart were observed during interface validation. The exact final release APK has not been exercised on that phone; network availability and delivery of Telegram application messages are not established by these observations.

## Assets
- `Kizu-TG-Proxy-1.0.0-arm64.apk` – signed Android package, 20,942,359 bytes.
  SHA-256: `7f30718bb175a6aec8133ee7684e43bd97f48a8de2cb96c0e70d77a1378cb77f`.
- `SHA256SUMS.txt` – integrity checksum of the release APK.
- `THIRD_PARTY_NOTICES.zip` – license texts and source provenance for bundled components.

Independent project under the MIT license, with original Flowseal attribution and separate third-party licenses.
