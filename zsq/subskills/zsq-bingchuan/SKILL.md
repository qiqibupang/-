---
name: zsq-bingchuan
description: 冰川、冰川 MCP、生图、改图、生视频、查询样片、转正、报价。用于核对模型、输入槽、费用、授权和异步任务。仅写提示词时不提交。
---

# 冰川 GPT MCP

GPT 生成新音频前先问用户是否需要，含默认带声视频与后期音效。未确认不开启，无法关闭则暂停该调用。保留原声不重生成。见[声音确认](../zsq-ai-production/references/sound.md#生成前确认)。

用户指定的其他服务优先。检查当前客户端的 bingchuan_gpt 工具和参数定义。新环境先用 list_skills、get_skill(name="platform") 确认连接，再按任务读取 image 或 video。连接缺失时检查当前主机已有的 MCP 配置、启用状态和可信官方接入说明。缺账号或密钥时保留本地可交付的内容，仅提示通过客户端安全配置。不要把账号配置、签名地址或密钥写入技能、提示词或仓库。

## 提交顺序

战斗生成按[战斗正文与实际提交](../../references/workflow.md#战斗正文与实际提交)传入完整请求，用 preflight 和 submit_checked 复核并发送。压缩、改写或换附件后旧摘要失效，先核预算和授权。

1. 用 list_media_models(media_type="image" 或 "video") 获取当前精确模型名、可选模式、画幅、质量、时长、音轨及参考上限。服务端契约优先于以下字段示例。查到的结论顺手更新[模型能力快照](../zsq-ai-production/references/models.md)并写日期。生图、改图和视频生成按[生成前选择模型](../../references/ai-media.md#生成前选择模型)列全可调用模型供用户选择，提交后核对返回型号。需要透明图时先核实原生透明支持与额外抠图费用，不因透明需求擅自改用其他模型。只检测连接时到此即可。
2. 按[素材清单](../zsq-ai-production/references/continuity.md)核对授权范围。未授权外传的素材留在本地。核对已有平台资源可访问性。需要上传时使用 upload_asset(filename, file_base64, kind)，按当前限制处理大文件，回填返回的真实地址。每一项对应一个明确用途。
3. 用 estimate_media_price 按实际模型、模式、数量、质量、时长和音轨估价，结合 get_my_quota 核对额度。区分报价、预算和结算。只有生成请求和相应费用授权均覆盖时才提交。不得把样片授权扩大到转正、重试或加量。
4. 选择操作，核对附件顺序和输入槽。参数取本次工具定义，未指定的可选项按模型能力省略。批量提交先确认单次并发上限，超出的逐条排队提交，每条受理后立刻记下 task_id，不要一次性并发打满；失败项单独重试，计入授权额度。

| 意图 | 方法与核对点 |
| --- | --- |
| 文生图、风格或身份参考 | generate_image，prompt、model、ratio、quality、n，支持参考时将实际地址按顺序放入 image_urls。 |
| 原图修改 | edit_image，image_urls 放原图及允许的参考，局部修改按契约传 mask，检查不变区。 |
| 简单单图动起来 | image_to_video 支持的 image_url、duration 满足需求才用。要求指定模型、样片或精确控制时检查 generate_video。 |
| 文生视频、首尾帧、多模态 | generate_video 按能力选 video_mode、seconds、ratio、quality、draft、generate_audio。首尾用 first_frame_image / last_frame_image，普通参考用 input_reference，动作和声音用模型支持的 reference_video、reference_videos 或 reference_audio。单首帧不得补尾帧。 |
| 查询、续做、转正 | 受理后保存 task_id，用 get_video_task 查询到终态。样片明确获选且授权后，先按 draft_task_id 重新估价，再按官方契约 finalize_video，跟踪返回的任务。 |

## 恢复与交付

请求超时先查原任务或本人生成历史，核对项目、时间与输入，状态未明时不重复扣费。失败时保留错误原因。成功后取回用户要求的原始成品，按[生成与审查](../../references/ai-media.md)做画面和规格检查。仅把已授权并采用的素材交给剪辑流程。
