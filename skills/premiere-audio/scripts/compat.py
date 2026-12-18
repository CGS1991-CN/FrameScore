"""Reversible, version-locked Chinese audio name mapping for the local MCP."""
from pathlib import Path
import hashlib, json, sys, os, tempfile
settings = Path(__file__).with_name('paths.json')
root = Path(json.loads(settings.read_text(encoding='utf8'))['root']) if settings.exists() else Path.home()/'.local/share/premiere-codex-hetpatel'
pkg = root/'node_modules/adobe-premiere-pro-mcp'
target = pkg/'dist/bridge/index.js'
backup = root/'backups/1.3.0/bridge-index.before-zh-audio.js'
sig = '01fdc621a7d27835c85a0b70ef6315d3d4e92c4de782925c6d7fdd797561d334'
marker = '    volume: "volume", volumen: "volume", lautstarke: "volume",'
extra = """
    // premiere-audio: Chinese PR audio names, keep channel volume separate.
    "音量": "volume", "级别": "level", "級別": "level", "电平": "level",
    "恒定功率": "constantpower", "恒定增益": "constantgain", "指数淡化": "exponentialfade","""
def require(ok,msg):
    if not ok: raise SystemExit(msg)
def atomic(p,data):
    fd, name = tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data)
        os.replace(name,p)
    finally:
        Path(name).unlink(missing_ok=True)
def main(action):
    require(action in ['status','apply','restore'],'Use status / apply / restore')
    require(json.loads((pkg/'package.json').read_text(encoding='utf8'))['version']=='1.3.0','Package changed, inspect before patching.')
    current = target.read_bytes()
    original = backup.read_bytes() if backup.exists() else current
    require(hashlib.sha256(original).hexdigest()==sig and original.count(marker.encode())==1,'Unexpected base file. Left unchanged.')
    patched=original.replace(marker.encode(),(marker+extra).encode())
    require(current in (original,patched),'Local file changed. Left unchanged.')
    if action=='apply' and current!=patched:
        backup.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not backup.exists(): atomic(backup,original)
        require(backup.read_bytes()==original,'Backup mismatch')
        atomic(target,patched)
    if action=='restore' and current==patched: atomic(target,original)
    print('Chinese audio mapping:', 'active' if target.read_bytes()==patched else 'original')
    print('Backup:',backup)
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)==2 else 'status')
