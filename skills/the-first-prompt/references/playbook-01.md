# Playbook 01 · 从已有证据开始

若已绑定 Agora 项目，优先走[原生接入](agora.md)。独立环境遵循下面的步骤。入口只需读取当前节点及其缺少的前置。已有经确认的地图不重复访谈。脚本变量见[共用规则](../../convoai-optimizer/references/protocol.md)。P 指向本包 the-first-prompt/scripts/playbook.py。涉及真实通话先去除个人信息。写作、回放、交接目录均留在业务工作区。

## 1 · voice-project

锁定项目、批次、语言、原件版本与权限。清单逐件记录来源和范围，区分已确认事实、原话、建议与未决。拿到音频时先由获准的工具转写并核对角色和时间戳。无法转写就保留缺口。SOP 或话术库直接保留页码和位置。不得编造通话记录。把独立留出从研究库、检索和作者包中剔除。

## 2 · voice-recording-research

有对话时写 calls.json，turn 为数组下标加一，保留原轮号。执行 `"$PY" "$P" rank`，从 research.json 查看按有效客户轮和总轮数排序的会话及相邻回应。角色不明或 ASR 失真的关键片段须回查。用“客户意图、坐席策略、下一反应”聚类，核对代表例、边界例、同词异义和未归类项。大批数据优先使用原生 BGE 和 BERTopic 工具。独立模式由宿主逐批归纳，rank 只整理上下文，不声称运行过模型聚类。记录主题、来源、频数、策略成败及未解释材料。与业务方确认示范、排除、修改和留出，区分逐字必说、语义要求与禁说。

```json
[{"id":"s1","source":"录音 A 第 1–2 轮","turns":[{"role":"user","content":"周六开吗？"},{"role":"assistant","content":"周六十点开。"}]}]
```

## 3 · voice-business-grill

从终点倒推，给出两个只差一个条件的真实近例，核实主成功、部分完成和正确退出。用“同意听介绍”和“同意提交”检验歧义。只追问会改变动作或判定的分歧。记录业务方原话和来源，确认固定开场已经完成的动作及模型第一步。先冻结目标和开场，再补岗位、自称、AI 身份问答、实际运行变量、缺值、能力及模型。目标改变须回到地图。

## 4 · voice-flow-design

从最短必要路径开始，列各步进入依据、期望输入、唯一动作、完成证据和下一步。标明可跳过的已知信息、复问、异常、单独拒绝某动作和停止联系的区别。每个分支有可观察的触发和出口，失败替代只用真实能力。

## 5 · voice-wording-extraction

按动作检索同批整轮原话。区分初次提问、复问和拒答。只替换真实变量，回填后必须逐字还原。原话中的承诺未经核实就标 pending，写 usage_issue。缺证据写 wording_gap，允许以确认事实拟稿并标为新写。禁止把 pending 原句当成业务承诺。

## 6 · voice-wording-map

将目标、客户话题和流程装配为 blueprint.json。执行 `"$PY" "$P" map` 检查来源、话术回填、未连接步骤、主路径与退出，生成同源 map.html 和 map.json。逐节点复核，交业务方查看，使用已有明确确认或记录修改。交付、确认和未决分别记账。三段最小示例如下，示例中的确认信息不能套入实际项目。

```json
{"goal":{"success":"解答开放时间","evidence":"准确告知时点","opening":"平台已播","first_action":"回答当前问题","confirmed_by":"示例需求第1行"},"topics":[{"id":"hours","concern":"周六开放","source":"s1 T1"}],"minimal_path":["A"],"flow":[{"id":"A","topics":["hours"],"enter":"询问周六时间","action":"回答时点","complete":"已说清时间","routes":[{"when":"无其他问题","to":"END"}],"cards":[{"sid":"s1","turn":2,"base_text":"周六【时间】开。","slots":{"时间":"十点"},"status":"confirmed"}]}]}
```

## 7–9 · voice-prompt-authoring

冻结 facts、地图、明确框架、风格、注入契约和判据。只给作者已确认的材料。先按[首稿入口](../SKILL.md)选择模板，再读[STE 与 ASR](ste-asr.md)。地图、销售策略和真实承诺冲突时服从确认事实。单稿由当前宿主写 candidate.md，明确标记 single。

双稿在 request.json 中设置 writing_mode 为 dual 和 authors 为两个实际作者标识。分别在隔离上下文用同一版本材料写 host.md、peer.md，禁止第二作者接触第一稿。原生双稿使用 Gemini，独立模式可使用获准的第二作者。缺少第二稿时停在已完成的阶段，不能以一次润色充数。逐模块比较目标、证据、动作、输入判断和口语，写 candidate.md 和 decisions.json 数组。每项按模板顺序写 module、take（host、peer、combine、same）、host_anchor、peer_anchor、final_anchor 与 reason。锚点必须在对应稿件的相应章节。执行 `"$PY" "$P" merge` 后再 check，正文变化要重做合稿记录。

## 10–11 · 首版回放与 voice-prompt-release

按[双模式回放](replay.md)执行完整回放、逐轮回放和专项探针。失败时逐项记录触发、实答、依据、差异和修订位置。改稿后重新合稿、静态检查并整套重跑。没有正式授权只交本地候选。交付 Markdown、同源 JSON、行为映射、判据、实答与已知缺口。按[统一契约](../../convoai-optimizer/references/contracts.md)记录候选、本地通过、正式运行及人工准出，避免把本地状态提升为 ready。
