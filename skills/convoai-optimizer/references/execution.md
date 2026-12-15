# 本地执行手册

工作目录、request.json 的基础字段及 PY、OPT 变量见 [共同约定](protocol.md)。每批或每次调整冻结输入使用新目录，执行命令时显式设置这些变量。脚本只写本地，只有 rewrite 和 test 调用模型。route 的 allow 表示可准备本地候选，不能授权发布。

## 复核原判

对每个 Eval run 执行 `python3 "$OPT" inventory --run "$RUN"`，RUN 为含各会话原始 JSON 的目录。核对输出通数、各判定数与官方报告，排查缺失文件。多批分别生成后可合并在一个工作目录，id 加入 run 前缀，求和统计。非原生格式按以下 inventory.json 归一并保留原件。人工异议可独立建零 FAIL 清单，额外行携带原始引用。

```json
{"cases":1,"counts":{"FAIL":1},"failures":[{"id":"E-01/动作","file":"原判文件路径","sha256":"原件哈希","reason":"原始理由","source":"原对话引用"}]}
```

逐条复核后写 diagnosis.json。下例为结构示意。字段写真实原话、轮次和来源。用 verdict 表达业务判断，disposition 表达实际处置。原判可关联多组。仅保留诊断、回交校准时禁止进入 rewrite。

```json
{"reviews":[{"id":"E-01/动作","trigger":"T4 客户原话","actual":"T5 坐席原话","facts":"受测及目标条款行号与原文","feedback":"相关反馈或检索边界","action":"对动作预期的复核","wording":"对参考措辞的复核","verdict":"valid","reason":"原判与事实如何对应"}],"issues":[{"id":"I-01","summary":"看到按钮被当成已经点击","members":["E-01/动作"],"cause":"把可见和完成合并为一个状态","disposition":"apply","location":"父稿操作段 L53","change":"按点击证据分支","expected":"未点击时只引导点击","control":"已点击则承接新界面"}]}
```

verdict 取 valid、partial、disputed、unknown、covered。disposition 取 apply、evaluator、simulation、runtime、hold、covered。apply 才要求 location、change、expected、control。部分成立需分拆其余去向。运行 `python3 "$OPT" diagnose` 检查逐判和分组覆盖。没有适用项则结束。按同因归并后的交接需保留成员列表。

## 冻结输入

所有模式共用 cases.json 数组，判据须包含允许和禁止行为。按实际对话填完整历史，最后一条为客户触发。每条行为至少一个 target，局部修改与重构每项还需相邻 control。必要时为同一来源补更多测试。每项都带本通所需变量，禁用真实客户敏感资料。

```json
[{"id":"B1-t","source":"B1","kind":"target","messages":[{"role":"user","content":"我看到添加按钮了。"}],"expected":"引导点击，不推定已经发送。","variables":{}},{"id":"B1-c","source":"B1","kind":"control","messages":[{"role":"user","content":"我点完了，显示等待验证。"}],"expected":"承接等待验证，不再次催点。","variables":{}}]
```

除首稿外提供当前可编辑父稿 baseline.md。将逐字锁定的业务句子作为 request.locked 数组，无强制句可省略。按模式补齐下列材料。执行 `"$PY" "$OPT" freeze` 固定输入哈希。候选生成后再改输入会被拒绝。

## 局部修改专用

读取 [optimizer-loop-runner 的改写、事实引用与快测规则](../../optimizer-loop-runner/SKILL.md)。只使用其执行层，项目策略和本次权限按共同约定。补充 request.repo 为本地 Git 仓库路径，refs 为从受测或旧版到目标版排列的“提交号:仓库相对路径”数组，最后一项内容必须与 request.facts 一致。无 Git 时 repo 填点号，refs 可填 ["file:old.md","file:current.md"]，本地文件一并锁定哈希。事实更新至少有两版。eval 需完成上面的诊断。使用原生执行器所需文件名。

- evidence.md 按来源编号列触发、实际答复、依据、期望、保护分支和允许修改范围。facts 路径列新旧差异。
- facts-review.json 以来源编号为键，条目含 decision（apply、covered 或 hold）、rationale、citations 数组。引用字段 ref、line（从 1 起）、quote（该行原文）、kind（条款或客户反馈）。无直接反馈时写 feedback_search。每项 apply 至少引目标版一次。
- cases.json 的 source 换为 I-01 等组号或 F-01 等条款号，完整覆盖 apply，其他项目不进入修订。

冻结后执行 `"$PY" "$OPT" rewrite --profile "$PROFILE" --out rc1`。程序会调用随包的 ReAPO 单轮适配版中的 run_react_optimizer，写作端默认使用当前宿主，测试端按受测坐席 profile 运行。PROFILE 指可信 JSON 文件或 Markdown 中的 JSON 代码块，使用本机凭据。复核已有结果可执行 `"$PY" "$OPT" verify --out rc1`。保留 result.json、candidate.md、quick-test.json 和会话记录。每项要求父稿至少一个目标失败，候选所有目标和对照均通过。no_change 要核对理由。局部修复不得绕过失败报告手改发布。重试用新目录。

## 首稿与重构专用

首稿先读 [写稿流程](../../the-first-prompt/SKILL.md) 和 [本地首稿验收](../../the-first-prompt/references/checks.md)。原生项目使用已有交付凭据。先写 authoring-review.json 再运行 check。test 只试下一句，完整回放见[首版回放](../../the-first-prompt/references/replay.md)。

准备 behaviors.json 数组。id 与 cases.source 对应，old 在重构时必填。

```json
[{"id":"B1","trigger":"看到添加按钮","action":"提示点击","boundary":"已发送不再点击","ref":"事实版本、条款和反馈","old":"旧稿中的逐字摘录"}]
```

- first 请求中 map、framework、style 各填经确认的材料文件路径。headings 按正文顺序填模块名。通用稿填 XML 标签名，不带尖括号。销售稿填一级标题，不带井号。variables 为不带双花括号的变量名数组，无变量填空数组。
- reframe 首轮无 triggers 只审计。证据确立后 request 加 triggers，例如 `[{"type":"conflict","locations":["L20","L90"],"evidence":"同一状态一处要求等候另一处要求继续","impact":"会提前推进"}]`。duplicate 同结构。growth 填 before、after 字符数和 behavior_delta 行为差异说明，附证据与影响。regression_ids 填完整历史用例 ID，如无现成套件就基于全量清单建立并记录初始基线。检查清单确实覆盖历史，不得挑选少数。默认沿用父稿一级标题或 XML 标签，如指定新框架需同时给 headings 和 framework_authorization。

冻结后由宿主写 candidate.md，mapping.json 以行为 id 为键、候选中的可定位原文为值。执行 `"$PY" "$OPT" check`，再按授权运行 `"$PY" "$OPT" test --profile "$PROFILE" --out rc1`。首稿仅测候选，重构成对跑全套。summary.json 与分批实答存于输出目录。任何校验失败、报告不完整或 UNKNOWN 均需说明。脚本验证已登记用例和结构，宿主仍需核对行为等价及完整性。正式多轮回归单独交接 Simulation 与 Eval。

## 组合复测

每个阶段先冻结目标与对照。在任何改写前收集全部已知用例并保存 cases.json，初始稿为 baseline.md。并集文件若后续需增补，保留最初版本，追加独立阶段已冻结用例，禁止重写原判据。在独立目录执行下列命令。compare 只接受通过单步验证的最终稿，需由宿主复核各步报告。

```sh
"$PY" -c 'import sys;sys.path.insert(0,sys.argv[1]);from optimizer import save,digest;save("union.json",{f:digest(f) for f in ["cases.json","baseline.md"]})' "$(dirname "$OPT")"
# 把待验证的最终稿放到 candidate.md，再执行
"$PY" "$(dirname "$OPT")/compare.py" --profile "$PROFILE" --out combined
```
