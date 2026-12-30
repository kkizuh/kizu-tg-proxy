# Android source build

The primary build path is from source using Android Gradle Plugin and Chaquopy. No prior release, APK, private toolchain or signing key is needed to compile an unsigned package.

## Requirements

- JDK 17 or 21; Python 3.13 on the build host.
- Android SDK Platform 35 and Build Tools 35.0.0.
- Gradle wrapper 8.13, AGP 8.9.2 and Chaquopy 17.2.0 (pinned in the project).
- Access to Google Maven, Maven Central and the Gradle distribution host for initial dependency resolution. The certifi wheel is vendored; the app's Python dependency installation uses it with `--no-index`.

## Build

From the repository root:

```bash
export ANDROID_HOME=/path/to/android-sdk
./gradlew :app:assembleRelease
```

The unsigned APK is in `app/build/outputs/apk/release/`. Use `./gradlew :app:assembleDebug` for development or `./gradlew :app:lintRelease` for Android lint checks.

## Align, sign and verify

A release may be signed with a maintainer-controlled Android signing key, stored outside the repository. Use official Android SDK Build Tools and never commit the signing password or private key. For example, on Linux:

```bash
BT="$ANDROID_HOME/build-tools/35.0.0"
"$BT/zipalign" -f -P 16 4 app/build/outputs/apk/release/app-release-unsigned.apk aligned.apk
"$BT/apksigner" sign --ks /private/path/release.p12 --ks-key-alias release --out Kizu-TG-Proxy-1.0.0-arm64.apk aligned.apk
"$BT/apksigner" verify --verbose --print-certs Kizu-TG-Proxy-1.0.0-arm64.apk
"$BT/zipalign" -c -P 16 4 Kizu-TG-Proxy-1.0.0-arm64.apk
sha256sum Kizu-TG-Proxy-1.0.0-arm64.apk
```

Use the actual signing key alias and keep the interactive password private. The source inspection script can compare the APK structure and compiled Python modules against the source tree:

```bash
python3.13 tests/inspect_apk.py Kizu-TG-Proxy-1.0.0-arm64.apk "$BT"
```

The pinned dependencies make source builds repeatable, not necessarily byte-identical across hosts and signing contexts. Verify the distributed APK independently. See [release procedure](../RELEASE.md) and the [QA report](../tests/QA-REPORT.md).
