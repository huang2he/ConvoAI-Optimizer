# Optimizer 的五个交接契约

输入由宿主从用户材料和项目证据中整理。每个字段引用文件、归档对象、提交或带版本的记录。人不必填表。定义中的字段是逻辑名称，具体路径跟随当前项目，原生 Agora 文件可直接引用。

## 所有子 Skill 共用

每次用 handoff.json 记录 project、mode、inputs、status、outputs、summary、next、gaps。inputs 和 outputs 都是名称到引用的字典。summary 是一句结论，next 写下一责任方与动作，gaps 是未完成事项数组。材料不足时用 blocked，记录已知引用与缺口，不能捏造文件。工作目录的 request.json、冻结输入和各报告由 [执行手册](execution.md) 规定，handoff.json 只做交接索引。

candidate 代表存在候选，可能尚未通过验证。local_pass 只表示本地测试通过。ready 专指首个经正式模拟、评估和人工准出的可用版本。diagnosed 为诊断完成，calibrate 为交评估方，no_change 为不改。任何模式都能以 review_only 仅交分析，或 blocked 保留进度。未授权外部动作时，交接只在本地记录。

[JSON Schema](handoff.schema.json) 校验引用字段和各状态的最低交付要求。执行 "$PY" "$S/convoai-optimizer/scripts/validate_handoff.py" handoff.json。程序不认证引用内的业务结论。

| 模式 | 输入字段 | 完整输出字段 |
|---|---|---|
| [the-first-prompt](../../the-first-prompt/SKILL.md) | facts、map、framework、style | prompt、content_json、behavior_map、cases、review |
| [optimizer-loop-runner · diagnose](../../optimizer-loop-runner/SKILL.md) | evaluation、conversations、tested_prompt、tested_facts、facts、rules | inventory、diagnosis |
| [optimizer-loop-runner · eval](../../optimizer-loop-runner/SKILL.md) | evaluation、conversations、tested_prompt、tested_facts、facts、rules、baseline | diagnosis、prompt、edits、cases、quick_test、changelog |
| [optimizer-loop-runner · facts](../../optimizer-loop-runner/SKILL.md) | previous_facts、facts、baseline | impact、prompt、edits、cases、quick_test、changelog |
| [reframe-after-rounds](../../reframe-after-rounds/SKILL.md) | facts、baseline、history | audit、prompt、behavior_map、cases、regression、changelog |

## 文件对应关系

- prompt 指完整 candidate.md 或原生 final.md，content_json 是同源 JSON。behavior_map 关联 behaviors.json 与 mapping.json。review 指 authoring-review.json 或原生内容验收记录。
- inventory 对应 inventory.json，diagnosis 对应 diagnosis.json。可将同一文件直接作为 Eval 路径的诊断输入。
- impact 对应 impact.json 的条款差异表。audit 对应 audit.md，包含是否触发重构的证据。
- cases 为冻结用例集。edits 对应 result.json，quick_test 对应 quick-test.json，regression 指全量实答和 summary.json。changelog 记录改动、原因与保护条件。
- replay 是绑定最终正文的首版回放记录。simulation、evaluation、human_clearance 分别引用正式对话、评分和人工准出决定。

示例为只审计、确认无需重构的交接。

~~~json
{"project":"预约提醒","mode":"reframe","inputs":{"facts":"facts.md","baseline":"baseline.md","history":"history.md"},"status":"no_change","outputs":{"audit":"audit.md"},"summary":"两处时间说明分别对应客户偏好和系统回执，不能合并。","next":"沿用当前版本","gaps":[]}
~~~
