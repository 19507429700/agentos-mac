"""macOS member-side verification. Never push, read secrets, or start a chat collection."""
from __future__ import annotations
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess as sp
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path('/Users/agentos/agentos')
LABEL = 'com.agentos.collect-ai'
GIT = '/usr/bin/git'
PY = '/usr/bin/python3'


class NotReady(RuntimeError):
    pass


def execute(args, *, fail=True, local=False, timeout=40):
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_MERGE_AUTOEDIT='no')
    if local:
        # The validated on-disk clone is the only source here. No network transport.
        env['GIT_ALLOW_PROTOCOL'] = 'file'
    p = sp.run([str(x) for x in args], timeout=timeout, capture_output=True,
               stdin=sp.DEVNULL, env=env)
    if fail and p.returncode:
        raise NotReady('本机操作未通过，请核对运行副本、备份分支和原安装权限。')
    return p


def git(repo, *args):
    cmd = [GIT, '-c', 'safe.directory='+str(repo), '-c', 'core.hooksPath=/dev/null',
           '-c','core.fsmonitor=false','-C',repo,*args]
    return execute(cmd, local=True).stdout.decode('utf8').rstrip('\n')


def real_path(path):
    if not path.is_absolute() or '..' in path.parts or path.resolve() != path:
        raise NotReady('目录含链接或路径无效，保留原文件。')


def triage(repo):
    if not (repo/'.git').is_dir() or (repo/'.git').is_symlink():
        raise NotReady('运行副本不是既有 Git 目录，停止自动处理。')
    for f in ('MERGE_HEAD','rebase-apply','rebase-merge','sequencer','CHERRY_PICK_HEAD',
              'REVERT_HEAD','index.lock','MERGE_AUTOSTASH','REBASE_HEAD'):
        if (repo/'.git'/f).exists():
            raise NotReady('还有未完成的 Git 操作，请保留现场。')
    if git(repo, 'diff', '--cached', '--name-only', '--no-ext-diff', '-z', 'HEAD'):
        raise NotReady('仍有暂存或冲突，保留两个目录。')


def validate_copy(repo, runtime):
    for directory in (repo,runtime):
        real_path(directory)
        triage(directory)
    branch = git(repo,'symbolic-ref','--short','HEAD')
    if not branch or branch != git(runtime,'symbolic-ref','--short','HEAD'):
        raise NotReady('运行副本与本机分支不同，不自动切换。')
    origin = git(runtime,'config','--local','--get','remote.origin.url')
    if (origin != str(repo) or git(runtime,'remote','get-url','origin') != str(repo)
            or git(runtime,'config','--get','branch.'+branch+'.remote') != 'origin'
            or git(runtime,'config','--get','branch.'+branch+'.merge') != 'refs/heads/'+branch):
        raise NotReady('运行副本未跟踪当前本机目录，保留原配置。')
    return branch


def note_changes(repo,*revisions):
    diff=git(repo,'diff','--raw','--no-ext-diff','--no-renames','--ignore-submodules=none',
             '-z',*revisions,'--')
    fields=diff.split('\0')
    names=set()
    for i in range(0,len(fields)-1,2):
        modes=fields[i].split()[:2]
        path=fields[i+1]
        if (modes not in ([':100644','100644'],[':000000','100644'],[':100644','000000'])
                or not re.fullmatch(r'spaces/me/kb/(?:[^/]+/)*(?:[^/]+[.]'
                                    r'(?ai:md|txt|csv|json|pdf|doc|docx|xls|xlsx|ppt|pptx|png|jpg|jpeg|gif|webp|svg)|[.]gitkeep)',path)):
            raise NotReady('存在知识库白名单以外的改动，停止自动合并。')
        names.add(unicodedata.normalize('NFC',path).casefold())
    return names


def advance_runtime(repo=ROOT,runtime=RUNTIME, *, check=False, pull=None):
    """Bring *only* nonoverlapping, ordinary notes back before fast-forwarding."""
    branch = validate_copy(repo,runtime)
    member = git(repo,'rev-parse','HEAD')
    other = git(runtime,'rev-parse','HEAD')
    if check:
        if member != other:
            raise NotReady('Mac 运行副本尚未跟上本机目录，请先更新。')
        note_changes(runtime)
        return
    local_dirty=note_changes(repo)
    note_changes(runtime)
    if member!=other:
        git(repo,'fetch','--no-write-fetch-head','--no-tags','--no-recurse-submodules',
            str(runtime),'refs/heads/'+branch)
        ancestor=git(repo,'merge-base','--all',member,other)
        if not re.fullmatch('[0-9a-f]{40}',ancestor):
            raise NotReady('无法确认唯一共同版本。')
        if ancestor!=other:
            incoming=note_changes(repo,ancestor,other)
            protected=git(repo,'diff','--name-only','--no-renames','--no-ext-diff','-z',
                          ancestor,member,'--','spaces/me/kb').split('\0')
            occupied=local_dirty|{unicodedata.normalize('NFC',p).casefold() for p in protected}
            if incoming & occupied:
                raise NotReady('两边均改动了同一份笔记，请先核对，未强制覆盖。')
            for name in git(repo,'diff','--name-only','-z','--diff-filter=A','--no-renames',
                            ancestor,other,'--').split('\0'):
                if name:
                    dest=repo/name
                    real_path(dest)
                    if dest.exists() or dest.is_symlink():
                        raise NotReady('已有同名未跟踪笔记，不自动合并。')
            if git(repo,'rev-parse','HEAD')!=member or git(runtime,'rev-parse','HEAD')!=other:
                raise NotReady('备份正在更新，请稍后重试。')
            git(repo,'-c','user.name=AgentOS','-c','user.email=agentos@localhost',
                'merge','--ff','--no-edit','--no-autostash','--no-overwrite-ignore',other)
            member=git(repo,'rev-parse','HEAD')
        if member!=other:
            for name in git(repo,'diff','--name-only','-z','--diff-filter=A','--no-renames',
                            other,member,'--').split('\0'):
                if name:
                    dest=runtime/name
                    real_path(dest)
                    if dest.exists() or dest.is_symlink():
                        raise NotReady('运行副本有同名文件，已保留。')
            if pull is not None:
                pull()
            else:
                if runtime!=RUNTIME or repo!=ROOT:
                    raise NotReady('不支持的运行副本。')
                # Only the fixed operation already provisioned by bootstrap-mac.sh.
                execute(['/usr/bin/sudo','-n','-H','-u','agentos',GIT,'-C',RUNTIME,'pull','--ff-only'])
    if git(runtime,'rev-parse','HEAD')!=git(repo,'rev-parse','HEAD'):
        raise NotReady('未能确认运行副本已更新。')
    note_changes(runtime)


def raw_dir(repo, state, runtime):
    home_raw=repo/'spaces/me/raw'
    legacy=runtime/'spaces/me/raw'
    config=state/'team-cloud/device.json'
    if config.exists():
        real_path(config)
        cfg=json.loads(config.read_text('utf8'))
        raw=Path(cfg.get('archive') or legacy)
        if raw not in (home_raw,legacy) or not raw.is_dir():
            raise NotReady('原接入归档路径需本人核实，不自动切换。')
        if 'ai' not in cfg.get('sources',()):
            print('AI LOCAL ONLY  已保留该设备原同步范围，AI 未获准上传。')
    else:
        candidates=[p for p in (home_raw, legacy) if any((p/k).is_dir() for k in ('ai','wechat','feishu'))]
        if len(candidates)>1:
            raise NotReady('两处均有归档，请本人确认，不自动合并原文。')
        raw=candidates[0] if candidates else legacy if runtime.exists() else home_raw
    real_path(raw/'ai')
    return raw


def launch_job(repo,home,raw,*,check=False,runner=execute):
    uid=str(os.getuid())
    gui='gui/'+uid
    agents=home/'Library/LaunchAgents'
    target=agents/(LABEL+'.plist')
    real_path(target)
    def ctl(*args,fail=True):
        return runner(['/bin/launchctl',*args],fail=fail)
    disabled=ctl('print-disabled',gui).stdout.decode('utf8')
    if re.search(r'"com\.agentos\.collect-ai"\s*=>\s*(?:true|disabled)',disabled):
        return False
    expected=plistlib.loads((repo/'ops/launchd'/target.name).read_bytes())
    expected['ProgramArguments']=[s.replace('__REPO__',str(repo)) for s in expected['ProgramArguments']]
    for k in ('StandardOutPath','StandardErrorPath'):
        expected[k]=expected[k].replace('__HOME__',str(home))
    expected['EnvironmentVariables']['AGENTOS_RAW']=str(raw)
    def loaded():
        status = ctl('print',gui+'/'+LABEL,fail=False)
        if status.returncode:
            return False
        text=status.stdout.decode('utf8')
        if str(repo/'ops/collect_ai_chats.py') not in text or str(target) not in text:
            raise NotReady('内存中已有其他目录的采集程序。')
        return True
    active=loaded()
    if target.exists():
        old=plistlib.loads(target.read_bytes())
        if old.get('Disabled') is True:
            return False
        prior=old.get('EnvironmentVariables',{}).get('AGENTOS_RAW',str(RUNTIME/'spaces/me/raw'))
        if (not all(old.get(k)==expected.get(k) for k in ('Label','ProgramArguments','StartInterval'))
                or prior!=str(raw)):
            raise NotReady('原采集任务指向不同的目录或时间，未覆盖。')
    elif active or check:
        raise NotReady('原采集任务文件缺失，请核对。')
    if not check:
        (raw/'ai').mkdir(parents=True,exist_ok=True)
        (home/'.agentos/logs').mkdir(exist_ok=True,parents=True)
        if not target.exists():
            agents.mkdir(mode=0o700,parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=agents,delete=False) as handle:
                handle.write(plistlib.dumps(expected))
            try:
                os.link(handle.name,target)
            finally:
                os.unlink(handle.name)
        if not active:
            ctl('bootstrap',gui,str(target))
            active=loaded()
    if not active:
        raise NotReady('无法核实 AI 采集任务。')
    return True


def bridge_runtime(repo, home, *, check=False, runner=execute):
    # The optional bot has its own uv environment. Keep it separate from the
    # system-Python collector, respect a disabled job and never kill live work.
    plist=home/'Library/LaunchAgents/com.agentos.bridge.plist'
    if not plist.exists():
        return
    real_path(plist)
    data=plistlib.loads(plist.read_bytes())
    gui='gui/'+str(os.getuid())
    disabled=runner(['/bin/launchctl','print-disabled',gui]).stdout.decode('utf8')
    if data.get('Disabled') is True or re.search(r'"com\.agentos\.bridge"\s*=>\s*(?:true|disabled)',disabled):
        return
    venv=home/'.agentos/venv'
    real_path(venv)
    interpreter=venv/'bin/python'
    args=data.get('ProgramArguments',[])
    if str(interpreter) not in args or str(repo/'ops/bridge/bridge.py') not in args:
        print('BRIDGE CUSTOM  现有机器人指向其他目录，未修改。')
        return
    if not (venv/'pyvenv.cfg').is_file() or not interpreter.is_file():
        raise NotReady('原机器人专用环境缺失，请核对。不会安装到系统 Python。')
    probe=[interpreter,'-I','-B','-c','import sys;assert sys.prefix!=sys.base_prefix;import lark_oapi']
    if runner(probe,fail=False,timeout=75).returncode:
        if check:
            raise NotReady('机器人依赖未就绪，请运行 Team-Update。')
        runner([interpreter,'-I','-B','-c','import sys;sys.exit(int(sys.prefix==sys.base_prefix))'])
        uv=next((p for p in (home/'.local/bin/uv',Path('/opt/homebrew/bin/uv'),
                             Path('/usr/local/bin/uv')) if p.is_file() and os.access(p,os.X_OK)),None)
        if not uv:
            raise NotReady('原本机机器人缺少 uv，请先核对原专用环境。')
        runner([uv,'pip','install','--python',interpreter,'--only-binary',':all:',
                'lark-oapi>=1.4,<2'],timeout=140)
        runner(probe,timeout=75)
    if not check and not runner(['/bin/launchctl','print',gui+'/com.agentos.bridge'],fail=False).returncode:
        print('BRIDGE RUNNING  保留运行中的本机机器人。若需加载新代码，等任务完成后注销并重新登录。采集不依赖这一步。')


def main(action):
    if sys.platform!='darwin' or os.getuid()==0:
        raise NotReady('请用原 Mac 登录账号运行。')
    state=Path.home()/'.agentos'
    real_path(state)
    if not state.is_dir():
        raise NotReady('未找到原本机环境。请核对安装，不会自动切换用户。')
    if action=='backup-preflight':
        advance_runtime()
        return
    if action not in ('update','setup','check'):
        raise NotReady('参数无效。')
    check=action=='check'
    if RUNTIME.exists() or RUNTIME.is_symlink():
        advance_runtime(check=check)
        print('RUNTIME READY  Mac 运行副本已核实。')
    bridge_runtime(ROOT,Path.home(),check=check)
    raw=raw_dir(ROOT,state,RUNTIME)
    settings=state/'ai_chats.json'
    if settings.exists():
        real_path(settings)
        enabled=json.loads(settings.read_text('utf-8-sig')).get('enabled',True)
        if not isinstance(enabled,bool):
            raise NotReady('AI 采集配置格式不正确。')
        if not enabled:
            print('AI PAUSED  保留已暂停的 AI 采集。')
            return
    execute([PY,'-I','-B','-c','import sys;sys.path.insert(0,sys.argv[1]);import collect_ai_chats,team_portal.sync_client',ROOT/'ops'])
    ready=launch_job(ROOT,Path.home(),raw,check=check)
    print('AI READY  已核实程序和 10 分钟采集任务，实际采集请看日志。' if ready else 'AI PAUSED  保留已暂停的任务。')


if __name__=='__main__':
    try:
        main(sys.argv[1])
    except (NotReady,OSError,ValueError,IndexError,AttributeError,TypeError,sp.SubprocessError,plistlib.InvalidFileException) as e:
        print(str(e) if isinstance(e,NotReady) else '未能核对 Mac 运行副本或任务，保留原配置。')
        sys.exit(4)
