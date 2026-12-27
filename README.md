# 云雾酒馆 · AI Chat & RPG

本地 Flask 网页：与智能体聊天，或选择世界书进行有角色状态、分支、关系和存档的文字跑团。源码自带 **5 位智能体、7 份世界书种子**；游戏列表还会过滤停用的世界。没有模型密钥也能启动、注册和体验本地兜底回复；真实模型输出需要自行配置服务。

## 从源码启动

建议使用 Python 3.11 或 3.12、虚拟环境和一个新的可写目录。Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --require-hashes -r src/backend/requirements.txt
.\.venv\Scripts\python src/backend/app.py
```

Linux / macOS：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r src/backend/requirements.txt
.venv/bin/python src/backend/app.py
```

打开 **http://127.0.0.1:9000**。Windows 安装好依赖后也可双击根目录的 `启动.bat`。它总是运行当前源码，优先使用项目的 `.venv`。不要把本地端口直接公开到互联网。若首次启动需要设置管理员密码，在启动前通过进程环境或不提交的 `src/backend/.env` 设置 `ADMIN_PASSWORD`；应用会在每次启动时用该值设置 admin 密码。不要把密码、模型密钥或真实数据库放进发布文件。

| 变量 | 用途 |
| --- | --- |
| `AI_API_KEY` / `AI_API_URL` | 可选；配置兼容接口的密钥及完整对话请求地址。不配置也可启动。 |
| `TAVERN_DATA_DIR` | 可选；独立的可写数据目录，含 SQLite、会话、日志和本地密钥。不设时保持旧安装位置（源码/可执行文件旁）。需要迁移时先备份，尤其保留 `.secret_key` 或原有 `SECRET_KEY`。 |
| `HOST` / `PORT` | 默认 127.0.0.1 / 9000。 |

前端使用浏览器和部分 CDN 视觉资源；本地测试覆盖后端，不代表断网时每种字体/动画可用。初次运行从源码中的种子初始化数据库。本项目不分发原有用户数据。如需从旧工作目录升级，请先将整个目录备份到私人位置，再用新的目录启动和验证；不要对正在使用的数据执行重置脚本。

## 验证与打包

```sh
python -m pip check
python scripts/test_rpg.py
python scripts/package_release.py dist/tavern-source.zip
```

测试使用临时 SQLite、Flask 客户端和模拟模型，无需 API Key、监听端口或现有账号。覆盖注册/登录、会话权限、CSRF、管理改名与反馈同步、离线聊天、积分退款、跑团开局与行动、磁盘存档、旧格式读取及发布包校验。正式供应商响应质量、浏览器动效和 Windows EXE 需另做验收。

`src/backend/` 是唯一运行源码。源码包由显式清单生成；相同输入生成相同 ZIP，不会覆盖已有文件。Windows 如需 EXE，可在构建环境额外安装官方 PyInstaller 后运行 `scripts\build.bat`；结果在新的 `dist\tavern-windows\`，只复制公开种子和页面资源，不打包 .env、数据库或会话。历史 `release/` 副本、可执行备份与运行数据不再随当前快照分发；这不清除旧提交、克隆或下载里的文件。旧快照若曾包含有效凭据，请到对应服务检查并轮换。不要公开分享含个人会话的备份。

`src/backend/requirements.in` 声明依赖范围，`requirements.txt` 固定实际版本及发行文件哈希；更新时可用文件头记录的 uv 命令重新生成，再跑测试。CI 在 Linux/Python 3.11 和 Windows/Python 3.12 安装锁定依赖并验证。

## 许可证

本项目原创内容使用 [MIT + NO CLAUDE（MITNC-1.0）](LICENSE)，按许可证定义排除 Anthropic 及其关联主体和系统；普通独立用户仍可按许可使用。该许可不等同于标准 MIT。此前版本已授出的 MIT 或 GPLv2 权利不受影响；第三方代码、依赖及资源仍遵循其原有许可。[历史 GPLv2 文本](https://github.com/MY-moss/yuwu_chat/blob/d8eaa1f6675b18fa420e2c746ff0f864fefa8460/LICENSE)。
