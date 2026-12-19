# 帧奏 FrameScore

用 Codex 或 Google Antigravity（反重力）在 Premiere Pro 里剪片、做字幕、让音乐跟着对白起落。保留原生时间线、分轨和可编辑的关键帧，方便你接着精剪。

**[下载帧奏 · Mac 和 Windows 通用版](https://github.com/CGS1991-CN/FrameScore/releases/latest/download/FrameScore.zip)** · [最新版本与校验值](https://github.com/CGS1991-CN/FrameScore/releases/latest)

## 复制这一句话给 Codex 或反重力

> 请从 https://github.com/CGS1991-CN/FrameScore/releases/latest 下载并校验「帧奏 FrameScore」安装包，自动识别这台电脑上的 Codex 和 Google Antigravity，为已安装的客户端配置 Premiere Pro 剪辑和混音功能，保留已有配置，完成后只读检查 PR 连接。

安装前核对同一版本的 `SHA256SUMS.txt` 与 `FrameScore.zip`。保留原有的其他 MCP、技能和工程。若需开启 CEP 调试，先向使用者说明影响并由其决定。

公开下载，无需登录 GitHub。推荐使用上面的完整 ZIP。GitHub 自动生成的 Source code 不含 npm 依赖缓存，安装时会另行下载。

## 手动安装

1. 准备好支持 CEP 扩展的 Premiere Pro，以及 Codex 或 Google Antigravity 中的至少一个。先打开一次要用的客户端。只用反重力时无需安装 Codex。保存 PR 正在编辑的项目。解压 ZIP 到本机普通目录。
2. **Mac** 双击 `Install-Mac.command`。也可以在解压目录的终端执行 `bash Install-Mac.command`。
3. **Windows** 双击 `Install-Windows.cmd`。也可以在解压目录的 PowerShell 运行 `.\Install-Windows.cmd`。请先解压全部文件。
4. 需要 Python 3.9 及以上版本，安装器优先查找 Codex 自带的 Python，未找到时使用系统中的 Python。若没有可用的 Python，请安装 [Python 3.12](https://www.python.org/downloads/) 后重新运行。安装器会自动查找 Node、NumPy、FFmpeg 和 FFprobe，按需联网补齐。缺 NumPy 时需要所选 Python 可运行 pip。无需全局安装 npm。
5. 若提示开启 CEP 调试，输入 `y` 同意，直接回车则保留原设置。此面板未签名。开启后，当前用户同版本 CEP 的其他未签名扩展也可能加载。仅在信任本机扩展来源时开启。详见 [Adobe CEP 12 扩展说明](https://github.com/Adobe-CEP/CEP-Resources/blob/master/CEP_12.x/Documentation/CEP%2012%20HTML%20Extension%20Cookbook.md#debugging-unsigned-extensions)。
6. 启动 PR 并打开工程。初装面板时若 PR 已运行且看不到面板，请在保存工作后重新打开 PR。从「窗口 → 扩展 → Premiere Pro MCP」打开并保留面板。在客户端的新对话里先做只读检查。安装器不会自动重启应用或改动项目。

## 选择安装位置

双击安装包内对应系统的启动脚本，会根据应用、命令和已有配置自动识别客户端。也可按下表在解压目录运行命令。已经用过 Codex 版的电脑，运行反重力单装命令即可补装。两个客户端各有一份技能，共用同一个本地服务目录和 PR 面板。请一次只让一个客户端修改工程。

| 安装目标 | macOS 终端 | Windows PowerShell |
| --- | --- | --- |
| 自动识别（默认） | `bash Install-Mac.command` | `.\Install-Windows.cmd` |
| 仅反重力 | `bash Install-Mac.command --client antigravity` | `.\Install-Windows.cmd --client antigravity` |
| 仅 Codex | `bash Install-Mac.command --client codex` | `.\Install-Windows.cmd --client codex` |
| 两者都装 | `bash Install-Mac.command --client both` | `.\Install-Windows.cmd --client both` |

## 第一次连接 PR

在本机新会话里发一句「请只读检查当前 PR 工程，告诉我活动序列、帧率、视频轨和音频轨数量，不要修改或保存」。也可以指定技能。

| 客户端 | 原生剪辑 | 音频混音 |
| --- | --- | --- |
| 反重力 | `/premiere-codex` | `/premiere-audio` |
| Codex | `$premiere-codex` | `$premiere-audio` |

剪辑技能沿用原有名称，反重力可直接使用。若想检查安装情况，在上表的安装命令末尾加上 `--check`。例如在 Windows 仅检查反重力时运行 `.\Install-Windows.cmd --client antigravity --check`。它会验证所选端的配置和两个技能，再启动本地服务只读连接 PR，不会启动 PR 或保存工程。此检查独立于客户端界面，不能据此判断当前对话是否已刷新工具列表。

## 面板里的 Save 和 Share

当 Bridge 显示 Connected、Premiere Pro 显示 Ready，且能从客户端读到当前工程时，保持面板开启即可。可以停靠在后台。Shared folder 是本机插件和服务交换命令的目录。安装器已自动配好。改动目录后才需要用 Save 保存设置，并让服务使用相同的路径。此按钮不保存 PR 工程。

Share anonymous usage data 控制插件的匿名使用统计。本套件默认在面板和服务端关闭统计。详见[插件隐私说明](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP/blob/main/PRIVACY.md)。分享面板截图前请遮住用户名、工程名和路径。

## 安装内容

- **[premiere-codex](skills/premiere-codex/SKILL.md)** 用于素材导入、时间线编排、同步剪切、序列、标记、中文关键帧、SRT 字幕和导出检查。
- **[premiere-audio](skills/premiere-audio/SKILL.md)** 用于人声电平校正、对白期间自动压乐、重叠配乐的双轨淡化、按拍缩短单曲、响度和真峰值测量。恒速曲目需要确认 BPM 和第一强拍。现场录音的静音检测无法可靠区分说话与背景声。
- **premiere_pro** 为本地 MCP 服务，固定 hetpatel-11 的 1.3.0 版，包含 CEP 面板。完整目录实测返回 284 个条目，含工具管理入口。客户端默认通过少量搜索和调用入口访问完整工具目录。详见[依赖说明](NOTICE.md)。
- **中文修复** 为音量、级别和常用音频转场名称补充映射，单独识别通道音量。原始文件保留备份。仅对匹配版本和文件摘要的桥接代码打补丁。
- **安装自检** 启动独立 MCP 进程读取工具清单，在临时目录生成测试音，校验响度、静音区间、关键帧、剪点及中文补丁。安装不导入素材，不调用打开工程的写入操作。

## 大小和适配范围

通用 ZIP 约 3.93 MB（3.75 MiB），包含服务及依赖的 14 个 npm 原始归档。复用运行环境时，展开的文件约 19.4 MB，本机 Mac 磁盘占用约 23 MiB。以下是**缺少相应工具时**的额外下载量，按十进制 MB 估算。

| 环境 | Node 缺失时 | FFmpeg 或 FFprobe 缺失时 |
| --- | ---: | ---: |
| Mac，Apple 芯片 | 53 MB | 24 MB |
| Mac，Intel | 按官方发行包大小 | 50 MB |
| Windows，x64 | 38 MB | 91 MB |

如需另外装 Python、NumPy、Codex、Antigravity 或 Adobe 应用，大小另计。预留 1 GB 临时空间便于展开依赖和暂存备份。运行环境组件按需下载到用户目录，未包含 Adobe 软件、用户项目、素材、账号或密钥。

本机测试为 Apple 芯片 Mac、PR 25.5 中文版、AME 25.6。原始测试工程中，两句旁白各让音乐降低 11 dB，双轨在 2.4 秒内完成交接，14.4 秒单曲缩短到 9.6 秒。安装包在隔离目录完成自检，移植后的脚本回读了主混音中的 126 个音量关键帧。1.1.0 在 Mac 完成两个客户端的单装、双装及已安装版本升级检查，在反重力新会话看到两项技能，并通过其技能脚本只读检查实际 PR 轨道和中文音量映射。Windows x64 已检查目录与配置生成、安装文件以及依赖归档，尚未在 Windows PR 中实机联调。未验证所有工具、任意 PR 版本或第三方音效。仅支持能加载该 CEP 面板的 Premiere 环境。

## 常见问题

**看不到面板。** 核对当前 PR 的 CEP 支持和调试设置。默认检查 CSXS.12，可用启动脚本加 `--csxs 11` 适配使用 CSXS.11 的主机。`--cep keep` 保留原设置，`--cep enable` 明确启用选定版本。若要恢复此前关闭的调试设置，可在 macOS 执行 `defaults write com.adobe.CSXS.12 PlayerDebugMode -string 0`，Windows 执行 `reg add "HKCU\Software\Adobe\CSXS.12" /v PlayerDebugMode /t REG_SZ /d 0 /f`。版本号应与安装时一致。关闭后未签名面板可能无法继续加载。

**客户端没有读到 PR。** 先打开 PR 工程和面板，再在新对话里检查。若装了 Codex CLI，可运行 `codex mcp get premiere_pro`。面板的 Watching 路径应和 `~/.premiere-mcp-bridge/commands` 的完整路径一致。若存在不同的同名服务，安装器会停止，保留原配置。请先核对差异。

**反重力的插件页没有更新。** 在本机新对话输入 `/premiere` 检查两项技能，在「插件 → 已安装 → MCP 服务器」核对 `premiere_pro`。若新技能已出现而 MCP 列表仍未刷新，允许使用本机终端时，可让技能用自带脚本读取轨道或混音。剪辑脚本仅开放部分常用操作，并在执行前核实工程和活动序列。使用完整 MCP 工具前请刷新客户端，必要时先保存工作再重新打开反重力。已被停用的服务和权限限制请先由使用者确认。配置说明见 Google 的 [MCP 文档](https://antigravity.google/docs/mcp/) 和 [技能文档](https://antigravity.google/docs/skills/)。

**音频预设缺失。** 若需 PR 直接导出试听 WAV，请安装配套 Media Encoder，或用 `PREMIERE_WAV_PRESET` 指向本机 48 kHz 16-bit WAV 的 .epr 绝对路径。时间线混音可独立使用。

**存储与回退。** 服务在用户目录下的 `.local/share/premiere-codex-hetpatel`。Codex 使用 `CODEX_HOME`（默认 `~/.codex`）下的 `config.toml` 和 `skills/`。反重力使用 `~/.gemini/config/mcp_config.json` 和 `~/.gemini/config/skills/`。面板位于 Mac 的 `~/Library/Application Support/Adobe/CEP/extensions/MCPBridgeCEP` 或 Windows 的 `%APPDATA%\Adobe\CEP\extensions\MCPBridgeCEP`。更换已有文件时会备份到 `~/.local/share/premiere-codex-backups` 下的时间戳目录。备份可能含本机私有配置，请勿上传。单端卸载只移除该端的 `premiere_pro` 注册项和两项技能。其余客户端仍需使用时，请保留共享服务和面板。完全卸载前检查有无旧版需要恢复，保留其他服务与后续改动。

## 开发与复测

在项目根目录执行 `python -m unittest discover -s tests -v` 运行配置和混音测试，执行 `node --test tests/test_actions.mjs` 检查本地剪辑脚本的工程和序列校验。运行 `python install.py --test-root "一个尚不存在的绝对目录"` 隔离试装。用 `--clean-runtime` 可强制单独下载运行时。需要打包时，在 Git 克隆目录运行 `python build_release.py`。生成物和校验值在 release 目录。
