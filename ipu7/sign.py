"""Sign only the built IPU7 capture module with a disposable, module-only key."""
import os, struct, subprocess, sys, tempfile
from pathlib import Path
os.umask(0o077)
kernel="7.0.0-48-generic"
signer=f"/lib/modules/{kernel}/build/scripts/sign-file"
cn="ThinkPad IPU7 7.0.0-48 capture fix"
def run(*args,**kw):
    return subprocess.run(args,check=True,**kw)
def verify(ko, pub, original):
    data=ko.read_bytes()
    magic=b'~Module signature appended~\n'
    if not data.endswith(magic): raise ValueError("Unsigned")
    end=len(data)-len(magic)-12
    size=struct.unpack('>I',data[end+8:end+12])[0]
    if size<=0 or data[:end-size] != original.read_bytes():
        raise ValueError("Unexpected signed payload")
    with tempfile.TemporaryDirectory() as d:
        pem=Path(d)/"public.pem"
        run("openssl","x509","-in",pub,"-inform","DER","-out",pem)
        run("openssl","cms","-verify","-binary","-inform","DER","-nointern","-certfile",pem,
            "-noverify","-content",original,"-out","/dev/null",input=data[end-size:end])
def sign(original,ko,pub):
    if pub.exists() or ko.exists(): raise ValueError("Signing output exists")
    key=os.memfd_create("camera-module-only")
    try:
        fd=f"/proc/self/fd/{key}"
        config=Path("/usr/lib/shim/mok/openssl.cnf").read_bytes()
        config=b"\n".join(line for line in config.splitlines() if not line.startswith(b"RANDFILE"))
        run("openssl","req","-quiet","-new","-x509","-newkey","rsa:3072","-noenc","-days","730","-sha256",
            "-config","-","-subj","/CN="+cn,"-keyout",fd,
            "-outform","DER","-out",pub,pass_fds=(key,),input=config)
        eku=run("openssl","x509","-in",pub,"-inform","DER","-noout","-ext","extendedKeyUsage",capture_output=True).stdout
        if b"1.3.6.1.4.1.2312.16.1.2" not in eku: raise ValueError("Missing module-only restriction")
        run(signer,"sha512",fd,pub,original,ko,pass_fds=(key,))
    finally:
        os.close(key)
    verify(ko,pub,original)
if __name__=="__main__":
    if sys.argv[1:]==['--test']:
        with tempfile.TemporaryDirectory() as d:
            trial=Path(d)/"dummy"
            trial.write_bytes(b'Test data only')
            sign(trial,Path(d)/"dummy.signed",Path(d)/"dummy.der")
        print("Temporary signing and signature verification passed")
    else:
        os.chdir(Path(__file__).resolve().parent)
        orig=Path("intel-ipu7-isys.ko")
        ko=Path("signed/intel-ipu7-isys.ko")
        pub=Path("signed/ipu7.der")
        if os.uname().release!=kernel or os.getuid()==0: sys.exit("Unexpected kernel or user")
        run("sha256sum","-c","build.sha256")
        if run("modinfo","-F","name",orig.resolve(),capture_output=True).stdout.strip()!=b"intel_ipu7_isys":
            sys.exit("Wrong module")
        if sys.argv[1:]==['--verify']:
            verify(ko,pub,orig)
        elif sys.argv[1:]==['--sign']:
            ko.parent.mkdir(exist_ok=True)
            sign(orig,ko,pub)
        else: sys.exit("Expected --verify or --sign")
        run("openssl","x509","-inform","DER","-in",pub,"-noout","-subject","-fingerprint","-sha256")
