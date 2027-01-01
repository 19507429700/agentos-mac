"""Exercise real dual Git repositories and the launchd plist adapter in isolation."""
import json
import os
from pathlib import Path
import plistlib
import platform
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import mac_runtime as rt


class MacInstall(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name).resolve()
        self.repo=self.home/'My AgentOS'
        self.runtime=self.home/'run copy'
        self.state=self.home/'.agentos'
        self.state.mkdir()
        self.raw=self.runtime/'spaces/me/raw'
        self.env=patch.dict(os.environ,dict(GIT_CONFIG_GLOBAL=str(self.home/'gitconfig'),
            GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file',GIT_AUTHOR_NAME='fixture',
            GIT_AUTHOR_EMAIL='fixture@localhost',GIT_COMMITTER_NAME='fixture',
            GIT_COMMITTER_EMAIL='fixture@localhost',HOME=str(self.home)))
        self.env.start()
        self.addCleanup(self.env.stop)
        fake=patch.object(rt,'GIT',shutil.which('git'))
        fake.start()
        self.addCleanup(fake.stop)
        self.repo.mkdir()
        rt.git(self.repo,'init','-q','-b','main')
        self.kb=Path('spaces/me/kb')
        (self.repo/self.kb).mkdir(parents=True)
        self.commit(self.repo,self.kb/'profile.md','first')
        rt.git(self.home,'clone','-q',str(self.repo),str(self.runtime))
        if os.name=='nt':
            rt.git(self.runtime,'config','remote.origin.url',str(self.repo))
        self.raw.mkdir(parents=True)
        (self.raw/'keep').write_bytes(b'archive')
        self.pull_count=0

    def commit(self,repo,path,value):
        (repo/path).write_text(value,encoding='utf8')
        rt.git(repo,'add','--',str(path))
        rt.git(repo,'commit','-qm','fixture')
        return rt.git(repo,'rev-parse','HEAD')

    def pull(self):
        self.pull_count+=1
        rt.git(self.runtime,'pull','--ff-only')

    def test_runtime_document_allowlist_and_program_rejection(self):
        base=rt.git(self.runtime,'rev-parse','HEAD')
        for name in ('.gitkeep', '文档.DOCX', 'data.JsOn', '图.sVg', 'local.PDF'):
            (self.runtime/self.kb/name).write_bytes(b'fixture')
        rt.git(self.runtime,'add','--',str(self.kb))
        rt.git(self.runtime,'commit','-qm','documents')
        self.assertEqual(len(rt.note_changes(self.runtime,base,'HEAD')),5)
        self.commit(self.runtime,self.kb/'fake.pdf.sh','script')
        with self.assertRaises(rt.NotReady):
            rt.note_changes(self.runtime,base,'HEAD')

    def test_real_divergence_recovered_and_second_run_idempotent(self):
        note=self.commit(self.runtime,self.kb/'profile.md','new private note')
        old=self.commit(self.repo,'new_program.py','print(1)')
        for _ in range(2):
            rt.advance_runtime(self.repo,self.runtime,pull=self.pull)
        self.assertEqual(self.pull_count,1)
        self.assertEqual((self.raw/'keep').read_bytes(),b'archive')
        self.assertEqual((self.runtime/'new_program.py').read_text(),'print(1)')
        self.assertEqual((self.repo/self.kb/'profile.md').read_text(),'new private note')
        for sha in (note,old):
            rt.git(self.runtime,'merge-base','--is-ancestor',sha,'HEAD')

    def test_conflict_keeps_both_copies(self):
        a=self.commit(self.repo,self.kb/'profile.md','private one')
        b=self.commit(self.runtime,self.kb/'profile.md','private two')
        with self.assertRaises(rt.NotReady):
            rt.advance_runtime(self.repo,self.runtime,pull=self.pull)
        self.assertEqual((a,b),tuple(rt.git(repo,'rev-parse','HEAD') for repo in (self.repo,self.runtime)))
        self.assertFalse(self.pull_count)

    def test_runtime_script_never_imported(self):
        self.commit(self.runtime,'script.sh','exit 1')
        with self.assertRaises(rt.NotReady):
            rt.advance_runtime(self.repo,self.runtime,pull=self.pull)
        self.assertFalse((self.repo/'script.sh').exists())

    def test_wrong_remote_and_copy_are_not_accepted(self):
        rt.git(self.runtime,'remote','set-url','origin',str(self.home/'wrong'))
        with self.assertRaises(rt.NotReady):
            rt.advance_runtime(self.repo,self.runtime,pull=self.pull)
        self.assertFalse(self.pull_count)

    def test_legacy_empty_then_missing_bound_archive(self):
        self.assertEqual(rt.raw_dir(self.repo,self.state,self.runtime),self.raw)
        conf=self.state/'team-cloud/device.json'
        conf.parent.mkdir()
        conf.write_text(json.dumps({'archive':str(self.repo/'spaces/me/raw')}))
        with self.assertRaises(rt.NotReady):
            rt.raw_dir(self.repo,self.state,self.runtime)

    def test_bridge_is_checked_without_restarting_or_changing_global_python(self):
        plist=self.home/'Library/LaunchAgents/com.agentos.bridge.plist'
        plist.parent.mkdir(parents=True)
        venv=self.home/'.agentos/venv'
        python=venv/'bin/python'
        python.parent.mkdir(parents=True)
        python.touch()
        (venv/'pyvenv.cfg').touch()
        uv=self.home/'.local/bin/uv'
        uv.parent.mkdir(parents=True)
        uv.touch()
        uv.chmod(0o700)
        plist.write_bytes(plistlib.dumps(dict(ProgramArguments=[str(python),str(self.repo/'ops/bridge/bridge.py')])))
        calls=[]
        def run(args,**kw):
            calls.append(args)
            missing='lark_oapi' in str(args[-1]) and not any(x[0]==uv for x in calls)
            return subprocess.CompletedProcess(args,int(missing),b'')
        with patch.object(rt.os,'getuid',return_value=1500,create=True):
            with self.assertRaises(rt.NotReady):rt.bridge_runtime(self.repo,self.home,check=True,runner=run)
            self.assertFalse(any(x[0]==uv for x in calls))
            rt.bridge_runtime(self.repo,self.home,runner=run)
            rt.bridge_runtime(self.repo,self.home,runner=run)
            self.assertEqual(len([x for x in calls if x[0]==uv and python in x]),1)
            for cmd in calls:
                if cmd[0]=='/bin/launchctl':self.assertIn(cmd[1],('print','print-disabled'))

    def test_one_agent_only_paused_and_conflict_preserved(self):
        target=self.home/'Library/LaunchAgents'/(rt.LABEL+'.plist')
        src=rt.ROOT/'ops/launchd'/target.name
        copy=self.repo/'ops/launchd'/target.name
        copy.parent.mkdir(parents=True)
        shutil.copyfile(src,copy)
        boots=[]
        disabled=False
        def ctl(args,fail=True):
            self.assertEqual(args[0],'/bin/launchctl')
            if args[1]=='print-disabled':
                return subprocess.CompletedProcess(args,0,b'"com.agentos.collect-ai" => disabled' if disabled else b'')
            if args[1]=='print':
                return subprocess.CompletedProcess(args,0 if boots else 113,
                    (str(target)+' '+str(self.repo/'ops/collect_ai_chats.py')).encode())
            self.assertEqual(args[1],'bootstrap')
            self.assertEqual(Path(args[-1]),target)
            boots.append(True)
            return subprocess.CompletedProcess(args,0,b'')
        with patch.object(rt.os,'getuid',return_value=1500,create=True):
            def run(check=False):
                return rt.launch_job(self.repo,self.home,self.raw,runner=ctl,check=check)
            with self.assertRaises(rt.NotReady): run(True)
            self.assertFalse(target.exists())
            disabled=True
            self.assertFalse(run())
            self.assertFalse(target.exists())
            disabled=False
            self.assertTrue(run())
            orig=target.read_bytes()
            self.assertTrue(run())
            self.assertTrue(run(True))
            self.assertEqual(len(boots),1)
            self.assertTrue((self.raw/'ai').is_dir())
            self.assertEqual(orig,target.read_bytes())
            task=plistlib.loads(orig)
            self.assertEqual(task['StartInterval'],600)
            self.assertEqual(task['EnvironmentVariables']['AGENTOS_RAW'],str(self.raw))
            task['StartInterval']=3600
            target.write_bytes(plistlib.dumps(task))
            with self.assertRaises(rt.NotReady):run()
            self.assertEqual(plistlib.loads(target.read_bytes())['StartInterval'],3600)
