# SAM 3 与 Depth Anything 3

从本页按交付物选一路。仅分析、写提示词时不运行模型。原片未授权上传时全部素材留在本地，模型和依赖由现有可信环境提供。脚本从 ZSQ 根目录执行；不同模型可用不同 Python 环境。中间文件按项目、镜号和输入版本隔离，输出目录必须是新目录。

| 用户目标 | 执行路径 |
| --- | --- |
| 只抠指定人物、武器或保护配角 | SAM 3 提取独立遮罩，核实对象后停在 PNG |
| 原片只做红蓝标记、检查遮挡 | SAM 3 → 核实 ID → paint。分色仅标注可见轮廓 |
| 原机位白模、动作与空间预演 | 仅转白模时保留原 V2 路径。[白模换皮](ai-media.md#白模换皮)默认走标准小人。指定 DA3、V3 或需要多帧深度时用 DA3 → 《喝雨》 |
| 石膏质感分色预演，保留彩色环境 | 同一原片分别做 SAM 3、DA3 白模，用 paint 的 --clay 仅在选区取白模明暗 |
| 正式换角、消除旧衣甲轮廓 | 先判断是否允许局部重绘，再按[原位换角](ai-media.md#已有成片的原位换角)处理。遮罩和深度只作为中间材料 |

## 开始前

- 先按[切镜流程](../subskills/zsq-ai-production/references/shot-workflow.md#分镜提取)核对原帧。一次只传一段已核实无切镜的 CFR 工作片，记录它在原片中的帧区间。跨切点重置跟踪、机位与深度比例。VFR 先建立时间戳对应表，不直接改帧率。长镜先小段测资源，技术分段交界处重新核对身份、遮挡和深度，不能把分段伪装成真实切镜。
- 检查 Python、NumPy、OpenCV、FFmpeg、ffprobe。只加载需要的模型。按实际权重核实使用范围、授权和环境。缺依赖、权重或显存时保留原始文件，说明可执行步骤，不自动下载、改环境、换模型或调用收费接口。模型不可用时可以检查已有缓存。只有真实推理完成并验证后才能称已跑模型。
- 脚本不生成音频。保留原声用原片时间轴，禁止重造；用户要新增声音时遵循[生成前确认](../subskills/zsq-ai-production/references/sound.md#生成前确认)。

## SAM 3 遮罩

使用 [Meta SAM 3](https://github.com/facebookresearch/sam3) 的 3.0 视频接口与已获访问权的本地匹配权重，要求 CUDA。先核对主体类别，按需把 person 换成 weapon 等具体概念。每次一个类别，每个会话的编号独立，不能按编号或屏幕左右跨镜认人。

```sh
python scripts/vision_pass.py sam3 shot.mp4 masks --checkpoint /models/sam3.pt --text person
python scripts/vision_pass.py paint shot.mp4 colors --masks masks --colors 4=FF0000 9=0066FF
```

- 查看 masks/manifest.json 的 tracks，按首现、交叉、最大遮挡、再出现与退场核对各 ID 的逐帧二值 PNG，建立角色映射。示例 4 和 9 必须换成实测值。跟丢、串人或重现分配新 ID 时先分段复核，不自动认定身份。仅选用户指定的人，单人只传一个 ID。武器、倒影、水花及特效需单独检查，不假定人形遮罩包含它们。
- paint 输出原尺寸 PNG 序列。无遮罩处保留源片解码像素，已知冲突区域回退原像素；manifest 的 review 记录缺席和重叠，分别确认正常离场还是漏跟。错分、遗漏和身份交换仍可能未被检测到。PNG 按原片同帧复核，不能用有损预览判断像素完全一致。遮罩填色会保留旧衣甲外轮廓，不能代替无衣甲人偶重建。

## DA3 深度与白模

使用 [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3) 的 depth_anything_3 包和本地完整模型目录（config.json 与匹配的权重）。未指定版本且允许代选时优先评估 DA3-SMALL 或 DA3-BASE。不同权重许可存在差异，不能按仓库代码许可推定商用范围。

```sh
python scripts/vision_pass.py da3 shot.mp4 depth3 --model /models/DA3-SMALL --window 8
python scripts/rain_clay.py shot.mp4 clay.mp4 --cache depth3 --cuts --depth-output depth-preview.mp4
python scripts/vision_pass.py paint shot.mp4 shaded --masks masks --colors 4=FF0000 9=0066FF --clay clay.mp4
```

最后一行只在需要带明暗的分色且已取得同源遮罩时执行。核实白模与原片同源同帧，脚本检查时长对应的帧数、帧率和宽高比，不能凭相同规格证明同源。

- 每窗联合估深度，相邻窗重叠两帧，按重叠深度比中位数校准尺度。先保留前窗结果，只追加新帧。缓存为近大远小的相对逆深度，统一镜内归一化范围。输出 manifest 后检查无 da3.pending 标记；缓存不全、源文件指纹不符或混传 V2 权重时停止。不要把临时目录当完成品。
- 模型返回相机参数时分窗保存在 camera_*.npz。参数属于各自预测空间，内参对应模型处理尺寸，窗口间未做世界坐标配准。不能直接当作真实焦距、米制距离或 UE 摄影机轨迹。
- 审核首尾、窗交界、快速动作、脸手与前后景。检查深度反转、跳变、边缘光晕、漂移和接触处形变。必要时在同一短段与 V2 对照。深度图只反映可见表面，不能推断被遮住的背面。按[白模验收](../subskills/zsq-ai-production/references/review-checklist.md#人物白模验收)分别记录事实与待核项。

## 可选静音预览

仅需要预览时用 manifest 中的实际 fps 替换示例帧率，另存文件。若尺寸为奇数，优先保留原 PNG 或明确预览补边，不能静默裁切。

```sh
ffmpeg -n -framerate 30000/1001 -i colors/%06d.png -an -c:v libx264 -pix_fmt yuv420p preview.mp4
```

交付前复核帧数、实测切点、音轨与原帧映射。进入全能参考前逐项核实平台槽位和本轮白名单。没有专用输入能力时仅在本地分析，不能把遮罩或深度图当人物设定图、首帧或尾帧自动上传。
