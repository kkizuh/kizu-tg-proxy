# Third-party notices and source availability

The project-authored Android wrapper and modifications are provided under the MIT license. This statement does not replace the original licenses, copyright notices, attribution requirements or source-availability obligations of the components below. The application is an independent project and is not endorsed by Telegram, Flowseal or Chaquo.

This notice supplements the original license files already embedded in the ARM64 APK (`assets/licenses/`). It should accompany the APK and the corresponding source distribution. Complete license texts, as retrieved from the tagged upstream sources, are in [`third_party/licenses/`](third_party/licenses/).

## Project and Android runtime

| Component | License and provenance | Original text |
| --- | --- | --- |
| Flowseal/tg-ws-proxy v1.12.0, commit `3fc8b9ee984fc36f52d59b2323735dc8d681864d` | MIT; copyright (c) 2026 Flowseal. The application uses selected, modified upstream files. [Exact upstream source](https://github.com/Flowseal/tg-ws-proxy/tree/3fc8b9ee984fc36f52d59b2323735dc8d681864d); see [UPSTREAM.md](UPSTREAM.md) for modifications. | [MIT](third_party/licenses/Flowseal-MIT.txt) |
| Chaquopy 17.2.0 | MIT; copyright (c) 2017-2025 Chaquo Ltd and contributors. [Exact SDK source and runtime build scripts](https://github.com/chaquo/chaquopy/tree/17.2.0). | [MIT](third_party/licenses/Chaquopy-MIT.txt) |
| CPython 3.13.16 | PSF License Version 2 and incorporated software on separate terms. The APK embeds the Chaquopy-built ARM64 CPython runtime; this project configures and packages that runtime rather than changing the CPython native code. Upstream Android build patches are provided by [Chaquopy](https://github.com/chaquo/chaquopy/tree/17.2.0/target). [Exact CPython source](https://github.com/python/cpython/tree/v3.13.16). | [CPython license](third_party/licenses/CPython-3.13.16-LICENSE.txt), [incorporated software acknowledgments](third_party/licenses/CPython-3.13.16-incorporated-notices.rst) |
| OpenSSL 3.5.9 | Apache License 2.0. Embedded in Chaquopy's runtime (`libssl_python.so`, `libcrypto_python.so`). [Exact source](https://github.com/openssl/openssl/tree/openssl-3.5.9). | [Apache 2.0](third_party/licenses/OpenSSL-3.5.9-Apache-2.0.txt) |
| certifi 2026.11.20 | Mozilla Public License 2.0. [Exact package source](https://github.com/certifi/python-certifi/tree/2026.11.20). The original wheel with source-form Python modules and CA bundle is included at [`app/wheels/certifi-2026.11.20-py3-none-any.whl`](app/wheels/certifi-2026.11.20-py3-none-any.whl). It is used without modification. | [Upstream notice](third_party/licenses/certifi-2026.11.20-LICENSE.txt), [MPL 2.0](third_party/licenses/MPL-2.0.txt) |
| Chaquopy-bundled Mozilla CA bundle | MPL 2.0. The separate `assets/chaquopy/cacert.pem` is available in [Chaquopy 17.2.0's exact source tree](https://github.com/chaquo/chaquopy/blob/17.2.0/product/gradle-plugin/src/main/resources/com/chaquo/python/cacert.pem). The build instructions identify this as a certifi-sourced copy. | [MPL 2.0](third_party/licenses/MPL-2.0.txt) |

### MPL source form

The MPL-covered CA bundles and certifi files remain under MPL-2.0. Their source forms can be downloaded from the version-specific links above or, for certifi, directly from the unmodified wheel included in this repository. No charge or additional conditions are imposed by this project for obtaining that source. This does not impose MPL on separate MIT project files.

## Additional components in the embedded Android Python runtime

CPython v3.13.16 identifies the following Android dependencies in [`Android/android.py`](https://github.com/python/cpython/blob/v3.13.16/Android/android.py#L190-L204). Chaquopy's own [target build](https://github.com/chaquo/chaquopy/blob/17.2.0/target/python/build.sh) documents the same dependencies; the native runtime contains the corresponding modules and libraries. Source links are given for reproducibility and license reference (the application does not modify these libraries).

| Component | License / source | Original text |
| --- | --- | --- |
| libbzip2 1.0.8 | BSD-style terms; copyright (c) 1996-2019 Julian Seward. [Official upstream source archive](https://sourceware.org/pub/bzip2/bzip2-1.0.8.tar.gz). | [LICENSE](third_party/licenses/bzip2-1.0.8-LICENSE.txt) |
| libffi 3.4.4 | MIT-style terms. [Exact upstream source](https://github.com/libffi/libffi/tree/v3.4.4). | [LICENSE](third_party/licenses/libffi-3.4.4-LICENSE.txt) |
| SQLite 3.53.4 | Public domain; [official dedication and explanation](https://sqlite.org/copyright.html). | No license required for the SQLite library. |
| liblzma (XZ Utils 5.4.6) | Public domain for liblzma, as identified by its upstream COPYING file. This does not imply every XZ Utils tool is public domain. [Exact source](https://github.com/tukaani-project/xz/tree/v5.4.6). | [COPYING](third_party/licenses/xz-5.4.6-COPYING.txt) |
| Expat (bundled with CPython) | MIT. [Version-specific CPython source](https://github.com/python/cpython/tree/v3.13.16/Modules/expat). | [COPYING](third_party/licenses/Expat-COPYING.txt) |
| libmpdec (bundled with CPython) | BSD 2-Clause; Copyright (c) 2008-2020 Stefan Krah, as stated in the [embedded source header](https://github.com/python/cpython/blob/v3.13.16/Modules/_decimal/libmpdec/mpdecimal.h). | [CPython incorporated notices, libmpdec section](third_party/licenses/CPython-3.13.16-incorporated-notices.rst) |
| HACL* (bundled with CPython hash modules) | MIT. [SHA2 source](https://github.com/python/cpython/blob/v3.13.16/Modules/_hacl/Hacl_Hash_SHA2.c) and [MD5 source](https://github.com/python/cpython/blob/v3.13.16/Modules/_hacl/Hacl_Hash_MD5.c), bearing their original copyright notices. | [SHA2](third_party/licenses/HACL-SHA2-LICENSE.txt), [MD5](third_party/licenses/HACL-MD5-LICENSE.txt) |
| pyelftools 0.26 in Chaquopy bootstrap | Public-domain/Unlicense terms. The nested bootstrap archive contains this version and its original license. [Exact upstream source](https://github.com/eliben/pyelftools/tree/v0.26). | [LICENSE](third_party/licenses/pyelftools-0.26-LICENSE.txt) |
| Construct, vendored by pyelftools 0.26 | MIT, copyright (c) 2009 Tomer Filiba, 2010-2011 Corbin Simpson. [Exact vendored source](https://github.com/eliben/pyelftools/tree/v0.26/elftools/construct). | [LICENSE](third_party/licenses/construct-LICENSE.txt) |

The CPython incorporated-software notices above additionally cover components and attribution associated with the Python standard library (e.g. random, asyncio, Unicode and zlib). Additional original source notices remain with the originating third-party source distributions.

## Source distribution build tooling

The Gradle 8.13 wrapper distributed in the source tree is Apache License 2.0, not MIT. The wrapper JAR includes its own `META-INF/LICENSE`; see [Gradle source](https://github.com/gradle/gradle/tree/v8.13.0) and the [license copy](third_party/licenses/Gradle-8.13-Apache-2.0.txt). Build-time SDK and tools are not relicensed by this project and are not included in the app APK.
