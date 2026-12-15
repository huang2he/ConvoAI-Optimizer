---
name: the-first-prompt
description: 从录音、转写、SOP 或已确认的话术地图生成第一份语音坐席 Prompt。按目标选择通用模版或销售模版，支持单稿、独立双稿合并、回放与修订。
---

# 写第一份坐席 Prompt

由当前宿主执行以下步骤。先看[共用规则](../convoai-optimizer/references/protocol.md)与项目权限，从缺少的材料开始。用户无需填写脚本文件。脚本变量 P 指向 `$S/the-first-prompt/scripts/first_prompt.py`。

| 手头已有的材料 | 从哪里开始 |
|---|---|
| 音频或转写 | 第 1 步，整理材料后研究话轮 |
| SOP 或业务事实 | 第 1 步登记来源，跳过没有证据的录音研究。第 3 步确认目标后设计流程 |
| 已确认的事实与话术地图 | 核对目标、开场、变量与版本仍一致，直接进入第 7 步。若有变化，只补受影响的步骤 |

确定能否进入写稿时，核对四项输入。facts 决定可说可做的事，map 决定路径和例外，framework 决定结构，style 决定表达与单稿或双稿。目标、身份、授权或关键条件不明确时，保留已完成工作，列出会改变行为的问题。用户只看草案时把缺口写在稿外。

## 1 · 整理材料（voice-project）

锁定项目、批次、语言、原件版本与权限。清单逐件记录来源和范围，区分已确认事实、原话、建议与未决。拿到音频时先由获准的工具转写并核对角色和时间戳。无法转写就保留缺口。SOP 或话术库直接保留页码和位置。不得编造通话记录。把独立留出从研究库、检索和作者包中剔除。

## 2 · 研究客户和坐席原话（voice-recording-research）

有对话时写 calls.json，turn 为数组下标加一，保留原轮号。执行 `"$PY" "$P" rank`，从 research.json 查看按有效客户轮和总轮数排序的会话及相邻回应。角色不明或 ASR 失真的关键片段须回查。用“客户意图、坐席策略、下一反应”聚类，核对代表例、边界例、同词异义和未归类项。由宿主逐批归纳，rank 只整理上下文，不声称运行过模型聚类。记录主题、来源、频数、策略成败及未解释材料。与业务方确认示范、排除、修改和留出，区分逐字必说、语义要求与禁说。

```json
[{"id":"s1","source":"录音 A 第 1–2 轮","turns":[{"role":"user","content":"周六开吗？"},{"role":"assistant","content":"周六十点开。"}]}]
```

## 3 · 确认成功条件与开场（voice-business-grill）

从终点倒推，给出两个只差一个条件的真实近例，核实主成功、部分完成和正确退出。用“同意听介绍”和“同意提交”检验歧义。只追问会改变动作或判定的分歧。记录业务方原话和来源，确认固定开场已经完成的动作及模型第一步。先冻结目标和开场，再补岗位、自称、AI 身份问答、实际运行变量、缺值、能力及模型。目标改变须回到地图。

## 4 · 设计通话路径（voice-flow-design）

从最短必要路径开始，列各步进入依据、期望输入、唯一动作、完成证据和下一步。标明可跳过的已知信息、复问、异常、单独拒绝某动作和停止联系的区别。每个分支有可观察的触发和出口，失败替代只用真实能力。

## 5 · 提取整轮话术（voice-wording-extraction）

按动作检索同批整轮原话。区分初次提问、复问和拒答。只替换真实变量，回填后必须逐字还原。原话中的承诺未经核实就标 pending，写 usage_issue。缺证据写 wording_gap，允许以确认事实拟稿并标为新写。禁止把 pending 原句当成业务承诺。

## 6 · 确认话术地图（voice-wording-map）

将目标、客户话题和流程装配为 blueprint.json。执行 `"$PY" "$P" map` 检查来源、话术回填、未连接步骤、主路径与退出，生成同源 map.html 和 map.json。逐节点复核，交业务方查看，使用已有明确确认或记录修改。交付、确认和未决分别记账。最小示例如下，示例中的确认信息不能套入实际项目。

```json
{"goal":{"success":"解答开放时间","evidence":"准确告知时点","opening":"平台已播","first_action":"回答当前问题","confirmed_by":"示例需求第1行"},"topics":[{"id":"hours","concern":"周六开放","source":"s1 T1"}],"minimal_path":["A"],"flow":[{"id":"A","topics":["hours"],"enter":"询问周六时间","action":"回答时点","complete":"已说清时间","routes":[{"when":"无其他问题","to":"END"}],"cards":[{"sid":"s1","turn":2,"base_text":"周六【时间】开。","slots":{"时间":"十点"},"status":"confirmed"}]}]}
```

## 7 · 选择模版并写稿（voice-prompt-authoring）

由宿主读通话目标和成功证据，选择一份模版并读完。相同业务可以选不同模版。例如邀约潜客首次到店试驾属于销售，提醒已预约客户明天到店属于通用。提到优惠、微信或外呼本身不足以判断。

| 目标 | 选用 | 要求 |
|---|---|---|
| 明确争取购买、续购、试用、销售线索或转化邀约 | [销售模版](assets/sales.md) | scene=sales，记录 conversion_evidence 原话。保留八个一级标题，写清真实利益、顾虑、下一步与平台支持的静默处理 |
| 通知、履约、售后、核实或目标不清 | [通用模版](assets/general.md) | scene=general 或 unclear，沿用第五章七个一级标题。按业务裁剪路径。目标不清时只出草案 |

用户明确指定其他结构时，记录 framework_authorization，保留其标题与顺序。模版不绑定写作模型。

两份模版均为编写参考。事实、身份透明、客户明确停止、隐私和平台能力优先。被问是否 AI 时如实回答，不编造来源或稀缺性，影响决定的费用和条件须在选择前说明。只在客户愿意继续时承接一个动作。关键号码同音歧义先局部核对。项目未提供计时、回拨或代办能力时不得虚构。

按[执行手册](../convoai-optimizer/references/execution.md)与[首稿检查](references/checks.md)准备行为表、用例、判据、必说原句和变量。需要首版回放时在冻结前准备 replay.json。执行 route 核对权限和选型，允许后执行 freeze。留出答案不交给作者。

读[写作方法](references/writing.md)和[STE 与 ASR](references/ste-asr.md)。每一步写清前提、客户输入、坐席下一句、完成证据和异常出口。开场已播就直接承接。逐轮朗读，检查有无机械接话、越权承诺和内部说明。默认 single，由当前宿主写 candidate.md。

双稿在 request.json 中设置 writing_mode 为 dual 和 authors 为两个实际作者标识。分别在隔离上下文用同一版本材料写 host.md、peer.md，禁止第二作者接触第一稿。第二作者按获准的项目配置选择。缺少第二稿时停在已完成的阶段，不能以一次润色充数。逐模块比较目标、证据、动作、输入判断和口语，写 candidate.md 和 decisions.json 数组。每项按模版顺序写 module、take（host、peer、combine、same）、host_anchor、peer_anchor、final_anchor 与 reason。锚点必须在对应稿件的相应章节。执行 `"$PY" "$P" merge` 后再 check，正文变化要重做合稿记录。

## 8 · 检查、回放与交付（voice-prompt-release）

1. **可测稿**。宿主逐条核对事实、目标、口播、例外和行为覆盖，填写 mapping.json 与 authoring-review.json。运行 check，脚本检查引用、锚点、模版标题、变量与必说原句，并导出同源 candidate.json。只要可测稿时交 Markdown、JSON、行为映射、用例与审阅记录，标明尚未实测。
2. **本地回放**。test 仅做单轮快测。要首个可用版时，按[回放规则](references/replay.md)用获准的坐席模型执行完整会话、逐轮对照和专项探针，各三遍。宿主复核实答。失败时记录原因并修订，正文变化后重新检查、整套重跑。缺模型、经费或证据时保留草稿与缺口。
3. **正式准出**。按[统一交接契约](../convoai-optimizer/references/contracts.md)记录实际状态。交 Simulation、Eval 做正式验证。只有正式运行证据和人工准出齐全才标 ready。不得自动发布。

已绑定外部工程且需复用其工具时，按[可选工具接入](references/agora.md)核对来源和凭据。独立安装可直接执行上述步骤。
