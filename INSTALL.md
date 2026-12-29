# 安装 VideoMind

在 Codex 中打开完整仓库。两个 Skill 共用根目录的脚本和依赖，只复制单个 SKILL.md 无法运行。

## 给安装 Agent 的步骤

1. **先检查，等确认。** 询问或沿用用户指定的功能范围。只做转写和笔记用 `--summary`，还要做封面用 `--cover`，需要额外的抖音主页组件才用 `--all`。不带参数会安装全部。检查本地脚本，再运行下方预检。预检不安装软件或下载模型。
2. **说明影响。** 报告系统、项目绝对路径、已有工具、磁盘余量、下载内容和缺失项。要求原生 Apple Silicon Mac、uv 和可用的 Python 3.12.13。自动选帧依赖 Swift 和 Vision，另用 `xcrun --find swift` 检查。人像模式需 macOS 14+。模型约 1.5 GiB，分块合并时模型部分可能占用约 3 GiB，依赖、缓存和原片副本另计。未获确认不要安装系统工具、更改全局 Python 或复制到用户级 Skill 目录。
3. **确认后安装。** 从仓库根目录执行用户选择的单条安装命令。主环境在 `.venv/`，模型、包缓存和备用浏览器在 `.cache/`。主页组件另用 `tools/dl-env/`。优先复用本机 Chrome，缺失时首次渲染或扫码登录会下载 Chromium。无需替用户登录。
4. **验证并交付。** 执行所选检查，逐条报告通过、失败和跳过项。检查只覆盖基础环境。用户提供测试素材后再实际转写、渲染或保存笔记，不自动扫描个人目录。最后说明成品位置、卸载方法，并请用户在此项目新建会话。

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

## 第一次验证

选择自己有权处理的一段短口播，在 Codex 里用真实文件路径替换示例。

> $media-summary 只转写 ~/Movies/测试.mp4，告诉我 TXT 和 SRT 的位置。

> $video-cover 给刚才的视频做一张 3:4 封面，返回 PNG。

默认成品在 `~/Documents/VideoMind/`，内部数据在 `~/Movies/VideoMind/`。旧用户和自定义路径见[数据位置](docs/usage.md)。拟题、总结时所需文稿进入当前 Agent 会话。

## 常见问题

- **找不到 Skill**　检查打开的是仓库根目录，包含隐藏的 `.agents/` 和共享的 `media/`，然后新建会话。
- **权限不足**　如果解压丢失了可执行位，核对脚本后用 `chmod +x setup.sh .agents/skills/media-summary/scripts/summary .agents/skills/video-cover/scripts/cover` 恢复。
- **Python 不匹配**　执行 `uv python find --offline 3.12.13`。请先解决缺失的解释器，安装脚本禁用自动下载 Python。
- **模型下载中断**　确认可访问 Hugging Face 且有足够空间，重跑同一命令。反复校验失败时先移走项目内的 `.cache/models/turbo/` 再试，不跳过校验。
- **浏览器启动失败**　检查本机 Chrome 或项目缓存是否可写。首次使用备用浏览器需要联网。检查命令不会测试实际渲染。
- **分享链接失效**　改用本地文件。无需为了处理本地素材安装主页组件。

## 升级与卸载

升级前备份 `videomind.local.json` 和自定义模板，核对数据及导出目录。更新项目源码后重跑原安装命令和检查。缩小安装范围不会删除已有组件。

卸载前停止任务。使用过登录功能时，在环境仍可用时运行 `.agents/skills/video-cover/scripts/cover logout`。确认配置、内部归档和导出文件都已另存，再移走整个专用项目目录。只清理运行环境时移走项目里的 `.venv/`、`.cache/` 和 `tools/`，先核对其中是否还有其他文件。不要清理系统 Python、Chrome、全局 uv 缓存或用户的素材目录。
