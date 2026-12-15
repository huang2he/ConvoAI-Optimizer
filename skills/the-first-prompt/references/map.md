# 从原话到话术地图

在本批工作目录里执行。按[运行说明](../../convoai-optimizer/references/protocol.md)设置 PY 和 S。把 P 设为 `$S/the-first-prompt/scripts/first_prompt.py`。以下是同一个图书馆例子，实际项目替换为业务方确认过的内容。

## 选几通值得看的电话

把获准使用的转写保存为 calls.json。保留通话标识、来源、角色、轮号和原文。把只留给验收的通话标记为 holdout，别让作者看到。

```json
[{"id":"s1","source":"录音 A 第 1–2 轮","turns":[{"role":"user","content":"周六开吗？"},{"role":"assistant","content":"周六十点开。"}]}]
```

运行 `"$PY" "$P" rank`，读 research.json。它按客户发言轮数和总轮数排序，列出每句前后的问答。主题和回应是否有效由你逐通判断。先查说话人和转写是否正确。只有 SOP 时跳过 rank。

## 把客户的话放回流程

把业务方确认的目标、客户问题和步骤写进 blueprint.json。turn 从 1 开始。保留完整的一轮话，变量填回去要能逐字还原。没有录音原话就用 wording_gap 说明缺口。未核实的承诺标 pending 并说明 usage_issue，别写进正式稿。

```json
{"goal":{"success":"解答开放时间","evidence":"准确告知时点","opening":"平台已播","first_action":"回答当前问题","confirmed_by":"示例需求第1行"},"topics":[{"id":"hours","concern":"周六开放","source":"s1 T1"}],"minimal_path":["A"],"flow":[{"id":"A","topics":["hours"],"enter":"询问周六时间","action":"回答时点","complete":"已说清时间","routes":[{"when":"无其他问题","to":"END"}],"cards":[{"sid":"s1","turn":2,"base_text":"周六【时间】开。","slots":{"时间":"十点"},"status":"confirmed"}]}]}
```

运行 `"$PY" "$P" map`。它检查步骤能否走到、是否有出口、话题有没有遗漏、选句是否还原。把 map.html 和 map.json 交给业务方。根据已有确认继续，目标或开场一旦变了，先修受影响的步骤。
