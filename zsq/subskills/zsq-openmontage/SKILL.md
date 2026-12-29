---
name: zsq-openmontage
description: OpenMontage、视频剪辑、素材分析、镜头拼接、字幕、配音、动态设计、时间线渲染及成片验证。可与 AE 和冰川 MCP 交接。
---

# OpenMontage

GPT 生成新音频前先问用户是否需要，含默认带声视频与后期音效。未确认不开启，无法关闭则暂停该调用。保留原声不重生成。见[声音确认](../zsq-ai-production/references/sound.md#生成前确认)。

## 环境

检查项目现有安装、OPENMONTAGE_HOME 和用户目录下 .local/share/zsq/OpenMontage。确认 AGENT_GUIDE.md、skills/INDEX.md、tools 与合成运行环境。缺失时，用户已要求安装或使用此工具才能完成制作，可从 zsq 根目录运行 `python scripts/setup_openmontage.py`。遵循[上游安装说明](https://github.com/OpenMontageInc/OpenMontage#quick-start)，复用可用的 Python 虚拟环境、FFmpeg 和满足补丁要求的 Node。环境调整限项目或用户级独立目录。已有 .env 保持原样，凭证不进入项目输出。仅写提示词和普通会话不触发安装或联网。

运行工具时使用安装输出中的 Python 虚拟环境和 Node 可执行文件。默认 Python 为 OpenMontage 下的 .venv/Scripts/python.exe 或 .venv/bin/python。使用独立 Node 时，在本次子进程的 PATH 前置用户目录 .local/share/zsq/runtime/node_modules/node-系统-架构/bin 的实际目录。Windows 上若 npm.cmd 优先使用旧 Node，则用独立 node.exe 直接运行 npm/bin/npm-cli.js。无需改系统 PATH。

## 制作

1. 按实际版本的 AGENT_GUIDE.md、skills/INDEX.md 和项目约定选工作流。已有工程先看素材、时间线和采用版本。将每个镜头的源入点、源出点、时间线位置、音轨和版本关联起来。时间统一为帧或带时间基的时间戳，明确出点是否包含。
2. 实拍剪辑查 skills/creative/video-editing.md、video-stitching.md。字幕与声音分别查 skills/core/subtitle-sync.md 和 skills/creative/sound-design.md。动画按 skills/meta/animation-runtime-selector.md 选可用运行时。按需加载，不把上游文档整包导入新会话。
3. 缺生成素材时把指定镜头交给[冰川](../zsq-bingchuan/SKILL.md)或用户指定服务。将已取得的真实文件接回时间线，避免上游流程自动再次生成。需 AE 工程时走[AE](../zsq-ae/SKILL.md)，以已渲染镜头回接，保留可编辑源。
4. 检查工具实际帮助和可用方法，先做短区间预览。核对 VFR 时间戳、转场重叠、速度变化、原声保留、字幕同步、响度和画幅。输出到独立路径，按[交付检查](../zsq-ai-production/references/delivery.md)验证完整解码、起止帧、剪点与声音。失败时从出错步骤恢复。
5. 安装验证只用临时合成素材，区分依赖就绪、OpenMontage 实际运行、完整成片和远端生成。FFmpeg 单独成功不能证明上游工具运行成功。
