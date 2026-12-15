# 在 Claude Code 里用

[客户端适配](README.md) · [第一次试用](../guide/01-start.md)

可以直接让 Claude Code 读取 `~/.agents/skills/convoai-optimizer/SKILL.md`。如果希望安装到自定义技能目录，使用如下命令，并让运行脚本的终端沿用同一个目录。

```sh
export CONVOAI_SKILLS_DIR="$HOME/.claude/skills"
python3 install.py --target "$CONVOAI_SKILLS_DIR"
```

```text
读安装目录里的 convoai-optimizer/SKILL.md，先看业务规则。
我只要你找出旧稿中哪些时间说错了，先不改文件。
```

- 会话提供 `AskUserQuestion` 时，可以让用户选择具体的业务结果。没有这项工具时在聊天里问，保留用户自己的说法。
- 会话支持任务清单时用当前提供的任务工具。文件对比不可用时列出旧句、新句和原因。
- 非交互执行不能等到真实业务答复时，记录缺口和可继续的位置，不能把缺失答复当作批准。仍要按宿主协议自行处理脚本返回的 42。
- 不要假定存在插件命名空间、第二个作者、自动模拟或发布权限。实际工具以当前会话为准。
