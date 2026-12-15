# 01　第一次用，先让它查一句话

[使用指南](README.md) · [下一页　提问和进度 →](02-interactions.md)

## 安装一次

准备 Python 3 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。下载解压后在项目根目录执行最后一行，或者运行下面三行。

```sh
git clone https://github.com/huang2he/ConvoAI-Optimizer.git
cd ConvoAI-Optimizer
python3 install.py
```

安装器默认写入 `~/.agents/skills`。看到四个 Skill 的自检通过后，打开新会话。已有同名目录时安装器会停下，先按[安装说明](../setup.md)选择新目录，保留旧版。

## 试一次只读分析

从客户端选择 `convoai-optimizer`。如果没有菜单，告诉 Agent 打开安装目录里的 `convoai-optimizer/SKILL.md`，再发下面这段。它用的是虚构资料，不需要连接坐席模型。聊天本身仍可能消耗客户端额度。

```text
帮我看这通试驾邀约，只分析，不改文件。
规则：客户明确选定日期和时段，才可以记录预约意向。没有系统回执不能说已预约。
坐席：您周六方便过来吗？
客户：周六可能有空，我再看看。
坐席：行，我已经给您约好了。
请指出坐席最早在哪一句做错了，给一句更合适的说法。
```

## 你可以这样检查回答

回答应该指出两件事。客户还没确定时间，坐席也没拿到预约回执。可以回“好，您先看看，时间定了再约。”

如果 Agent 追问“要不要算已预约”，提醒它读第一行规则。材料已经给了答案。如果它说测试通过，问它实际调用了哪个坐席模型。这次任务只读了对话。

要试仓库自带的数据，可以打开[图书馆样例](../../examples/facts/)，让它比较新旧开门时间。先让它解释变化，别运行测试。
