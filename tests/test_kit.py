import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

from install import deploy
from tools.settings import registration, tomllib, targets, select_preset
from tools.packages import ROOT, RUNTIMES

class Kit(unittest.TestCase):
    def test_windows_中文(self):
        home=PureWindowsPath('C:/Users/张 三')
        appdata=PureWindowsPath('D:/Roaming 用户')
        t=targets(home,True,appdata)
        self.assertEqual(t['panel'],appdata/'Adobe/CEP/extensions/MCPBridgeCEP')
        self.assertEqual(t['config'],home/'.codex/config.toml')
        n=home/'Program Files/node/node.exe'
        m=t['root']/'node_modules/adobe-premiere-pro-mcp/dist/index.js'
        c=t['bridge']/'commands'
        original=b'# existing\r\n[mcp_servers.other]\r\ncommand="other"\r\n'
        first=registration(original,n,m,c)
        self.assertTrue(first.startswith(original))
        self.assertEqual(first,registration(first,n,m,c))
        config=tomllib.loads(first.decode())['mcp_servers']
        self.assertEqual(config['other']['command'],'other')
        pr=config['premiere_pro']
        self.assertEqual(pr['command'],str(n))
        self.assertEqual(pr['args'],[str(m)])
        self.assertEqual(pr['env']['PREMIERE_TEMP_DIR'],str(c))
        self.assertEqual(pr['env']['PREMIERE_MCP_TELEMETRY'],'0')
        self.assertEqual(pr['env']['PREMIERE_MCP_UPDATE_CHECK'],'0')
        with self.assertRaises(RuntimeError):registration(first,'other',m,c)

    def test_macos(self):
        home=Path('/Users/User Name')
        t=targets(home,False)
        self.assertEqual(t['panel'],home/'Library/Application Support/Adobe/CEP/extensions/MCPBridgeCEP')
        self.assertEqual(t['bridge'],home/'.premiere-mcp-bridge')

    def test_download_matrix(self):
        for key in ['node-darwin-arm64','node-darwin-x64','node-win-x64','node-win-arm64','ffmpeg-darwin','ffmpeg-win','ffmpeg-darwin-arm64','ffprobe-darwin-arm64']:
            self.assertEqual(len(bytes.fromhex(RUNTIMES[key]['sha256'])),32)
        self.assertIn('win_amd64',RUNTIMES['ffmpeg-win']['url'])
        self.assertIn('darwin-arm64',RUNTIMES['ffmpeg-darwin-arm64']['url'])

    def test_preset(self):
        with tempfile.TemporaryDirectory() as td, patch.dict('os.environ',{'PREMIERE_WAV_PRESET':''}):
            path=Path(td)/'Adobe Media Encoder 2025/MediaIO/systempresets/3F3F3F3F_57415645/Waveform Audio 48kHz 16-bit.epr'
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertEqual(str(path),select_preset([Path(td)]))

    def test_preserve_on_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            new=d/'new'
            new.mkdir()
            old=d/'old'
            old.mkdir()
            (old/'sentinel').write_text('keep')
            cfg=d/'cfg'
            cfg.write_bytes(b'concurrent edit')
            pending=d/'pending'
            pending.write_bytes(b'planned')
            with self.assertRaises(RuntimeError):
                deploy([('service',new,old),('config',pending,cfg)],d/'backup',{cfg:b'original'})
            self.assertEqual((old/'sentinel').read_text(),'keep')
            self.assertEqual(cfg.read_bytes(),b'concurrent edit')

    def test_automation(self):
        with tempfile.TemporaryDirectory() as td:
            spec=Path(td)/'混音 plan.json'
            base=dict(start=0,end=10,clipId='abc',baseDb=-4,dropDb=11,sourceIn=2.4)
            doc=dict(fps=25,speech=[[3,5]],music=[base])
            def run():
                spec.write_text(json.dumps(doc),encoding='utf-8-sig')
                return subprocess.run([sys.executable,'-X','utf8',str(ROOT/'skills/premiere-audio/scripts/mix.py'),'plan',str(spec)],capture_output=True)
            keys=json.loads(run().stdout)['music'][0]['keyframes']
            self.assertEqual(keys[0]['time'],2.4)
            self.assertEqual(keys[-1]['time'],12.36)
            self.assertTrue(any(p['level']==-15 for p in keys))
            base['speed']=.5
            self.assertNotEqual(run().returncode,0)
            base['speed']=1
            doc['music'].append(base)
            self.assertNotEqual(run().returncode,0)

if __name__=='__main__':unittest.main()
