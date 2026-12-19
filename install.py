"""FrameScore, per-user installer for macOS and Windows."""
import argparse, datetime, json, os, shutil, sys, tempfile, subprocess, wave, math, struct
from pathlib import Path
sys.dont_write_bytecode=True
from tools.packages import ROOT, require, extract_npm
from tools.settings import targets, select_preset, debug_enabled, enable_debug
from tools.clients import (CLIENTS, LABELS, SKILLS, app_roots, client_files,
                           configure, select_clients)
from tools.check_client import check_client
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
    schema=run([node,skills/'premiere-codex/scripts/status.mjs','schema','list_sequence_tracks'],
               stdout=subprocess.PIPE,timeout=45)
    require(json.loads(schema.stdout)['matches'][0]['mode']=='read','剪辑工具参数检查未通过')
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

def includes_files(src,dst):
    """Reuse an identical installation without unloading a running CEP panel."""
    if not dst.is_dir() or dst.is_symlink():
        return False
    for f in src.rglob('*'):
        target = dst/f.relative_to(src)
        if target.is_symlink():
            return False
        if f.is_dir():
            if not target.is_dir():
                return False
        elif not target.is_file() or f.stat().st_size!=target.stat().st_size or f.read_bytes()!=target.read_bytes():
            return False
    return True


def prepare_client_changes(w,skills,configs,originals,paths):
    changes,registrations=[],[]
    for client,cfg in configs.items():
        data=configure(client,originals[cfg],paths)
        pending=w/(client+'-registration')
        pending.write_bytes(data)
        for name in SKILLS:
            copied=w/client/name
            shutil.copytree(skills/name,copied)
            dst=cfg.parent/'skills'/name
            require(not dst.is_symlink() and not dst.parent.is_symlink(),
                    '技能目录指向其他位置，请检查 '+str(dst))
            if dst.exists():
                marker='status.mjs' if name=='premiere-codex' else 'premiere.mjs'
                script=dst/'scripts'/marker
                require(script.is_file() and any(label in script.read_bytes()
                    for label in (b'framescore-check',b'premiere-local-check')),
                    '已有来源不同的同名技能，已保留 '+str(dst))
            if not includes_files(copied,dst):
                changes.append((client+'-'+name,copied,dst))
        registrations.append((client+'-'+cfg.name,pending,cfg))
    return changes,registrations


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
                    if os.name!='nt' and src.stat().st_mode & 0o111:os.chmod(name,0o700)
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
    require(not (test and args.check),'--check 只检查正式配置，不能与 --test-root 同用')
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
    files=client_files(home,codex)
    choice='both' if test and args.client=='auto' else args.client
    selected=select_clients(choice,home,files,app_roots(home,win))
    configs={key:files[key] for key in selected}
    require(len(set(p.parent for p in configs.values()))==len(configs),
            '两个客户端的技能目录相同，请分别选择安装位置。')
    print('目标客户端', ' + '.join(LABELS[k] for k in selected), flush=True)
    if args.check:
        for client,cfg in configs.items():
            check_client(client,cfg,root,commands)
        return

    panel_cfg=bridge/'config.json'
    originals={x:old_bytes(x) for x in [*configs.values(),panel_cfg]}
    state=json.loads(originals[panel_cfg].decode('utf-8-sig') or '{}')
    require(isinstance(state,dict),'面板设置格式异常')
    prior_state=state.copy()
    state.update(tempDirectory=str(commands),telemetry=False,updateCheck=False)
    for p in (root,panel,bridge,commands,*configs.values(),panel_cfg):
        require(not p.is_symlink(),'检测到符号链接，请检查 '+str(p))
    apps=[Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Adobe'] if win else [Path('/Applications')]
    preset=select_preset(apps)
    found=[d.name for d in apps[0].glob('Adobe Premiere Pro*')]
    print('Premiere Pro',', '.join(found) or '未在默认目录检测到，非标准位置请在启动后核对')
    print('WAV 预设',preset or '暂未找到，可设置 PREMIERE_WAV_PRESET 指向 Adobe 音频预设')
    if not test:
        print('安装到',root,'\n面板',panel,flush=True)
        for client,cfg in configs.items():print(LABELS[client],cfg)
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

        def save_paths(values):
            for skill in SKILLS:dump(w/'skills'/skill/'scripts/paths.json',values)
        save_paths({**paths,'commands':str(w/'smoke-commands')})
        py=[paths['python'],'-X','utf8']
        run([*py,w/'skills/premiere-audio/scripts/compat.py','apply'],stdout=subprocess.DEVNULL)
        check_skills(paths,w/'skills',w)
        final={k:(str(root/Path(v).relative_to(stage)) if v and Path(v).is_relative_to(stage) else v)
               for k,v in paths.items()}
        save_paths(final)
        dump(stage/'paths.json',final)
        skill_changes,registrations=prepare_client_changes(w,w/'skills',configs,originals,final)
        (w/'bridge').write_bytes(originals[panel_cfg] if prior_state==state else
                                 (json.dumps(state,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
        changes=[]
        if not root.exists():
            changes.append(('service',stage,root))
        else:
            # Keep the original launcher and installed runtimes when adding a second client.
            require((root/'node_modules/adobe-premiere-pro-mcp/package.json').is_file(),
                    '安装目录中有其他内容，请检查 '+str(root))
            if not includes_files(stage/'node_modules',root/'node_modules'):
                changes.append(('node_modules',stage/'node_modules',root/'node_modules'))
            for group in ('bin','packages','backups/1.3.0'):
                src=stage/group
                if src.exists() and not includes_files(src,root/group):
                    if group=='bin':
                        for f in src.iterdir():
                            if not (root/group/f.name).is_file() or f.read_bytes()!=(root/group/f.name).read_bytes():
                                changes.append(('bin-'+f.name,f,root/group/f.name))
                    else:
                        changes.append((src.name,src,root/group))
            for name in ('package.json','package-lock.json','paths.json'):
                if old_bytes(root/name)!=(stage/name).read_bytes():
                    changes.append((name,stage/name,root/name))
        if not includes_files(w/'panel',panel):
            changes.append(('MCPBridgeCEP',w/'panel',panel))
        changes.extend(skill_changes)
        changes.append(('bridge-config.json',w/'bridge',panel_cfg))
        changes.extend(registrations)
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
    else:print('已安装。打开 PR 工程，在「窗口 → 扩展」打开 Premiere Pro MCP。刷新客户端的 MCP 服务，在新对话中先做只读检查。')
    return final

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--client',choices=['auto',*CLIENTS,'both'],default='auto',
                   help='默认自动识别 Codex 和 Antigravity，可单选或用 both 同时安装')
    p.add_argument('--check',action='store_true',help='只读校验客户端注册、技能和 PR 连接，不启动 PR')
    p.add_argument('--test-root',type=Path,help='隔离试装到一个新目录，不改真实用户配置')
    p.add_argument('--cache',type=Path,help='可选下载缓存位置')
    p.add_argument('--clean-runtime',action='store_true',help='单独下载 Node 和 FFmpeg')
    p.add_argument('--csxs',choices=['11','12'],default='12')
    p.add_argument('--cep',choices=['ask','keep','enable'],default='ask')
    try:install(p.parse_args())
    except Exception as e:
        print('帧奏未完成操作，原因如下',e,file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
