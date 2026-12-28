import hashlib
import json
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch
from team_portal import mac, binding as b
from team_portal.sync_client import inventory

class CloudTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.raw=self.root/'spaces/me/raw'
        self.day='2026-12-15'
        self.file=self.raw/'ai'/self.day/'claude-1234567890abcdef.md'
        self.file.parent.mkdir(parents=True)
        self.file.write_text('- 12:33:41 用户：今天的安排','utf8')

    def test_assets(self):
        b.validate(self.raw,['ai'])
        name=hashlib.sha256(b'abc').hexdigest()[:12]+'-demo.pdf'
        ref='ai/files/'+self.day+'/'+name
        asset=self.raw/ref
        asset.parent.mkdir(parents=True)
        asset.write_bytes(b'abc')
        self.file.write_text('- 12:33:41 用户：[文件 demo.pdf] 可看：spaces/me/raw/'+ref,'utf8')
        def count():
            return sum(x['linked_asset'] for x in inventory({'raw':str(self.raw)},self.root/'cache',['ai']))
        self.assertEqual(count(),1)
        asset.write_bytes(b'wrong')
        self.assertEqual(count(),0)

    def test_schedule(self):
        with patch.object(mac,'AGENTS',self.root),patch.object(mac,'HOME',self.root),patch.object(mac,'stop'),patch.object(mac,'start'),patch.object(mac,'loaded',return_value=True):
            mac.install()
            data=plistlib.loads(mac.plist(mac.JOB).read_bytes())
            self.assertEqual(data['StartInterval'],600)
            self.assertTrue(data['RunAtLoad'])
            self.assertEqual(data['ProgramArguments'][1:],['-m','team_portal.mac','sync'])

    def test_login(self):
        config=self.root/'device.json'
        with patch('team_portal.onboarding.require_terminal'),patch('team_portal.onboarding.configure',return_value='declined'),patch.multiple(mac,HOME=self.root,CONFIG=config,RAW=self.raw),patch.object(mac.sys,'platform','darwin'),patch.object(mac.os,'getuid',return_value=501,create=True),patch.object(mac.os,'umask'),patch.object(b,'enroll',return_value=dict(device='mac_abc',user_id='member',token='private',expected_instance='demo')),patch.object(mac,'keychain'),patch.object(mac,'request',side_effect=[{'instance':'demo'},{'user':{'id':'member'}}]),patch.object(mac,'install') as install,patch.object(mac,'retire') as retire,patch.object(mac,'report'),patch('builtins.input',side_effect=['member','','']),patch.object(mac.getpass,'getpass',return_value='fake'):
            mac.main('setup')
            install.assert_called_once()
            retire.assert_called_once()
            self.assertNotIn('token',json.loads(config.read_text()))

    def test_bridge(self):
        (self.root/'bridge.env').write_text('FEISHU_APP_ID=demo\nFEISHU_APP_SECRET=fake\nOWNER_OPEN_ID=owner','utf8')
        cfg=dict(enabled=True,verified=True,has_secret=True,app_id='demo',open_id='owner')
        actions=[]
        def api(path,body=None):
            if path=='/api/model':return {'has_key':True}
            if path.endswith('/config'):return cfg
            if body:actions.append('cloud')
            return dict(enabled='cloud' in actions,capabilities=list(b.REQUIRED_TOOLS),processing_receipt=True)
        b.migrate(self.root,api,actions.append)
        self.assertEqual(actions,['StopBridge','cloud'])
        cfg['open_id']='different'
        with self.assertRaises(b.SetupError):b.migrate(self.root,api,actions.append)
        self.assertEqual(actions,['StopBridge','cloud'])
