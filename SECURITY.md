# Security policy

## Scope

Kizu TG Proxy is a personal, user-operated bridge, not a public proxy service. Its network scope is limited to the local listener and the permitted production Telegram data-center routes. All remote connections use WebSocket over TLS and validate both the server hostname and its certificate chain. A TLS failure is not a reason to disable verification.

The application has no VPN service, public listening interface, root requirement, account login, external analytics or remote code updater. It does not change Android network routing or manage Telegram's message-level security.

## Local credentials and limitations

- The local transport secret is generated from 16 random bytes and stored in private app preferences; it is not included in logs or diagnostic reports. Android backup is disabled in the application manifest.
- Copying the full diagnostic report and copying the proxy URL are separate actions. If the user copies their proxy URL, it enters the Android clipboard. The app marks this clipboard entry as sensitive on Android 13 and later, but clipboard access depends on OS version, installed software and device configuration. Do not publish, paste into bug reports or forward the full proxy URL.
- Loopback restricts exposure to the same device, not to one Android UID. Another local process can attempt connections. This is not a defense against malicious local software, a compromised/rooted device or denial of service.
- TLS authenticates the permitted remote hostname and protects the transport. This is not a promise of anonymity, immunity to monitoring, unrestricted network access or end-to-end encryption for every type of Telegram chat.
- Signing keys and signing passwords belong outside the source tree. Verify any downloaded release against a trusted checksum and signing certificate. A checksum distributed by an untrusted source is not proof of authenticity.

## Reporting security issues

Use the repository's private vulnerability reporting feature if available (GitHub **Security** → **Report a vulnerability**): [private reporting guidance](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability).

If private reporting is not enabled, open a minimal issue asking the maintainer for a private reporting channel. Do not publish exploit details, packet captures or credentials in a public issue.

Useful report contents:

- App version, Android version, device model and whether Wi-Fi/mobile data or another approved test network was used.
- Steps to reproduce, expected result and observed result.
- Relevant sanitized diagnostic counters from the application.
- Whether the issue is reproducible with a locally generated test instance and dummy credentials.

Never attach a `tg://proxy` link, a local secret, personal messages, chat IDs, authentication keys, real packet captures, signing material or third-party private information. Use only systems you own or are authorized to test.

## Verification and releases

The validation record distinguishes source/unit tests, local integration, external endpoint checks, binary inspection and physical-device tests. See the [QA report](tests/QA-REPORT.md) and [Release notes](RELEASE_NOTES.md). A ready listener or historical WSS total is not an assertion of active Telegram connectivity. Reports about connection failures should include the test stage and sanitized counters, not assume a cause from the UI's listener state.

This is an experimental independent project and does not provide a production support SLA.
