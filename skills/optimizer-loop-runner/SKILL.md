---
name: optimizer-loop-runner
description: 处理一批已有坐席 Prompt 的 Eval、人工异议或已确认 Facts 变更。复核、聚类、决定去向，必要时用内置 ReAPO 和本地 Codex 局部改写并配对快测。
---

# 先决定哪一条指令应该改

读[共用规则](../convoai-optimizer/references/protocol.md)和[归因与改写方法](references/method.md)。引用原判和原话。每个问题先用一句话讲清“什么条件下，做错了什么”。

1. **Eval**。从原始结果还原会话和受测稿。逐项核实 FAIL，有人工异议也查 PASS。分别对照 expected action、expected word、原生事实、客户反馈和例外。能由同一处指令修改解释的归一组。误判交 Evaluator，缺触发交 Simulation，工具问题交运行方，事实冲突留给人。只有目标稿尚未覆盖、证据成立且获准的配置问题才进入改写。校准回执按来源对账，ERROR 与 UNKNOWN 不结案。
2. **Facts**。比对新旧全文，查主干、示例、相反条件与收尾。只改受影响的决策点。已覆盖则交原文位置，不伪造评估失败。混合输入走[组合流程](../convoai-optimizer/playbooks/combine.md)。
3. **执行**。按[执行手册](../convoai-optimizer/references/execution.md)建证据包，先冻结每项 target 和相邻 control。逐项复读判据再执行 rewrite。编辑器只接收父稿、证据和事实审阅，禁止把留出答案给作者。检查 diff，保持一级标题、变量和业务边界。若需要整稿改造，另走重构。
4. **停止**。no_change 说明依据。候选须在项目坐席模型上全部通过，父版每个改动都要复现，失败或证据不足留草稿。逐条列问题、原因、改前改后、测试证据和正式复测要求。未获发布授权只交本地文件。
