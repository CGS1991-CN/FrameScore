import json
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from unittest import TestCase
from tools.clients import (SKILLS, CLIENTS, antigravity_registration, client_files,
                           configure, read_entry, select_clients)
from install import deploy, prepare_client_changes
from tools.packages import ROOT


class Clients(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)/'剪辑 工作区'
        self.home.mkdir()
        self.cfg=client_files(self.home,self.home/'.codex')
        self.paths={'node':str(self.home/'bin/node'),'server':str(self.home/'svc/index.js'),
                    'commands':str(self.home/'.premiere-mcp-bridge/commands')}

    def auto(self):
        return select_clients('auto',self.home,self.cfg,[self.home/'Apps'],lambda exe:None)

    def test_automatic_and_manual_modes(self):
        with self.assertRaises(RuntimeError):self.auto()
        (self.home/'Apps/Antigravity.app').mkdir(parents=True)
        self.assertEqual(self.auto(),('antigravity',))
        self.cfg['codex'].parent.mkdir()
        self.cfg['codex'].touch()
        self.assertEqual(self.auto(),CLIENTS)
        for key in CLIENTS:
            self.assertEqual(select_clients(key,self.home,self.cfg),(key,))
        self.assertEqual(select_clients('both',self.home,self.cfg),CLIENTS)

    def test_antigravity_works_without_codex_or_gemini_cli(self):
        self.cfg['antigravity'].parent.mkdir(parents=True)
        self.cfg['antigravity'].write_text('{}')
        self.assertEqual(self.auto(),('antigravity',))

    def test_detect_windows_and_ignore_bare_gemini_folder(self):
        (self.home/'.gemini').mkdir()
        with self.assertRaises(RuntimeError):self.auto()
        ag=self.home/'Apps/Antigravity/Antigravity.exe'
        ag.parent.mkdir(parents=True)
        ag.touch()
        self.assertEqual(self.auto(),('antigravity',))

    def test_windows_chinese_json(self):
        home=PureWindowsPath('D:/Users/张 三')
        self.assertEqual(client_files(home,home/'my-codex')['antigravity'],home/'.gemini/config/mcp_config.json')
        args=(home/'bin/node.exe',home/'服务 目录/index.js',home/'共享目录')
        old={'mcpServers':{'other':{'args':['中文'],'env':{'X':'value'}}},'otherKey':[False,12]}
        data=antigravity_registration(json.dumps(old).encode('utf-8-sig'),*args)
        d=json.loads(data)
        pr=d['mcpServers'].pop('premiere_pro')
        self.assertEqual(d,old)
        self.assertEqual(pr['command'],str(args[0]))
        self.assertEqual(pr['args'],[str(args[1])])
        self.assertEqual(pr['env']['PREMIERE_TEMP_DIR'],str(args[2]))
        self.assertEqual(pr['env']['PREMIERE_MCP_TELEMETRY'],'0')
        self.assertEqual(pr['env']['PREMIERE_MCP_UPDATE_CHECK'],'0')
        self.assertEqual(antigravity_registration(data,*args),data)

    def test_conflicts_never_replace_remote_or_disabled_servers(self):
        for original in (b'{"mcpServers":{"premiere_pro":{"serverUrl":"https://example.invalid"}}}',
                         b'{"mcpServers":[]}',b'{',b'{"mcpServers":{},"mcpServers":{}}',b'null'):
            with self.assertRaises((ValueError,RuntimeError)):
                configure('antigravity',original,self.paths)
        data=json.loads(configure('antigravity',b'',self.paths))
        data['mcpServers']['premiere_pro']['disabled']=True
        with self.assertRaises(RuntimeError):configure('antigravity',json.dumps(data).encode(),self.paths)

    def test_per_client_install_and_repeat(self):
        for kind in ('antigravity','codex'):
            target=self.cfg[kind]
            for attempt in [1,2]:
                w=self.home/(kind+str(attempt))
                w.mkdir()
                initial={target:target.read_bytes() if target.exists() else b''}
                skills,registrations=prepare_client_changes(w,ROOT/'skills',{kind:target},initial,self.paths)
                self.assertEqual(len(skills),2 if attempt==1 else 0)
                deploy(skills+registrations,w/'backup',initial)
                entry=read_entry(kind,target.read_bytes())
                self.assertEqual(entry['args'],[self.paths['server']])
                for s in SKILLS:self.assertTrue((target.parent/'skills'/s/'SKILL.md').is_file())
                self.assertEqual(list((w/'backup').iterdir()),[])
            if kind=='antigravity':self.assertFalse(self.cfg['codex'].parent.exists())

    def test_both_rollback_including_previous_skills(self):
        snapshot={}
        for c,config in self.cfg.items():
            config.parent.mkdir(parents=True)
            snapshot[config]=b'# keep\n' if c=='codex' else b'{}'
            config.write_bytes(snapshot[config])
            other=config.parent/'skills/other'
            other.mkdir(parents=True)
            (other/'SKILL.md').write_bytes(b'untouched')
        w=self.home/'stage'
        w.mkdir()
        skills,regs=prepare_client_changes(w,ROOT/'skills',self.cfg,snapshot,self.paths)
        self.cfg['antigravity'].write_bytes(b'{"changed":true}')
        with self.assertRaises(RuntimeError):deploy(skills+regs,w/'backup',snapshot)
        self.assertEqual(self.cfg['codex'].read_bytes(),b'# keep\n')
        self.assertEqual(self.cfg['antigravity'].read_bytes(),b'{"changed":true}')
        for config in self.cfg.values():
            folder=config.parent/'skills'
            self.assertEqual([p.name for p in folder.iterdir()],['other'])
            self.assertEqual((folder/'other/SKILL.md').read_bytes(),b'untouched')

    def test_distinct_backup_names(self):
        for key in CLIENTS:
            p=self.cfg[key].parent/'skills/premiere-codex/scripts'
            p.mkdir(parents=True)
            (p/'status.mjs').write_bytes(b'premiere-local-check')
        w=self.home/'stage'
        w.mkdir()
        snapshot={p:b'' for p in self.cfg.values()}
        skills,regs=prepare_client_changes(w,ROOT/'skills',self.cfg,snapshot,self.paths)
        deploy(skills+regs,w/'backup',snapshot)
        for key in CLIENTS:
            self.assertTrue((w/'backup'/(key+'-premiere-codex')/'scripts/status.mjs').is_file())
