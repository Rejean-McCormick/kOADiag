"""Standalone optional owner-side tool. No tests are executed. Private keys stay with owners."""
import argparse, getpass, hashlib, json, os, re, zipfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization as ser

def digest(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def unique(pairs):
    obj={}
    for k,v in pairs:
        require(k not in obj,'duplicate JSON key');obj[k]=v
    return obj

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    for action in ('new-key','public','pack'):
        g=sub.add_parser(action);g.add_argument('--private-key',required=True)
        if action=='pack':
            for n in ('response','artifacts','out'):g.add_argument('--'+n,required=True)
    a=p.parse_args()
    if a.action=='new-key':
        password=getpass.getpass('New key passphrase: ');require(len(password)>=12 and password==getpass.getpass('Confirm passphrase: '),'passphrase mismatch or too short');k=Ed25519PrivateKey.generate()
        raw=k.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.BestAvailableEncryption(password.encode()));fd=os.open(a.private_key,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as f:f.write(raw)
    else:k=ser.load_pem_private_key(Path(a.private_key).read_bytes(),getpass.getpass('Owner key passphrase: ').encode());require(isinstance(k,Ed25519PrivateKey),'Ed25519 required')
    pub=k.public_key().public_bytes(ser.Encoding.Raw,ser.PublicFormat.Raw);print('Public key (raw hex):',pub.hex());print('SHA-256 fingerprint:',digest(pub))
    if a.action!='pack':return
    response=Path(a.response).read_bytes();r=json.loads(response,object_pairs_hook=unique);require(r['format']=='koa.owner-evidence-response.v1' and r['key_fingerprint']==digest(pub),'wrong response format/key fingerprint')
    require(len(response)<=8_000_000 and isinstance(r['artifacts'],dict) and 0<len(r['artifacts'])<=510,'response size/artifact count')
    files={'response.json':response,'signature.ed25519':k.sign(response)}
    for n,h in r['artifacts'].items():
        require(isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h) and n=='artifacts/'+h,'artifact name');path=Path(a.artifacts)/h;require(path.is_file() and not path.is_symlink(),'artifact missing or linked')
        with path.open('rb') as f:b=f.read(8_000_001)
        require(len(b)<=8_000_000 and digest(b)==h,'artifact size/hash mismatch');files[n]=b
    require(sum(map(len,files.values()))<=64_000_000,'expanded size')
    dest=Path(a.out);require(dest.suffix.lower()=='.zip','ZIP required')
    with dest.open('xb') as f:
        try:
            with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for n,b in sorted(files.items()):z.writestr(n,b)
            require(f.tell()<=32_000_000,'ZIP too large')
        except BaseException:f.close();dest.unlink(missing_ok=True);raise
    print('Signed return:',dest,'SHA-256:',digest(dest.read_bytes()))
if __name__=='__main__':main()
