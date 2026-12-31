# 动态构图与个人偏好

1. 明确传入 --mode、--style、--photo 或 --classic 时走手动流程。仅 --format 指定表现形式，--frame 指定画面。已保存的该形式偏好优先，老配置的全局 mode/style 只兼容个人口播。--adaptive 只在本次忽略模板偏好，仍保留署名和比例，不改配置。
2. 没有锁定时，视频通过本机 Swift / Vision 均匀抽 18 帧初判构图。指定 --frame 时直接使用指定时间点，跳过自动精选。用明显单人近景、多人同框或密集文字占有效帧三分之二判断口播、访谈、录屏。其余按画面处理。Vlog、展示和交替特写的访谈若需使用该类已存偏好，可明确指定 --format。纯音频按播客处理。
3. 结合明暗、人脸完整度、疑似闭眼、人物占比、中央细节和字幕密度选帧。优先避开已有大字的帧，选中有大字的画面则保留原图。已有顶部标题及多处文字、录屏或上下均被占用时优先保留完整画面，不另加字。宽屏单人镜头按脸部位置裁切，照片占高度 75%（大特写 70%），下方单独放小标题。人脸下方留白充足时收掉底部字幕区。其他近脸和过宽画面使用独立原景卡片。背景杂乱且人脸适中、无明显叠字时才尝试抠图，失败退回原景。横向演讲近景保留舞台并从画面取色。其他画面按上下留白、亮度选小字位置和对比色。算法只能估计，不能读懂画面含义。检查输出再交付。原画无叠字时不显示署名，多标题比较时用带标题的版式。
4. 音频与文稿只用于文案，禁止据此选择模板。实际决策在 versions 下的 titles.json 记录 format、mode、style 和动态检测 observation（含时间点），不使用生图模型。

未指定时间点或图片时，人像和原景模式会按时长粗选 30～120 帧，再在候选附近精查并复核原分辨率画面。自动检测会排除已识别的抖音片尾卡。已有自动构图时，若精选帧不适合当前版式，则保留原选帧。

支持 talking-head 个人口播、interview 访谈、podcast 播客、vlog 生活记录、screencast 录屏、product 展示。保存偏好时口播默认 portrait，播客默认 text，其他默认 scene。下表是可手动选择的模板。

例如 `cover prefer talking-head --style orange-cut` 与 `cover prefer podcast --style ink` 互不影响。单次用 `cover render 批次号 --format vlog --style paper` 不写入偏好。单独指定 --mode 或 --style 是手动选版；指定照片或时间点并希望沿用某种形式偏好时同时传 --format。旧几何版 --classic 仅手动使用，固定配色。


| 模式 | 画面选择 |
|---|---|
| --mode portrait | Vision 选单人正脸、抠图并自动校正面部亮度，保留原图。不能核验身份。多人或失败时用 --frame 秒数指定单人画面，或 --photo 单人照片。音频需要照片。 |
| --mode scene | 保留背景。未指定时间点时也会自动选帧。可传 --frame 秒数。自动时间点没有语义判断，录屏应检查关键区域是否完整。 |
| --mode text | 播客默认。无图片，适合观点和播客。 |
| --mode asset | 必须用 --photo 本地图片路径。完整展示自备照片或截图，不抠图。 |

| --style | 可用模式 | 气质 |
|---|---|---|
| purple-orbit（D） | portrait | 紫色光轨，沉浸、探索 |
| orange-cut（B） | portrait | 橙黑斜切，果断、直率 |
| neon（A） | portrait | 荧光未来，活泼、实验 |
| paper | text、scene、asset | 极简白，清晰、理性 |
| ink | text、scene、asset | 黑白沉思，克制、凝练，图片转灰度 |
| editorial | text、scene、asset | 杂志红，鲜明、有立场 |
| linen | text、scene、asset | 暖色随笔，亲近、舒缓 |
| midnight | text、scene、asset | 深蓝声波，沉稳、专注 |
| signal | text、scene、asset | 黄色宣言，直接、醒目 |
