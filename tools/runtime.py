import os, platform, subprocess, sys, shutil
from pathlib import Path
from .packages import binary, require

def run(args,**kw):
    return subprocess.run([str(x) for x in args],check=True,**kw)

def usable(exe,args):
    try:
        return subprocess.run([str(exe),*args],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              timeout=12).returncode==0
    except (OSError,subprocess.TimeoutExpired):
        return False

def tools(home,stage,cache,clean=False):
    win=os.name=='nt'
    suffix='.exe' if win else ''
    arch='arm64' if platform.machine().lower() in ('arm64','aarch64') else 'x64'
    system='win' if win else 'darwin'
    deps=home/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
    dirs=[home/'bin',home/'.local/bin',Path('/opt/homebrew/bin'),Path('/usr/local/bin')]
    if win:
        dirs=[home/'bin',Path(os.environ.get('ProgramFiles','C:/Program Files'))/'nodejs']
    prior=home/'.local/share/premiere-codex-hetpatel'
    candidates=[prior/'bin',*sorted((home/'.local').glob('node-v*/bin'),reverse=True),
                deps/'node/bin',deps/'node',*dirs]
    result={}
    def check(name):
        return ['-e','process.exit(Number(process.versions.node.split(".")[0])>=20?0:1)'] if name=='node' else ['-version']
    for name in ('node','ffmpeg','ffprobe'):
        exe=name+suffix
        found=shutil.which(exe)
        choices=[p/exe for p in candidates]
        if found:choices.append(Path(found))
        for candidate in ([] if clean else choices):
            if candidate.is_file() and usable(candidate,check(name)):
                result[name]=str(candidate.resolve())
                break
    if 'node' not in result:binary('node-'+system+'-'+arch,cache,stage/'bin')
    if not all(k in result for k in ('ffmpeg','ffprobe')):
        if not win and arch=='arm64':
            for k in ('ffmpeg','ffprobe'):binary(k+'-darwin-arm64',cache,stage/'bin')
        else:binary('ffmpeg-'+system,cache,stage/'bin')
    for name in ('node','ffmpeg','ffprobe'):
        if (stage/'bin'/(name+suffix)).is_file():
            result[name]=str(stage/'bin'/(name+suffix))
        require(usable(result[name],check(name)),name+' 无法启动')
    result['python']=sys.executable
    result['packages']=''
    if not usable(sys.executable,['-c','import numpy as n;assert hasattr(n.lib.stride_tricks,"sliding_window_view")']):
        prev=prior/'packages'
        check_numpy='import sys;sys.path.insert(0,sys.argv[1]);import numpy as n;assert hasattr(n.lib.stride_tricks,"sliding_window_view")'
        if not clean and prev.is_dir() and usable(sys.executable,['-c',check_numpy,str(prev)]):
            result['packages']=str(prev)
            return result
        target=stage/'packages'
        print('下载独立 NumPy，仅安装到本工具的目录',flush=True)
        run([sys.executable,'-m','pip','--disable-pip-version-check','install','--only-binary=:all:',
             '--no-deps','--target',target,'numpy>=1.22,<3'])
        result['packages']=str(target)
    return result
