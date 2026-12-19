"""Validate a client registration, then query the PR bridge without opening an app."""
from pathlib import Path
import json, subprocess
from .clients import LABELS, SKILLS, read_entry, configure
from .packages import require


def check_client(client, config_path, root, commands):
    name = LABELS[client]
    original = config_path.read_bytes()
    entry = read_entry(client,original)
    require(entry is not None, name+' 尚未注册 premiere_pro')
    scripts = config_path.parent/'skills'/SKILLS[0]/'scripts'
    paths = json.loads((scripts/'paths.json').read_text(encoding='utf8'))
    require(paths['server']==str(root/'node_modules/adobe-premiere-pro-mcp/dist/index.js')
            and paths['commands']==str(commands) and Path(paths['server']).is_file(),
            name+' 的技能与本机 PR 服务路径不匹配')
    for skill in SKILLS:
        folder = config_path.parent/'skills'/skill
        require((folder/'SKILL.md').is_file() and
                json.loads((folder/'scripts/paths.json').read_text(encoding='utf8'))==paths,
                name+' 的技能尚未完整安装')
    require(configure(client,original,paths)==original,name+' 的服务配置不匹配')
    node = Path(entry['command'])
    require(node.is_absolute() and node.is_file() and node.name.lower() in ('node','node.exe'),
            name+' 的 Node 路径无效')
    result = subprocess.run([str(node),str(scripts/'status.mjs')],stdout=subprocess.PIPE, timeout=55)
    require(result.stdout, name+' 服务没有返回状态')
    check = json.loads(result.stdout)['check']
    require(result.returncode==0 and check.get('success'),
            check.get('nextStep') or name+' 无法连接，请在 PR 打开工程并保持 Premiere Pro MCP 面板开启。')
    print(name+' 注册和两套技能正常。只读连接通过，Premiere Pro '+str(check.get('premiere',{}).get('version','')))
    return check
