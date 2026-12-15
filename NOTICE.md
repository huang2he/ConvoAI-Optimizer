# 来源和适配范围

- 入口与按需加载子技能的组织方式参考 Lauren Tan 的 [pstack](https://github.com/cursor/plugins/tree/main/pstack) 与 [poteto-mode](https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-mode/SKILL.md)。文档按 [pstack/docs](https://github.com/cursor/plugins/tree/main/pstack/docs) 的使用指南和客户端适配两条路径组织。文中的试驾案例和互动演示为本项目示例。运行时不依赖 Cursor 插件。
- 销售模版来自项目方提供的 Gemini 框架。通用模版保留 Agora Meta-Prompt v2.4 原文。可选接入既有工程工具。未重新分发 Agora 完整安装包、Studio 或聚类模型。
- [reapo.py](skills/optimizer-loop-runner/scripts/reapo.py) 从 [UiPath agents-gym-core](https://github.com/UiPath/agents-gym-core/blob/82b3e722583e7f8d1bd64ca1c85a8bd57ae72f03/src/agents_gym_core/prompt_optimization/react_optimizer/optimizer.py) 适配。保留上下文管理、运行记录与 LangGraph ReAct 调用，接入宿主文件协议或可选 Codex 模型和局部替换、无需修改两个工具。只运行一次编辑决策，沿用外层冻结用例和配对回放。未包含上游多轮实验环境、MCP 服务、断点恢复或计费统计。原代码 Copyright (c) 2025 UiPath，[MIT 许可原文](skills/optimizer-loop-runner/scripts/LICENSE-ReAPO)随包保留。
