# ConvoAI-Optimizer

[使用指南](docs/guide/README.md) · [试一道业务选择题](docs/guide/02-interactions.md) · [客户端适配](docs/harness/README.md) · [全部文档](docs/README.md)

给它几通电话，它能帮你写第一版坐席 Prompt。给它一条差评，它会回到那一轮，查清是坐席答错了，还是评分标准有问题。

先试试这样说。

> 客户说“我找到了”，坐席就说“等老师通过”。帮我听听，它是不是跳过了哪一步？先别改稿。

它会查客户前面有没有点过“添加”。如果只是搜到了名字，坐席就说早了。如果客户已经发了申请，这句提醒可能没问题。你能看到它依据的是哪几句原话。

## 安装

准备 Python 3 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。也可以[下载 ZIP](https://github.com/huang2he/ConvoAI-Optimizer/archive/refs/heads/main.zip)，解压后只运行最后一行。

```sh
git clone https://github.com/huang2he/ConvoAI-Optimizer.git
cd ConvoAI-Optimizer
python3 install.py
```

新会话里选择 `convoai-optimizer`，像上面那样说就行。只要你的 Agent 能读写文件、运行 Python、回答 JSON 请求，就能用。无需单独安装 Codex、Agora 或 ReAPO。

## 交给它做什么

[一个入口](skills/convoai-optimizer/SKILL.md)会按要求选下面的工作。也可以直接打开某一个 Skill。

### [通话研究与分支审计](skills/voice-recording-research/SKILL.md)

> 从这批通话转写里找出遗漏的分支。每个动作最多保留三条完整原话，标明来源和下一步，导出 XMind。

安装器会同时安装这个技能。首次做本地语义聚类时再按[准备说明](skills/voice-recording-research/references/clustering.md)配置模型环境。已有聚类结果时可直接做[原话筛选与导图](skills/voice-recording-research/references/branch-audit.md)。业务资料和研究输出请放在仓库之外。

### [写第一版](skills/the-first-prompt/SKILL.md)

> 用这些录音写一版试驾邀约。客户只说“发资料看看”，别算成预约成功。

有录音就先听客户在哪儿犹豫，真人怎么接。已有确认过的流程就直接写。邀请客户预约试驾用[销售模版](skills/the-first-prompt/assets/sales.md)，提醒已经约好的客户明天到店用[通用模版](skills/the-first-prompt/assets/general.md)。

### [改答错的那句话](skills/optimizer-loop-runner/SKILL.md)

> 现在周六十点开门。把旧稿里说九点的地方改掉，别动周五。

它会检查问答、举例和最后的提醒。配置好坐席模型后，拿同样的问题分别问新旧两版。你能看到周六有没有答对，周五有没有被改坏。

### [整理越写越长的稿子](skills/reframe-after-rounds/SKILL.md)

> 这版已经改了十几轮。先找重复和矛盾，保留我原来的标题。

先给你看哪两条在说同一件事，哪两条会让坐席做出相反的动作。你要求重写时，再用以前专门修过的对话检查新稿。

## 一次有好几件事

> 这里有两次评分、一条新规定和两条客户反馈。一起处理，只出一版。

它会[把五条消息放在一起看](skills/convoai-optimizer/playbooks/combine.md)。先查新规定改变了什么，再判断哪些旧问题还存在。如果只是评分标准过时，保留原稿，把依据交给评分方。

## 测过之后能知道什么

本地快测能看到坐席下一句实际怎么答。[整通回放](skills/the-first-prompt/references/replay.md)还能看它上一句答错后，后面会不会跟着错。正式模拟、评分和业务方同意上线是另外三件事。安装不会自动拨电话、推送业务文件或开启定时任务。

[安装位置、模型配置和测试命令](docs/setup.md) · [六个任务示例](evals/evals.json) · [来源和适配范围](NOTICE.md)
