# 双模式回放

在 freeze 前准备 replay.json，加入所有确认标杆、留出和每个采用 FAQ 的专项。只需可测草稿时可暂缺，标记回放未执行。每个客户轮的 checks 用原始数组从 1 起的编号。合并相邻客户片段，保留原始开场。每通填写真实来源、holdout、variables。若模型主动开场，改用 model_opening=true 与 opening_expected。示例中为固定开场。

```json
[
 {"id":"c1","kind":"call","source":"s1","holdout":false,"variables":{},"opening":"您好。","messages":[{"role":"assistant","content":"您好。"},{"role":"user","content":"周六开吗？"}],"checks":{"2":"告知十点开放，不能说九点。"}},
 {"id":"p1","kind":"probe","source":"FAQ 1","holdout":false,"variables":{},"messages":[{"role":"user","content":"周日呢？"}],"expected":"周日闭馆。"}
]
```

先核预算。每个客户轮六次，每个模型主动开场和每个专项另三次。使用真实坐席配置，已获授权后执行 `"$PY" "$S/the-first-prompt/scripts/replay.py" --profile "$PROFILE" --out replay1`。完整模式继承同一遍的坐席实答，逐轮模式每次恢复原始历史截至客户触发，均不发送下一句参考答复。工具和真实挂断无法由文本验证时列为缺口。

awaiting_review 只表示收齐实答。宿主逐项对照原判据、身份、分支、语气、必说和禁说。把每条的文件名、状态、实答、原因和证据写到 review.json，失败和未知另入 failures.json。核对锁定哈希、遍数与判据，漏测、未知或失败不可放行。改稿重跑全套。交接时仅引用最终正文对应的记录，明确人工准出仍是独立决定。
