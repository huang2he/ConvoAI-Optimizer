---
name: convoai-optimizer
description: ConvoAI-Optimizer。用户要写语音坐席 Prompt、依据 Eval 或 Facts 优化、处理一批反馈、审计或压缩多轮版本时使用。按证据选择首稿、局部修复、全稿重构或组合。Use for voice agent prompt authoring, diagnosis, revision and regression.
---

# ConvoAI-Optimizer

从这通电话要达成什么开始。先用一句话说明这次会做哪几步，直接执行，用户无需知道子命令。子 Skill 在本文件的同级目录旁，沿下面的相对链接完整阅读选中的文件。每次只加载当前步骤需要的资料。

## 先判范围

读[项目规则与交付边界](references/protocol.md)。找出本次项目、目标、成功证据、人工裁定、当前可编辑稿和用户要求的停止点。只分析就不写稿。只给定稿要求发布就核对原文与变量后按授权交付。不同项目不得共享客户数据或业务裁定。

## 选最短路径

| 看到什么 | 打开什么 | 到哪里停 |
|---|---|---|
| 没有父稿，要把已确认业务写成首稿 | [the-first-prompt](../the-first-prompt/SKILL.md) | 可测稿和用例。用户要求首个可用版时继续验证 |
| 既有稿收到 Eval、投诉、事实变化或校准回执 | [optimizer-loop-runner](../optimizer-loop-runner/SKILL.md) | 归因及去向，或有本地证据的修订稿 |
| 多轮后重复、打架、过长或要求换框架 | [reframe-after-rounds](../reframe-after-rounds/SKILL.md) | 先审计。授权且有证据才重写，保护历史行为 |
| 同时命中几行 | [组合流程](playbooks/combine.md) | 独立保留各步验证，最后交一份候选 |

明确以获取新购买、续购、商机或转化邀约为目标才选 Gemini 销售模板。一般通知、已约提醒、核实、售后和目标不明选 Agora v2.4。根据已确认目标判断，不能凭外呼、优惠、微信等词触发。已有稿默认保护原结构。

## 执行与核对

把材料中识别出的意图写到本地 task.json，用 [plan.py](scripts/plan.py) 核对组合顺序。工具只核对结构，语义归因由你负责。无合适路径就指出缺少的决定。项目有校准或冻结要求时，不用重构绕开。按[执行手册](references/execution.md)冻结输入和对照再生成。模型缺失只影响依赖它的步骤。

用一句话报告处理结果，再给出改动依据、候选及证据链接、尚未验证的行为和下一责任方。指出哪些是本地单轮结果、正式多轮结果、人工准出。校准回执缺失或运行错误时保留未决。不要自行部署。

读[宿主协议](references/host.md)完成改写和实答评审，默认由当前宿主执行。各阶段使用[统一交接契约](references/contracts.md)。
