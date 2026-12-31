# zsq 历史需求与回归清单

以 e70f063 为基线。升级时核对历史能力与新要求，使用独立的 ZSQ_STATE_DIR 运行 `python -B -m unittest discover -s tests`。可通过 ZSQ_ROOT 指向正式安装副本。对新发现的失败补入可复现的自然说法和相反的限制条件。保留原场景测试，不靠删掉旧测试处理冲突。引用简短的无身份信息需求，私有任务单和偏好留本机。

| 历史依据 | 必须保持的行为 | 持续测试 |
| --- | --- | --- |
| 330ae81、321485c、fdcd954、a592f4a | 真实选择进入执行，避免自行代答和重复询问，允许明确代选 | test_intake 的 CLI、回答、偏好和失效检查 |
| 46426f7、9454c42、7e1d1a2 | 口语、人物简称、承接、语义目标和新技能资料能触发相应方法 | test_intake 的动态目录、模糊引用、非战斗选择 |
| e0b969f、a96a3f4、a80af1b | 只有明确选择的快打才核对交锋密度。慢打、单招、单方压制、局部修改和文戏受保护 | test_intake、test_workflow、test_directing |
| f773e7d、9bd2225、4c3e92e、b851e17 | 四组创作来源与用户经验继续参与编排，逐镜落实动作、表演、转场、连续性和原稿保护 | test_bundled_library、test_fight_library、test_fusion_main、test_scene_studio、test_shared_director |
| 7ca18ff、e70f063 | 第三人称、人物摄影与走位分别决定，命中有触点、受力、变调、回彩与结果 | test_game_camera、test_combat_fusion、test_impact_design、test_intake |
| ec388c9 | 计划、引文、真实文件及选择相符，结论与通过状态一致 | test_workflow、test_intake |
| 6a453ff、2084623、ea0c8d9、ef89a59 | 分镜、镜头拆解、换角、声音和费用、原片交付、视觉中间件与工具边界 | test_shot_tools、test_vision_pass、test_workflow、test_intake |
| 工程、预演、广告和后期入口 | 原有模块与专项入口可读，工程任务不会继承战斗风格 | test_intake 的保留清单、技术阶段和设计用例 |

这些是离线测试。生成器效果、审美、引擎或第三方服务的实际表现要按任务单独验证。
