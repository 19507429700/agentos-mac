> 本页用于本机安装。已安装的团队成员看[单行接入与更新](member-setup.md)。日常只用 `Team-Update`，无需重装。

# AgentOS 安装教程：Mac

照着从上往下做。每一步都在**你自己的账号**的「终端」里运行（按 ⌘ + 空格，输入「终端」或 Terminal，回车；新版 macOS 没有「启动台 → 其他」这个入口了）。代码块里的命令**一次复制一条**，粘贴到终端，回车。

核心只有一条安装脚本，**可以反复运行**：每填好一样钥匙，就再跑一次，它会把能装的装上，已经装好的不会弄坏。

```bash
~/AgentOS/ops/install-mac.sh
```

---

## 先看懂：它在 Mac 上怎么跑

- **手机上的飞书**是遥控器：你给机器人发消息派活，回复推回手机。
- **这台 Mac** 一直开着、插着电，上面跑着：飞书机器人（收消息、叫醒 AI）、每 10 分钟唤醒的采集任务（飞书按第九步的间隔取数据，其他任务照常）、每晚 23:00 的复盘、每天 03:00 的知识库备份。
- **安全上的设计**：AI 跑在一个隐藏的系统账号 `agentos` 里，它干活的地方是 `/Users/agentos/agentos`（运行副本）。你的钥匙都在**你自己账号**的 `~/.agentos` 里，`agentos` 账号**从系统层面就读不到**。AI 不能直接给任何人发消息、发邮件，对外的事都要你在飞书卡片上点头。
- 代码在 `~/AgentOS`；采集的原文（聊天、邮件……）只存在这台电脑上，不上传；知识库（画像、人物、项目、复盘）每天备份到**你自己的** GitHub 私有仓库。

装完大约 **1～2 小时**，大部分时间花在飞书开放平台点权限上。

---

## 第零步：准备

**电脑**
- 一台 Mac，最好是 Apple 芯片（M1 以后）。Intel 的 Mac 要改几处 `/opt/homebrew` 路径，先别用。
- 这台 Mac 的**开机密码**（装的时候要用一次）。
- **一直开着、插着电**：系统设置 → 电池（或「节能」）→ 打开「插电时防止自动睡眠」。笔记本合盖会睡，要开着盖。
- 在国内要有**代理软件**（连 Claude、GitHub 用），**装之前就打开**，并在代理软件里打开「设置为系统代理」。

**账号**（全部用你自己的）
- **Claude** 的 Pro 或 Max 订阅（当 AI 底座）。不想用 Claude，可以用 DeepSeek 等的 API 密钥，见最后「底座怎么选」。
- **飞书**：能登录飞书开放平台 https://open.feishu.cn （个人也能在自己的组织里建应用）。
- **邮箱**（可选）：QQ 或 163 邮箱的 IMAP **授权码**（邮箱网页版「设置」里生成，不是登录密码）。
- **GitHub**：一个空的**私有**仓库，放你自己的知识库备份（比如叫 `my-agentos`）。
- 可选：微信（第十三步）、讯飞录音笔（第十五步）、PushPlus 和 healthchecks.io（第十一步告警）。

---

## 第一步：装软件

先装苹果的命令行工具（自带 git）。弹窗点「安装」，等它装完：

```bash
xcode-select --install
```

再装 **Homebrew**。它要从 GitHub 下载，国内**先让这个终端走代理**（终端里的命令不会自动用代理软件的「系统代理」；端口换成你代理软件里写的，常见 7890）：

```bash
export HTTPS_PROXY=http://127.0.0.1:7890 HTTP_PROXY=http://127.0.0.1:7890
```

然后打开 https://brew.sh ，把首页那一行命令复制到**同一个终端**运行：
- 先问 `Password:`：输开机密码（屏幕不显示，是正常的），回车；
- 再问 `Press RETURN/ENTER to continue`：直接回车；
- 下载要几分钟，看到 `Installation successful!` 就装好了。

装完它会提示运行两三行 `echo … >> ~/.zprofile` 之类的命令，**照着运行**，然后**关掉终端重新打开**。

检查一下，能显示版本号就好：

```bash
brew --version
```

其他软件（Python 3.14、uv、sqlcipher、LibreOffice）第三步的安装脚本会自动装，不用管。

---

## 第二步：拿代码，设好两个仓库

国内连 GitHub 慢或者连不上，先让 git 走代理（端口换成你代理软件里写的，常见 7890）：

```bash
git config --global http.proxy http://127.0.0.1:7890
```

拿代码。**必须放在 `~/AgentOS`**，安装脚本按这个位置找。模板仓库是私有的话，先让作者把你的 GitHub 账号加为协作者：

```bash
git clone https://github.com/19507429700/agentos-mac.git ~/AgentOS
```

把模板仓库改名叫 `upstream`（以后从这里拉更新），再把 `origin` 设成**你自己的私有仓库**（知识库每天备份到这里）：

```bash
git -C ~/AgentOS remote rename origin upstream
```

```bash
git -C ~/AgentOS remote add origin https://github.com/你的账号/你的私有仓库.git
```

```bash
git -C ~/AgentOS push -u origin main
```

> 最后一条会在终端里问两样：`Username` 填你的 GitHub 用户名（GitHub 右上角头像菜单里那个名字，**不是邮箱**）；`Password` **不是登录密码**，要填「访问令牌」：浏览器打开 https://github.com/settings/personal-access-tokens/new ，Token name 随便写，有效期选长一点，Repository access 选 **Only select repositories** 并选你的私有仓库，Permissions 里加 **Contents → Read and write**，点 Generate token，复制 `github_pat_` 开头那串粘贴进去（屏幕不显示）。之后钥匙串会记住，每天的自动备份不用再输。
> 报 `Repository not found`：多半是这台 Mac 钥匙串里存着**别人**的 GitHub 登录，git 拿别人的账号去推了。把地址里带上你的用户名再推：`git -C ~/AgentOS remote set-url origin https://你的用户名@github.com/你的用户名/你的私有仓库.git`
> 不设自己的仓库也能用，只是知识库不备份。安装脚本会自动检查：`origin` 还是模板仓库时，**绝不会**把你的知识库推上去。

---

## 第三步：运行安装脚本

**先确认代理软件开着**，然后：

```bash
~/AgentOS/ops/install-mac.sh
```

中间要你回答两次：
- Homebrew 列出要装的软件后问 `Do you want to proceed with the installation? [y/n]`：输 `y`，回车；
- 然后问 `Password:`：输**开机密码**（屏幕上不显示，是正常的），回车。

建 `agentos` 账号那一步可能**停几分钟**，还会打出几行英文（`No clear text password…`、`Error:-14987`、`Home directory is assigned (not created!)`），都是正常的，等它往下走。装 Claude Code 时提示 `~/.local/bin is not in your PATH`，也不用管（教程里都写了完整路径）。

它会：
1. 用 Homebrew 装 Python 3.14、uv、sqlcipher、LibreOffice（LibreOffice 约 1GB，第一次要等一会儿）；
2. 建隐藏账号 `agentos`、运行副本 `/Users/agentos/agentos`、令牌文件，配好免密规则，以 agentos 身份装 Claude Code；
3. 生成空白配置 `~/.agentos/bridge.env`、`~/.agentos/mail.env`，装好飞书机器人（还没填钥匙，所以先不启动）；
4. 装上「提取文字」定时任务；其他的（飞书、邮件、微信……）会写「跳过」和原因，后面填好钥匙再跑一次就会装上。

只要**没有红色的报错**，就往下走。

---

## 第四步：填 Claude 令牌

> 不想用 Claude 订阅（不登录 Claude、不开代理）：跳过这一步，改做最后「底座怎么选」里的 **B. DeepSeek**，做完 `check-agent.sh` 通过后直接到第五步。

切到 agentos 账号（要输开机密码）：

```bash
sudo -u agentos -i
```

在 agentos 的终端里，先让它用上代理设置，再生成一年期令牌：

```bash
set -a; . ~/.env; set +a
```

```bash
~/.local/bin/claude setup-token
```

浏览器里登录 Claude 并同意，终端会打印一串 `sk-ant-oat01-` 开头的令牌，复制下来。然后运行下面这一整行，**粘贴令牌、回车**（屏幕上不显示，是正常的）：

```bash
read -s "T?粘贴令牌后按回车："; echo; grep -q '^CLAUDE_CODE_OAUTH_TOKEN=' ~/.env && sed -i '' "s|^CLAUDE_CODE_OAUTH_TOKEN=.*|CLAUDE_CODE_OAUTH_TOKEN=$T|" ~/.env || echo "CLAUDE_CODE_OAUTH_TOKEN=$T" >> ~/.env; chmod 600 ~/.env; unset T; grep -c '^CLAUDE_CODE_OAUTH_TOKEN=sk-ant-oat' ~/.env
```

显示 `1` 就成功了。回到自己的账号：

```bash
exit
```

检查底座通了没有，应该看到 `Claude 回复：OK`：

```bash
~/AgentOS/ops/check-agent.sh
```

> 报 `403`、`连不上`：代理没开，或者第三步时代理没开（令牌文件里没写代理）。打开代理后重跑第三步的安装脚本，再做这一步。

---

## 第五步：飞书应用（第一部分）

**【模型 API Key 和飞书 App Secret 不同，不能混填】**

模型 API Key 从本人使用的模型服务商控制台获取，飞书 App Secret 从[飞书开放平台](https://open.feishu.cn/app)对应的企业自建应用获取。密钥由本人填写，不要发给他人或 AI。

打开飞书开放平台 https://open.feishu.cn → 开发者后台 → 创建「**企业自建应用**」（名字随便，比如 agentos）：
- 添加应用能力 → 「**机器人**」；
- 权限管理 → 「**批量导入/导出权限**」→ 导入，把框里原来的内容全部删掉，粘贴下面这段，点「下一步，确认新增权限」，弹出的「确认导入权限」里应该是应用身份 4 项、用户身份 19 项，再点「**申请开通**」。**第九步要用的权限也一次开好了**，后面不用再开：

```json
{
  "scopes": {
    "tenant": [
      "im:message.p2p_msg:readonly",
      "im:message:send_as_bot",
      "im:resource",
      "im:message:readonly"
    ],
    "user": [
      "offline_access",
      "im:message:readonly",
      "im:message.p2p_msg:get_as_user",
      "im:message.group_msg:get_as_user",
      "im:chat:readonly",
      "search:message",
      "contact:user.base:readonly",
      "contact:contact.base:readonly",
      "docx:document:readonly",
      "wiki:wiki:readonly",
      "calendar:calendar:readonly",
      "minutes:minutes.transcript:export",
      "docs:document.media:download",
      "sheets:spreadsheet:readonly",
      "bitable:app:readonly",
      "drive:drive:readonly",
      "docx:document",
      "docx:document.block:convert",
      "docs:document.media:upload"
    ]
  }
}
```

- 安全设置 → 重定向 URL → 添加 `http://localhost:18080/feishu/callback`（第九步授权要用）；
- 在「基础信息 → 凭证与基础信息」查看 **App ID** 和 **App Secret**，供下一步使用。

> 已经有一台电脑在跑 AgentOS（比如 Windows 版）：这里要**另建一个新应用**，不要两台电脑共用一个机器人，否则飞书会把消息随机交给其中一台。

---

## 第六步：填飞书钥匙，启动机器人

用「文本编辑」打开配置：

```bash
open -e ~/.agentos/bridge.env
```

把 `FEISHU_APP_ID=`、`FEISHU_APP_SECRET=` 后面填上第五步记下的值（等号后面直接写，不要空格、不要引号），保存（⌘S），关掉。再跑一次安装脚本：

```bash
~/AgentOS/ops/install-mac.sh
```

看到 `state = running` 就是机器人启动了。

---

## 第七步：飞书应用（第二部分）——必须在第六步之后

机器人连上飞书之后，开放平台才能保存「长连接」设置：
- 事件与回调 → 事件配置 → 订阅方式选「**使用长连接接收事件**」→ 添加事件 `im.message.receive_v1`（接收消息）；
- 事件与回调 → 回调配置 → 同样选长连接 → 添加「**卡片回传交互**」（发邮件前的确认卡片要用）；
- 版本管理与发布 → 创建版本 → 发布。

---

## 第八步：绑定你自己

在手机飞书里搜到这个机器人，随便发一句。它会回一串 `ou_` 开头的 open_id。打开配置：

```bash
open -e ~/.agentos/bridge.env
```

填进 `OWNER_OPEN_ID=`，保存，再跑一次安装脚本：

```bash
~/AgentOS/ops/install-mac.sh
```

之后机器人只听你一个人的；每日复盘也会装上。

---

## 第九步：飞书采集（读你的聊天、文档、日程）+ 写飞书文档

第五步已经把这一步要的权限（`user` 那一组）和重定向 URL 都开好了。最后三项 `docx:document`、`docx:document.block:convert`、`docs:document.media:upload` 是让机器人能**建飞书文档、往里补内容**。

授权（会自动打开浏览器）：

```bash
python3 ~/AgentOS/ops/feishu_auth.py
```

⚠️ 浏览器里显示的飞书账号**必须是你自己的**：这台电脑的浏览器如果登录着别人的飞书，先退出再换你的账号，否则机器人读的就是别人的聊天。确认后点「授权」。

看到 `✅ 授权成功`，并且下面**没有** `⚠️ 以下权限没有授予` 就对了。再跑一次安装脚本，装上飞书采集：

```bash
~/AgentOS/ops/install-mac.sh
```

> 以后每次新开权限，都要**重新运行 `feishu_auth.py`**，新权限才生效。

### 可选　接入飞书

普通资料同步、云端复盘、本地回传和微信采集都可以跳过本节。**已迁移成功的成员无需重做。** 客户端 3.2.5 默认保留原有设置。要迁移本机机器人，请在绑定后按[单独选配](member-setup.md#单独选配)运行 `Team-Cloud.command bot`。 打开网站「设置 → 飞书通知」，看到「已验证本人接收身份」就跳过下面 4 步。验证后才能点「飞书云文档 → 连接个人飞书」。

1. **找应用凭据。** 应用管理员或有权限的开发者用本人企业账号登录[飞书开放平台](https://open.feishu.cn/app)，选对应的企业自建应用，进「基础信息 → 凭证与基础信息」查看 App ID 和 App Secret。找不到请联系负责人协助，不要互发密钥、发给 AI 或截图。
2. **找自己的 Open ID。** 在[飞书 API 调试台](https://open.feishu.cn/api-explorer)选同一应用，找带 `user_id_type` 的接口，在「查询参数」选 `open_id` →「复制 open_id」→ 选本人 →「复制成员 ID」。应以 `ou_` 开头，换应用后会变。[查看飞书图解](https://open.feishu.cn/document/faq/trouble-shooting/how-to-obtain-openid)
3. **先保存。** 在网站「我的机器人」填 App ID，展开「机器人凭据与任务通知」，填 App Secret 和本人 Open ID。同一应用已加密保存的 App Secret 请留空。勾选「启用我的飞书任务通知」，点「保存个人配置」。
4. **再验证。** 在「确认手机接收身份」点一次「发送绑定验证码到飞书」。本人在 10 分钟内将手机飞书收到的 8 位验证码填回网站，点「验证并启用通知」。

**按需开启以下功能，二者独立。**

- **在线读云文档。** 只有这项需要添加网站回调地址。负责人开通对应的用户身份权限，在「安全设置 → 重定向 URL」新增并保存 `https://team.bitflows.cn/`，保留本机地址 `http://localhost:18080/feishu/callback`。同一 App ID 只配一次，独立应用各配一次。成员各自点「飞书云文档 → 连接个人飞书」并授权，看到「已连接」即可。只读无需勾选写入。报错 `20029` 时核对应用和末尾斜杠。
- **云端飞书问答**需要个人模型。确认同一应用的本机接收端已停用后，勾选「启用我的云端飞书问答」，选择范围、确认停用和计费授权，点「保存云端问答设置」。已启用就不用再切换。

**验证失败**时先核对应用、权限和本人身份，不要反复发码、重装或重新上传资料。同一企业共用飞书月额度，遇到 `99991403` 等待额度恢复。

**飞书采集频率**　每 10 分钟仅做本机检查。实际采集一般间隔 4 小时，空闲最长 12 小时，有变更提示时最快 2 小时。每份本机采集状态每月最多预留 9,000 次请求，企业共用额度另算。已有预算限制继续生效。机器人收消息、微信和普通同步频率保持原样。

### 在本机用机器人写飞书文档

**写飞书文档**（开了最后三项就能用）：在飞书里说「建一个飞书文档，写上……」「往那篇文档里补上……」，AI 写好内容，机器人**以你本人身份**建在你的飞书云盘里，把链接发给你。
- 试一下：发「建一个飞书文档，标题叫测试，写三条今天的待办」，过一会儿收到「📄 已建好飞书文档《测试》：链接」。
- 想建在某个文件夹里：浏览器打开那个文件夹，复制网址里 `/folder/` 后面那串字符，`open -e ~/.agentos/bridge.env` 加一行 `FEISHU_DOC_FOLDER=那串字符`，再运行 `~/AgentOS/ops/deploy.sh`。不设就建在「我的空间」根目录。
- 只往**机器人自己建的**文档里补内容，只加在末尾；你原有的文档不会去改。新文档默认只有你能看。

---

## 第十步：邮箱（可选）

先在邮箱网页版里打开 IMAP、生成**授权码**（QQ 邮箱：设置 → 账号 → POP3/IMAP 服务 → 开启 → 生成授权码；163 / 126 邮箱：设置 → POP3/SMTP/IMAP → 开启 IMAP/SMTP 服务，按提示发短信验证，授权码只显示一次）。然后打开配置：

```bash
open -e ~/.agentos/mail.env
```

填三项：`MAIL_IMAP_HOST=`（QQ 邮箱填 `imap.qq.com`，163 邮箱填 `imap.163.com`，126 邮箱填 `imap.126.com`）、`MAIL_USER=`（邮箱地址）、`MAIL_PASSWORD=`（授权码）。保存，再跑一次安装脚本：

```bash
~/AgentOS/ops/install-mac.sh
```

看到 `登录 imap.qq.com 成功` 和「之后每 10 分钟自动拉」就好了。邮箱也用来发信：AI 写好邮件草稿，飞书弹卡片，你点「发送」才用这个邮箱发出。

---

## 第十一步（可选）：告警

**PushPlus**（告警和每日复盘也推到微信；实名认证约 10 元）：在 https://www.pushplus.plus 微信扫码登录、实名，复制「一对一推送」的 token，`open -e ~/.agentos/bridge.env` 加一行 `PUSHPLUS_TOKEN=那串token`，保存。

**healthchecks.io**（电脑关机、断网时发邮件提醒，免费）：在 https://healthchecks.io 注册，每个任务建一个检查（Period 10 分钟、Grace 1 小时；复盘和备份是 Period 1 天、Grace 3 小时），复制打卡地址，写进 `~/.agentos/healthchecks.env`，一个任务一行：

```
HC_COLLECT_MAIL=https://hc-ping.com/…
HC_COLLECT_FEISHU=https://hc-ping.com/…
HC_EXTRACT_TEXT=https://hc-ping.com/…
HC_DAILY_REVIEW=https://hc-ping.com/…
HC_PUSH_KB=https://hc-ping.com/…
```

（做了微信、讯飞的，再加 `HC_COLLECT_WECHAT`、`HC_FETCH_WECHAT_ARTICLES`、`HC_COLLECT_IFLYREC`。）不想建这么多，至少建邮件采集或飞书采集一个。

---

## 第十二步：验收

- 手机飞书发「介绍一下你能做什么」，一分钟内有回复；
- 发一段自我介绍、常打交道的人、正在跟的项目，说「整理进我的画像、人物页和项目页」；
- 发一张图片或一个 PDF，问它是什么；
- 当晚 23:00 收到第一份复盘。

到这里主要功能就齐了。下面几步是可选的。

---

## 第十三步（可选）：微信聊天记录

做完这一步，AI 能读这台 Mac 上登录的微信里的私聊和你选的几个群，每 10 分钟存进知识库，语音会在本机转成文字。

**先知道这几件事：**
- **只读这台电脑上你自己登录的微信**，不发消息、不改微信。读不到手机上有、电脑上没同步的历史。
- 做法是解密微信存在电脑里的聊天库，**违反微信用户协议，有小概率封号**；只适合个人自用。
- 这台 Mac 上要先**登录你自己的微信**。电脑上以前登录过别人的微信也没关系，会自动认最近在用的那个账号。
- 最好先让这个微信**收过一条语音**（让别人发一条，或者自己给文件传输助手发一条），语音转文字才稳。

**1. 取钥匙、写配置**（一条命令）：

```bash
~/AgentOS/ops/wechat-key-mac.sh
```

它会：下载取钥匙的开源工具（第一次）→ 找出当前登录的微信账号 → **提示你正常退出微信**（菜单栏「微信」→ 退出微信，⌘Q；只退出程序，不要退出登录）→ 打开一个微信的临时窗口取钥匙（点「进入微信」，手机上要确认就确认）→ 验证 → 写好 `~/.agentos/wechat.env`。看到 `✅ 钥匙能打开全部数据库` 就成了。

**2. 想采群**（私聊默认全采，群只采你点名的，群太多全采会很乱）：

```bash
open -e ~/.agentos/wechat.env
```

在 `WECHAT_GROUPS=` 后面填群名里的关键词，多个用逗号隔开，保存；想采所有群就填 `WECHAT_GROUPS=全部`（群消息很多，会很吵）。不采群就不用管。

同一个文件里的 `WECHAT_INITIAL_DAYS=3` 是**每个会话第一次往回读几天**（默认只读 3 天；飞书是 30 天）。想多读，**在第 3 步装采集之前**改成比如 `15`、`30`；采过一次以后再改，已经采过的会话不会再往回补。

**3. 再跑一次安装脚本**：装上微信采集、公众号文章抓取，下载语音转文字的模型（约 460MB，只下一次）：

```bash
~/AgentOS/ops/install-mac.sh
```

**4. 给微信采集开「完全磁盘访问权限」**（不开的话每 10 分钟弹一次「想访问其他 App 的数据」）：系统设置 → 隐私与安全性 → 完全磁盘访问权限 → 点 + → 按 ⌘⇧G，粘贴 `~/.agentos/wechat-python/bin/python3.14` → 打开。**只加这一个**，不要把平时用的 python3.14 加进去。

要知道的：
- 语音会写成「[语音 14秒] 转出的文字」，只能转电脑上有音频的语音，没有的只留「[语音]」；在本机转写，不上传。不想要：`wechat.env` 加一行 `WECHAT_VOICE=0`。
- 图片会解密存进知识库，写成「[图片] 可看：…」，AI 能看图、图里的字能搜到，也能把图发到飞书；只有电脑微信上有的图才有（手机上收、电脑没同步的看不到）。不想要：`wechat.env` 加一行 `WECHAT_IMAGES=0`。
- 微信「退出登录」、换账号、重装、大版本升级后钥匙会失效，日志里会写「打开微信库失败」，重跑第 1 步。关微信、重启电脑不影响。
- 取钥匙工具里「发消息、操控微信」的部分我们不编译、不使用。

---

## 第十四步：公众号文章

做了第十三步就已经装好了。聊天里出现的公众号文章，每 10 分钟抓一次正文（连图片），存进 `raw/wechat/articles/`，之后问「我存过哪些公众号文章」「总结一下那篇讲 XX 的文章」，AI 能读全文。

抓正文用的是开源工具（伪装成微信客户端绕过「环境异常」验证），**用不用由你决定**；不想用，在微信里把文章转发给飞书机器人也行。

---

## 第十五步（可选）：讯飞录音笔

用讯飞录音笔（讯飞听见 App）录的会议和谈话，接进来后每 10 分钟把新录音的「讯飞生成的总结」和「带发言人的转写」存进知识库，能问、能进复盘。只有文字，不存声音。

```bash
~/AgentOS/ops/install-iflyrec.sh
```

它下载讯飞官方的只读客户端（逐个核对指纹），给出一个授权链接。浏览器打开链接，核对用户码，用**录音笔绑定的讯飞账号**登录、点同意，再按它最后提示的命令确认，看到 `"authenticated": true` 就好了。然后：

```bash
~/AgentOS/ops/install-mac.sh
```

第一次往回取 30 天，每轮最多 15 条。刚录完的要等讯飞转写好（十几分钟到一小时）才进来。授权失效时日志会写「授权失效」，重跑上面第一条。

---

## 附：开发模式（可选，最高权限）

在飞书里发「开发：……」，机器人就在这台 Mac 上以**你本人账号**运行 Claude Code，**跳过所有权限确认**：能改代码、执行任何命令、操作电脑上的软件、截屏，文件会发回手机。平时的消息照旧走受限的助理。

- `开发：会话`：列出电脑上最近的 Claude 会话；`开发：接着 2 ……`：接着第 2 个干；`开发：新任务 ……`：新开；`开发：结束`：下次新开。
- 第一次用前，命令行要登录一次（国内要走代理，端口换成你的）：

```bash
HTTPS_PROXY=http://127.0.0.1:7890 ~/.local/bin/claude auth login
```

  再 `open -e ~/.agentos/bridge.env` 加一行 `DEV_PROXY=http://127.0.0.1:7890`，运行 `~/AgentOS/ops/deploy.sh`。
- 让它操作 Word、Excel 这类软件时，Mac 第一次会弹「想要控制……」，要在电脑前点「好」。
- **这等于把整台电脑交给飞书里的你**：谁拿到你的飞书账号，谁就能让它做任何事。不用时在 `bridge.env` 里写 `DEV_MODE=0`，再运行 `deploy.sh`。

---

## 底座怎么选

底座就是「真正干活的那个 AI」。有三种，机器人、采集、复盘都不用动，只换 agentos 账号里 `~/.env` 的钥匙。**本教程第四步用的是第一种。**

- **A. Claude 订阅**（默认，第四步）：效果最好；要 Pro 或 Max 订阅，国内要代理。
- **B. DeepSeek 等其他公司的接口**：Claude Code 不换，只让它去调别家的模型。国内直连、按量付费，效果要拿真实任务比一比。**用这一种就不用做第四步**（不用登录 Claude）。
  - **DeepSeek**：在 https://platform.deepseek.com 注册、充值，「API keys」里创建一个密钥（`sk-` 开头，只显示一次，先复制好）。然后在你自己的账号里运行（要输开机密码，再粘贴密钥，屏幕都不显示）：

```bash
sudo -u agentos -H ~/AgentOS/ops/use-deepseek.sh
```

    它按 DeepSeek 官方给 Claude Code 的配置写好 agentos 的 `~/.env`，模型**全部用 `deepseek-flash`**：这个模型能看图；如果只填地址和密钥、不指定模型，Claude Code 默认的 Opus 档会被 DeepSeek 换成 `deepseek-v4-pro`，**看不了图**（图片会变成 `[Unsupported Image]`）。DeepSeek 不走代理，代理软件关了也能用。再运行 `~/AgentOS/ops/check-agent.sh`，看到 `Claude 回复：OK` 就通了（名字还叫 Claude，实际是 DeepSeek 在回；上面多一行 `[claude-code:unrecognized_model]` 是正常的，只是 Claude Code 不认识 DeepSeek 的模型名）。
  - **其他厂商**：`sudo -u agentos -i` 切到 agentos，`nano ~/.env`，把 `CLAUDE_CODE_OAUTH_TOKEN=` 那行前面加 `#`，按厂商文档加上 `ANTHROPIC_BASE_URL`、`ANTHROPIC_AUTH_TOKEN`，并且把 `ANTHROPIC_MODEL`、`ANTHROPIC_DEFAULT_OPUS_MODEL`、`ANTHROPIC_DEFAULT_SONNET_MODEL`、`ANTHROPIC_DEFAULT_HAIKU_MODEL`、`CLAUDE_CODE_SUBAGENT_MODEL` 都写成厂商的模型名（要看图就选能看图的那个）。保存（⌃O 回车、⌃X），`exit`，运行 `~/AgentOS/ops/check-agent.sh` 验证。
- **C. WorkBuddy（腾讯的 CodeBuddy Code）**：用腾讯的 API 密钥，国内直连。**Mac 版还没接上**（Windows 版已经能用，在 `agent.env` 里写 `AGENT_ENGINE=codebuddy`）。要注意：WorkBuddy 桌面 App 本身不能当底座，要的是它的命令行 `codebuddy`（`npm install -g @tencent-ai/codebuddy-code`），密钥在 https://copilot.tencent.com/profile/ 生成。Mac 上要用，先找作者把这一项接上。

---

## 日常和排错

- **本机 AI 聊天**（WorkBuddy、Claude Code、Codex、Grok Bot）：安装脚本自动装好，每 10 分钟采集一次，在飞书里问「我最近和 AI 聊了什么」就能查。项目共享见[成员指南](team-cloud.md)。
- **日志**都在 `~/.agentos/logs/`：`bridge.log`（机器人）、`collect-mail.log`、`collect-feishu.log`、`daily-review.log` 等。看最后几行：`tail -50 ~/.agentos/logs/bridge.log`
- **拉更新**（模板有新版本时）：

```bash
git -C ~/AgentOS pull --no-rebase --no-edit upstream main
```

```bash
~/AgentOS/ops/install-mac.sh
```

- **拉更新报 `Need to specify how to reconcile divergent branches`**：命令里少了 `--no-rebase`。你这边每天有知识库备份的提交、模板也有新提交，要用「合并」的方式接起来，照上面那条完整命令运行。
- **拉更新报 `Failed to connect to github.com`**：git 没走代理。照第二步第一条设好代理（`git config --global http.proxy http://127.0.0.1:你的端口`）再拉。
- **机器人没反应**：先看 `bridge.log` 最后几行；再跑 `~/AgentOS/ops/check-agent.sh` 看底座通不通。
- **令牌失效**（机器人突然不回、复盘写不出来，日志里有 `OAuth token revoked`、`401`）：重做第四步。
- **代理没开或换了端口**：Claude 连不上。打开代理；端口变了就 `sudo -u agentos -i` 后 `nano ~/.env` 改 `HTTPS_PROXY`、`HTTP_PROXY` 两行。
- **电脑重启后**：要登录一次你的账号，机器人和定时任务才会开始跑。
- **断网、关机过**：采集会自动补齐；当晚没出的复盘可以手动补：`~/AgentOS/ops/daily-review.sh 2026-11-18`。
- **飞书新开了权限没反应**：重新运行 `python3 ~/AgentOS/ops/feishu_auth.py`。
- **采集日志里「新存 0 条」**：表示本轮没有新增归档。飞书任务可能仍在等待下一次采集。
- **「文档：新存 N 份，读不了 M 份」**：读不了的多半是别人的文档没分享给你、已删除，或者云盘里上传的 PDF/Word 文件。具体哪几份、为什么，看 `collect-feishu.log` 里「读不了：标题（原因）」。
- **知识库不要在 `~/AgentOS` 里直接改**：它是 AI 在运行副本里写的，要改就在飞书里让机器人改，否则同步时会冲突。

---

## 测试记录（请照着填，发给作者）

每一步做完记一下：✅ 通过；❌ 失败 + 报错原文（截图或复制最后几行）。

- 第一步 装软件：
- 第二步 拿代码、两个仓库：
- 第三步 安装脚本第一次运行（有没有红色报错）：
- 第四步 `check-agent.sh` 的结果：
- 第六步 机器人启动（`state = running`）：
- 第八步 手机发消息有回复：
- 第九步 飞书授权、建文档收到链接：
- 第十步 用的哪个邮箱、登录成功没有：
- 第十二步 出 Word、复盘：
- 第十三步 取钥匙有没有 ✅、采到几条、语音有没有转成文字：
- 第十五步 讯飞授权、存了几条：
