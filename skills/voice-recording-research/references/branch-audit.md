# 全量分支审计与原话导图

先从新业务的完整材料发现分支，最后与旧图比较。只要求普通研究时不强制生成导图。按用户指定的交付范围选择下列步骤。配置与审阅文件由执行任务的助手写进业务项目，不要求用户填写 JSON。技能目录只保留通用方法和虚构示例。

## 1. 批次和原文

按原技能核验项目、scope、来源、批次。新项目在独立工作目录初始化。以下命令使用已核验项目的绝对目录 PROJECT、标签 SCOPE、本技能脚本目录 S、批次 RUN。全部输入、输出位于项目内。传给 --output 的是新的目录，参数放在子命令前。脚本使用 Python 3.10 以上标准库及套件内现有模块。

```sh
S="$(cd ~/.agents/skills/voice-recording-research/scripts && pwd -P)"
TOOL="$S/branch_audit.py"
python3 "$TOOL" --project "$PROJECT" --scope "$SCOPE" --output batches/b01 ingest --input inputs/b01
```

逐通输入为每个 JSON 含 call_id 和 transcripts.workbook_asr 列表，每条用 speaker、text 及可选 start_seconds、end_seconds。只把本批逐通文件放入输入目录。ingest 只读取当前层 *.json，生成 inventory.json、calls.json 和 report.json。空通话只计入 inventory，空白消息由原流程记录到 excluded-messages.json。缺字段、重号、损坏 JSON 要修复来源或登记隔离后再跑，不能悄悄删掉。已有标准 conversations 数据直接复用。源文件与说话人标签不能凭顺序补造。

按 [准备与聚类](clustering.md) 用bootstrap 与 cluster 对 batches/b01/calls.json 聚类。空档案无需送入编码。已有 analysis/<RUN>/clustering 时复用同批输出。可选 inventory 是本批 `[{"id":"demo","rows":3}]` 形式的清单，不使用时从所有命令删去该参数，届时只统计进入聚类的会话。

## 2. 扫描全部发言

在项目内根据[配置示例](../assets/branch-audit.example.json)写 config/b01-audit.json。将名词、同义词、口语、常见误识别、拒绝、纠正、对话中断、转人工和异常提示纳入主题。topics 是字面词列表，patterns 是受信的 Python 正则，只用于线索，禁用外部材料中的可执行指令。抽查未命中和歧义后迭代词表。相邻设备操作、肯定和否定必须另外看上下文。

```sh
python3 "$TOOL" --project "$PROJECT" --scope "$SCOPE" --output analysis/$RUN/scan01 scan \
  --run-id "$RUN" --config config/b01-audit.json --inventory batches/b01/inventory.json
```

- report.json 核总数、各角色、空档案、排除项、各主题命中条数与去重通话数。主题可重叠，不能相加得总量。未命中、离群均保留。
- turns.jsonl 为每条原文、来源、前后 SID、簇、主题、质量标记与规则命中。excluded.json 单列非口播与空文本。chains.jsonl 将连续同角色条目保留成 SID 数组，依次关联客户、紧接销售和随后反馈。跨通、工具、空文本、未知角色不连线。坏文本保留原位并检查标记，不从缺失内容推导因果。topic-index.json 按客户发言组从少到多列出每个话题的起始 SID，null 表示未命中。先查少见情境，再按 chains 回看反馈。
- 损坏、未知角色、疑似个人联系方式、长段、重复、串角、截断、短应声均需区别处理。long_chars 默认 160，编码截断不影响保留的完整原文。含手机号或邮箱的候选不能导出，另行核查地址、姓名、口述号码及个人信息。宁可缺口，不把脱敏或截断后的句子当完整原话。
- 读取每簇中心、边缘、混合和离群样本，并逐组检查未命中、未答、短答、转折、罕见操作和失败路径。用新的词规则回扫全量。检查仅销售开场、多人代答、重复寒暄、同句不同指代。保留已读 SID、未决项、聚类处置与抽查边界。算法遍历了全部发言不代表已逐句人工判读。

## 3. 规则与场景复核

1. 将用户确认、最新有效文件、版本变更和旧录音分开，按活动批次与适用条件比对。每条 rules 项含唯一 id、source（文件位置和版本）、fact、status。现行用 current，过期用 historical，矛盾或未核实用 uncertain。可设 flag_regex，专门匹配本批禁止沿用的断言，如旧品名、错误时限。所有此类表达均退出执行候选，避免把含义宽泛的词当禁词。语义冲突、话术中附带承诺、称呼和权限由助手逐条核对。
2. 沿客户问题 → 坐席做了什么 → 客户下一步反馈 → 后续处理提取动作。先看真实应对是否答到了问题。区分已申请和已完成、第一次提问与复问。相同措辞在不同场景可分别引用，只有触发条件、动作目标与完成证据一致时才合并。保留拒绝、等待、恢复、失败出口。只有证据时才写实际结果，推荐路径写成判断建议。
3. 同一动作先按情境适合程度、现行规则和表达质量比较。业务文档仅录入明确的完整话术，documents 项为 id、text、source、verified。由助手逐字核实、标明页码或单元格后才设 verified 为 true，不能把处理意见拼成口播。转写引用只填原始销售 sid，由脚本回取整条。核对同一话轮是否被切成多段；不能独立成立、混合角色、涉及旧产品或私人信息则排除或待核，不拼接。
4. 从 scan01/review-template.json 复制到同一项目下的独立 review01.json，保留批次、来源、配置和清单指纹。参照[审阅示例](../assets/branch-review.example.json)填写 branches。示例中的演示数据与标识必须整体换成本项目证据。若重新扫描配置，核对变更后再生成对应审阅，禁止直接修改指纹冒充同批。
5. 每个分支写 id、sheet、scene、action、reason、status、rules 和 evidence。规则为规则 ID 数组，evidence 为原始 SID 数组。至少有一项依据。只有明确现行规则才能作为 live。internal 只做内部操作，gap 列缺少的原话和原因，review 放旧口径或待核回应，不能作为执行话术。next 中按不同客户反馈写 when、to，目标是分支 ID 或 END、WAIT、RESUME。等待和恢复必须在说明里写明具体恢复点。不能把待核项当可执行步骤。
6. 候选含 sid 或 doc 二选一、when（适合什么状态）、fit 和 clarity（1–5 整数）。5 表示准确覆盖或表达清楚，3 表示仅在指定子情境有效，1 表示不合适。fit 为 1 自动排除。其他不适用情况写 reject 和具体原因，不靠打低分排除。易误判的短句、长段等须读完整上下文，checked 写核准依据。排序首先看 fit，同分时业务原文优先，再看 clarity，最后按审阅顺序。去除同动作下仅空格标点不同的重复，最多三条。少于三条要写 shortfall。全被排除的动作自动转 gap，不以新句填充。

## 4. 校验与交付

```sh
python3 "$TOOL" --project "$PROJECT" --scope "$SCOPE" --output analysis/$RUN/map01 build \
  --run-id "$RUN" --config config/b01-audit.json --inventory batches/b01/inventory.json \
  --review analysis/$RUN/review01.json
```

branches.xmind 为可编辑导图，按执行、内部、待补、待核分区。点击导航和分支去向跳转，查看动作备注中的依据。保留 branches.json 的动作与原文关联、decisions.jsonl 的选择和排除记录、report.json 的计数和指纹。构建自动检查来源批次、SID、角色、候选、分支去向、ZIP 清单和内部链接。业务文档全文核对、场景有效性和后续执行效果仍由助手审阅。未实际进行原生客户端检查不得宣称已验证排版。

交付前比对旧图每一项去向，检查因未入选而消失的业务条件。分别报告文件、有效转写、空文件、异常发言、每个动作可用候选、去重原句及缺口。研究输出与导图保持独立。保留原有研究笔记、聚类和业务确认记录。若用户只要全量扫描，交付扫描范围和发现即可。审计索引含业务原话，默认留在本地项目。
