# VideoMind

**为中文视频生成封面，把值得回看的片段整理成笔记。**

VideoMind 是一套面向中文音视频的 Agent Skills。给出本地视频、录音或文件夹路径，就能制作封面或整理笔记。两个 Skill 可单独使用，也能复用同一份转写稿。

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

## 不同画面怎么排版

| [访谈片段](https://www.douyin.com/video/7564068389666484404) | [简佳人儿](https://www.douyin.com/video/7716915963300799970) | [郑点小铃钱](https://www.douyin.com/video/7722409221485274852) |
| :---: | :---: | :---: |
| ![横屏访谈按人脸裁切](docs/examples/interview.png) | ![竖屏口播保留原景](docs/examples/talk.png) | ![网球日常避开片头大字](docs/examples/vlog.png) |
| 横屏单人镜头放大主体 | 让出底部字幕区 | 跳过大字片头，标题放上方 |

这些是实际测试输出。网球视频使用分享文案拟题。默认根据画面和已保存的偏好选版，音频仅用于文案。可指定时间点、换照片、改标题，或让 Agent 记住某种形式的风格。[浏览九款预设](docs/gallery/) · [了解自动选帧](.agents/skills/video-cover/references/styles.md)

## 开始使用

首版需要搭载 Apple 芯片的 Mac 和 macOS 15 或更高版本，已在 Codex 验证。其他 Agent 需要能读取本地文件、执行命令并加载项目中的 `.agents/skills/`，兼容性尚未验证。

**让 Agent 安装**　直接把下面这段发给 Agent。

> 请把 https://github.com/55kwukai/VideoMind 克隆到本地。如果已有本地仓库，请直接使用。阅读仓库根目录的 INSTALL.md，帮我安装封面和总结功能。先检查环境，告诉我下载量和安装位置，等我确认后再安装并验证。Skill 只装在项目内。

**手动安装**　在终端进入想存放项目的目录，运行以下命令。没有 Git 也可以[下载 ZIP](https://github.com/55kwukai/VideoMind/archive/refs/heads/main.zip)，解压后在终端进入 `VideoMind-main` 目录，跳过下面两行。

```sh
git clone https://github.com/55kwukai/VideoMind.git
cd VideoMind
```

首次下载约 1.5 GiB 模型，另需依赖和临时空间。自动选帧和人像抠图需要 Swift，安装 Apple 命令行工具即可，无需完整 Xcode。如未安装 Chrome，首次渲染会额外下载项目专用 Chromium。

```sh
./setup.sh --plan --cover
./setup.sh --cover
```

安装后在仓库中新建会话。以下示例使用 Codex 的调用方式。只要转写和总结可将两处参数换成 `--summary`。

| 你可以直接说 | 结果 |
| --- | --- |
| $video-cover 给 ~/Movies/本周素材 里的视频各做一张封面 | 默认 1080 × 1440 PNG |
| $media-summary 只转写 ~/Music/采访.m4a，不做总结 | TXT 原稿 |
| $media-summary 比较这两段访谈，保留分歧和时间点 | Markdown 笔记，支持[五种提示词](.agents/skills/media-summary/prompts/) |

成品默认在 `~/Documents/VideoMind/`。做封面只导出 PNG，写笔记只导出 Markdown。需要转写稿或字幕时直接告诉 Agent。已完成任务的缓存可复用 24 小时，之后在下次处理时清理。

本地文件无需登录，也支持可访问的附件路径和获授权的抖音分享链接。其他平台请先提供本地文件。

**数据边界**　转写、选帧和 HTML/CSS 渲染在本机执行，不调用生图模型。拟题和总结会把所需文稿交给当前 Agent，可能产生模型费用。无有效语音时请补充文案。人名、数字和自动裁切建议发布前复核。

[安装、升级与卸载](INSTALL.md) · [配置与数据位置](docs/usage.md) · [版本记录](CHANGELOG.md)

## 许可证

项目代码采用 [MIT 许可证](LICENSE)。第三方组件和示例中的第三方素材由各自权利人授权，详见[依赖与素材记录](docs/dependencies.md)。
