# ConvoAI-Optimizer

给语音坐席写第一份 Prompt，复核失败对话，或整理越改越长的版本。你只要说清想让坐席做到什么、手头有什么材料、这次允许改到哪里。入口会选择一个或多个子 Skill。

> `convoai-optimizer` 按新退费规则修订坐席 Prompt，复核昨天的 Eval。重复的说法可以合并。给我看改动和测试结果，先不发布。

上面这条请求会先核对新旧规则，再检查哪些失败仍然成立。遇到重复指令，单独审计并验证重构。各步留存证据，最终只交一份候选。

## 安装和调用

默认由当前宿主 Agent 读材料、写稿、作出编辑决策并评审实答。支持文件读写、执行 Python 和处理 JSON 的宿主都可以按[宿主协议](skills/convoai-optimizer/references/host.md)接入。不要求安装 Codex、Agora Stack 或克隆 ReAPO。安装器需要 Python 3 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。也可以[下载 ZIP](https://github.com/huang2he/ConvoAI-Optimizer/archive/refs/heads/main.zip)，解压后运行最后一行。

```sh
git clone https://github.com/huang2he/ConvoAI-Optimizer.git
cd ConvoAI-Optimizer
python3 install.py
```

默认安装到 `~/.agents/skills`。指定其他位置用 `python3 install.py --target /path/to/skills`。安装器保留四个相邻目录，配置锁定的 Python 3.12 环境并自检。首次需要联网。已有同名目录时安全退出，可把新版本安装到隔离的项目目录。宿主支持 Skill 发现时选择 convoai-optimizer，其他宿主直接读取安装目录中的 [convoai-optimizer/SKILL.md](skills/convoai-optimizer/SKILL.md)，把 CONVOAI_SKILLS_DIR 指向这四个目录的父目录。

## 三种用法

| 给入口的任务 | 入口调用 | 主要交付 |
|---|---|---|
| 用这些业务资料写一版试驾邀约 | [the-first-prompt](skills/the-first-prompt/SKILL.md) | 完整首稿、行为映射、用例和未决项 |
| 根据评估结果和客户反馈修复重复问答 | [optimizer-loop-runner](skills/optimizer-loop-runner/SKILL.md) | 逐项归因、修订稿或不改理由、新旧快测 |
| 已经改了十几轮，先审计冲突和重复 | [reframe-after-rounds](skills/reframe-after-rounds/SKILL.md) | 审计、授权后的重构稿、历史行为回归 |

- **选模板**。明确要促成购买、续购、试用或获取销售线索，用 [Gemini 销售框架](skills/the-first-prompt/assets/gemini-sales.md)。一般服务、已约提醒、售后或目的不清，用 [Agora Meta-Prompt v2.4](skills/the-first-prompt/assets/agora-v2.4.md)。模板名称不绑定模型。两份源文件保留原文，实际写稿遵循项目事实、身份透明、客户停止要求和重要条件提前披露。
- **保留历史**。已有稿保留一级标题、变量和必说句。全稿重构需要明确证据和允许改写的范围。需要切换框架时写明授权。
- **组合任务**。[入口](skills/convoai-optimizer/SKILL.md)按[组合流程](skills/convoai-optimizer/playbooks/combine.md)组织调用。宿主理解自然语言，脚本核对路由、引用和测试记录。仅校准项目保留原稿，错误和未知判定继续待核。

## 首稿如何生成

[Playbook 01](skills/the-first-prompt/references/playbook-01.md) 从最早缺少的证据继续。有人确认过的话术地图可直接进入写作。

```text
the-first-prompt
├── voice-project              归档、版本、标杆与留出
├── voice-recording-research   转写研究与相邻回应
├── voice-business-grill       业务确认、开场、成功证据
├── voice-flow-design          最短路径、分支和退出
├── voice-wording-extraction   整轮原话、槽位还原
├── voice-wording-map          目标、话题、流程的 HTML 和 JSON
├── voice-prompt-authoring     模板选择、STE、ASR、宿主单稿或独立双稿合并
└── voice-prompt-release       回放、修订、验收、统一交接
```

[原生路径](skills/the-first-prompt/references/agora.md)复用已安装的 Agora 工具与凭据。独立路径由宿主研究脱敏转写、确认业务、组织地图和写稿。随包脚本负责标杆排序、路径校验、原话还原、地图导出、逐模块合稿校验、[双模式回放](skills/the-first-prompt/references/replay.md)与[统一交接](skills/convoai-optimizer/references/contracts.md)。语音转写需要获准的转写能力。原生 BGE 与 BERTopic 聚类、Gemini 原生双稿和 Studio 发布需相应工具及授权。独立路径可以用其他真实第二作者，单稿和双稿分开标注。

## 模型与数据

局部改写使用内置 ReAPO 单轮适配版。默认通过文件请求当前宿主。脚本返回 42 时，宿主按 [JSON 请求和恢复步骤](skills/convoai-optimizer/references/host.md)写入响应并恢复执行。仅显式设置 `CONVOAI_BACKEND=codex` 时依赖已登录的 Codex CLI。数据可能发送给所配置的模型服务，使用经过授权的脱敏材料。单会话自评须披露，只有隔离的评审上下文才算独立盲评。

实际坐席测试需要项目认可的 Chat Completions 兼容服务。复制[配置示例](examples/profile.json)到私有工作目录，填入可信 URL、模型名和密钥环境变量名，密钥只通过环境提供。每个配对用例调用坐席两次。未配置坐席时仍可分析和写草稿，不能标已实测。

快测验证指定客户话轮的下一次答复。父稿须复现各待修问题，候选须通过所有目标与对照。重构要求完整历史套件，允许父稿已正确。正式多轮 Simulation、Eval 与人工准出另行记录。安装本包不会开启监听、推送项目或部署坐席。

## 验证安装

在仓库根目录执行下列离线测试。模型和坐席均为测试替身，不消费模型额度。测试覆盖两种模板、混合路由、Eval 与 Facts 改写、保留标题、对照用例、重构和组合回归。

```sh
S="${CONVOAI_SKILLS_DIR:-$HOME/.agents/skills}"
PY="$S/convoai-optimizer/.venv/bin/python"
TEST_SKILLS="$S" "$PY" -m unittest discover -s tests -v
```

需要验证真实 Codex 连接时运行 `TEST_SKILLS="$S" "$PY" tests/demo.py --live-codex`。它使用[合成图书馆样例](examples/facts)，让 Codex 修改周六开放时间并盲评，坐席是本地测试服务。会使用 Codex 额度。测试通过只能证明调用链可用。

[输入与执行手册](skills/convoai-optimizer/references/execution.md) · [六个路由实例](evals/evals.json) · [来源和适配范围](NOTICE.md)
