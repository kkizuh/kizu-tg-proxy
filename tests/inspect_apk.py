"""Usage: python3 tests/inspect_apk.py /path/to/app.apk /path/to/android-sdk/build-tools/35.0.0"""
import argparse
import hashlib
import io
import sys
import importlib.util
import marshal
from pathlib import Path
import struct
import subprocess
import zipfile


def require(ok, msg):
    if not ok: raise SystemExit(msg)


def run(apk, tools):
    with zipfile.ZipFile(apk) as z:
        names=z.namelist(); so=[i for i in names if i.startswith('lib/') and i.endswith('.so')]
        require(so and all(i.startswith('lib/arm64-v8a/') for i in so),'Missing or unexpected ABI')
        lib='lib/arm64-v8a/libcrypto_python.so'
        require(lib in so, 'Missing the native crypto library loaded by the current Android adapter')
        blob=z.read(lib)
        for sym in (b'EVP_CIPHER_CTX_new', b'EVP_CIPHER_CTX_free', b'EVP_aes_128_ctr', b'EVP_aes_256_ctr', b'EVP_EncryptInit_ex', b'EVP_EncryptUpdate'):
            require(sym+b'\0' in blob,'Native library lacks: '+repr(sym))
        mods=[]
        for i in names:
            if i.startswith('assets/chaquopy/') and i.endswith('.imy'):
                with zipfile.ZipFile(io.BytesIO(z.read(i))) as data:
                    mods.extend(data.namelist())
                    if i.endswith('/app.imy') and sys.version_info[:2]==(3,13):
                        source=Path(__file__).resolve().parents[1]/'app/src/main/python'
                        for n in data.namelist():
                            if not n.endswith('.pyc'): continue
                            b=data.read(n);require(b[:4]==importlib.util.MAGIC_NUMBER, 'Unexpected CPython build')
                            # Only inspect trusted, locally built artifacts. Never execute archive contents.
                            code=marshal.loads(b[16:]); path=source/n[:-1]
                            require(path.is_file() and any(compile(path.read_bytes(),code.co_filename,'exec',optimize=o)==code for o in (0,1,2)),
                                    'APK does not match supplied source: '+n)
        for prefix in ('tgbridge.py','proxy/tg_ws_proxy.py','certifi/cacert.pem'):
            require(any(i.startswith(prefix) for i in mods),f'{prefix} missing from package')
        for name in so:
            blob=z.read(name); require(blob[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',blob,18)[0]==183,f'{name} not arm64')
            phoff=struct.unpack_from('<Q',blob,32)[0]; step,n=struct.unpack_from('<HH',blob,54)
            align=[struct.unpack_from('<Q',blob,p+48)[0] for p in (phoff+j*step for j in range(n)) if struct.unpack_from('<I',blob,p)[0]==1]
            require(align and min(align)>=16384, f'{name} has a load segment not 16 KiB aligned')
    subprocess.run([str(tools/'apksigner'),'verify','--verbose',str(apk)],check=True)
    subprocess.run([str(tools/'zipalign'),'-c','-P','16','4',str(apk)],check=True)
    perms=subprocess.check_output([str(tools/'aapt'),'dump','permissions',str(apk)],text=True)
    actual={line.split("name='")[1].split("'")[0] for line in perms.splitlines() if line.startswith('uses-permission') and "name='" in line}
    expected={'android.permission.'+s for s in ('INTERNET','FOREGROUND_SERVICE','FOREGROUND_SERVICE_SPECIAL_USE','POST_NOTIFICATIONS')}
    require(actual==expected, 'APK permissions differ from source: '+str(sorted(actual)))
    print(f'{len(so)} aligned arm64 libraries; Python bridge, engine, CA bundle, package permissions OK.')
    print('SHA256:',hashlib.file_digest(apk.open('rb'),'sha256').hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('apk',type=Path);parser.add_argument('tools',type=Path);args=parser.parse_args();run(args.apk,args.tools)
