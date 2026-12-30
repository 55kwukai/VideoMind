## 从素材到成品

本地支持常见音视频和文件夹第一层，也可用获授权的抖音分享链接。下载可能受网络或平台限制，可改用本地文件。转写默认普通话。标题和总结由当前 Agent 根据文稿撰写，HTML/CSS 离线生成封面，无生图模型。只要转写时，Skill 不把正文交给 Agent。总结和拟题时所需的文稿会进入当前会话，敏感素材请先确认使用范围。

**封面**　先确定画面，再选表达气质。喜欢某一版，可以告诉 Agent「以后都用这版，署名山野来信」。未保存风格时视频按画面动态排版，纯音频默认深蓝声波，每条一张 1080×1440。需要对比时可先用同一标题试两三款。多人视频请指定单人时间点或自备照片。手动指定原景且未指定时间时截取约 30% 位置，关键操作请指定秒数。需要靠画面才能理解的无声演示暂不支持自动拟题。

**按形式记住模板**　运行 `"$C" prefer talking-head --style purple-orbit` 或 `"$C" prefer podcast --style ink`，分别保存口播和播客偏好。支持 talking-head、interview、podcast、vlog、screencast、product。模板只看表现形式和个人选择，语音只负责文案。视频依赖 Swift 和 Vision 抽帧，按单人近景、多人同框、密集文字推断口播、访谈、录屏。未锁定模板时，根据人物大小、背景复杂度、已有文字和上下留白选择抠图、原景卡片、全屏小字或不加字。可用 --adaptive 临时忽略模板偏好。Vlog、产品展示和不确定的画面可用 `render 批次号 --format vlog` 等明确指定。单次调整不会覆盖偏好。

**总结**　可选通用、深度学习、访谈、会议和多来源综合。可直接修改对应的 Markdown 提示词。重要观点要求对照字幕核实时间，无法核实会省略。转写可能误听人名、数字和同音字，分享前请复核。

**交付**　默认在 `~/Documents/VideoMind/` 下，按日期和标题保存。封面导出到 `Covers/`，笔记导出到 `Summaries/`。只有明确要求转写稿或字幕才会写入 `Transcripts/`。线上取发布日期，本地取修改日期。多来源用首条素材日期与汇总标题。内容相同复用，同名不同内容追加编号。改导出文件不会改写内部文稿。

## 个人配置与数据

可把 [配置示例](../videomind.example.json) 的字段合并到仓库根目录 `videomind.local.json`，不提交个人配置。旧版 style、mode 仅作为个人口播的兼容设置。支持 creator、ratio（3:4 或 9:16）和 output。未配置时无署名。用 VIDEOMIND_CONFIG 可切换配置文件。单次命令参数优先。

内部数据默认在 `~/Movies/VideoMind`，已有 `~/Movies/douyin-cover` 时继续沿用。可设 VIDEOMIND_DATA（兼容 DOUYIN_DATA），此时成品默认在其 Exports 下。VIDEOMIND_OUTPUT 始终优先，可指向知识库。请使用绝对路径，避开项目运行目录。

- 本地素材直接读取，处理和改版时请保留原文件。远程下载、转写、选帧、人像和历史版本临时存入 `works/`。修改文稿请另存为作品目录下的 `修订.txt`，重新 run 后再拟题或总结。原稿.srt 仍对应原转写。
- 成功导出后可复用缓存 24 小时。下次 scan、run、render 或 save 时检查到期项目，无后台任务。批次过期后重新扫描并处理。多条任务按作品清理，未完成的批次保留记录。同一素材仍被其他未完成任务使用时暂缓清理。
- 只自动清理新版创建的已完成任务缓存。未交付、失败、旧版归档、人工修订、用户原件和导出成品均保留。不要在缓存内直接修改自动生成的文件，长期需要的内容请单独导出。
- batches/ 是任务记录，previews/ 是含本机路径的封面预览。分享时选成品，先核查隐私。不要公开整个工作目录。
- 扫描抖音主页需要 --all。仅封面入口会用项目登录态，执行 `"$C" login` 后本人在独立浏览器窗口扫码，`"$C" logout` 删除本地凭证。凭证明文位于 .cache/douyin-auth/cookies.json，权限 0600。登录不保证列表完整。不会发布作品。

## 命令行与维护

在项目根目录执行以下命令。先设置脚本路径，再按需选择步骤。

```sh
S=.agents/skills/media-summary/scripts/summary
C=.agents/skills/video-cover/scripts/cover
```

```sh
"$S" scan "$HOME/Music/访谈.m4a"
"$S" run 批次号  # 总结前准备文稿，不额外导出
# 单独交付文稿或字幕时，在 run 后加 --export txt、--export srt 或 --export both
"$S" save 批次号 --only 1 < 单篇.md  # 仅归档已写好的内容
"$C" scan "$HOME/Movies/素材" --audio
"$C" run 批次号 --only 1
# Agent 按标题规范写好作品目录的 titles.json 后
"$C" render 批次号 --only 1 --mode text --style paper
```

scan 支持 --since、--until、--limit、--exclude。失败项可用 --only 重试，已识别的远程作品可用 --only N --file 本地文件 补录。改样式可直接 render。[标题规范](../.agents/skills/video-cover/references/titles.md) · [完整封面流程](../.agents/skills/video-cover/SKILL.md) · [总结流程](../.agents/skills/media-summary/SKILL.md)。

主环境由 uv.lock 锁定，FFmpeg 来自 imageio-ffmpeg。模型在 .cache/models/turbo，model.py 校验固定提交的文件摘要。run 可传 --model 指定本地 MLX 模型。可选的 jiji262/douyin-downloader 固定源码提交和归档摘要，tools/dl-env 由 downloader.lock 隔离。[隔离测试](../tests/README.md)运行 `./tests/experiment.sh .venv/bin/python -B -m unittest discover -s tests -v`，完整测试需要 --all。

停用单个 Skill 时移走对应的 .agents/skills 子目录，如有旧 douyin-cover 入口也同时移走，重开会话。保留共享 media/ 与环境。卸载全部时先停止任务并登出，再移走项目的 .venv、tools、.cache 和两个 Skill 及旧入口。保留个人配置、内部数据和成品。无需清理全局缓存。

[发布前验证与评测清单](release-checklist.md)
