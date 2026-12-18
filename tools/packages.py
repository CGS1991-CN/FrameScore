"""Install only integrity-pinned files. No npm lifecycle scripts are executed."""
import base64, hashlib, json, os, shutil, subprocess, tarfile, zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
LOCK=json.loads((ROOT/'package-lock.json').read_text(encoding='utf8'))['packages']
RUNTIMES=json.loads((ROOT/'runtime.json').read_text(encoding='utf8'))

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def fetch(url, dest, algorithm, digest):
    require(url.startswith(('https://registry.npmjs.org/', 'https://nodejs.org/dist/',
                            'https://files.pythonhosted.org/')), 'Unexpected source')
    if not dest.is_file():
        print('下载',dest.name,flush=True)
        dest.parent.mkdir(exist_ok=True,parents=True)
        tmp=dest.with_suffix(dest.suffix+'.part')
        try:
            subprocess.run(['curl.exe' if os.name=='nt' else '/usr/bin/curl','--disable','-fLsS',
                            '--proto','=https','--retry','2','--connect-timeout','15','--max-time','600',
                            '-o',str(tmp),url],check=True)
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
    h=hashlib.new(algorithm)
    with dest.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    require(h.digest()==digest, '校验不符，请移走后重试 '+str(dest))
    return dest

def npm_files(cache):
    for folder, entry in LOCK.items():
        if not folder: continue
        path=PurePosixPath(folder)
        require(path.parts[0]=='node_modules' and not set(path.parts)&{'..','.'} and
                not (':' in folder or '\\' in folder), 'Bad package name')
        url=entry['resolved']
        name=url.split('/')[-1]
        bundled=ROOT/'npm-packages'/name
        dest=bundled if bundled.is_file() else cache/name
        kind, value=entry['integrity'].split('-',1)
        require(kind=='sha512','Unexpected integrity format')
        yield folder, fetch(url,dest,kind,base64.b64decode(value))

def extract_npm(root,cache):
    for folder, archive in npm_files(cache):
        with tarfile.open(archive,'r:gz') as tar:
            for m in tar:
                if m.isdir(): continue
                parts=PurePosixPath(m.name).parts
                require(m.isfile() and len(parts)>=2 and parts[0]=='package'
                        and '..' not in parts and '\\' not in m.name and ':' not in m.name,
                        'Unexpected archive entry '+m.name)
                dst=root/folder/Path(*parts[1:])
                dst.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(m) as src, dst.open('xb') as out:
                    shutil.copyfileobj(src,out)
        require(json.loads((root/folder/'package.json').read_text(encoding='utf8'))['version']
                == LOCK[folder]['version'],'Wrong version '+folder)
    for file in ('package.json','package-lock.json'):shutil.copyfile(ROOT/file,root/file)

def binary(key,cache,output):
    entry=RUNTIMES[key]
    url=entry['url']
    src=fetch(url,cache/url.split('/')[-1],'sha256',bytes.fromhex(entry['sha256']))
    output.mkdir(parents=True,exist_ok=True)
    def copy(stream,name):
        target=output/name
        with stream, target.open('xb') as out:shutil.copyfileobj(stream,out)
        target.chmod(0o755)
    if key.startswith(('ffmpeg-darwin-arm64','ffprobe-darwin-arm64')):
        name=key.split('-')[0]
        with tarfile.open(src,'r:gz') as tar:
            copy(tar.extractfile('package/'+name),name)
    elif key.startswith('node-darwin'):
        with tarfile.open(src,'r:gz') as tar:
            copy(tar.extractfile(src.name[:-7]+'/bin/node'),'node')
    else:
        with zipfile.ZipFile(src) as wheel:
            if key.startswith('node-win'):
                copy(wheel.open(src.stem+'/node.exe'),'node.exe')
            else:
                for exe in ('ffmpeg','ffprobe'):
                    name=exe+'.exe' if key.endswith('-win') else exe
                    member='ffmpeg/binaries/'+('bin/' if key.endswith('-win') else '')+name
                    copy(wheel.open(member),name)
