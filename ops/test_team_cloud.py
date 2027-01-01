import hashlib
import json
from pathlib import Path
import plistlib
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from team_portal import onboarding, notebook_mirror as nb, sync_client
from unittest import mock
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
        raw_env=patch.dict(mac.os.environ, {'AGENTOS_RAW':str(self.raw)})
        raw_env.start()
        self.addCleanup(raw_env.stop)
        with patch('team_portal.onboarding.require_terminal'),patch('team_portal.onboarding.configure',return_value='declined'),patch.multiple(mac,HOME=self.root,CONFIG=config,RAW=self.raw),patch.object(mac.sys,'platform','darwin'),patch.object(mac.os,'getuid',return_value=501,create=True),patch.object(mac.os,'umask'),patch.object(b,'enroll',return_value=dict(device='mac_abc',user_id='member',token='private',expected_instance='demo')),patch.object(mac,'keychain'),patch.object(mac,'request',side_effect=[{'instance':'demo'},{'user':{'id':'member'}}]),patch.object(mac,'install') as install,patch.object(mac,'retire') as retire,patch.object(mac,'report'),patch('builtins.input',side_effect=['member']),patch.object(mac.getpass,'getpass',return_value='fake'):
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


class TeamCloudEntry(unittest.TestCase):
    """Run the actual command dispatcher and consent flow with a private fixture."""
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        use = stack.enter_context
        self.root = Path(use(tempfile.TemporaryDirectory())).resolve()
        raw = self.root/'spaces/me/raw'
        (raw/'ai').mkdir(parents=True)
        (raw/'feishu').mkdir()
        (raw.parent/'kb').mkdir()
        self.home = self.root/'team-cloud'
        self.home.mkdir()
        p = dict(user_id='member', expected_instance='demo', device='mac_'+'e'*24,
                 sources=['ai','feishu'], roots={'raw':str(raw)}, state_dir=str(self.home))
        self.mirror = nb.home(p)
        self.state = self.mirror/'state.json'
        self.output = use(redirect_stdout(StringIO()))
        self.ask = use(mock.patch('builtins.input', side_effect=[]))
        use(mock.patch.object(onboarding, 'require_terminal'))
        self.cloud = dict(imported=None, enabled=False, updated=None, count=0)
        self.routes = {'/api/storage/health':{'instance':'demo'},
                  '/api/me':{'user':{'id':'member','role':'member'}},
                  '/api/sync/status':{'enabled':True}, '/api/personal-review':self.cloud,
                  '/api/model':{'has_key':True}}

        def request(profile, path, body=None):
            self.assertEqual(profile['user_id'], 'member')
            self.assertIsNone(body)
            self.assertIn(path, self.routes)
            return self.routes[path]

        self.api = mock.Mock(side_effect=request)
        use(mock.patch.object(onboarding, 'request', self.api))
        self.handoff = use(mock.patch.object(onboarding.tr, 'migrate', return_value=True))
        use(mock.patch.object(onboarding.tr, 'stop_local', side_effect=AssertionError))
        self.ops = {
            'documents':use(mock.patch.object(sync_client, 'configure_documents')),
            'backup':use(mock.patch.object(nb, 'configure_backup')),
            'bot':use(mock.patch.object(b, 'migrate')),
        }
        self.enroll = use(mock.patch.object(b, 'enroll', side_effect=AssertionError))
        use(mock.patch.object(mac, 'request', self.api))
        use(mock.patch.multiple(mac, HOME=self.home, CONFIG=self.home/'device.json', RAW=raw,
                                STATE=self.root, MARK=self.home/'bridge-cutover'))
        use(mock.patch.object(mac.sys, 'platform', 'darwin'))
        use(mock.patch.object(mac.os, 'getuid', return_value=501, create=True))
        use(mock.patch.object(mac.os, 'umask'))
        use(mock.patch.object(mac.getpass, 'getpass', side_effect=AssertionError))
        use(mock.patch.object(mac, 'keychain', return_value='fixture'))
        use(mock.patch.object(mac, 'report'))
        self.install = use(mock.patch.object(mac, 'install'))
        self.retire = use(mock.patch.object(mac, 'retire'))
        self.tasks = use(mock.patch.object(mac, 'task'))
        self.binding = mac.CONFIG
        p['archive'] = str(raw)
        self.bound = json.dumps(p).encode()

    def invoke(self, action='setup'):
        mac.main(action)

    def assert_no_tasks(self):
        self.install.assert_not_called()
        self.retire.assert_not_called()
        self.tasks.assert_not_called()

    def configured(self):
        self.binding.write_bytes(self.bound)
        self.cloud.update(imported=1, enabled=True)
        self.mirror.mkdir(parents=True)
        nb.save(self.state, dict(known={}, pushed={}, repo='fixture/keep'))

    def test_setup_preserves_existing_settings_without_prompts_or_bot_lookup(self):
        self.configured()
        mac.MARK.touch()
        before = self.state.read_bytes()
        self.invoke()
        self.assertIn('SETUP CONFIGURED', self.output.getvalue())
        self.ask.assert_not_called()
        self.assertEqual(self.state.read_bytes(), before)
        self.handoff.assert_not_called()
        self.enroll.assert_not_called()
        for op in self.ops.values():
            op.assert_not_called()

    def test_setup_only_prompts_for_handoff(self):
        self.binding.write_bytes(self.bound)
        self.ask.side_effect = ['Y']
        self.invoke()
        self.assertIn('SETUP CONFIGURED', self.output.getvalue())
        self.ask.assert_called_once()
        self.handoff.assert_called_once()
        self.assertTrue(self.state.is_file())
        for op in self.ops.values():
            op.assert_not_called()

    def test_sync_only_does_not_ask_about_other_services(self):
        self.binding.write_bytes(self.bound)
        self.ask.side_effect = ['N']
        self.invoke()
        self.assertIn('SYNC ONLY', self.output.getvalue())
        self.ask.assert_called_once()
        self.handoff.assert_not_called()
        self.assertFalse(self.state.exists())
        for op in self.ops.values():
            op.assert_not_called()

    def test_optional_commands_only_run_the_selected_action(self):
        self.configured()
        for action, selected in self.ops.items():
            with self.subTest(action=action):
                self.ask.side_effect = ['Y'] if action=='bot' else []
                self.invoke(action)
                selected.assert_called_once()
                if action=='backup':
                    selected.assert_called_with(self.mirror, self.state)
                for other, op in self.ops.items():
                    if other != action:
                        op.assert_not_called()
                selected.reset_mock()
                self.assertEqual(self.binding.read_bytes(), self.bound)
                self.assert_no_tasks()
        self.ask.assert_called_once()
        self.handoff.assert_not_called()
        self.enroll.assert_not_called()
        self.assertTrue(all(call.args[1] in ('/api/storage/health', '/api/me') for call in self.api.call_args_list))

    def test_unbound_optional_commands_cannot_create_a_binding(self):
        for action in self.ops:
            with self.subTest(action=action):
                with self.assertRaises((b.SetupError, SystemExit)) as raised:
                    self.invoke(action)
                if isinstance(raised.exception, SystemExit):
                    self.assertTrue(raised.exception.code)
                self.assertFalse(self.binding.exists())
                self.assert_no_tasks()
        self.api.assert_not_called()
        self.ask.assert_not_called()
        self.enroll.assert_not_called()
        for op in self.ops.values():
            op.assert_not_called()

    def test_bot_already_enabled_never_restarts_migration(self):
        self.configured()
        mac.MARK.touch()
        self.routes['/api/feishu/agent'] = dict(
            enabled=True, capabilities=sorted(b.REQUIRED_TOOLS), processing_receipt=True)
        self.invoke('bot')
        self.ask.assert_not_called()
        self.ops['bot'].assert_not_called()
        self.assert_no_tasks()

    def test_bot_decline_keeps_existing_settings(self):
        self.configured()
        self.ask.side_effect = ['']
        self.invoke('bot')
        self.ask.assert_called_once()
        self.ops['bot'].assert_not_called()
        self.assert_no_tasks()
