# Changelog

## 1.0.0

Initial release.

- Native Android interface with a restrained graphite/ivory palette, a focused connection panel, adaptive session metrics, and expandable diagnostics and events.
- Local-only MTProto listener, foreground service, notification and one-tap Telegram setup; Android 8.0+ on ARM64.
- Allowlisted Telegram WSS routes including the upstream DC2/DC4 IP route and official DNS alternatives, with mandatory certificate and hostname verification.
- Separate listener readiness, WSS outcomes, traffic and message-delivery semantics; complete diagnostic copy and separate sensitive proxy-link copy.
- No system VPN, root, third-party relays, automatic remote configuration or plaintext TCP fallback.

All 55 host checks passed. The signed APK passed source correspondence, signature, ARM64 and 16 KiB alignment checks.

See the [release notes](RELEASE_NOTES.md), [QA report](tests/QA-REPORT.md) and [upstream provenance](UPSTREAM.md).
