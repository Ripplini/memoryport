# 更新日志 Changelog

## v0.1.0 - 2026-12-22

- **Windows exe**：下载 MemoryPort.exe 双击运行即打开界面，不用装 Python（GitHub Actions 自动构建并附到 Release）
- **自动导入版**：真正搬走已经存在 AI 里的记忆，手动添加降为补充。新增导入器（纯标准库、本地解析）：ChatGPT 导出 zip / conversations.json（含自定义指令字段）、Claude 导出、通用文本/Markdown 粘贴、Codex AGENTS.md / MEMORY.md 列表解析；规则提取（「记住…」「以后都…」「我叫/我喜欢…」等明确信号），结果进待确认列表勾选后入库、自动去重
- UI 主流程改为：拖拽导出文件 → 勾选要搬走的记忆（显示来源）→ 一键复制粘贴给新 AI；附导出位置说明（ChatGPT 设置→数据控制→导出数据；Claude 设置→隐私→导出数据）；手动添加折叠为次要区域
- CLI 新增 `memoryport import <包> <文件> [--from ...] [--yes]`
- Auto-import release: drag in a ChatGPT/Claude data export (or AGENTS.md), review rule-extracted memory candidates, confirm, then copy-paste into your new AI. Rule-based extraction, honestly documented; everything stays local

- UI 人性化重做：背景加金色月牙、闪烁星星、水面涟漪；顶部一句话讲清用途 + 三步引导卡片；主界面去掉「记忆包」等术语，默认自动使用、路径收进折叠的高级选项；分类改大白话按钮并带解释；示例一键填入、空状态引导；导出合并为大按钮「一键复制，粘贴给新 AI」；操作成功有明显提示

- 新增本地网页界面：`memoryport serve` 启动深蓝月夜风中文 UI（记忆列表分组/搜索、添加/删除、导出 Markdown 一键复制与下载、导入提示词一键复制、打开/新建记忆包）；无参数运行默认启动界面并打开浏览器，为打包 exe 双击即用做准备
- 新增 `delete_memory` / `pack_info` 核心接口与 UI 接口测试

- Local web UI: `memoryport serve` (or no arguments) opens a moonlit Chinese interface for browsing, searching, adding and deleting memories, exporting Markdown, and generating import prompts

- `init`：生成记忆包模板（manifest.json + memories.json + memory.md）
- `add`：添加记忆（分类、标签，重复内容自动跳过，Markdown 同步生成）
- `list` / `search`：列出与搜索记忆
- `export`：导出为单个 Markdown，可直接粘贴给任何 AI
- `import-prompt`：为 ChatGPT / Claude / Codex / 通用平台生成导入提示词
- `validate`：校验记忆包结构
- `merge`：合并两个记忆包（去重、合并标签）
- 附带示例记忆包生成脚本与单元测试

- `init`: create a memory pack template (manifest.json + memories.json + memory.md)
- `add`: add memories with category/tags; duplicates skipped, Markdown kept in sync
- `list` / `search`: browse and search memories
- `export`: export one Markdown file to paste into any AI
- `import-prompt`: generate import prompts for ChatGPT / Claude / Codex / generic
- `validate`: validate pack structure
- `merge`: merge two packs with dedupe and tag union
- Example pack generator and unit tests included
