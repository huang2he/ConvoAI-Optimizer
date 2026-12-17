# 本地准备与聚类

本技能处理转写文本。业务文件放在仓库与技能目录之外，使用新的研究工作区。下例以 macOS 或 Linux 为例。先把 S 指向本技能的 scripts 目录。标准化、扫描、导图和单元测试只用 Python 标准库。只有运行聚类需要额外安装模型环境。

## 1. 初始化工作区

```sh
S="$(cd ~/.agents/skills/voice-recording-research/scripts && pwd -P)"
PROJECT="$(mktemp -d)"
SCOPE=demo
RUN=batch01
python3 "$S/research_project.py" init --project "$PROJECT" --scope "$SCOPE"
```

已有同一项目时，直接使用已确认的目录、scope 和新的批次标识。绝不重新初始化已有项目。标准输入为 JSON，顶层 conversations 列表，每通包含唯一 conversation_id、可选 source 及有序 messages。每条含 message_id、role、content 和可选 timestamp、source。缺少 ID 会按顺序生成。角色可用销售、客户、未知或 assistant、user、unknown。不要用交替顺序猜测角色。

```json
{"conversations":[{"conversation_id":"demo","messages":[{"message_id":"demo:m0001","role":"客户","content":"怎么查进度？"},{"message_id":"demo:m0002","role":"销售","content":"点开记录就能看到进度。"}]}]}
```

标准输入可直接存到项目下的 batches/b01/calls.json。每通一个含 workbook_asr 的 JSON 时，先执行[导入步骤](branch-audit.md)，无需手工改写。空通话要保留在清单中，不构造虚假发言。

## 2. 准备聚类环境

```sh
uv venv --python 3.12 "$PROJECT/.venv"
PY="$PROJECT/.venv/bin/python"
uv pip install --python "$PY" -r "$S/../requirements/clustering.txt"
"$PY" "$S/bootstrap.py" --project "$PROJECT" --scope "$SCOPE"
```

已有兼容环境可直接指定 PY。首次准备时会下载公开的 BAAI/bge-small-zh-v1.5，不需要 API Key。可传 --offline 使用本地缓存，或用 --model-path 指向已经下载的完整模型目录。准备脚本用合成文本验证编码，写入本地 config/runtime.json。已配置的项目直接复用其中的解释器和模型，不覆盖旧配置。聚类离线运行。不要把转写或模型环境提交到版本库。

## 3. 对同批原文聚类

```sh
"$PY" "$S/transcript_analysis.py" --project "$PROJECT" --scope "$SCOPE" cluster \
  --input batches/b01/calls.json --run-id "$RUN"
```

脚本保留完整原文，编码默认附带前一轮末尾 120 字。相同角色和完全相同的编码输入只计算一次，所有原始出现位置均保留。按角色分别聚类。少于五个唯一输入的组保留原句，不强行分簇。用小示例检查管线时不会得到有意义的主题。

查看 analysis/<RUN>/clustering 中的 run_manifest.json、segments.jsonl、naming_tasks.json 和 raw_clusters.jsonl。核对截断数量与每组离群项。助手将样本出处、簇合并或拆分理由、冲突、未决项写入本地研究笔记。完成聚类不等于完成语义审阅。按[分支审计第二步](branch-audit.md)继续扫描、复核和导出。

如需核对安装，在本技能下运行 `python3 -B tests/test_branch_audit.py`。测试使用虚构会话，无需网络和模型。
