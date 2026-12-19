# 第三方组件

这是独立维护的安装和技能套件，未附带 Adobe、Codex 或 Google Antigravity 应用。为便于复现，安装程序使用锁定的依赖，保留包中的作者信息、许可证和声明。

- [hetpatel-11 / Adobe Premiere Pro MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) 采用 MIT 许可，版权归 hetpatel-11 所有。固定的 npm 版本为 `adobe-premiere-pro-mcp@1.3.0`。发布包包含原始 npm 归档及其中的 LICENSE.md。本套件仅在安装后对用户本地副本中的名称映射应用可回退的中文补丁。
- [package-lock.json](package-lock.json) 记录各 npm 包的原始地址、版本、许可及 SHA-512 完整性摘要。分发 ZIP 以未经修改的归档保留这些文件。安装时逐包检查摘要，不执行第三方 npm 安装脚本。
- [Tomli 2.2.1](https://pypi.org/project/tomli/2.2.1/) 的通用 Python wheel 用于 Python 3.9–3.10 读取 TOML，包含 MIT 许可。
- [runtime.json](runtime.json) 列出缺少工具时使用的 [Node.js](https://nodejs.org/dist/v24.22.2/)、[ffmpeg-binaries](https://pypi.org/project/ffmpeg-binaries/1.1.0/)、[@ffmpeg-installer/darwin-arm64](https://www.npmjs.com/package/@ffmpeg-installer/darwin-arm64) 和 [@ffprobe-installer/darwin-arm64](https://www.npmjs.com/package/@ffprobe-installer/darwin-arm64) 下载地址与 SHA-256。这里不分发对应的二进制文件。有需要时由目标电脑直接下载。缺少 NumPy 时使用本机 Python 的 pip 获取适配平台的预编译 wheel。
