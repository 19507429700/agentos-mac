# AgentOS · Mac

[打开团队工作台](https://team.bitflows.cn/) · [成员接入与更新](docs/team-cloud.md) · [云端复盘和备份](docs/Cloud-notebooks.md)

**[客户端 3.2.7｜网页更新、旧版助手与首次接入](docs/member-setup.md)**

只用网页直接登录。需要自动同步电脑上的聊天时，在原安装目录操作。

| 场景 | 操作 |
| --- | --- |
| 已安装，首次接入或补开复盘和回传 | 按[单行接入指南](docs/member-setup.md)更新并打开 `Team-Cloud.command`。本人在复盘提示输入一次 `Y` 或 `YES` 同意，`N` 仅同步 |
| 已接入，日常更新 | 「设置 → 同步范围 → 电脑端更新」点「检查并更新」。旧版先在目标电脑运行一次网站提供的 Mac 更新助手。保留 `Team-Update.command` 备用 |
| 选配飞书文档、GitHub 私有备份或迁移机器人 | 保留原设置无需操作。更改时只运行[对应命令](docs/member-setup.md#单独选配) |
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

- 拉更新：`git -C ~/AgentOS pull --no-rebase --no-edit upstream main`，再 `~/AgentOS/ops/install-mac.sh`
- 只改了代码、重启飞书机器人：`~/AgentOS/ops/deploy.sh`
- 检查底座：`~/AgentOS/ops/check-agent.sh`
- 手动补写某天的复盘：`~/AgentOS/ops/daily-review.sh 2026-11-09`
- 手动备份知识库：`~/AgentOS/ops/push-kb.sh`
- 本机 AI 聊天（WorkBuddy、Claude Code、Codex、Grok Bot）：安装脚本自动每 10 分钟采集，搜索和复盘都会用到
- 离线测试：`/usr/bin/python3 -m unittest discover -s ~/AgentOS/ops -p 'test_*.py'`
