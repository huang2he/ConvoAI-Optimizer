# ConvoAI-Optimizer

给语音坐席写第一份 Prompt，复核失败对话，或整理越改越长的版本。你只要说清想让坐席做到什么、手头有什么材料、这次允许改到哪里。入口会选择一个或多个子 Skill。

> `$convoai-optimizer` 按新退费规则修订坐席 Prompt，复核昨天的 Eval。重复的说法可以合并。给我看改动和测试结果，先不发布。

上面这条请求会先核对新旧规则，再检查哪些失败仍然成立。遇到重复指令，单独审计并验证重构。各步留存证据，最终只交一份候选。

## 安装到 Codex

准备 Python 3、[uv](https://docs.astral.sh/uv/getting-started/installation/) 和已登录的 [Codex CLI](https://developers.openai.com/codex/cli/)。可下载 [ZIP](https://github.com/huang2he/ConvoAI-Optimizer/archive/refs/heads/main.zip) 解压后运行最后一行。以下命令适用于 macOS / Linux。

```sh
git clone https://github.com/huang2he/ConvoAI-Optimizer.git
cd ConvoAI-Optimizer
python3 install.py
```

安装器向 `$CODEX_HOME/skills`（默认 `~/.codex/skills`）写入四个相邻目录，用 uv 准备 Python 3.12 和锁定依赖，最后自检。首次需要联网下载依赖。已存在同名目录时安全退出。也可在目标项目下执行 `python3 /path/to/ConvoAI-Optimizer/install.py --target .agents/skills`，只给该项目安装。安装后开启新会话，在技能菜单选择 `convoai-optimizer`，或输入 `$convoai-optimizer`。其他宿主需支持读取相邻技能文件并执行本地命令。

## 三种用法

| 给入口的任务 | 入口调用 | 主要交付 |
|---|---|---|
| 用这些业务资料写一版试驾邀约 | [the-first-prompt](skills/the-first-prompt/SKILL.md) | 完整首稿、行为映射、用例和未决项 |
| 根据评估结果和客户反馈修复重复问答 | [optimizer-loop-runner](skills/optimizer-loop-runner/SKILL.md) | 逐项归因、修订稿或不改理由、新旧快测 |
| 已经改了十几轮，先审计冲突和重复 | [reframe-after-rounds](skills/reframe-after-rounds/SKILL.md) | 审计、授权后的重构稿、历史行为回归 |

- **选模板**。明确要促成购买、续购、试用或获取销售线索，用 [Gemini 销售框架](skills/the-first-prompt/assets/gemini-sales.md)。一般服务、已约提醒、售后或目的不清，用 [Agora Meta-Prompt v2.4](skills/the-first-prompt/assets/agora-v2.4.md)。模板名称不绑定模型。两份源文件保留原文，实际写稿遵循项目事实、身份透明、客户停止要求和重要条件提前披露。
- **保留历史**。已有稿保留一级标题、变量和必说句。全稿重构需要明确证据和允许改写的范围。需要切换框架时写明授权。
- **组合任务**。[入口](skills/convoai-optimizer/SKILL.md)按[组合流程](skills/convoai-optimizer/playbooks/combine.md)组织调用。宿主理解自然语言，脚本核对路由、引用和测试记录。仅校准项目保留原稿，错误和未知判定继续待核。

## 模型与数据

局部改写使用内置 ReAPO 单轮适配版和本机 `codex exec`。无需克隆 agents-gym-core 或安装 Agora Stack。Codex CLI 沿用本机配置，可能将证据和正文发送给所配置的模型服务。快测还需项目认可的 OpenAI 兼容 Chat Completions 坐席端点。把[配置示例](examples/profile.json)复制到私有工作目录，填入可信 URL、真实模型名与环境变量名。密钥仅通过环境提供。每个配对用例调用坐席两次，Codex 盲评。仅用有权处理的脱敏数据。

快测验证指定客户话轮的下一次答复。父稿须复现各待修问题，候选须通过所有目标与对照。重构要求完整历史套件，允许父稿已正确。正式多轮 Simulation、Eval 与人工准出另行记录。安装本包不会开启监听、推送项目或部署坐席。

## 验证安装

在仓库根目录执行下列离线测试。模型和坐席均为测试替身，不消费模型额度。测试覆盖两种模板、混合路由、Eval 与 Facts 改写、保留标题、对照用例、重构和组合回归。

```sh
S="${CODEX_HOME:-$HOME/.codex}/skills"
PY="$S/convoai-optimizer/.venv/bin/python"
TEST_SKILLS="$S" "$PY" -m unittest discover -s tests -v
```

需要验证真实 Codex 连接时运行 `TEST_SKILLS="$S" "$PY" tests/demo.py --live-codex`。它使用[合成图书馆样例](examples/facts)，让 Codex 修改周六开放时间并盲评，坐席是本地测试服务。会使用 Codex 额度。测试通过只能证明调用链可用。

[输入与执行手册](skills/convoai-optimizer/references/execution.md) · [六个路由实例](evals/evals.json) · [来源和适配范围](NOTICE.md)
