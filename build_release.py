"""Build the same cross-platform ZIP from the tracked source and npm tarballs."""
import hashlib,subprocess,zipfile
from pathlib import Path
from tools.packages import ROOT,npm_files,require

out=ROOT/'release'
out.mkdir(exist_ok=True)
file=out/'Premiere-Codex-Kit-1.0.0.zip'
prefix=file.stem+'/'
tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().strip('\0').split('\0')
sources=[]
for name in tracked:
    path=Path(name)
    require(path.parts[0] in ('Install-Mac.command','Install-Windows.cmd','package.json','package-lock.json',
             'runtime.json','README.md','install.py','skills','tools','tests','build_release.py','NOTICE.md',
             '.gitignore','.gitattributes') and path.name!='paths.json' and not (ROOT/path).is_symlink(),name)
    if name in ('.gitignore','.gitattributes','build_release.py'):continue
    sources.append((name,(ROOT/path).read_bytes()))
for folder,archive in npm_files(ROOT/'npm-packages'):
    sources.append(('npm-packages/'+archive.name,archive.read_bytes()))
require(len(sources)==len(set(n for n,_ in sources)),'Archive name conflict')
with zipfile.ZipFile(file,'w') as z:
    for name,data in sorted(sources):
        if name.endswith('.cmd'):data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        info=zipfile.ZipInfo(prefix+name,(2026,12,19,0,0,0))
        info.create_system=3
        info.external_attr=(0o100755 if name.endswith('.command') else 0o100644)<<16
        info.compress_type=zipfile.ZIP_STORED if name.endswith('.tgz') else zipfile.ZIP_DEFLATED
        z.writestr(info,data)
with zipfile.ZipFile(file) as z:require(z.testzip() is None,'ZIP failed')
digest=hashlib.sha256(file.read_bytes()).hexdigest()
(out/'SHA256SUMS.txt').write_bytes((digest+'  '+file.name+'\n').encode())
print(file.name,file.stat().st_size,'bytes',digest)
