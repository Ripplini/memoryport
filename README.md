# MemoryPort · AI 记忆搬家

不用重新教新 AI：把旧 AI 已经记住的你的事自动搬出来，打包成开放格式，搬到另一个 AI。

换模型、换工具时，不用再从零开始自我介绍：记忆是你的，应该跟着你走，而不是锁在某个平台里。MemoryPort 全部本地处理，格式就是普通 JSON + Markdown，没有云服务、没有账号、没有锁定。

## 下载使用（Windows，推荐）

**[⬇️ 下载 MemoryPort.exe](https://github.com/Ripplini/memoryport/releases/latest)**，双击运行即可，会自动打开浏览器界面，不用装 Python、不用敲命令。第一次运行 Windows 可能弹 SmartScreen 提示，点「更多信息 → 仍要运行」就行。

Windows users: **[download MemoryPort.exe](https://github.com/Ripplini/memoryport/releases/latest)** and double-click — the web UI opens in your browser. No Python, no commands.

## 网页界面

双击 exe 打开的就是这个界面。开发者从源码运行时：

```bash
memoryport serve        # 启动本地网页界面，自动打开浏览器
memoryport              # 无参数运行同样启动界面
```

界面是深蓝月夜风中文页面（月牙、星星、水面涟漪背景），按小白也能看懂来设计，主流程三步：① 把旧 AI 的导出文件拖进来（ChatGPT 设置→数据控制→导出数据；Claude 设置→隐私→导出数据；Codex 的 AGENTS.md 也行）→ ② 勾选要搬走的记忆（自动提取、显示来源，不对的去掉）→ ③ 一键复制，粘贴给新 AI。手动添加保留为折叠的次要区域。默认地址 http://127.0.0.1:8766 ，只监听本机，文件只在本地处理。

**提取策略（诚实说明）**：这是规则提取，不是 AI 理解。我们只从你自己说过的话里找明确信号——「记住……」「以后都……」「我叫/我是/我喜欢……」这类句子，以及导出文件里的自定义指令字段。隐含的偏好可能漏掉，也可能误报，所以提取结果先进待确认列表，由你勾选后才入库。

Web UI: run `memoryport serve` (or just `memoryport`), drag in your ChatGPT/Claude data export, review the extracted memories, then copy-paste them into your new AI. Extraction is rule-based (explicit signals like "remember…", "from now on…"), not AI understanding — candidates always wait for your confirmation. Localhost only, files never leave your machine.

## 快速开始（命令行，开发者）

安装（从源码，普通用户请直接下载上面的 exe）：

```bash
git clone https://github.com/Ripplini/memoryport.git
cd memoryport
pip install .
```

从旧 AI 的导出文件自动导入（推荐）：

```bash
memoryport init my-memory --name "我的记忆"
memoryport import my-memory ~/Downloads/chatgpt-export.zip   # 先列出待确认，交互勾选
memoryport import my-memory ~/Downloads/claude-export.zip --yes  # 全部导入
memoryport import my-memory AGENTS.md --from agents
```

支持 ChatGPT / Claude 导出 zip 与 conversations.json、AGENTS.md / MEMORY.md、普通文本。手动补充：

```bash
memoryport init my-memory --name "我的记忆"
memoryport add my-memory "用简体中文交流，回复简洁直接" -c preferences -t 语言,沟通
memoryport add my-memory "正在做桌面宠物项目 MoonPet" -c projects
memoryport add my-memory "时区是北京时间" -c facts
```

导出成单个 Markdown，粘贴给任何 AI：

```bash
memoryport export my-memory -o export.md
```

或生成针对某个平台的导入提示词：

```bash
memoryport import-prompt my-memory --platform chatgpt
memoryport import-prompt my-memory --platform claude
memoryport import-prompt my-memory --platform codex
```

## 命令一览

| 命令 | 说明 |
| --- | --- |
| `memoryport init <目录> [--name 名称]` | 生成记忆包模板 |
| `memoryport import <包> <文件> [--from auto/chatgpt/claude/text/agents] [--yes]` | 从旧 AI 导出文件自动提取记忆，待确认后导入 |
| `memoryport add <包> <内容> [-c 分类] [-t 标签,标签]` | 添加一条记忆（重复内容自动跳过） |
| `memoryport list <包> [-c 分类] [-t 标签]` | 列出记忆 |
| `memoryport search <包> <关键词>` | 搜索内容/分类/标签 |
| `memoryport export <包> [-o 文件]` | 导出单个 Markdown，可直接粘贴给任何 AI |
| `memoryport import-prompt <包> --platform <平台>` | 生成 ChatGPT / Claude / Codex / 通用导入提示词 |
| `memoryport validate <包>` | 校验记忆包结构 |
| `memoryport merge <包A> <包B> -o <输出>` | 合并两个记忆包（自动去重、合并标签） |

分类默认有 `profile`（个人资料）、`preferences`（偏好）、`facts`（事实）、`projects`（项目）、`people`（人物）、`notes`（备注），也可以用 `-c` 自定义新分类，会自动登记。

## 记忆包格式

记忆包就是一个普通目录，三个文件：

```text
my-memory/
├── manifest.json   # 包名、格式版本、分类列表
├── memories.json   # 结构化条目（唯一数据源）
└── memory.md       # 自动生成的可读 Markdown，给人看
```

`memories.json` 里每条记忆长这样：

```json
{
  "id": "a1b2c3d4e5f6",
  "category": "preferences",
  "content": "用简体中文交流，回复简洁直接",
  "tags": ["语言", "沟通"],
  "created_at": "2026-12-22T00:00:00Z",
  "updated_at": "2026-12-22T00:00:00Z"
}
```

id 由分类+内容派生，同一条记忆重复添加、跨包合并都不会产生副本。格式完全开放，你可以手写 JSON、放进 Git 同步、或写脚本批量导入。

## 示例

```bash
python examples/make_example_pack.py
memoryport export examples/demo-pack
```

## 隐私

所有处理都在本地完成，不联网、不上传。记忆包里有什么完全由你决定；导出前建议扫一眼，别把密码之类的东西写进记忆。

## 许可证

MIT。记忆包内容归你所有，不受本项目许可证约束。

---

# MemoryPort (English)

Pack what an AI remembers about you — preferences, facts, projects — into an open-format "memory pack" and move it to another AI.

When you switch models or tools, you shouldn't have to re-introduce yourself from scratch. Your memory belongs to you, not to a platform. MemoryPort runs entirely locally; the format is plain JSON + Markdown. No cloud, no account, no lock-in.

## Quick start

```bash
git clone https://github.com/Ripplini/memoryport.git
cd memoryport
pip install .

memoryport init my-memory --name "My Memory"
memoryport add my-memory "Reply in Simplified Chinese, keep it concise" -c preferences -t language
memoryport export my-memory -o export.md
memoryport import-prompt my-memory --platform chatgpt
```

## Commands

| Command | Description |
| --- | --- |
| `memoryport init <dir> [--name NAME]` | Create a memory pack template |
| `memoryport add <pack> <content> [-c category] [-t tag,tag]` | Add a memory (duplicates are skipped) |
| `memoryport list <pack> [-c category] [-t tag]` | List memories |
| `memoryport search <pack> <keyword>` | Search content / category / tags |
| `memoryport export <pack> [-o file]` | Export one Markdown file to paste into any AI |
| `memoryport import-prompt <pack> --platform <platform>` | Import prompt for ChatGPT / Claude / Codex / generic |
| `memoryport validate <pack>` | Validate pack structure |
| `memoryport merge <packA> <packB> -o <out>` | Merge two packs (dedupe + tag union) |

A pack is a plain directory: `manifest.json` (metadata), `memories.json` (structured entries, the single source of truth), and `memory.md` (auto-generated, human-readable). Entry IDs are derived from category + content, so re-adding or merging never creates duplicates.

MIT licensed. Your memory pack contents are yours.
