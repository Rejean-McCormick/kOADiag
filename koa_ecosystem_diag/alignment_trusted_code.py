"""Verify reviewed executable bytes; allow only CRLF/LF checkout representation."""
import hashlib

def verified_bytes(raw, expected):
    if hashlib.sha256(raw).hexdigest()==expected:return raw
    normalized=raw.replace(b'\r\n',b'\n')
    if hashlib.sha256(normalized).hexdigest()==expected:return normalized
    raise ValueError('TRUSTED_CODE_HASH_MISMATCH')

# Child repeats the exact check and executes only the verified bytes. The
# command is a fixed allowlist, not a shell or dynamically chosen code path.
BOOTSTRAP=("import sys,hashlib; from pathlib import Path; p=Path(sys.argv[1]); b=p.read_bytes(); "
           "b=b if hashlib.sha256(b).hexdigest()==sys.argv[2] else b.replace(b'\\r\\n',b'\\n'); "
           "sys.exit(3) if hashlib.sha256(b).hexdigest()!=sys.argv[2] else None; "
           "sys.argv=[str(p),*sys.argv[3:]]; exec(compile(b,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})")
