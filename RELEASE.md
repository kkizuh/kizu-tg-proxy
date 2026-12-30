# Release procedure

The public source tree contains application source, Gradle wrapper, pinned certifi wheel, license notices, test suites and CI. No release signing material, private credentials, generated binaries or locally installed toolchain is committed.

## Build and verification

A complete source build uses the pinned Gradle wrapper 8.13, AGP 8.9.2, Chaquopy 17.2.0, Android SDK 35 / Build Tools 35.0.0, JDK 17/21 and Python 3.13. It does not depend on an already published APK or a prior release tag. See [BUILD-RELEASE.md](tools/BUILD-RELEASE.md).

[GitHub Actions](https://github.com/kkizuh/kizu-tg-proxy/actions) runs automated host tests, builds an unsigned release, checks a separately signed disposable audit copy, and uploads the unsigned artifact and checksum. It does not publish an official release or use the official signing key. The distributed APK was assembled with official AAPT2, D8, zipalign and apksigner, using a retained, verified Chaquopy runtime component. The Java/resources were rebuilt from this source, and the packaged Python modules were verified against source. This does not constitute a full Gradle/Lint run for the specific signed APK; the documented public source build does not depend on the retained component.

## Release assets

Create tag `v1.0.0` on the exact source commit corresponding to the verified signed APK. Attach:

- `Kizu-TG-Proxy-1.0.0-arm64.apk` (20,942,359 bytes, SHA-256 `7f30718bb175a6aec8133ee7684e43bd97f48a8de2cb96c0e70d77a1378cb77f`)
- `SHA256SUMS.txt`
- `THIRD_PARTY_NOTICES.zip` containing the complete license notices and source availability information.

GitHub generates the source snapshot from the tag. Do not commit the distributed APK to the source tree. Preserve mandatory upstream attribution and license texts.

## Package identity, signing and updates

Application ID: `dev.kizuhara.tgws`. Version: `1.0.0` (versionCode 3); supported APK architecture: `arm64-v8a`, minSdk 26, targetSdk 35.

Release signing certificate SHA-256: `06c96ccf4c5e6a709b53a8217ae3c379fc5f85dee0ce1e88d0eaaef486d092e2`. Use a securely managed release key. Android refuses an update signed with an unrelated certificate; replacing such an installation requires removing it, which also removes its saved proxy secret. Keep the signer and password outside the repository. Never publish private signing material.

Before distribution verify the exact APK SHA-256 against [SHA256SUMS.txt](SHA256SUMS.txt), production package/version, certificate fingerprint, `apksigner verify --verbose --print-certs`, `zipalign -c -P 16 4`, architecture and permissions. A successful build, signature verification or cloud transport test is not a guarantee of connectivity on every Android device or network. See [QA report](tests/QA-REPORT.md).
