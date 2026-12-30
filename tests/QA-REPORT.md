# QA report – Kizu TG Proxy 1.0.0

This report separates automated host tests, development end-to-end checks, final release artifact inspection and physical-device observations. A local listener or a successful WSS upgrade does not alone establish delivery of an application-level Telegram message.

## Development transport evidence

- Local unit, integration and fault-injection suites exercise wrong secrets, busy ports, handshake timeouts, DNS/TLS/HTTP failures, route ordering, restart, sanitized diagnostics and TLS/WebSocket round trips.
- Eight official Telegram WSS upgrade probes returned HTTP 101 in a cloud test environment.
- A single synthetic unauthenticated `req_pq_multi` sent through the actual relay returned a valid `resPQ` with matching nonce. No Telegram account, credentials or user messages were used. Cloud-specific trust was confined to the authorized test harness, and the production CA/hostname validation policy was unchanged.
- During interface validation on a physical Android 17 device, successful WSS sessions and bidirectional traffic, stop and restart were observed. These observations concern the application interface and transport, not independent physical operation of the exact final release APK or delivery of Telegram user messages.

## Release verification

- 39/39 upstream unit checks and 16/16 integration/regression checks passed on the release source.
- Signed APK: `Kizu-TG-Proxy-1.0.0-arm64.apk`, application ID `dev.kizuhara.tgws`, versionCode 3, minSdk 26, targetSdk 35, ARM64.
- Size: 20,942,359 bytes. SHA-256: `7f30718bb175a6aec8133ee7684e43bd97f48a8de2cb96c0e70d77a1378cb77f`.
- Signing certificate SHA-256: `06c96ccf4c5e6a709b53a8217ae3c379fc5f85dee0ce1e88d0eaaef486d092e2`. APK signature v2/v3 passed; non-debuggable release manifest, package and permissions were inspected.
- All 11 packaged Python source modules correspond to project source; 67 ARM64 ELF files and 16 KiB ELF/ZIP alignment were verified.

The release package was assembled with official Android/AOSP build tools (AAPT2, D8, zipalign and apksigner) and a retained, hash/signature-verified embedded Chaquopy runtime. Java and resources were rebuilt from source; packaged Python modules were compared to the exact source. A complete Gradle/Lint run for this specific signed APK was not performed. The public Gradle source build remains independent of the retained build component; byte-for-byte reproducibility of the signed artifact is not promised.

## Reproduction

```bash
python3 -m pip install certifi cryptography
PYTHONPATH=app/src/main/python python3 -m unittest discover -s tests/upstream
python3 -m unittest discover -s tests -p 'test_*.py'
```

Python, certifi, cryptography and OpenSSL are required for host fixtures. See [QA.md](QA.md) for manual-device acceptance and [inspect_apk.py](inspect_apk.py) for artifact inspection. Never share real client credentials, proxy links, secrets, messages or packet traces. Test only systems and networks that you own or are authorized to use.
