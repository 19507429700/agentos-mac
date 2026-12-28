#!/bin/bash
set -eu
cd "$(dirname "$0")"
git -c http.version=HTTP/1.1 pull --ff-only https://github.com/19507429700/agentos-mac.git main
echo "源码已更新，下一轮资料同步读取新代码。更新不包含授权，核实三项请运行 Team-Cloud.command check，补开请本人运行 Team-Cloud.command。"
