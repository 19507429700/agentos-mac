# AgentOS · Mac

> **电脑端 3.2.10**　首次升级或缺少入口请用[成员教程 A](docs/member-setup.md#a-旧版一次补齐)。以后日常更新只用 Team-Update。已绑定的电脑无需重新接入。网站若仍提供 3.2.8 下载，请使用本页教程。

[打开团队工作台](https://team.bitflows.cn/) · [成员接入与更新](docs/team-cloud.md) · [云端复盘和备份](docs/Cloud-notebooks.md)

**[成员手动操作](docs/member-setup.md) · [交给 AI 操作](docs/member-ai.md)**

只用网页可直接登录。已安装团队版的电脑看下表，选择一项即可。

| 场景 | 操作 |
| --- | --- |
| 缺入口、版本早于 3.2.10 或不确定 | 用[手动版 A](docs/member-setup.md)一次补齐两个文件并完成本机更新 |
| 已核实过新版，日常只更新程序 | 用[手动版 B](docs/member-setup.md)运行 `Team-Update.command`，无需重新绑定 |
| 接入云端或补开复盘、回传 | 完成本机更新后用[手动版 C](docs/member-setup.md)运行 `Team-Cloud.command` |
| 选配飞书文档、GitHub 备份或迁移机器人 | 沿用原设置无需操作。更改时按[单独选配](docs/team-cloud.md#单独选配)操作 |
| 新电脑需要本机采集 | 查看[Mac 安装指南](docs/deploy-mac.md) |

## 仅供维护本机独立版

已接入云端的成员按上方指南更新。已迁移飞书或每日复盘的电脑请勿重复启动对应的本机任务。

[本机方案](docs/plan.md)

## 它在 Mac 上怎么跑

- 手机上装飞书当遥控器；Mac 一直开着、插着电。
- AI 跑在一个隐藏的系统账号 `agentos` 里，**从系统层面就读不到你的钥匙**；它干活的地方是运行副本 `/Users/agentos/agentos`。
- 代码在你自己账号的 `~/AgentOS`；钥匙在 `~/.agentos`（只有你能读）；采集的原文 `spaces/me/raw/` 不上传 GitHub。
- 飞书机器人和定时任务由 launchd 管，名字以 `com.agentos.` 开头；日志在 `~/.agentos/logs/`。

## 底座

默认用 Claude 订阅（Claude Code + 一年期令牌，国内要开代理）；也可以换成 DeepSeek 等其他公司的接口，见部署文档「底座怎么选」。

## 目录

```
CLAUDE.md             AI 的总规则
.claude/              AI 的权限 settings.json、技能 skills/
spaces/me/kb/         知识库：profile.md、people/、projects/、daily/、decisions.md
spaces/me/raw/        采集原文，不进 Git
ops/                  安装脚本、飞书机器人（bridge/）、采集、复盘、备份、检索、出文件
ops/launchd/          定时任务的配置模板
docs/                 部署文档、方案
```

## 日常

- [更新本机程序](docs/member-setup.md)　使用 `Team-Update.command`，仅需接入云端时运行 `Team-Cloud.command`。
- 只改了代码、重启飞书机器人：`~/AgentOS/ops/deploy.sh`
- 检查底座：`~/AgentOS/ops/check-agent.sh`
- 手动补写某天的复盘：`~/AgentOS/ops/daily-review.sh 2026-11-09`
- 手动备份知识库：`~/AgentOS/ops/push-kb.sh`
- 本机 AI 聊天（WorkBuddy、Claude Code、Codex、Grok Bot）：安装脚本自动每 10 分钟采集，搜索和复盘都会用到
- 离线测试：`/usr/bin/python3 -m unittest discover -s ~/AgentOS/ops -p 'test_*.py'`
