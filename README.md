# VideoMind

**把中文视频做成封面，把值得回看的片段整理成笔记。**

在 Codex 中给出本地视频、录音或文件夹路径。两个项目级 Skill 共用一份转写稿，可以单独使用。首版面向 Apple Silicon Mac。

[让 Agent 帮我安装](INSTALL.md) · [查看总结样例](docs/examples/summary.md) · [使用指南](docs/usage.md) · [反馈问题](CONTRIBUTING.md)

| 人像 · 紫色光轨 | 人像 · 橙黑斜切 | 纯文字 · 深蓝声波 |
| :---: | :---: | :---: |
| ![发条朋友圈，纠结20分钟，紫色人像版](docs/examples/portrait.png) | ![橙黑版](docs/examples/orange.png) | ![深蓝声波版](docs/examples/audio.png) |

## 一条视频，两种用法

上面三张封面都来自 [Tech 阿凯的这条口播](https://www.douyin.com/video/7706953765791267556)。默认每条视频生成一张，想比较风格时可以请 Agent 多做几版。

**准备发布**　把下面的路径换成自己的文件。

> $video-cover 给 ~/Movies/我的口播.mp4 做一张 3:4 封面。先保留原景，字小一点。

**留作笔记**　继续在同一个项目里说。

> $media-summary 把刚才的视频整理成一篇笔记，标出最值得回听的片段。

[打开完整 Markdown 笔记](docs/examples/summary.md) · 节选

> **01:37–02:13**　聚餐时说“都可以”，被冒犯时笑笑带过。讲者认为，朋友从这些反应里很难知道你的偏好和边界。

默认按画面和个人偏好排版，语音仅用于文案。[浏览九款预设](docs/gallery/) · [自动选帧](.agents/skills/video-cover/references/styles.md)

## 开始使用

用 Codex 打开整个仓库，把下面这段发给 Agent。

> 请阅读仓库根目录的 INSTALL.md，帮我安装 VideoMind 的封面和总结功能。先检查环境、下载量和安装位置，等我确认后再安装并验证。只在本项目里安装。

手动安装需预装 uv 和 Python 3.12.13。首次下载约 1.5 GiB 模型，另需依赖和临时空间。自动选帧需要 Swift，建议使用 macOS 14+。如未安装 Chrome，首次渲染会额外下载项目专用 Chromium。

```sh
./setup.sh --plan --cover
./setup.sh --cover
```

安装后在仓库中新建 Codex 会话。只要转写和总结可将两处参数换成 `--summary`。

| 你可以直接说 | 结果 |
| --- | --- |
| $video-cover 给 ~/Movies/本周素材 里的视频各做一张封面 | 默认 1080 × 1440 PNG |
| $media-summary 只转写 ~/Music/采访.m4a，不做总结 | TXT 原稿和 SRT 字幕 |
| $media-summary 比较这两段访谈，保留分歧和时间点 | Markdown 笔记，支持[五种提示词](.agents/skills/media-summary/prompts/) |

成品默认在 `~/Documents/VideoMind/`。本地文件无需登录，也支持可访问的附件路径和获授权的抖音分享链接。其他平台请先提供本地文件。

**数据边界**　转写、选帧和 HTML/CSS 渲染在本机执行，不调用生图模型。拟题和总结会把所需文稿交给当前 Agent，可能产生模型费用。无有效语音时请补充文案。人名、数字和自动裁切建议发布前复核。

[安装、升级与卸载](INSTALL.md) · [配置与数据位置](docs/usage.md) · [版本记录](CHANGELOG.md)

## 许可证

项目代码采用 [MIT 许可证](LICENSE)。第三方组件和示例中的第三方素材由各自权利人授权，详见[依赖与素材记录](docs/dependencies.md)。
