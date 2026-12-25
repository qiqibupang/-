# 特效镜头速查

写能量、法术、爆炸、烟尘、时间冻结这类特效镜头时，先按[提示词模板库](prompt-templates.md)的「特效镜头」骨架写，再从这里查具体拍法、量级搭配和粒子写法。本页是从两份公开资料整理出的中文速查：MountainandSeaTech/ai-anime-production-kb（CC-BY 4.0）的技法词库，与 ZeroLu/awesome-seedance-2.5（MIT）的官方案例写法，出处见文末。只取规则和短写法，不整段搬运原库。

## 先定量级，再选拍法

一镜里冲击反馈要和动作量级对得上，越重的击才配越满的特效：

| 量级 | 动作例子 | 推荐叠加 | 克制边界 |
| --- | --- | --- | --- |
| 轻碰 | 格挡、掌击、小技能起手 | 碰撞点局部冲击闪、汗珠或火星飞溅、镜头微震即止 | 全画面不闪白，不加冲击帧 |
| 重击 | 蓄力命中、武器重砍、中技能 | 放射冲击帧或反相负片、尘环、光尾、方向性运动模糊、碎石分层 | 主导粒子仍只有一种，碎片分主次两层 |
| 爆发 | 大招、终结技、地图炮 | 白闪、凝滞帧、球状或柱状爆、冲散烟尘、Bloom 泛光 | 先拉远看清全貌再切特写；只用在转折点 |

战斗镜头先按[动作重音与画风](../subskills/zsq-fight/SKILL.md#武打冲击帧与特效冲击帧)决定是否使用表中效果。轻挡可只写改线，重击先读双向受阻。主导粒子每镜只有一种。整幅冲击帧是剪辑语言，写在镜头时间轴上（“第 0.5 秒插入 2 帧黑白剪影”），不写在角色动作里。

## 法术与技能特效五段式

比模板里的“时间四段”多拆一步命中，适合有施法过程的技能：

1. **蓄力**：能量收束在载体上，载体出现异变（刃口发亮、皮肤下血管被映亮、瞳孔变形）。
2. **成形**：能量有了明确形状和材质，锚点两处呼应（指尖加地面法阵）。
3. **释放**：离开载体，写方向、速度和轨迹。
4. **命中**：写撞击点、穿透或包裹，环境被压弯或照亮。
5. **消散**：不直接消失，按“消散美学”收尾——燃尽成火星雨、结晶剥落、化作流萤、褪色成灰，给 0.5–2 秒余韵。

两条硬规则：

- **锚定特效**：光效必须长在载体上（指尖、杖身、晶石、法阵纹路、刃口、瞳孔），不写凭空浮在空中的光。
- **按量级压缩**：小技能压成三段（成形即释放），锚点单写一处，环境反馈只写一种；中技能写完整五段，锚点两处，环境反馈两三种；大招和禁术加释放前 0.5 秒静默、载体龟裂、环境压弯，消散留下焦土或结晶等永久痕迹。

## 冲击与速度拍法

每条按“什么时候用 + 中文写法 + 可直接贴的英文短语”给：

| 拍法 | 什么时候用 | 写法 |
| --- | --- | --- |
| 黑白冲击帧 | 碰撞瞬间，越重停留越久 | 碰撞瞬间插入 1–2 帧高反差黑白剪影，角色和背景反转为纯黑白 `high-contrast black-and-white impact frame at the moment of collision, 0.1s, inverted monochrome silhouettes` |
| 局部冲击闪 | 轻碰专用 | 只有碰撞点周围一小块做黑白闪烁，其余画面不变 `localized black-and-white impact flash only around the point of contact` |
| 放射冲击帧 | 重击 | 从碰撞点画出放射状高反差爆线，版画感 `high-contrast radial burst lines emanating from the collision point, woodcut style` |
| 反相负片 | 重击以上，和冲击帧成对卡点 | 命中帧整画面反相 0.1 秒 `full-screen color-inverted negative frame on impact` |
| 白闪 | 爆发、大招命中 | 闪入约 2 帧、闪出约 15 帧慢衰减 `white flash filling the screen for 0.15s at detonation, fading out slowly` |
| 黑闪 | 斩击必杀 | 命中瞬间切纯黑，只留一道白色斩线 `screen cuts to pure black for a split second, the slash visible only as a single white line` |
| 凝滞帧 | 爆发前悬置、终结一击后 | 动作停在最张力姿势，碎片悬浮，镜头缓推或微震 `time freezes at the peak of impact, debris suspended mid-air, subtle push-in` |
| 残影与涂抹帧 | 高速位移、瞬步 | 角色身后拖出 2–3 层渐淡残影，背景拉成方向性模糊 `2-3 fading after-images trailing the moving figure, directional motion blur streaking the background` |
| 速度线 | 突进、挥击 | 沿运动方向的集中线从画面边缘向焦点收束 `speed lines converging toward the focal point along the direction of motion` |

## 爆炸与烟尘

| 拍法 | 特点 | 写法 |
| --- | --- | --- |
| 球状膨胀爆 | 地图炮、终结技 | 能量先缩成奇点再均匀膨胀成完美球体，边缘带环形冲击波 `energy collapsing into a pinpoint, then expanding into a perfect glowing sphere, ring shockwave at its edge` |
| 柱状爆 | 地下能量、垂直释放 | 火柱或光柱从撞击点垂直冲天 `a vertical pillar of fire erupting skyward from the point of impact` |
| 地面连环爆 | 火力追击 | 爆炸沿直线逐个接力炸开，追咬逃跑目标 `a chain of explosions detonating one after another, advancing across the ground toward the fleeing target` |
| 桥本式爆炸 | 写实感、体积感最强 | 泡泡状爆团层层膨胀，内部再爆，颜色由亮黄到橙红到深褐渐变表示温度 `nested spherical blast bubbles expanding, color gradient from bright-yellow core through orange and red to dark-brown smoke` |
| 吉成式爆炸 | 风格化主爆炸 | 胶状爆团，烟触手朝八方伸出后二次爆炸 `gelatinous fireball, smoke tendrils reaching in all directions before detonating secondary blasts` |
| 尘环 | 重击落地、震地 | 贴地向外推开一圈齐膝高的烟尘环，前缘密后缘散 `a knee-high ring of dust blasting outward along the ground, dense at the leading edge, thinning behind` |
| 碎片分层 | 有碎石的爆炸必写 | 主层是大块碎片带透视飞散，次层是细砂和尘雾，各自不同速度 `large debris chunks with exaggerated perspective, finer gravel and dust trailing at a different speed` |

## 光效与能量

- **体积光**：光穿过烟尘或树林形成可见光柱，给空气厚度 `volumetric god rays cutting through the dust-filled air`。
- **边缘光**：逆光在角色边缘勾一圈亮轮廓，把人从背景剥离 `strong rim light tracing the outline against the dark background`。
- **光尾**：高速能量体或武器拖出光轨，数帧后衰减 `a glowing light trail following the blade's arc, fading over several frames`。
- **电弧缠绕**：不规则分叉电弧在掌心或武器上跳动，配高频闪烁 `forked electric arcs crackling around the clenched fist`。
- **Bloom**：高亮区向四周溢柔光，能量越强溢出越大 `intense bloom, the light bleeding softly into the surrounding frame`。
- **金田光**：强逆光把角色压成剪影，轮廓外溢光晕加圆圈十字闪光 `character backlit into silhouette, halo flaring around the outline, circle and cross sparkles`。
- 夜景光源：主光只留一个，辅光交代环境轮廓；发光体要写出它在周围物体上投出的颜色，不写“很亮”。

## 粒子：少写、写具体、写焦点

粒子类特效写糊的第一原因是名词堆太多。按粒子系统的思路翻译成提示词，一次只加 1–2 种粒子：

| 概念 | 翻成提示词 |
| --- | --- |
| 发射器 | 写源头和速率：`erupting from the palms, a steady stream` |
| 生命周期 | 写出生到消失：`glowing brightly at birth, drifting for a moment, fading into nothing` |
| 物理 | 写运动动词和环境交互：`swirling upward on air currents, bouncing off the ground` |
| 父子级 | 写主次分层：`main burst of sparks, smaller trailing embers behind` |

常用粒子用具体名词，不用“particles / debris / fog”这类抽象词：火花余烬 `glowing embers`、金尘 `golden motes of light`、浓烟 `thick billowing smoke`、灰烬 `fine black ash`、花粉孢子 `glowing pollen`、细尘 `dust motes`、薄雾 `fine atmospheric haze`。

再加一句焦点分层制造纵深：`some bright and in focus near camera, others soft and blurred in background`。不写焦点就是全部清晰，画面发平。

## 时间冻结与回溯

“时间冻结”最常翻车成慢动作，必须四样都写：

1. 瞬间停住：`time stops instantly`，不是 slows down。
2. 细节冻结：`all motion completely frozen including eyes, hair, clothing and body position`。
3. 环境冻结：`raindrops hang suspended as perfect spheres`、`sparks frozen in mid-air`。
4. 例外角色：只有谁还能动，`only the caster moves freely through the frozen world`。

不要写“时间”本身，写时间对物质的影响：悬浮的咖啡拉成玻璃丝带和完美液滴、碎片倒退飞回、雨滴凝成完美球体。

时间回溯三步，缺一步就没有叙事：什么在逆转（`shattered glass fragments flying back together`）→ 回到哪里（`reassembling into a complete window`）→ 什么改变了（`but this time the hand is in a different position`）。

## 多主体与长镜头的写法（Seedance 2.5 案例提炼）

Seedance 2.5 的高分案例几乎都靠固定的几段结构，换任何模型也适用：

- **首句定风格和权重**：第一句写媒介、时代、场景、光线和质感（`Photorealistic cinematic 1990s American diner, chrome details, neon signs, soft window light, heavy film grain`），后面不再重复风格词。
- **参考图锁定句**：`Use the provided reference image as the exact character lock for [人物]. Maintain perfect facial structure, hair, skin texture and clothing consistency at all times.` 换角场景下只锁指定角色，其余人物保留原样。
- **时间轴分段**：每段以 `0-5s: [景别] 动作 + 镜头 + 环境反馈` 开头，动词先行，动作链按“先—然后—接着—最后”线性写，不用“同时”。
- **道具归属表**：多主体打斗或道具戏，单列一段写清每件道具归谁、位置、损坏后不再复原（`Exactly one bag, folded umbrella, tray... Preserve prop position, ownership and damage across cuts. No resets, repairs, duplicates or teleporting.`）。
- **行动逻辑**：写清每个角色何时进、何时退、攻击后是收招还是追击，禁“摆姿势、看着、等待”；剪点卡在接触、反击或道具易手处。
- **负面限制写进正文**：没有独立负面块时，用自然语言收尾：`no artifacts, stable characters, motion blur only on moving elements, temporal coherence`。
- **特效镜头用摄影术语撬动**：快门角度、帧率、运动模糊、焦段，比堆形容词更能让模型给出对的质感（`high shutter speed, crisp debris`、`slow-motion 120fps, 35mm lens`）。
- **尺度靠参照物**：不写“巨大”，写“高过人物两倍、遮住半条街”，或用前景小人对照。

## 自检清单

- 量级和拍法配上了吗？轻碰有没有被写成全屏白闪。
- 主特效有锚点、有触发动作、有消散吗？是否只留了一个主特效。
- 粒子是否超过两种、是否用了抽象名词、有没有写焦点分层。
- 时间冻结是否写了瞬间停住、细节冻结、环境冻结和例外角色。
- 特效有没有糊住脸、眼神和接触点；有没有和场景主光方向打架。
- 多主体镜头有没有写道具归属、损坏后不复原、剪点位置。

## 出处与许可

- MountainandSeaTech/ai-anime-production-kb：CC-BY 4.0（https://github.com/MountainandSeaTech/ai-anime-production-kb），本页取其《特效镜头拍法库》《法术/技能特效描写库》《粒子系统→AI替代》《时间魔法》等条目的规则并改写为中文速查。
- ZeroLu/awesome-seedance-2.5：MIT（https://github.com/ZeroLu/awesome-seedance-2.5），本页取其 Visual Effects 与 Anime & Animation 案例的结构写法并提炼为通用规则，未搬运原文提示词。
