"""FrameScore, per-user installer for macOS and Windows."""
import argparse, datetime, json, os, shutil, sys, tempfile, subprocess, wave, math, struct
from pathlib import Path
sys.dont_write_bytecode=True
from tools.packages import ROOT, require, extract_npm
from tools.settings import targets, registration, select_preset, debug_enabled, enable_debug
from tools.runtime import run, tools

def dump(file, obj):
    file.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def old_bytes(path):
    return path.read_bytes() if path.is_file() else b''

def check_skills(paths,skills,tmp):
    node=paths['node']
    scripts=skills/'premiere-audio/scripts'
    py=[paths['python'],'-X','utf8']
    for js in (scripts/'premiere.mjs',skills/'premiere-codex/scripts/status.mjs'):
        run([node,'--check',js])
    run([node,ROOT/'tools/smoke.mjs',paths['server'],tmp/'smoke-commands'],timeout=45)
    # Synthetic 12-second cue, including a gap. No user project is opened.
    audio=tmp/'声音 Test.wav'
    with wave.open(str(audio),'wb') as wav:
        wav.setparams((1,2,16000,0,'NONE',''))
        wav.writeframes(b''.join(struct.pack('<h',int(5200*math.sin(i*math.pi*440/16000)) if i<64000 or i>=80000 else 0) for i in range(192000)))
    def perform(script,*args):
        out=run([*py,scripts/script,*args],stdout=subprocess.PIPE,timeout=90).stdout
        return json.loads(out.decode('utf8'))
    measurement=perform('mix.py','measure',audio)
    require(measurement['LUFS'] is not None and len(measurement['quiet'])==1,'FFmpeg 检测未通过')
    plan=tmp/'plan.json'
    dump(plan,dict(fps=25,speech=[[2,4]],music=[dict(clipId='11',start=0,end=7.2,baseDb=-4,dropDb=11),
                                                   dict(clipId='12',start=6.6,end=9.6,sourceIn=3.4,baseDb=-4,dropDb=11)]))
    keys=perform('mix.py','plan',plan)['music']
    require(keys[1]['keyframes'][0]['time']==3.4 and any(k['level']==-15 for k in keys[0]['keyframes']),'音量曲线异常')
    edit=perform('splice.py',audio,'--fps','25','--target','9.6','--bpm','100')
    require(edit['offsetFrames']==0 and edit['candidates'],'音乐剪点异常')
    print('通过 MCP 工具清单、中文补丁、响度、静音、音量关键帧与音乐剪点自检。')

def deploy(changes, backup, originals):
    backup.mkdir(parents=True,mode=0o700)
    completed=[]
    try:
        for tag,src,dst in changes:
            require(not dst.is_symlink(),'目标为符号链接，已停止 '+str(dst))
            dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            if dst in originals:
                require(old_bytes(dst)==originals[dst],'配置在安装期间已变化，已停止')
                if originals[dst]==src.read_bytes():continue
            prev=None
            if dst.exists():
                prev=backup/tag
                if dst.is_file():
                    shutil.copy2(dst,prev)
                else:
                    shutil.move(str(dst),str(prev))
            completed.append((dst,prev))
            if src.is_file():
                fd,name=tempfile.mkstemp(dir=dst.parent)
                try:
                    with os.fdopen(fd,'wb') as f:f.write(src.read_bytes())
                    os.replace(name,dst)
                finally:Path(name).unlink(missing_ok=True)
            else:shutil.move(str(src),str(dst))
    except BaseException:
        for dst,prev in reversed(completed):
            if dst.is_dir():shutil.rmtree(dst)
            else:dst.unlink(missing_ok=True)
            if prev:shutil.move(str(prev),str(dst))
        raise

def install(args):
    print('帧奏 FrameScore · Premiere Pro 剪辑与混音',flush=True)
    test=bool(args.test_root)
    require(sys.version_info>=(3,9),'需要 Python 3.9 或更高版本')
    require(test or sys.platform in ('darwin','win32'),'支持 macOS 与 Windows')
    win=os.name=='nt'
    if not win:os.umask(0o077)
    home=args.test_root.resolve() if test else Path.home()
    if test:
        require(home!=Path.home() and not home.exists(),'请用一个尚不存在的测试目录')
        home.mkdir(parents=True,mode=0o700)
    codex=home/'.codex' if test else Path(os.environ.get('CODEX_HOME',home/'.codex')).expanduser().resolve()
    targets_now=targets(home,win,Path(os.environ['APPDATA']) if win and not test else None,codex)
    root=targets_now['root']
    bridge=targets_now['bridge']
    commands=bridge/'commands'
    panel=targets_now['panel']
    cfg=targets_now['config']
    panel_cfg=bridge/'config.json'
    originals={x:old_bytes(x) for x in [cfg,panel_cfg]}
    state=json.loads(originals[panel_cfg].decode('utf-8-sig') or '{}')
    require(isinstance(state,dict),'面板设置格式异常')
    state.update(tempDirectory=str(commands),telemetry=False,updateCheck=False)
    for p in (root,panel,bridge,commands,cfg,panel_cfg):
        require(not p.is_symlink(),'检测到符号链接，请检查 '+str(p))
    apps=[Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Adobe'] if win else [Path('/Applications')]
    preset=select_preset(apps)
    found=[d.name for d in apps[0].glob('Adobe Premiere Pro*')]
    print('Premiere Pro',', '.join(found) or '未在默认目录检测到，非标准位置请在启动后核对')
    print('WAV 预设',preset or '暂未找到，可设置 PREMIERE_WAV_PRESET 指向 Adobe 音频预设')
    if not test:
        print('安装到',root,'\n面板',panel,'\nCodex',codex,flush=True)
    root.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
    backup=root.parent/'premiere-codex-backups'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    with tempfile.TemporaryDirectory(prefix='pr-',dir=root.parent) as work:
        w=Path(work)
        stage=w/'svc'
        stage.mkdir()
        cache=args.cache.resolve() if args.cache else w/'cache'
        print('准备运行环境及已锁定的 MCP 依赖…',flush=True)
        executables=tools(home,stage,cache,args.clean_runtime)
        extract_npm(stage,cache)
        pkg=stage/'node_modules/adobe-premiere-pro-mcp'
        shutil.copytree(pkg/'cep-plugin',w/'panel')
        paths={**executables,'root':str(stage),'server':str(pkg/'dist/index.js'),
               'commands':str(commands),'wavPreset':preset}
        shutil.copytree(ROOT/'skills',w/'skills',ignore=shutil.ignore_patterns('__pycache__','*.pyc','paths.json','.DS_Store'))
        groups=('premiere-codex','premiere-audio')
        def save_paths(values):
            for skill in groups:dump(w/'skills'/skill/'scripts/paths.json',values)
        save_paths(paths)
        py=[paths['python'],'-X','utf8']
        run([*py,w/'skills/premiere-audio/scripts/compat.py','apply'],stdout=subprocess.DEVNULL)
        check_skills(paths,w/'skills',w)
        final={k:(str(root/Path(v).relative_to(stage)) if v and Path(v).is_relative_to(stage) else v)
               for k,v in paths.items()}
        save_paths(final)
        dump(stage/'paths.json',final)
        (w/'cfg').write_bytes(registration(originals[cfg],final['node'],final['server'],commands))
        dump(w/'bridge',state)
        changes=[('service',stage,root),('MCPBridgeCEP',w/'panel',panel)]
        changes.extend((s,w/'skills'/s,codex/'skills'/s) for s in groups)
        changes.extend([('bridge-config.json',w/'bridge',panel_cfg),('codex-config.toml',w/'cfg',cfg)])
        commands.mkdir(parents=True,mode=0o700,exist_ok=True)
        if not win:
            for directory in (bridge,commands):directory.chmod(0o700)
        deploy(changes,backup,originals)
        if any(backup.iterdir()):print('旧版本备份',backup)
        else:backup.rmdir()
    if not test and not debug_enabled(args.csxs):
        mode=args.cep
        if mode=='ask':
            print('CEP 面板未签名。开启当前用户 CSXS.'+args.csxs+' 调试模式会同时允许该版本加载其他未签名扩展。')
            mode='enable' if sys.stdin.isatty() and input('是否开启？输入 y 确认，其余跳过 [y/N] ').strip().lower()=='y' else 'keep'
        if mode=='enable':enable_debug(args.csxs)
        else:print('保留原调试设置。未启用时，未签名的面板可能无法显示。')
    if test:print('隔离安装通过，实际用户配置与 Adobe 偏好未修改。')
    else:print('已安装。打开 PR 工程，在「窗口 → 扩展」打开 Premiere Pro MCP。用 Codex 新对话先执行只读检查。')
    return final

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--test-root',type=Path,help='隔离试装到一个新目录，不改真实用户配置')
    p.add_argument('--cache',type=Path,help='可选下载缓存位置')
    p.add_argument('--clean-runtime',action='store_true',help='单独下载 Node 和 FFmpeg')
    p.add_argument('--csxs',choices=['11','12'],default='12')
    p.add_argument('--cep',choices=['ask','keep','enable'],default='ask')
    try:install(p.parse_args())
    except Exception as e:
        print('安装未完成：',e,file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
