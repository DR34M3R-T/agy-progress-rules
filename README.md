# agy-progress-rules

一个为 **Antigravity** 设计的 0 侵入过程纪律（Progress Discipline）插件，用于防止 Agent 在执行大量连续工具调用时长时间“静默跑路”，强制其在关键节点向用户输出简明扼要的进度汇报。

## 灵感来源

本项目灵感来自并移植自 DeepSeek Harness (DSH) 插件 [Adamaik/dsh-progress-rules](https://github.com/Adamaik/dsh-progress-rules)。

原版 DSH 插件通过系统提示词注入 + 确定性静默步数提醒（Progress Nudge）来约束 Agent 行为；本项目将其完整映射为 Antigravity 原生的 **Plugin（`Rules` + `PreInvocation Hook`）** 机制，无需修改 Antigravity 宿主源码。

## 实际功能

插件由两层协同工作：

1. **软规则约束（`rules/AGENTS.md`）**：
   - 以 `trigger: always_on` 注入全局规范，要求 Agent 在连续工具调用之间用 1–3 句话简要说明当前发现与下一步计划，且只汇报真实观测到的结果。
2. **确定性进度提醒（`hooks.json` + `hooks/progress_nudge.py`）**：
   - 挂载 Antigravity 的 `PreInvocation` 生命周期钩子，在每次调用模型前检查 `transcriptPath` 末尾的对话轨迹。
   - 当连续“静默步数”（仅包含工具调用、无可见文本输出）达到设定阈值（默认 `5` 步）时，自动通过 `injectSteps` 注入一条 `systemMessage` 提醒，促使 Agent 先向用户汇报进度再继续执行。
3. **轻量设置面板（`ui/settings_server.py`）**：
   - 零第三方依赖的本地 Web 设置界面，支持可视化调整：
     - 启用 / 禁用 `PreInvocation` 强提醒
     - 触发提醒的连续静默步数阈值（`everySteps`）
     - 自定义提醒提示词（`nudgePrompt`，支持 `{steps}` 占位符）

## 安装方式

### 全局安装（所有工作区生效）

```bash
# Windows (PowerShell)
git clone https://github.com/DR34M3R-T/agy-progress-rules.git "$env:USERPROFILE\.gemini\config\plugins\progress-rules"

# macOS / Linux
git clone https://github.com/DR34M3R-T/agy-progress-rules.git ~/.gemini/config/plugins/progress-rules
```

> **提示**：macOS / Linux 用户如果系统仅提供 `python3` 命令，请将 `hooks.json` 中的 `python ./hooks/progress_nudge.py` 修改为 `python3 ./hooks/progress_nudge.py`。

### 项目级安装（随仓库共享）

将本仓库克隆到项目的 `.agents/plugins/progress-rules/` 目录下即可。

## 打开设置 UI

插件已通过 **MCP App**（`mcp_config.json` + `mcp_server.py`）直接集成到 Antigravity 内部：

- **侧边栏 / 全局入口**：在 Antigravity 右侧边栏 `+` 菜单或左侧边栏中点击 **Progress Rules** 即可打开设置面板。
- **对话内打开**：直接对 Agent 说“打开 progress-rules 设置”即可内嵌渲染设置面板。
- **外部备用方式**：也可在插件目录下手动运行 `python ui/settings_server.py` 在浏览器中打开。

## 目录结构

```text
progress-rules/
├── plugin.json             # Antigravity 插件清单
├── hooks.json              # PreInvocation 钩子配置
├── settings.json           # 插件配置文件（阈值、提示词、开关）
├── rules/
│   └── AGENTS.md           # always_on 过程纪律规则
├── hooks/
│   └── progress_nudge.py   # 静默步数统计与提醒注入脚本
├── ui/
│   └── settings_server.py  # 零依赖本地 Web 设置界面
└── README.md
```
