"""macOS team client. Explicit enrollment, no SSH or server credentials."""
import getpass
import http.cookiejar
import json
import os
import secrets
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor, ProxyHandler
from .sync_client import NoRedirect, run, SyncBusy, linked_path

SITE = 'https://team.bitflows.cn'
OPTIONS = {'ai', 'wechat', 'feishu'}


class EnrollmentError(RuntimeError):
    pass


def explain_http(path, error):
    stages = {'/api/storage/health':'检查网站','/api/login':'网站登录',
              '/api/me':'核对登录身份','/api/token':'申请同步凭据'}
    try:
        with error:
            data = json.loads(error.read(2048))
        reason = data.get('error') if isinstance(data, dict) else None
    except (ValueError, OSError):
        reason = None
    hint = '请把这行错误发给管理员，不要发送密码。'
    if path == '/api/login' and reason == '账号或密码错误':
        hint = '账号或密码错误。请用当前网站密码，检查输入法、大小写和粘贴空格。'
    elif error.code == 429:
        hint = '请求过于频繁，请等一分钟再试。'
    elif reason in ('请先登录','会话校验失败，请刷新'):
        hint = '登录会话校验失败。请检查电脑时间和网站入口。'
    elif reason in ('重复请求头','需要 HTTPS','来源不允许','缺少网页来源','未配置的代理来源'):
        hint = '请求来源校验失败，请管理员检查网站入口配置。'
    return f"{stages.get(path,'网站请求')}未完成（HTTP {error.code}）。{hint}"


def enroll(uid, password, opener=None):
    client = opener or build_opener(ProxyHandler({}), NoRedirect(),
                                    HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(path, body=None, csrf=''):
        data = None if body is None else json.dumps(body).encode()
        req = Request(SITE + path, data, {'Content-Type':'application/json',
                      'Origin':SITE, 'X-CSRF-Token':csrf})
        try:
            with client.open(req, timeout=20) as response:
                return json.load(response)
        except HTTPError as error:
            if path == '/api/logout':
                raise
            raise EnrollmentError(explain_http(path,error)) from None
    h = call('/api/storage/health')
    if (h.get('service') != 'agentos-portal' or h.get('mode') != 'cloud'
            or not h.get('https_entry') or not h.get('instance')):
        raise ValueError('无法确认团队 HTTPS 入口。')
    # A device token changes the next local Feishu round. Prove server support
    # before submitting the password or creating a token. Never delete a binding.
    from .onboarding import needs_feishu_budget
    if needs_feishu_budget() and h.get('feishu_device_budget') is not True:
        raise EnrollmentError('网站尚未确认飞书设备额度权限。为保留本机采集，暂不接入。请管理员先核对网站补丁，无需重填密钥。')
    csrf = call('/api/login', {'id':uid, 'password':password})['csrf']
    try:
        user = call('/api/me')['user']
        if user['id'] != uid or user['role'] not in ('member','admin'):
            raise ValueError('请使用本人账号。')
        if h.get('personal_device'):
            key = call('/api/token', {'scope':'personal-device'}, csrf)['token']
            if not key.startswith('device_'):raise ValueError('未获得个人设备凭据')
        elif user['role']=='member':
            print('旧网站凭据权限不限上传，请尽快升级网站。')
            key = call('/api/token', {}, csrf)['token']
        else:
            raise ValueError('管理员设备接入需要先升级网站至 3.0.2')
        return {'user_id':uid,'token':key,'expected_instance':h['instance'],
                'device':'mac_'+secrets.token_hex(12)}
    finally:
        try:
            call('/api/logout', {}, csrf)
        except OSError:
            pass


def system_path(root):
    # macOS aliases /var and /tmp. Never resolve links inside a user's archive.
    if root.anchor=='/' and len(root.parts)>1 and root.parts[1] in ('var','tmp'):
        alias=Path('/')/root.parts[1]
        canonical=Path('/private')/root.parts[1]
        if alias.is_symlink() and alias.resolve()==canonical:
            return canonical.joinpath(*root.parts[2:])
    return root

def validate(root, sources):
    root=system_path(root)
    if not sources or not set(sources) <= OPTIONS:
        raise ValueError('同步范围只接受 ai、wechat、feishu。')
    if (not root.is_absolute() or root.parts[-3:] != ('spaces','me','raw')
            or not root.is_dir() or any(linked_path(p)
                                        for p in (root,*root.parents))):
        raise ValueError('请选择本人已有的本机 AgentOS 归档目录 spaces\\me\\raw，不能使用链接。')



def report(profile,result='status',failures=0,states=None):
    # Optional on older deployments. Reporting failures must never replay an upload.
    try:
        fields=states or {}
        payload={'device':profile['device'],'result':result,'failures':failures}
        for key in ('scheduler','sharing','bridge'):
            value=fields.get(key)
            payload[key]=value if value in ('enabled','disabled','absent') else 'unknown'
        request(profile,'/api/sync/device-state',payload)
        return True
    except (ValueError,AttributeError,KeyError,OSError,RuntimeError,subprocess.SubprocessError):
        return False

import subprocess
class SetupError(Exception):
    pass


REQUIRED_TOOLS = {
    'cloud-search', 'word', 'original-files', 'file-inbox', 'web-research',
    'mail-read', 'confirmed-mail-send', 'xlsx', 'pptx', 'pdf',
}


def check_tools(agent):
    missing = REQUIRED_TOOLS.difference(agent.get('capabilities') or [])
    if not agent.get('processing_receipt'):
        missing.add('processing_receipt')
    if missing:
        raise SetupError('云端未声明以下能力，已停止切换，请联系管理员升级：' + ', '.join(sorted(missing)))


def bot_fields(path):
    if linked_path(path):
        raise SetupError('本机没有可用的 bridge.env。可在网站「飞书通知」绑定。')
    keys={'FEISHU_APP_ID':'app_id','FEISHU_APP_SECRET':'app_secret','OWNER_OPEN_ID':'open_id'}
    cfg={}
    for line in path.read_text('utf-8-sig').splitlines():
        key,_,value=line.partition('=')
        if key.strip() in keys:
            cfg[keys[key.strip()]]=value.strip().strip('"').strip("'")
    if len(cfg)!=3 or not all(cfg.values()):
        raise SetupError('本机飞书设置不完整，请在网站绑定。保留本机接收端。')
    return cfg


def migrate(state, api, task, code=getpass.getpass):
    if not api('/api/model').get('has_key'):
        raise SetupError('请先在网站「模型配置」保存个人模型，再重新打开接入程序。未停用本机机器人。')
    agent=api('/api/feishu/agent')
    check_tools(agent)
    cloud=api('/api/feishu/config')
    cfg=bot_fields(state/'bridge.env')
    if any(cloud.get(k) and cfg[k]!=cloud[k] for k in ('app_id','open_id')):
        raise SetupError('网站已绑定其他飞书身份，不覆盖。请先核对账号。')
    if agent['enabled'] and not (cloud.get('enabled') and cloud.get('verified') and cloud.get('has_secret')):
        raise SetupError('云端问答状态和绑定不一致，请先在网站核对。')
    if not cloud.get('enabled') or not cloud.get('verified'):
        fields=dict(cfg,enabled=True)
        if cloud.get('has_secret') and cloud.get('verified'):
            fields.pop('app_secret')
        result=api('/api/feishu/config',fields)
        if result['verification_required']:
            api('/api/feishu/send-code',{})
            pin=code('请输入本人手机飞书收到的 8 位验证码（不显示）: ').strip()
            if len(pin)!=8 or not pin.isdigit():
                raise SetupError('请填写手机飞书收到的 8 位数字验证码。本次仅飞书机器人迁移未完成，未停用本机接收端。已配置的普通同步、云端复盘和本地回传保持不变。')
            api('/api/feishu/verify',{'code':pin})
    checked=api('/api/feishu/config')
    if not checked.get('verified') or not checked.get('enabled') or any(checked[k]!=cfg[k] for k in ('app_id','open_id')):
        raise SetupError('飞书身份未核实，未停用本机接收端。')
    try:
        task('StopBridge')
    except subprocess.CalledProcessError:
        if not agent['enabled'] and MARK.exists():
            task('RestoreBridge')
        raise
    if not agent['enabled']:
        try:
            api('/api/feishu/agent',dict(enabled=True, scope='personal',
                                         local_receiver_stopped=True, consent=True))
        except (RuntimeError, OSError, ValueError):
            # A timeout does not tell us whether the server committed the switch.
            pass
    try:
        enabled=api('/api/feishu/agent')['enabled']
    except (OSError,RuntimeError,ValueError,KeyError):
        raise SetupError('暂时无法确认是否已切换。为防抢消息，本机接收端保持停止。网络恢复后重新运行并核对网站开关。') from None
    if not enabled:
        task('RestoreBridge')
        raise SetupError('云端问答未启用，已请求恢复原本机状态。')
    print('云端问答开关已确认。请用手机单聊机器人，再到网站「飞书通知」核对最近任务。')
