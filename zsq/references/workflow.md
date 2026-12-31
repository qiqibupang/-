# 强制流程检查

打斗统一走[逐镜导演](../subskills/zsq-fight/references/scene-studio.md)的融合流程。省略 approach 或填写 fusion。旧版任务请保留原始需求和限定条件，移除旧模式字段后重新运行 plan。逐镜工作稿通过 studio 加入 files，最终投词放在 timelines 末尾。所有路径以 brief 所在目录为准。

适用于有实际交付物的工作，包括只交文字的分镜和提示词。纯问答、进度答复、澄清和已写清的单一小改可直接聚焦核对。用户要求简短、只给正文或只点名一个技能时，检查在后台完成。不要让用户填写检查表。用户要求的格式、阶段和授权优先。

战斗分镜与投词可直接说第三人称玩家跟拍，也可选 [game_camera](../subskills/zsq-fight/references/game-camera.md)。它和既有打法独立，只有需要指定才填参数。

## 先确定范围

新写剧本、分镜和视频提示词，按[叙事导演](../subskills/zsq-director/SKILL.md)确定调度与镜头承接。涉及交锋再按[动作创作与核验](../subskills/zsq-fight/references/creative-direction.md)把 director 的构思和实际任务对应，再写正文。只给冲击帧、只换角色或只评审时保留原编排。snapshot 生成的 direction 空表仅供本机复核，check 同时绑定方法与可选资料。restore 需要重核取舍。

1. 用原始要求、已确认上下文和实际输入判断当前阶段。保留有效的限制及已有选择。按主入口和子技能递归读本轮适用的指南，直到没有新要求。相同指南只处理一次。只展开实际命中的条件分支。已明确打法或已选模型的同一任务不重问。
2. 由助手把语义判断写入本机私有任务目录的 brief.json。记录原始任务、必要上下文、阶段、补充功能、预期文件及检查项。避免写入凭证、素材内容和无关历史。只交聊天文字时使用临时目录留存与答复一致的正文或核对记录。不要把这些临时记录提交到共享仓库。
3. 从 zsq 根目录运行下列命令。先按[口语需求分析](intake.md)运行 intake 并回填确认的选择。待答时暂停依赖该选择的创作。开工前 plan，完成终稿后 snapshot，填写验收证据后 check。始终使用同一份需求。路径相对 brief 所在目录解析，命令中的文件参数相对当前目录。已有记录不会被覆盖。

```sh
python -B -X utf8 scripts/workflow.py intake /private/task/brief.json /private/task/options.json
python -B -X utf8 scripts/workflow.py plan /private/task/brief.json /private/task/plan.json
python -B -X utf8 scripts/workflow.py snapshot /private/task/brief.json /private/task/plan.json --out /private/task/run.json
python -B -X utf8 scripts/workflow.py check /private/task/brief.json /private/task/run.json
```

版本 2 的 plan 保存 intake 选择及来源。只要问题未决就不能进入 snapshot 或逐镜成稿。旧计划先保留需求与选择，重新生成计划再复核。快打额外填写 [tempo](intake.md#核对创作证据)。

将 /private/task 换为真实本地目录。使用 Python 3.9 以上标准库。清单示例只含本轮要交的文字，实际生成另按原流程核对授权。

```json
{
  "request": "按既定打法完善出场和大招的分镜、提示词",
  "context": "竖屏，暗黑风暴，长枪，群战，悬浮发令后持续对地打击，沿用角色原设，静音",
  "stage": "board",
  "features": ["prompt", "finisher", "art"],
  "seconds": 12,
  "files": ["分镜.md", "正向.txt", "负面.txt"],
  "timelines": ["分镜.md", "正向.txt"],
  "extra": {
    "command": {"guide": "subskills/zsq-fight/SKILL.md", "rule": "手势完成前没有对地攻击"}
  }
}
```

- stage 选当前交付阶段。board 为定时分镜，prompt 为视频提示词，design 为视觉设定，review 为审片，generate 为实际生成，technical 为改名、转码等技术交付。只写未定时间的剧情或动作大纲用 script，其他通用任务用 task 加对应检查，不能借此跳过已要求的分镜验收。制作跨阶段时逐阶段核对。
- `request` 保留用户原话。`context` 只写当前有关的素材事实、已有决定和限制。`features` 由助手主动补齐，不等关键词命中。例如上轮是两人用刀枪快速交手，本轮说“两道光把手都挡住了，就改这个”。从上文和素材核实后选 `fight`、`multi`、`ability`、`vfx`，锁住动作、机位和时序。相同的“没劲”若指按钮回弹，应查动效，不能套用打斗。用途仍未知时先问用途，不先建制作计划。
- 可用能力包括 direction（公共导演）、showcase（人物展示）、transition（剧情转场）、creative（重编动作）、variation（多拍比较）、performance（文戏）、impact_only（只加冲击帧）、fight、multi、ability、fast、command、finisher、vfx、motion、vertical、role、art、visual、ad、kling45、bingchuan、jimeng、ae、openmontage。分镜兼交提示词时加 prompt。自动信号只帮助发现遗漏，不能代替审阅。仅核对当前交付阶段，技术改名不因旧片含打斗而重做创作。静态持械设定不触发武打。不得用技术阶段绕开创作检查。
- 仅当正文需要逐字保留片段时用 preserve，按原顺序列出字符串。只加冲击帧且不能改原文时，在拟插入位置分开完整原句，原始时序照旧。以当前要求为准，在 context 里删除已撤销的限制，避免过期内容影响判断。
- 查看生成的 routes、guides、checks，逐一对照实际子技能。脚本通过 [规则表](../scripts/workflow_rules.py) 递归展开已登记依赖，未覆盖的规则、任务特有限制、新指南和用户验收项逐项加入 extra，写明唯一名称、zsq 内相对路径与要求。用户明确排除的内容按实际范围记录，不得用扩大授权消除检查项。若范围、指南或选定版本变化，更新需求并另建记录，只复用未变且仍能核实的证据。上下文恢复后重新核对原始要求和未完成项。
- files 必填，列出全部实际终稿，须存在且非空。无文件交付时列私有核验记录。snapshot 对每个文件计算 SHA-256，生成全部待验的 run.json。任一终稿被改动，旧记录失效，重新 snapshot 至新文件并复核。定时分镜必须写全长 seconds 和 timelines。定时提示词同样填写。每条主镜一行，以 0–3.2 秒、【0–3.2秒｜或 Markdown 表格第一列时间开头，子节拍写在行内或用项目符号。多个 timelines 须为同一剪辑的同级时间线。用户指定其他版式时，在私有目录另存从原稿核对提取的时间表，保持交付格式。不要把原参考时间或次级节拍混入主镜。

## 执行与复核

按依赖先后落实每项要求。规划与审核之间保留原始 plan.json。逐项填 run.json 的 checks，保留原 rule 和其他计划字段。例如发令检查项可填为

```json
{"rule":"手势完成前没有对地攻击","status":"pass","file":"正向.txt","quote":"左手落定，云层才开始向下放电","result":"第三镜只有云内闪电，第四镜首次触地，动作先后清楚。"}
```

- 每项须有可定位的本地 UTF-8 文本原文和独立、具体的判断。引用正文、逐镜记录、测试日志或附时间码的实看记录。二进制成品列在 files，另用小于 8 MiB 的文本记录实际核验。只读过、勾选、引用技能内容、套用同一结论均不算执行。审查任务可报告原稿不通过并说明依据，pass 只表示本项审查已实际完成。未查、待确认或没证据的工作保留 pending。
- 反向审查时先脱离清单，从原话、采用素材、明确排除项、各指南强制要求和最终文件逐项找反例。把核对结果写进 audit。逐镜核对时间、主体、机位、切点、动作后果和接镜状态。分镜只验方案，成片才验实拍帧和实际时码。静音不新增声音。检查记录不替代专业审片或已要求交付的逐项结论。
- check 重新推导清单，核对需求与指南版本、必填项、证据原文、文件及时间线。退出码 0 表示结构通过，1 列出漏项或证据问题，2 表示输入或运行错误。修正根因并重新运行，终稿有改动时重新核对。遇到确实无法消除的阻塞，交付可核实的部分并说明缺项。脚本不可用时先修复，确实无法运行则按同表人工核对并明示未运行。任何检查都不能授权生成、付费、改片、上传、公开或重复执行。
- 漏掉已规划的行时，运行 `python -B -X utf8 scripts/workflow.py restore brief.json run.json --out repaired.json` 恢复缺行，重新执行缺项并复查 audit，再对 repaired.json 执行 check。旧记录保持原样。需求或指南变动须重新 plan，禁止自动填通过。
- 本脚本按技能指令调用，无法在宿主层拦截回复。它不能判断语义真假、画面美感、外部授权真实性或发现从未写入的背景。禁止只凭退出码宣称内容通过。维护时在仓库根目录运行 `python -B -X utf8 -m unittest discover -s tests`，复现实际遗漏时补脱敏用例。

## 战斗正文与实际提交

1. 脚本、分镜、投词、生成各阶段保留本轮原话。将已定的攻防、镜头、命中数量及时间段逐行写入 context。重投时继承已批准的这些条件，改词后重做检查。明确禁用、固定机位、只改局部按原范围处理。
2. 先读 plan.combat.shots 与 frames，逐招安排武器带出的形色、换向收束、跟随与地标、对手如何拆解。每个重音写在对应实触处，逐一给出主形、具体笔触、独立明暗配色、覆盖范围、卡肉和顺势震镜、回彩后的重心变化。禁用项不加。分段内用自然句，不靠片尾总则、全局风格或一句高反差补齐。两帧连续变调仍属同一次接触。帧数为目标，另验原片。
3. 用 submission 指明 files 中的模型正文，提供 timelines 时其末项须相同。只发一份终稿。多份候选分别建记录。scene_studio 模板的 combat 供创作参考，render 和 check 复核正文。生成单独建 stage 为 generate 的记录，保留同一时间线与禁止项。改动提示词、附件、费用或参数都要重新复核授权范围。
4. 战斗生成统一通过 scripts/workflow.py 的函数调用。先用真实的完整参数构造 payload，prompt 应与 UTF-8 终稿逐字相同。按下例操作，send 为宿主已授权的单次发送函数，实际成功以平台任务号为准。不要将带签名的地址或密钥存入记录。检查失败时停在本地，修订后重新审查。网络结果不明先查原任务。

```python
receipt = workflow.preflight(brief, folder, payload)
# 确认素材、音轨、预算和授权后，用同一请求发送一次
result = workflow.submit_checked(brief, folder, payload, receipt, send)
# 立即在本地记录真实 task_id，交付时将 receipt 放入 snapshot 的 submitted
```

5. 实际交付再做 snapshot 和 check，film、camera、exchange、accents 逐项引用终稿，并核对成功回执。脚本仅能识别部分中文句型。人工逐招核对主客体、空间因果、实际画风与原片效果。检查通过不代表平台生成必然符合目标，也不能当成付费授权。
