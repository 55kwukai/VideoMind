# 发布前验证

## 交付范围

在根目录核对待发布提交，确保 README 和示例都已提交。只从已审查的 Git 提交生成候选包，未提交的修改不会进入压缩包。

```sh
git status --short
git ls-tree -r --name-only HEAD
mkdir -p dist
git archive --format=zip --prefix=VideoMind/ -o dist/VideoMind-0.1.0-beta.zip HEAD
unzip -t dist/VideoMind-0.1.0-beta.zip
```

核对以下内容及脚本的可执行位。

- README.md、INSTALL.md、CHANGELOG.md、CONTRIBUTING.md、.github/ISSUE_TEMPLATE、setup.sh、model.py、pyproject.toml、uv.lock、downloader.lock、.gitignore、videomind.example.json
- media 下的 Python 源文件、tests 下的测试源文件、docs 下的说明和公开示例图
- .agents/skills 下的 video-cover 与 media-summary 源码、模板、说明，新安装包省略旧兼容入口
- 确认包含 MIT LICENSE 及所需第三方声明，检查示例图、文稿和链接中是否含个人信息

不得打包个人配置、.cache、.venv、tools、登录凭证、真实用户输入、归档或历史导出。核对打包后的实际文件清单。确认依赖、模型、字体及示例的分发条件。换一台没有旧缓存的 Apple Silicon Mac 从零安装，测试安装、升级、停用一个 Skill 和全部卸载，确认成品与共享环境未被误删。

## 体验验证

招募不同表达风格的创作者，用获得授权的素材。每个作品单独记录首次结果、返工原因及最终采用情况，失败也计入总数。不要在公开仓库保存私人原片或文稿。

| 样本 | 期望结果 | 检查方法 |
|---|---|---|
| 单人口播，含逆光、眼镜和手势 | 人像自然，标题有依据 | 放大看边缘和眼睛，缩到手机列表宽度检查可读性 |
| 多人访谈，含嘉宾单人画面 | 不擅自认定谁是创作者 | 改用指定时间或照片，核验人物 |
| 录屏教程 | 关键操作完整 | 对照原画，必要时指定截图，检查是否裁掉信息 |
| 纯音频 | 可直接导出纯文字封面 | 不需人脸和视频帧 |
| 无语音或严重幻听 | 暂停拟题 | 检查有无编造内容 |
| 同一作者连续五条 | 风格与署名一致 | 对比成品并检查单次调整未改默认配置 |
| 同一主题两段相反的访谈 | 保留分歧与适用条件 | 逐一回听时间点，检查是否混淆说话人 |
| 会议与课程 | 不编造决策或补齐缺失论据 | 核对人名、同音字、数字、否定词、待定事项 |

比较两版提示词时固定文稿、模型和任务，隐藏版本并交换展示顺序。逐条记录事实错误、重要遗漏、无法回溯的引用以及用户是否愿意收藏。封面记录首次无需修改即可采用的数量与全部请求数。样本少时同时报告分子、分母和失败案例。

[依赖与素材记录](dependencies.md)
