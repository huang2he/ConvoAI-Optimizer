# 首稿的输入、检查与输出

本包独立检查结构、证据与行为映射。原生 Agora 工程的正式双稿、发布凭据与回放如有要求，另行核验。

## 冻结

按 [本地执行手册](../../convoai-optimizer/references/execution.md) 建立本地工作目录。request.json 增加 map、framework、style 的路径和 headings、variables 数组。scene 取 sales、general 或 unclear。明确销售时附 conversion_evidence 目标原话。framework 指向包内对应模版原文件。自定结构附 framework_authorization。框架与写作模式来自用户或记录明确来源的项目默认。可选 materials 是证据代号到本地文本文件的映射。topic_ids 填已确认地图的完整话题 ID。没有独立话题目录时按行为 ID 跟踪覆盖。长告知例外 notice_exceptions 须提供 module、text、reason、evidence_ids，核实逐字依据。保全原始材料，脚本用可读文本副本。

运行 freeze 前完成 behaviors.json 和 cases.json。每个行为绑定目标证据，加入最容易误判的邻近情况。留出题目与作者输入分离。生成 candidate.md 后填 mapping.json，准备 authoring-review.json。

## 审阅记录

| 字段 | 要求 |
|---|---|
| prompt_sha256 | 当前 candidate.md UTF-8 文字 SHA256，正文变化后重新核对 |
| evidence | 按来源 ID 索引。每条有 doc 和 quote，doc 取 facts、map、framework、style 或 materials 中的实际代号，quote 须在该文档逐字出现 |
| checks | 逐项写 call_goal、seat_profile、greeting、object_consistency、conditions_boundaries、answer_relevance、value_preservation、rule_ownership。每项需 result、reason、evidence_ids、prompt_anchor。逐个回查目标、身份、开场、对象、条件、正面回答、价值保真、规则唯一归属。未解决用 pending 或 fail，不能预填 pass |
| bindings | 固定与半固定原句记录 evidence_id、selected_text，选择依据和正文均能查到原句。要逐字锁定的最终表达同时列入 request.locked。纯动态时为空 |
| coverage | 按 topic_ids 每项一次。id、status、reason、evidence_ids。采用写 prompt 和 prompt_anchor，排除写 excluded 及证据，未决保留 pending |
| input_review | 填业务关键字段、原文锚点、七类走查。每类有实际上下文、客户原话、预期动作、预期状态、术语和依据。无关键字段记原因，确实不适用要引用业务范围 |

用七类 capability 标识 direct_progress、speaker_target、asr_ambiguity、semantic_ambiguity、implausible_value、nonliteral_intent、critical_confirmation。自定框架只验实际章节的锚点，不硬插入第二模块。走查字段为 id、capability、context、user_text、expected_action、expected_state、prompt_anchor、result、reason。not_applicable 另列 evidence_ids。

运行 check。按选定结构检查标题、锚点、证据与覆盖。程序不能保证事实判断正确，仍须人工或宿主逐轮阅读。静态检查完成时生成 candidate.json，解析后 content 与正文逐字一致。test 仅单轮冒烟。缺验证保留草稿和缺口，绝不能标已完成正式回放。

## 选模版与合稿文件

通用模版按 [general.md](../assets/general.md) 的骨架写，headings 填实际模块名数组 `["角色","任务","沟通逻辑","知识库","规则限制","开始"]`。需要可选模块时把名称插在任务之后。双稿决定中的 module 也用这些名称。标题层级、列表、数字读法与分支覆盖须逐项走查。销售模版取 sales.md 的八个标题。只按已确认事实写权益、费用、限制和号码来源。客户做决定之前说明重要条件。被问是否 AI 时如实回答，明确要求停止就停止。没有平台事件或权限时不许虚构回拨、代办或计时能力。

单稿默认 writing_mode=single。双稿在 request.json 中设置 writing_mode=dual 和 authors 两个作者标识。分别保存 host.md、peer.md、candidate.md。按章节顺序写 decisions.json，每项包含 module、take（host、peer、combine 或 same）、host_anchor、peer_anchor、final_anchor 和 reason。每段引用要能回到对应稿件的同一章。运行 `"$PY" "$S/the-first-prompt/scripts/first_prompt.py" merge` 后再 check。正文变化就重新合稿并保存新记录。
