# 安装 VideoMind

## 获取项目

已有本地仓库可跳过下载。首次安装可以请 Agent 将 https://github.com/55kwukai/VideoMind 克隆到本地，或在终端进入想存放项目的目录后执行以下命令。

```sh
git clone https://github.com/55kwukai/VideoMind.git
cd VideoMind
```

没有 Git 也可以[下载 ZIP](https://github.com/55kwukai/VideoMind/archive/refs/heads/main.zip)，解压后进入 `VideoMind-main` 目录。

使用 Agent 时，请打开包含 `setup.sh` 的项目根目录。下文以已验证的 Codex 为例。两个 Skill 共用根目录的脚本和依赖，只复制单个 SKILL.md 无法运行。

## 给安装 Agent 的步骤

1. **先检查，等确认。** 询问或沿用用户指定的功能范围。只做转写和笔记用 `--summary`，还要做封面用 `--cover`，需要额外的抖音主页组件才用 `--all`。不带参数会安装全部。检查本地脚本，再运行下方预检。预检不安装软件或下载模型。
2. **说明影响。** 报告系统、项目绝对路径、已有工具、磁盘余量、下载内容和缺失项。要求 Apple Silicon Mac、macOS 15 或更高版本，以原生 arm64 运行。无需预装 uv 或 Python。报告将复用或下载的组件及位置。若预检时没有可用的 uv，说明可能需要下载共享解释器，正式安装时再确定路径。封面预检会查找 Swift。缺失时说明受影响的功能，按下文处理。模型约 1.5 GiB，分块合并时模型部分可能占用约 3 GiB，依赖、缓存和远程下载另计。未获确认不要安装系统工具、更改全局 Python 或复制到用户级 Skill 目录。
3. **确认后安装。** 从仓库根目录执行用户选择的单条安装命令。主环境在 `.venv/`，模型、包缓存和备用浏览器在 `.cache/`。主页组件另用 `tools/dl-env/`。优先复用本机 Chrome，缺失时首次渲染或扫码登录会下载 Chromium。无需替用户登录。
4. **验证并交付。** 执行所选检查，逐条报告通过、失败和跳过项。封面检查会尝试加载 Swift 和 Vision。出现警告时需说明自动选帧和抠图尚未就绪。检查不验证实际素材效果。用户提供测试素材后再实际转写、渲染或保存笔记，不自动扫描个人目录。最后说明成品位置、卸载方法，并请用户在此项目新建会话。

## 手动执行

以下示例安装两个 Skill 的本地处理能力。选择其他范围时，同步替换两处参数。

```sh
./setup.sh --plan --cover
```

确认后执行

```sh
./setup.sh --cover
.agents/skills/media-summary/scripts/summary check
.agents/skills/video-cover/scripts/cover check
```

仅装总结时跳过最后一行。安装选项决定依赖，两个 Skill 的说明仍在项目中可见。安装主页组件后，封面检查应显示抖音主页已安装。

## uv、Python 与隔离

- 优先复用 PATH 中支持 `uv python find --resolve-links` 和 `uv python install --no-bin` 的 uv。找不到可用版本时，才使用 `.cache/uv-bin/` 中的备用版。备用版缺失或校验失败时，下载 [uv 0.11.15 的 macOS ARM64 发布包](https://github.com/astral-sh/uv/releases/tag/0.11.15)（约 19 MiB），校验压缩包和程序的 SHA-256。脚本不会升级全局 uv 或修改 PATH 和 Shell 配置。
- 当前支持 **CPython 3.12.x**。先查找本机兼容解释器（包括 uv 已管理的版本），再检查旧版项目的 `.cache/python/`。都没有时，由 uv 下载到共享目录，通常是 `~/.local/share/uv/python/`，实际位置以 `uv python dir` 为准。安装时使用 `--no-bin`，不添加用户级 Python 命令。
- macOS 上，`.venv/bin/python` 通常通过软链接引用解释器。多个项目可以共用解释器，各自安装第三方依赖。
- 只有 3.11 或 3.13 等其他版本也可以直接运行安装脚本。当前锁定的 NumPy、SciPy 等要求至少 3.12。`pyproject.toml` 和 `uv.lock` 仅覆盖 3.12 系列，3.13 及以上尚未验证。
- `.venv/` 隔离项目依赖，仍需保留它引用的解释器。若移除了被复用的 Python，请重新运行原安装命令。

## 第一次验证

选择自己有权处理的一段短口播，在 Codex 里用真实文件路径替换示例。

> $media-summary 只转写 ~/Movies/测试.mp4，告诉我 TXT 和 SRT 的位置。

> $video-cover 给刚才的视频做一张 3:4 封面，返回 PNG。

默认成品在 `~/Documents/VideoMind/`，任务缓存在 `~/Movies/VideoMind/`，成功导出满 24 小时后于下次处理时清理。旧用户和自定义路径见[数据位置](docs/usage.md)。拟题、总结时所需文稿进入当前 Agent 会话。

## 常见问题

- **Swift 或 Vision 未就绪**　自动选帧和人像抠图需要 Swift 和 macOS SDK。无需完整 Xcode。经用户确认后执行 `xcode-select --install`，由用户在系统窗口确认安装 [Apple 命令行工具](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools)。若已安装但加载失败，请先在系统设置中检查命令行工具更新。完成后重跑 `cover check`。只做转写、总结或纯文字封面可跳过。
- **找不到 Skill**　检查打开的是仓库根目录，包含隐藏的 `.agents/` 和共享的 `media/`，然后新建会话。
- **权限不足**　如果解压丢失了可执行位，核对脚本后用 `chmod +x setup.sh .agents/skills/media-summary/scripts/summary .agents/skills/video-cover/scripts/cover` 恢复。
- **uv 下载或校验失败**　检查 GitHub Releases 网络连接和项目写入权限，重跑原安装命令。缓存的 uv 校验失败时会重新下载。若下载内容仍不匹配，请停止安装并报告错误，不要跳过校验。
- **Python 下载失败**　检查网络和 uv 共享解释器目录的写入权限后重试。也可提前准备本机可用的 CPython 3.12.x，再运行预检确认路径。
- **模型下载中断**　确认可访问 Hugging Face 且有足够空间，重跑同一命令。反复校验失败时先移走项目内的 `.cache/models/turbo/` 再试，不跳过校验。
- **浏览器启动失败**　检查本机 Chrome 或项目缓存是否可写。首次使用备用浏览器需要联网。检查命令不会测试实际渲染。
- **分享链接失效**　改用本地文件。无需为了处理本地素材安装主页组件。

## 升级与卸载

升级前备份 `videomind.local.json` 和自定义模板，核对数据及导出目录。更新项目源码后重跑原安装命令和检查。缩小安装范围不会删除已有组件。

卸载前停止任务。使用过登录功能时，在环境仍可用时运行 `.agents/skills/video-cover/scripts/cover logout`。确认配置、内部归档和导出文件都已另存，再移走整个专用项目目录。只清理运行环境时移走项目里的 `.venv/`、`.cache/` 和 `tools/`，先核对其中是否还有其他文件。备用 uv 和旧版项目内的 Python 会随 `.cache/` 移除。uv 下载到共享目录的 Python 会保留，其他项目可能仍在使用。不要清理复用的外部 Python、系统 Python、Chrome、全局 uv 缓存或用户的素材目录。
