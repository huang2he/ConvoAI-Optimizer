# 安装和测试

[安装命令](guide/01-start.md) · [客户端适配](harness/README.md) · [文档目录](README.md)

默认安装到 `~/.agents/skills`。指定其他位置用 `python3 install.py --target /path/to/skills`。安装器保留五个相邻目录，配置锁定的 Python 3.12 环境并自检。首次需要联网。已有同名目录时安全退出，可把新版本安装到隔离的项目目录。宿主支持 Skill 发现时选择 convoai-optimizer，其他宿主直接读取安装目录中的 [convoai-optimizer/SKILL.md](../skills/convoai-optimizer/SKILL.md)，把 CONVOAI_SKILLS_DIR 指向这五个目录的父目录。

[可选工具接入](../skills/the-first-prompt/references/agora.md)复用已安装的 Agora 工具与凭据。默认由宿主研究脱敏转写、确认业务、组织地图和写稿。随包脚本负责标杆排序、路径校验、原话还原、地图导出、逐模块合稿校验、[双模式回放](../skills/the-first-prompt/references/replay.md)与[统一交接](../skills/convoai-optimizer/references/contracts.md)。语音转写需要获准的转写能力。原生 BGE 与 BERTopic 聚类、Gemini 原生双稿和 Studio 发布需相应工具及授权。独立路径可以用其他真实第二作者，单稿和双稿分开标注。

## 模型与数据

局部改写使用内置 ReAPO 单轮适配版。默认通过文件请求当前宿主。脚本返回 42 时，宿主按 [JSON 请求和恢复步骤](../skills/convoai-optimizer/references/host.md)写入响应并恢复执行。仅显式设置 `CONVOAI_BACKEND=codex` 时依赖已登录的 Codex CLI。数据可能发送给所配置的模型服务，使用经过授权的脱敏材料。单会话自评须披露，只有隔离的评审上下文才算独立盲评。

实际坐席测试需要项目认可的 Chat Completions 兼容服务。复制[配置示例](../examples/profile.json)到私有工作目录，填入可信 URL、模型名和密钥环境变量名，密钥只通过环境提供。每个配对用例调用坐席两次。未配置坐席时仍可分析和写草稿，不能标已实测。

快测验证指定客户话轮的下一次答复。父稿须复现各待修问题，候选须通过所有目标与对照。重构要求完整历史套件，允许父稿已正确。正式多轮 Simulation、Eval 与人工准出另行记录。安装本包不会开启监听、推送项目或部署坐席。

## 验证安装

在仓库根目录执行下列离线测试。模型和坐席均为测试替身，不消费模型额度。测试覆盖两种模版、混合路由、Eval 与 Facts 改写、保留标题、对照用例、重构和组合回归。

```sh
S="${CONVOAI_SKILLS_DIR:-$HOME/.agents/skills}"
PY="$S/convoai-optimizer/.venv/bin/python"
TEST_SKILLS="$S" "$PY" -m unittest discover -s tests -v
```

需要验证真实 Codex 连接时运行 `TEST_SKILLS="$S" "$PY" tests/demo.py --live-codex`。它使用[合成图书馆样例](../examples/facts)，让 Codex 修改周六开放时间并盲评，坐席是本地测试服务。会使用 Codex 额度。测试通过只能证明调用链可用。

[输入与执行手册](../skills/convoai-optimizer/references/execution.md) · [六个路由实例](../evals/evals.json) · [来源和适配范围](../NOTICE.md)
