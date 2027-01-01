"""Existing macOS installation. Run in the logged-in member's launchd domain."""
import ctypes as c
import getpass
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from . import binding as b
from .sync_client import run, request, SyncBusy

STATE=Path.home()/'.agentos'
HOME=STATE/'team-cloud'
CONFIG=HOME/'device.json'
MARK=HOME/'bridge-cutover'
b.MARK=MARK
LEGACY=Path('/Users/agentos/agentos/spaces/me/raw')
RAW=Path(__file__).resolve().parents[2]/'spaces/me/raw'

def archive(config=None):
    # Existing installations always used LEGACY. Never silently bind a different tree.
    if config is not None:
        return Path(config.get('archive') or LEGACY)
    if os.environ.get('AGENTOS_RAW'):return Path(os.environ['AGENTOS_RAW']).expanduser()
    candidates=[r for r in (RAW,LEGACY) if any((r/k).is_dir() for k in b.OPTIONS)]
    if len(candidates)>1 and not RAW.samefile(LEGACY):
        print('发现两个归档，请确认本人采集位置。1',RAW,' 2',LEGACY)
        answer=input('选择 1 或 2，回车取消 ').strip()
        if answer not in ('1','2'):raise b.SetupError('已取消，未绑定。')
        return candidates[int(answer)-1]
    return candidates[0] if candidates else RAW
AGENTS=Path.home()/'Library/LaunchAgents'
JOB='com.agentos.member-sync'
BRIDGE='com.agentos.bridge'
OLD='com.agentos.team-chat'

def keychain(device,token=None):
    # Keep tokens out of argv, plist and the source checkout.
    lib=c.CDLL('/System/Library/Frameworks/Security.framework/Security')
    svc=b'cn.bitflows.team.agentos'
    account=device.encode()
    args=(None,len(svc),svc,len(account),account)
    if token is not None:
        raw=token.encode()
        status=lib.SecKeychainAddGenericPassword(*args,len(raw),raw,None)
        if status:raise b.SetupError('写入登录钥匙串失败，请确认钥匙串已解锁。')
        return
    size=c.c_uint32()
    data=c.c_void_p()
    status=lib.SecKeychainFindGenericPassword(*args,c.byref(size),c.byref(data),None)
    if status:raise b.SetupError('无法读取登录钥匙串，请解锁后重新运行。')
    try:return c.string_at(data,size.value).decode()
    finally:lib.SecKeychainItemFreeContent(None,data)

def atomic(path,data):
    tmp=path.with_suffix('.new')
    tmp.write_bytes(data)
    tmp.replace(path)

def plist(label):
    return AGENTS/(label+'.plist')

def domain():
    return 'gui/'+str(os.getuid())

def ctl(*args,check=True):
    return subprocess.run(['/bin/launchctl',*args],check=check,capture_output=True,timeout=25)

def loaded(label):
    return ctl('print',domain()+'/'+label,check=False).returncode==0

def stop(label):
    target=domain()+'/'+label
    ctl('disable',target)
    if loaded(label):ctl('bootout',target)
    if loaded(label):raise b.SetupError('本机任务仍在运行，已停止切换。')

def start(label):
    ctl('enable',domain()+'/'+label)
    if not loaded(label):ctl('bootstrap',domain(),str(plist(label)))

def task(action):
    if action=='StopBridge':
        if not MARK.exists():atomic(MARK,b'1' if loaded(BRIDGE) else b'0')
        stop(BRIDGE)
    elif action=='RestoreBridge' and MARK.exists():
        if MARK.read_bytes()==b'1':start(BRIDGE)
        MARK.unlink()

def retire():
    path=STATE/'team-sharing.json'
    if path.exists():
        cfg=json.loads(path.read_text('utf8'))
        if cfg.get('enabled'):
            cfg['enabled']=False
            atomic(path,json.dumps(cfg,ensure_ascii=False).encode())
    stop(OLD)

def install():
    AGENTS.mkdir(parents=True,exist_ok=True)
    config=dict(Label=JOB,ProgramArguments=[sys.executable,'-m','team_portal.mac','sync'],
                WorkingDirectory=str(Path(__file__).resolve().parents[1]),
                StartInterval=600,RunAtLoad=True,ProcessType='Background',
                StandardOutPath=str(HOME/'sync.log'),StandardErrorPath=str(HOME/'error.log'))
    stop(JOB)
    atomic(plist(JOB),plistlib.dumps(config))
    start(JOB)
    if not loaded(JOB):raise b.SetupError('定时同步任务没有加载。')

def report(p,status,failed=0):
    def state(label):
        return 'enabled' if loaded(label) else ('disabled' if plist(label).exists() else 'absent')
    b.report(p,status,failed,dict(scheduler=state(JOB),bridge=state(BRIDGE),sharing=state(OLD)))

def main(action):
    if sys.platform!='darwin' or os.getuid()==0:raise b.SetupError('请用 Mac 当前登录账号执行，不要使用 sudo。')
    from . import onboarding
    if action=='setup' or action in onboarding.OPTIONAL:onboarding.require_terminal()
    os.umask(0o077)
    if action!='check':HOME.mkdir(parents=True,exist_ok=True,mode=0o700)
    if action=='status':
        print('本机绑定',CONFIG.is_file(),'同步任务',loaded(JOB),'旧互查运行',loaded(OLD),'本机飞书运行',loaded(BRIDGE))
        result=HOME/'last-result.json'
        if result.exists():print(result.read_text('utf8'))
        return
    if action=='pause':
        stop(JOB)
        print('已暂停本机定时同步。')
        return
    if action not in ('setup','sync','local','check',*onboarding.OPTIONAL):raise b.SetupError('支持 setup / sync / status / pause / local / check / documents / backup / bot')
    if CONFIG.exists():
        p=json.loads(CONFIG.read_text('utf8'))
        p['token']=keychain(p['device'])
        raw=b.system_path(archive(p))
        if action=='setup' and (not raw.is_dir() or any(not (raw/k).is_dir() for k in p['sources'])):
            new=b.system_path(archive())
            print('原归档不可用。请确认本人网站账号、原目录、新目录',p['user_id'],raw,new)
            if input('确认迁移同一人的归档请输入 YES，回车取消 ').strip()!='YES':raise b.SetupError('未变更原绑定')
            b.validate(new,p['sources'])
            if not all((new/k).is_dir() for k in p['sources']):raise b.SetupError('原授权来源不齐全')
            raw=new
            p['archive']=str(raw)
            atomic(CONFIG,json.dumps({k:v for k,v in p.items() if k!='token'}).encode())
    elif action=='setup':
        raw=b.system_path(archive())
        sources=sorted(k for k in b.OPTIONS if (raw/k).is_dir() and not b.linked_path(raw/k))
        if not sources:raise b.SetupError('没有找到可读归档，请核对采集目录 '+str(raw)+' 。')
        b.validate(raw,sources)
        print(b.SITE,raw,sources)
        print('登录即绑定。将每10分钟上传上述来源已有和新增的本人授权会话及匹配附件，请核对网站共享范围，3.2.0 起默认固定版本，仅持续共享会跟随新消息。停用本机旧互查。')
        print('长期个人接口凭据存入登录钥匙串，可管理本人同步、复盘、分类与飞书配置，改密码不会撤销。')
        uid=input('本人网站成员账号（回车退出） ').strip()
        if not uid:raise b.SetupError('未绑定，尚未接入。')
        p=b.enroll(uid,getpass.getpass('网站密码（不显示） '))
        p['sources']=sources
        p['archive']=str(raw)
        keychain(p['device'],p['token'])
        atomic(CONFIG,json.dumps({k:v for k,v in p.items() if k!='token'}).encode())
    elif action=='check':
        print('CHECK INCOMPLETE  本机未绑定，请本人运行 Team-Cloud。')
        raise SystemExit(2)
    else:raise b.SetupError('请先执行首次接入。')
    p.update(url=b.SITE,roots={'raw':str(raw)},state_dir=str(HOME),include_files=False)
    def api(path,body=None):return request(p,path,body)
    if action=='sync':
        try:
            p['_bound_archive']=True
            result=run(p,client_updates=True)
        except SyncBusy:return
        except Exception:
            report(p,'failed',1)
            raise
        n=result.get('failed',0)
        report(p,'paused' if result.get('paused') else 'failed' if n else 'ok',n)
        return
    if api('/api/storage/health')['instance']!=p['expected_instance'] or api('/api/me')['user']['id']!=p['user_id']:
        raise b.SetupError('网站实例或成员不一致，未修改本机任务。')
    if action=='check':
        raise SystemExit(onboarding.command_check(p,'enabled' if loaded(JOB) else 'absent'))
    print('当前成员',p['user_id'])
    if action in onboarding.OPTIONAL:
        if action=='bot' and MARK.exists():
            agent=api('/api/feishu/agent')
            if agent['enabled']:
                b.check_tools(agent)
                print('云端飞书问答已开启，保留原配置。')
                return
        return onboarding.optional(p,action,lambda: b.migrate(STATE,api,task))
    if action=='local':
        if not MARK.exists():raise b.SetupError('无本机迁移记录。')
        cfg=b.bot_fields(STATE/'bridge.env')
        cloud=api('/api/feishu/config')
        if any(cfg[k]!=cloud.get(k) for k in ('app_id','open_id')):raise b.SetupError('绑定身份不匹配。')
        api('/api/feishu/agent',dict(enabled=False))
        if api('/api/feishu/agent')['enabled']:raise b.SetupError('未确认云端停用。')
        task('RestoreBridge')
        print('云端已关闭。本机飞书运行',loaded(BRIDGE))
        return
    result=onboarding.configure(p)
    install()
    retire()
    print('已启动定时同步，请在网站确认首次上传结果。本机旧互查已停用。')
    try:
        onboarding.finish(result)
    finally:report(p,'status')

if __name__=='__main__':
    try:main(sys.argv[1] if len(sys.argv)>1 else 'setup')
    except (EOFError,KeyboardInterrupt):
        print('交互中断，请运行 Team-Cloud check 核对。')
        sys.exit(2)
    except (b.SetupError,b.EnrollmentError,RuntimeError) as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as exc:
        print('未完成，请检查归档权限、网络与登录任务。',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
