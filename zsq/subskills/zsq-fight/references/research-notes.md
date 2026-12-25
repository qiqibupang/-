# 公开工作流研究

本文件记录本次重构参考的公开方法和可迁移结论。它不是第三方原文的副本，示例和规则已按本技能重新编排。

## GitHub 公开项目的共同有效点

- [irenerachel/fight-prompt-director](https://github.com/irenerachel/fight-prompt-director) 把动作拆成发起、接触、回应、位移和下一拍，并区分高强度、慢节奏和中间型，同时管理角色、武器、弹道与环境状态。
- [RICKY556677/ai-film-skills](https://github.com/RICKY556677/ai-film-skills) 的 fight-scene、cinematic-shot 和 Seedance 方向强调先空间阻挡、首帧占位、镜头职责、物理和连续性，再写风格词；失败时按动作、镜头、参考素材分组修复。
- [2683229629-bot/fight-choreography-plugin](https://github.com/2683229629-bot/fight-choreography-plugin) 强调双方目标、主动攻击、有效防守、反击机会、重量/距离/人数与世界规则决定动作密度，并将升格、降格限制在关键事件。
- [arturitu/ComfyUI-scene-camera-action](https://github.com/arturitu/ComfyUI-scene-camera-action) 展示了 3D 预演、演员轨迹、多演员链、相机切点和防碰撞摄影机对 AI 参考视频的价值。没有预演工具时，也要用文字状态卡模拟这些约束。
- [MNZ02/ReelFrame](https://github.com/MNZ02/ReelFrame) 将镜头预设和生成参数分离，提醒我们把“镜头动作”写成可复用的职责与路径，而不是只写电影感形容词。

## 吸收后的规则

1. 先锁首帧、空间和动作因果，再补镜头风格。
2. 每个攻击必须有回应和空间结果，哪怕回应是落空后的暴露。
3. 速度档和强度档分开，快速不等于增加无来源镜头。
4. 参考图、动作视频和运镜视频分工，不能让一份素材同时控制所有变量。
5. 失败修正一次只改变一类变量，方便判断是否有效。
6. 预演可用简化人物、地标、路径和相机轨迹代替复杂美术，先验证读图再追求细节。

## 动画与电影常识的安全使用

本技能也采用动画制作中的通用原则：预备、加速、接触、跟随、重心、弧线、重叠运动、停顿和材质反馈。这些是行业通用方法，不把某个创作者的独特句子或整段分镜当作模板。电影摄影的轴线、视线、景别、焦距和遮挡同样只作为可解释的工具。

## 研究边界

公开仓库的星标、版本和平台能力会变化。这里仅记录本次读取到的公开 README 和文件内容，不把项目宣传语当成模型保证。实际生成时仍以目标模型当前能力、用户素材和样片验收为准。
## 新一轮动作控制研究

本次查看了 GitHub 上公开的 MotionClone、MotionStream、Uni3C、MagicMotion、Motion-I2V 和 Time-to-Move 项目页面，提炼出适合本技能的四条工作规则。

- **把物体运动和摄影机运动分开**。MotionClone 同时讨论全局相机运动与局部物体运动；写提示词时把“角色轨迹”和“摄影机路径”分成两段，避免模型把角色前冲误解成镜头前推。
- **用轨迹而不是只用方向词**。MagicMotion 将运动控制细化为掩码、边界框和稀疏框等不同密度。无法使用轨迹工具时，在文字中至少写起点、转折点、落点、相对距离和速度变化，复杂群战先降低轨迹数量。
- **相机路径需要可参数化的锚点**。Uni3C 和 Time-to-Move 的公开工作流把相机距离、俯仰、环绕、摆动和自定义路径作为独立控制量。提示词不必虚构供应商参数，但可以写物理距离、相对高度、运动方向、速度曲线和终点构图。
- **运动信号过强会引入变形和重复物体**。Time-to-Move 的公开说明提醒，过强控制可能导致场景变形、物体复制或意外镜头运动。若样片出现这类问题，先降低轨迹/镜头约束的复杂度，保留一个主运动，不要同时增加负面词。

这些项目的代码、模型和参数会持续更新，不能把 README 的方法描述当成任何平台的质量保证。它们只补强本技能的“轨迹、镜头和参考职责分离”原则。

## 可灵 4.5 与动作写法

2026-12-25 公开资料复核。以下为写作依据，示例是重新编排的原创动作，不作为已实测的成功率记录。

- [可灵 4.5 Preview 官方 FAQ](https://kling.ai/feature/kling-4-5-preview) 用于确认网页 Keyframes 输入与多镜边界。实际渠道仍单独核实。
- [Diko 的摄影说明](https://github.com/zhaidike123456ai-ux/diko-ai-film-director/blob/main/.agents/skills/diko-kling/references/motion-camera.md)与[打戏导演](https://github.com/zhaidike123456ai-ux/diko-ai-film-director/blob/main/.agents/skills/diko-director/references/fight-direction.md)用于比较相机起动时差、双方重叠反应和预判。
- [公开可灵案例](https://github.com/evalcases/awesome-kling-4-5-preview-cases/tree/79854005ccc710d777925693f162adb1aa11f004/cases)中，峡谷追击用退路变化增加压力，屋顶对抗以接触点组织运镜。只分析公开文字，作者写出的帧数与参数并无逐帧执行保证。
- [LearnPrompt](https://github.com/LearnPrompt/awesome-seedance/blob/main/docs/templates/zh/combat-choreography.md)、[武戏设计库](https://github.com/AAAAAAAJ/ai-film-general-skill/blob/main/references/seedance-action-design-library.md)与[动作节奏](https://github.com/snowfrost/skill-movie/blob/main/seedance-fight-director/SKILL.md)用于提炼环绕参照、进攻端受阻和连续快打的轻重差。各平台的参数与素材标记不混用。
