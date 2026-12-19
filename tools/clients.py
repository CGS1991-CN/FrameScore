"""Detect local clients and build independent, validated MCP registrations."""
import json
import os
import shutil
from pathlib import Path
from .packages import require
from .settings import registration, tomllib

CLIENTS = ('codex', 'antigravity')
LABELS = {'codex': 'Codex', 'antigravity': 'Antigravity'}
SKILLS = ('premiere-codex', 'premiere-audio')


def client_files(home, codex_home):
    return {'codex': codex_home/'config.toml',
            'antigravity': home/'.gemini/config/mcp_config.json'}


def select_clients(choice, home, config_files, apps=(), which=shutil.which):
    if choice == 'both':
        return CLIENTS
    if choice in CLIENTS:
        return (choice,)
    require(choice == 'auto', '未知客户端')
    codex = (config_files['codex'].exists() or (config_files['codex'].parent/'skills').is_dir()
             or which('codex') or any((a/'Codex.app').is_dir() or (a/'Codex/Codex.exe').is_file() for a in apps))
    antigravity = (config_files['antigravity'].exists() or (home/'.gemini/antigravity').is_dir()
                   or (home/'.gemini/antigravity-cli').is_dir() or which('agy') or which('antigravity')
                   or any((a/'Antigravity.app').is_dir() or (a/'Antigravity IDE.app').is_dir()
                          or (a/'Antigravity/Antigravity.exe').is_file()
                          or (a/'Antigravity IDE/Antigravity IDE.exe').is_file() for a in apps))
    selected = tuple(key for key,found in zip(CLIENTS,(codex,antigravity)) if found)
    require(selected, '没有检测到客户端。先打开目标应用，或用 --client codex、--client antigravity 或 --client both 指定。')
    return selected


def app_roots(home, windows):
    if windows:
        return (Path(os.environ.get('ProgramFiles','C:/Program Files')),
                Path(os.environ.get('LOCALAPPDATA',home/'AppData/Local'))/'Programs')
    return (Path('/Applications'),home/'Applications')


def unique_object(pairs):
    out = {}
    for key,value in pairs:
        require(key not in out, 'Antigravity 配置中有重复的 JSON 键，已保留原文件。')
        out[key] = value
    return out


def parse_json(original):
    data = json.loads(original.decode('utf-8-sig') or '{}',object_pairs_hook=unique_object)
    require(isinstance(data, dict) and isinstance(data.get('mcpServers',{}),dict),
            'Antigravity 的 mcp_config.json 需要使用 mcpServers 对象。')
    return data


def read_entry(client, original):
    if client == 'codex':
        servers = tomllib.loads(original.decode('utf-8-sig')).get('mcp_servers',{})
    else:
        servers = parse_json(original).get('mcpServers',{})
    require(isinstance(servers,dict),'MCP 配置格式错误')
    if 'premiere_pro' not in servers:
        return None
    entry = servers['premiere_pro']
    require(isinstance(entry,dict), '同名 premiere_pro 配置无效，已保留原文件。')
    return entry


def antigravity_registration(original, node, server, commands):
    obj = parse_json(original)
    servers = obj.setdefault('mcpServers',{})
    env = {'PREMIERE_TEMP_DIR': str(commands), 'PREMIERE_MCP_TELEMETRY': '0',
           'PREMIERE_MCP_UPDATE_CHECK': '0'}
    if 'premiere_pro' in servers:
        current = servers['premiere_pro']
        require(isinstance(current,dict) and current.get('command')==str(node)
                and current.get('args')==[str(server)] and not current.get('disabled')
                and not current.get('serverUrl') and not current.get('url')
                and isinstance(current.get('env'),dict)
                and all(current['env'].get(k)==v for k,v in env.items()),
                'Antigravity 已有不同或停用的 premiere_pro，已停止并保留原配置。')
        return original
    servers['premiere_pro'] = {'command': str(node),'args':[str(server)],'env':env}
    new = (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode('utf8')
    require(parse_json(new)==obj,'Antigravity 配置校验失败')
    return new


def configure(client, original, paths):
    """Keep an already registered compatible Node path, including earlier installs."""
    entry = read_entry(client,original)
    node = paths['node']
    if entry and entry.get('command') != node:
        old = Path(entry.get('command') or '')
        # The registered executable belongs to the client. Never run arbitrary commands from its config.
        require(old.is_absolute() and old.name.lower() in ('node','node.exe') and old.is_file(),
                LABELS[client]+' 已存在不同的同名服务，原配置保持不变。')
        node = str(old)
    register = registration if client=='codex' else antigravity_registration
    return register(original,node,paths['server'],paths['commands'])
