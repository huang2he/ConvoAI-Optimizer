# Playbook 01 的原生执行路径

通过 `"$PY" "$S/the-first-prompt/scripts/playbook.py" native` 定位实际工具。不可用时进入[独立路径](playbook-01.md)。原生七模块检查器只用于匹配的通用稿。Gemini 八模块与自定义标题保留原结构，采用独立合稿和检查。

## 选择起点

先确认目标。要第一份可测稿，完成双稿合并、内容检查和可执行测试包即可标记 candidate。要第一份实际可用版本，继续首版内部修订循环、正式评估和项目的人工准出。已经给出确认材料的项目复用同批证据，从最早缺失环节继续。不得为了满足阶段名称重复访谈、伪造确认或新建同名项目。

Agora 安装根 A 取 AGORA_SKILLS_HOME，未指定时为 ~/.agents/skills。以下路径均相对于 A，进入目录后按真实安装位置解析其相对路径。打开 agora-harness-stack/SKILL.md 和 agora-harness-stack/playbooks/01-recordings-to-voice-prompt.md。项目设置前按 setup-agora-harness-stack/SKILL.md 检查 status，核对绑定。只做本地材料写作不连接无关 Studio。项目正式模式复用原仓库对象、scope、run、版本和凭据，不用本地替身绕过原检查。

## 必读的写作原文

1. voice-prompt-authoring/SKILL.md 与 assets/system-prompt-authoring.md。完整读取实际 Meta-Prompt，含七模块生产模板及装配后自检。
2. voice-prompt-authoring/references/asr-input-v1.md、input-quality.md、sales-framework-adoption.md、ste-zh-review.md。分别落实输入语义、七项走查、客户价值和明确指令。无需营销的项目只取相关规则。
3. voice-prompt-authoring/references/双稿合并.md、voice-project/references/first-replay.md 及 voice-prompt-release/references/content-quality.md。读取实际协议和命令。原生项目用原检查器。找不到安装时按本包 writing.md 完成可用的本地部分，列明未执行的原生步骤。

## 按 Playbook 01 逐节点恢复

| 节点与入口 | 实际动作 | 可以往下走的证据 |
|---|---|---|
| 1 · voice-project | 绑定目标项目、范围、批次，归档录音、转写、SOP、PDF、话术库和人工决定 | input 清单、来源定位、版本，确认无混批 |
| 2 · voice-recording-research | 保留角色与原始轮号。本地 BGE 编码带上下文的原文，按角色 BERTopic 聚类。回看前问、原话、后果，复核短答、角色、模板、混群和离群 | Topic 目录、原文索引、策略证据、未解释材料。只有已确认地图时无需重建全部研究 |
| 标杆与留出 · voice-project/references/first-replay.md | rank 按有效客户轮数及总轮数排序，展示有区分度的原话。业务方选参考、排除、修改判据，明确逐字必说、语义要求、禁说和预期动作，区分留出及专项 | 真实选择和依据、原场景条件、关键问答与排除项 |
| 3 · voice-business-grill | sharpen 用差一个条件的近例确认成功证据与部分结果。reframe 澄清会改变路由的同义词。确定平台开场及首个模型动作 | confirm-map，原话、裁定人、版本、开场、成功条件 |
| 4 · voice-flow-design | 倒推 minimal_path，标明每个步骤的进入、动作、完成、出口及异常。每个可选项写触发及影响 | 与 map_basis_sha256 同源的 flow、步骤 ID、Topic 关系 |
| 5 · voice-wording-extraction | 区分首次发问、复问和拒答。选整轮原话，槽位回填逐字相等。未核实承诺保留为 pending，缺原话记录 wording_gap | 节点原句卡、来源与可用条件 |
| 6 · voice-wording-map | 确认目标、客户话题、通话流程三部分。原生项目 finalize 和报告后交同源 HTML、JSON 再登记 deliver-report | 已交付版本、冻结 blueprint 与地图来源 |
| 7 · voice-business-grill 和 voice-project | 补齐岗位、自称、被问 AI 时的答复、注入字段与缺值、开场归属、目标坐席模型、首批标杆和补充材料。每份资料逐项标明采用或排除，FAQ 采用项各设探针 | confirm-injection、confirm-business、实际模型、冻结选例和材料。目标或开场变更须重办受影响地图 |
| 8 · voice-prompt-authoring | prepare 冻结同批 fact、must_do、must_not_do、注入契约与 blueprint。宿主独立写 host.md，按外发授权脱敏后 peer 用 Gemini 读同一包独立写 gemini.md | 两个实际作者的原稿与模型、输入版本。不得让后一作者看到前稿或留出答案 |
| 9 · 同上 | 对七模块逐项比较证据、动作、表达和跨段一致性，保留 host_anchor、gemini_anchor、final_anchor、take 和 reason。两稿均偏时依确认依据改正，执行 merge | final.md、decisions.json、blueprint.json、合并凭据。每个锚点存在于对应模块 |
| 10 · voice-project/references/first-replay.md | 在实际坐席模型上双模式回放和专项，按实答做 review，失败则保留历史、修订、重新合稿、全量重跑 | 当前正文、模型参数、案例版本绑定的实答和结论。缺预算、依赖或无改善就停在已验证状态 |
| 11 · voice-prompt-release | 先 review-content。项目已授权本地正式版本时才 save-version、delivery。正式 Simulation、Eval 与人工裁定另记 | 精确版本引用、Markdown、content JSON、回放档案和未覆盖说明 |

## 原生执行与恢复细节

从 voice-prompt-authoring/scripts/whole_prompt.py 执行 prepare、peer、merge。参数取上面双稿合并文档及真实脚本 --help。prepare 后完整读取 request.json 与全部确认资料，不将原始转写档案和密钥发送给同写模型。仅在用户指定本机、其他框架或当前外发范围不允许时，保留实际完成的单稿或按指定模式写作，标出与原生链路差异。不可伪造 Gemini 稿、取舍凭据或成功状态。

首版回放使用实际安装根的 shared/voice/scripts/local_replay.py。rank、confirm 后，完整模式每遍从真实开场重启，保留客户原话并继承当遍坐席实答。逐轮模式每次恢复原始历史截至客户触发轮，绝不把原坐席的下一句喂给被测模型。两种模式各三遍。专项探针各三遍。计划调用数约为有效客户轮数乘六，加专项数乘三，另加需模型开场的标杆数乘三。对照预算和已授权范围，缺授权或依赖时只交能完成的产物。

逐项审身份、来源、话术和推进力度、状态、事实边界、必说与禁说。案例标示示范或留出，整通未参与研究设计时才称独立留出。不可表达的工具事件注明缺口。记录原话、实答、偏差、归因、来源页或话轮、修订位置。保存 failures.json 和历次实答。正式结果以最终稿整套记录为准。单轮快测只用于定位。
