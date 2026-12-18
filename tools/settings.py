"""Per-user CEP and Codex configuration with explicit conflict checking."""
from pathlib import Path
import json, os, subprocess, sys, hashlib
from .packages import ROOT, require

try:
    import tomllib
except ImportError:
    wheel=ROOT/'tools/tomli-2.2.1-py3-none-any.whl'
    require(hashlib.sha256(wheel.read_bytes()).hexdigest()=='cb55c73c5f4408779d0cf3eef9f762b9c9f147a77de7b258bef0a5628adc85cc','TOML reader hash')
    sys.path.insert(0,str(wheel))
    import tomli as tomllib

def targets(home,windows,roaming=None,codex=None):
    support=(roaming or home/'AppData/Roaming') if windows else home/'Library/Application Support'
    return {'config':(codex or home/'.codex')/'config.toml',
            'panel':support/'Adobe/CEP/extensions/MCPBridgeCEP',
            'root':home/'.local/share/premiere-codex-hetpatel',
            'bridge':home/'.premiere-mcp-bridge'}

def registration(original, node, server, commands):
    encode=lambda value:json.dumps(str(value),ensure_ascii=False)
    text=original.decode('utf-8-sig')
    before=tomllib.loads(text)
    current=before.get('mcp_servers',{}).get('premiere_pro')
    fields={'PREMIERE_TEMP_DIR':str(commands),'PREMIERE_MCP_TELEMETRY':'0','PREMIERE_MCP_UPDATE_CHECK':'0'}
    if current is not None:
        require(current.get('command')==str(node) and current.get('args')==[str(server)]
                and current.get('enabled',True) and all(current.get('env',{}).get(k)==v for k,v in fields.items()),
                '已经存在不同的 premiere_pro 配置。已停止，保留原配置。请先核对 codex mcp get premiere_pro。')
        return original
    toml='\n[mcp_servers.premiere_pro]\ncommand = '+encode(node)+'\nargs = ['+encode(server)+']\n[mcp_servers.premiere_pro.env]\n'
    toml+=''.join(k+' = '+encode(v)+'\n' for k,v in fields.items())
    # Append only this server and validate the entire result before any write.
    before.setdefault('mcp_servers',{})['premiere_pro']={'command':str(node),'args':[str(server)],'env':fields}
    require(tomllib.loads(text+toml)==before,'TOML round-trip failed')
    return original+toml.encode()

def select_preset(roots):
    override=os.environ.get('PREMIERE_WAV_PRESET')
    if override:
        require(Path(override).is_file() and override.lower().endswith('.epr'),'Invalid PREMIERE_WAV_PRESET')
        return str(Path(override).absolute())
    for root in roots:
        for app in sorted(root.glob('Adobe Media Encoder*'),reverse=True):
            for p in app.rglob('Waveform Audio 48kHz 16-bit.epr'):
                if p.is_file():return str(p)
    return ''

def debug_enabled(version):
    if os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Software\\Adobe\\CSXS.'+version) as k:
                return str(winreg.QueryValueEx(k,'PlayerDebugMode')[0])=='1'
        except FileNotFoundError:return False
    data=subprocess.run(['/usr/bin/defaults','read','com.adobe.CSXS.'+version,'PlayerDebugMode'],capture_output=True)
    return data.stdout.strip()==b'1'

def enable_debug(version):
    if os.name=='nt':
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,'Software\\Adobe\\CSXS.'+version) as k:
            winreg.SetValueEx(k,'PlayerDebugMode',0,winreg.REG_SZ,'1')
    else:
        subprocess.run(['/usr/bin/defaults','write','com.adobe.CSXS.'+version,'PlayerDebugMode','-string','1'],check=True)
    require(debug_enabled(version),'PlayerDebugMode write failed')
