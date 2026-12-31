# 在隔离目录验证两个 Skill

日常生成、试做和比较不同封面都走普通 Skill 入口，照常保留导出成品。即使在开发仓库中，也不要仅凭“试试”“测试”等措辞切换到临时目录。只有开发调试、回归验证等可丢弃的任务才使用下方脚本。

从仓库根目录启动测试子 Shell。每次启动都会在 `.cache/experiments/` 下创建独立目录，终端第一行显示路径。

```sh
./tests/experiment.sh
"$C" check
"$S" check
"$C" scan "/绝对路径/已授权样片.mp4"
# 按需要继续 run、render 或 save
exit
```

在同一个子 Shell 中完成一组对比。也可以运行 `./tests/experiment.sh .venv/bin/python -B -m unittest discover -s tests -v`。工作数据写入 `work/`，导出写入 `outputs/`，测试偏好写入 `preferences.json`。通过这两个入口测试时禁用登录和退出，主页只做匿名请求。代码、模型和运行环境仍然共享。不要在测试命令中直接修改个人目录。

## 测试目录的保留期限

原视频放在测试目录外，直接传路径。脚本退出后保留 24 小时，下次启动脚本时清理到期的整个测试目录，包括测试导出、配置和失败任务。运行中的会话、没有标记的旧目录和链接指向的外部文件会保留。没有后台定时任务。需要长期对比的图片请在退出前另存到测试目录外。

## 回归用例

使用自制或获授权的样片。先固定同一段素材、标题、署名、尺寸和指定帧，单独比较排版。测试自动选帧时去掉指定帧，记录选中时间。按以下标准检查手机缩略图和原图。

| 样片 | 检查内容 |
| --- | --- |
| 单人口播，眼镜或逆光 | 眼睛清晰，发丝、镜框和肩部边缘自然，曝光不过度 |
| 有硬字幕的人物近景 | 标题不压脸，不和字幕重叠，人物占比合适 |
| 双人访谈和嘉宾特写 | 不裁掉对话主体，避免错误抠图 |
| 烹饪、产品演示 | 菜品或产品完整，文字避开操作区域 |
| 网球、舞蹈等运动 | 主体清楚，动作完整，避开模糊帧和片头 |
| 混剪、录屏 | 优先保留画面已有信息，不重复叠字 |
| 纯音频、会议 | 可生成文字封面，笔记保留分歧和可核对的时间点 |
| 同一素材先制图再总结 | 复用转写，默认仅交付 PNG 和 Markdown，原文件不变 |

每次记录样片代号、版本、通过项、失败原因和返工次数。不要把私人样片、文稿、凭证或未获发布许可的图片提交到 Git。更多检查见[发布清单](../docs/release-checklist.md)。

## 可选运行记录 v1

在上面的隔离子 Shell 中、执行 scan 前设置以下变量。每次独立任务使用新的文件和编号，同一任务的所有命令继承这两个变量。

```sh
export VIDEOMIND_TRACE="$VIDEOMIND_TEST_DIR/product.jsonl"
export VIDEOMIND_RUN_ID="trial-001"
```

默认关闭。调用方提前创建父目录，提供专用文件的绝对路径，负责留存和删除。每行一个 JSON 对象，追加写入，新建文件权限 0600。写入失败不影响交付，缺失或不完整的记录应标为诊断信息不足。不要将普通命令输出视为脱敏记录。

- 通用字段为 v=1、ts_ms（Unix 毫秒）、pid、run_id（1–128 个英文字母、数字、点、下划线或短横线，否则为 null）、event。允许增加字段和事件。batch 关联同一批次，item 为从 1 开始的素材序号。process 下有 skill 和 action。阶段成对出现 .start 和 .ok 或 .error，结束时带 elapsed_ms。错误只记录类型。
- scan 给出数量和失败数。acquire、transcribe、transcript.cache、transcript.ready、transcript.export 记录导入、转写、复用、修订稿和导出。summary.save 覆盖保存阶段，summary.export.items 列出引用序号。item.error 标识单项失败。
- cover.render 内的 title.validated 表示原句与强调词校验通过，不能证明标题质量。layout.policy、layout.initial、layout.final 记录决策方式和实际模板。frame.probe.samples 含时间、画面类别及片尾过滤结果。frame.rank.candidates 含秒数、分数、质量标记和入围状态，face_mismatch 列出人数不匹配的时间。frame.verify 和 frame.finalists 记录复核及质量筛除。frame.reject 和 frame.fallback 解释构图保护和回退。frame.selected 给出取图来源和时间，原景为请求时间，人像为 Swift 返回时间，纯文字无需取帧。
- frame.cache 命中时直接复用 seconds 数组，跳过排序与复核。portrait.cache、render.cache 分别标记抠图和渲染复用。cover.export 表示导出步骤完成，仍需检查实际文件。重试可能产生多个同名事件。
- 不写入原片路径、链接、登录信息、标题、转写正文或笔记。调用方从隔离工作目录和成品目录核对内容，另行采集 Agent 操作与用量。运行记录不负责打分。
