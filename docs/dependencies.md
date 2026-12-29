# 依赖与素材记录

源码候选包不包含模型权重、浏览器、第三方下载器源码或安装环境。安装时会按配置另行取得组件。

| 组件 | 来源与固定方式 |
| --- | --- |
| MLX Whisper、imageio-ffmpeg、Playwright 等 | [Python 依赖锁](../uv.lock)，封面依赖按需安装 |
| 中文转写使用的 Whisper large-v3-turbo | [模型仓库](https://huggingface.co/mlx-community/whisper-large-v3-turbo/tree/a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb) · [下载及摘要校验](../model.py) |
| 可选抖音主页组件 | [jiji262/douyin-downloader](https://github.com/jiji262/douyin-downloader/tree/4de26bb136282e078d3644449c5ec959853a7ab5) · [源码归档校验](../setup.sh) · [独立依赖锁](../downloader.lock) |
| 浏览器与系统能力 | 优先使用本机 Chrome，备用 Chromium 由 Playwright 下载。自动构图依赖本机 Vision。未附带系统字体文件。 |

示例图与对应作品的权利归各自权利人。公开前分别核实代码许可、依赖分发条件和图片展示授权。
