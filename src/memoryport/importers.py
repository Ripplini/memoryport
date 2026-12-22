"""自动导入：从旧 AI 的导出数据里提取「它记住的你的事」。

支持来源：
- ChatGPT 数据导出（zip 或 conversations.json）
- Claude 数据导出（zip 或 conversations.json）
- 通用文本 / Markdown（粘贴或文件，按行拆条目）
- Codex 的 AGENTS.md、MEMORY.md（解析 Markdown 列表）

提取策略（诚实说明）：这是规则提取，不是 AI 理解。
我们只从「你自己说过的话」里找明确信号——「记住……」「以后都……」
「我叫/我是/我喜欢……」这类句子，以及导出文件里的自定义指令字段。
提取结果一律先进待确认列表，由用户勾选后才入库；规则可能漏掉
隐含的偏好，也可能误报，所以确认这一步不能省。

全部本地解析，纯标准库，不上传任何数据。
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

from .core import MemoryPortError, add_memory, normalize_content

SOURCES = ("auto", "chatgpt", "claude", "text", "agents")

SOURCE_LABELS = {
    "chatgpt": "ChatGPT 导出",
    "claude": "Claude 导出",
    "text": "粘贴的文本",
    "agents": "AGENTS.md / MEMORY.md",
}

# ---------- 规则提取 ----------

# 明确要求记住：捕获「记住」后面的内容
_REMEMBER_RE = re.compile(
    r"(?:请|帮我|麻烦你?|以后|今后)?\s*记住[：:，,]?\s*(.+)", re.IGNORECASE
)
_REMEMBER_EN_RE = re.compile(
    r"(?:please\s+)?remember(?:\s+that)?[：:，,]?\s+(.+)", re.IGNORECASE
)
# 长期指令 / 自我介绍 / 偏好信号
_SIGNAL_RES = [
    re.compile(r"以后(?:都|请|要|别|不要|记得).+"),
    re.compile(r"今后(?:都|请|要|别|不要).+"),
    re.compile(r"从现在起.+"),
    re.compile(r"我(?:叫|的名字是|是|住在|来自|在).{1,60}"),
    re.compile(r"我(?:很|最|比较|特别)?(?:喜欢|不喜欢|讨厌|偏好|习惯|希望|想要).+"),
    re.compile(r"我(?:养了|有一只|有一个|有).{1,60}"),
    re.compile(r"我(?:正在|最近在|现在在).{2,60}"),
    re.compile(r"我的(?:名字|生日|时区|职业|工作|猫|狗|电脑|手机).{0,60}"),
    re.compile(r"(?:回复|回答)(?:我)?(?:的时候|时)?.{2,40}"),
    re.compile(r"不要(?:再|总是|老是).+"),
    re.compile(r"\bmy name is\b.+", re.IGNORECASE),
    re.compile(r"\bi (?:prefer|like|love|hate|live in|am from|work as)\b.+", re.IGNORECASE),
    re.compile(r"\b(?:always|never) (?:reply|respond|answer|use|write)\b.+", re.IGNORECASE),
    re.compile(r"\bfrom now on\b.+", re.IGNORECASE),
]

_SENTENCE_SPLIT = re.compile(r"[。！？!?；;\n]+")

_CATEGORY_HINTS = [
    ("preferences", re.compile(r"喜欢|不喜欢|讨厌|偏好|以后|今后|回复|回答|请用|不要|prefer|like|always|never", re.I)),
    ("profile", re.compile(r"我叫|名字是|我是|住在|来自|生日|职业|my name|live in|from", re.I)),
    ("projects", re.compile(r"项目|正在做|在做|开发|project|building", re.I)),
    ("people", re.compile(r"妈妈|爸爸|女朋友|男朋友|老婆|老公|朋友|同事|老板|老师|奶奶|爷爷|妹妹|弟弟|姐姐|哥哥")),
]


def guess_category(text: str) -> str:
    for category, pattern in _CATEGORY_HINTS:
        if pattern.search(text):
            return category
    return "facts"


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ，,。．.、:：;；\"'“”‘’")
    return text.strip()


def extract_from_user_text(text: str) -> list[str]:
    """从一段用户说的话里规则提取记忆候选（去重、限长）。"""
    found: list[str] = []
    seen: set[str] = set()
    for sentence in _SENTENCE_SPLIT.split(text or ""):
        sentence = sentence.strip()
        if not (4 <= len(sentence) <= 300):
            continue
        candidate = None
        match = _REMEMBER_RE.search(sentence) or _REMEMBER_EN_RE.search(sentence)
        if match:
            candidate = _clean(match.group(1))
        else:
            for pattern in _SIGNAL_RES:
                hit = pattern.search(sentence)
                if hit:
                    candidate = _clean(hit.group(0))
                    break
        if candidate and 3 <= len(candidate) <= 200:
            key = normalize_content(candidate)
            if key not in seen:
                seen.add(key)
                found.append(candidate)
    return found


def _candidate(content: str, source: str, detail: str = "") -> dict:
    return {
        "content": content,
        "category": guess_category(content),
        "source": source,
        "source_label": SOURCE_LABELS.get(source, source),
        "detail": detail,
    }


def _dedupe(candidates: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result = []
    for item in candidates:
        key = normalize_content(item["content"])
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result


# ---------- 自定义指令 / 资料字段 ----------

_PROFILE_KEYS = {
    "custom_instructions", "about_user_message", "about_model_message",
    "user_profile", "profile", "memory", "memories", "saved_memories",
    "instructions", "system_prompt",
}


def _extract_profile_fields(data, source: str, detail: str) -> list[dict]:
    """递归找导出 JSON 里的自定义指令/记忆字段，字符串按行拆条目。"""
    found: list[dict] = []

    def walk(node, key_hint: str = ""):
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, str(key).lower())
        elif isinstance(node, list):
            for value in node:
                walk(value, key_hint)
        elif isinstance(node, str) and key_hint in _PROFILE_KEYS:
            for line in node.splitlines():
                line = _clean(re.sub(r"^[-*•\d.、\s]+", "", line))
                if 3 <= len(line) <= 200:
                    found.append(_candidate(line, source, detail or "自定义指令"))

    walk(data)
    return found


# ---------- ChatGPT ----------

def _chatgpt_user_texts(conversations: list) -> list[tuple[str, str]]:
    """返回 [(对话标题, 用户消息文本)]。兼容 mapping 树结构。"""
    results = []
    for conv in conversations if isinstance(conversations, list) else []:
        if not isinstance(conv, dict):
            continue
        title = str(conv.get("title") or "未命名对话")
        mapping = conv.get("mapping")
        if isinstance(mapping, dict):
            for node in mapping.values():
                message = (node or {}).get("message") or {}
                if (message.get("author") or {}).get("role") != "user":
                    continue
                parts = (message.get("content") or {}).get("parts") or []
                text = "\n".join(p for p in parts if isinstance(p, str))
                if text.strip():
                    results.append((title, text))
        # 少数导出/第三方工具用 messages 数组
        for message in conv.get("messages") or []:
            if isinstance(message, dict) and message.get("role") == "user":
                text = message.get("content")
                if isinstance(text, str) and text.strip():
                    results.append((title, text))
    return results


def parse_chatgpt(data) -> list[dict]:
    candidates = _extract_profile_fields(data, "chatgpt", "自定义指令")
    conversations = data if isinstance(data, list) else data.get("conversations", [])
    for title, text in _chatgpt_user_texts(conversations):
        for content in extract_from_user_text(text):
            candidates.append(_candidate(content, "chatgpt", f"对话「{title}」"))
    return _dedupe(candidates)


# ---------- Claude ----------

def _claude_user_texts(conversations: list) -> list[tuple[str, str]]:
    results = []
    for conv in conversations if isinstance(conversations, list) else []:
        if not isinstance(conv, dict):
            continue
        title = str(conv.get("name") or conv.get("title") or "未命名对话")
        for message in conv.get("chat_messages") or []:
            if not isinstance(message, dict):
                continue
            if message.get("sender") not in ("human", "user"):
                continue
            text = message.get("text")
            if not (isinstance(text, str) and text.strip()):
                blocks = message.get("content") or []
                text = "\n".join(
                    b.get("text", "") for b in blocks
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            if text and text.strip():
                results.append((title, text))
    return results


def parse_claude(data) -> list[dict]:
    candidates = _extract_profile_fields(data, "claude", "个人资料/项目说明")
    conversations = data if isinstance(data, list) else data.get("conversations", [])
    for title, text in _claude_user_texts(conversations):
        for content in extract_from_user_text(text):
            candidates.append(_candidate(content, "claude", f"对话「{title}」"))
    return _dedupe(candidates)


# ---------- 文本 / Markdown ----------

_LIST_PREFIX = re.compile(r"^\s*(?:[-*+•]|\d+[.、)])\s+")


def parse_text(text: str, source: str = "text") -> list[dict]:
    """通用文本：按行拆，跳过标题和空行，每行一条待确认。"""
    candidates = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("```"):
            continue
        line = _clean(_LIST_PREFIX.sub("", line).replace("**", ""))
        if 3 <= len(line) <= 300:
            candidates.append(_candidate(line, source, "粘贴的文本"))
    return _dedupe(candidates)


_HEADING_CATEGORY = [
    ("preferences", re.compile(r"偏好|喜好|preference", re.I)),
    ("profile", re.compile(r"个人|资料|关于我|profile|about", re.I)),
    ("projects", re.compile(r"项目|正在|project", re.I)),
    ("people", re.compile(r"人物|关系|people", re.I)),
    ("facts", re.compile(r"事实|情况|环境|fact", re.I)),
]


def parse_agents_markdown(text: str) -> list[dict]:
    """AGENTS.md / MEMORY.md：按标题归类，解析列表条目。"""
    candidates = []
    category = "notes"
    in_code = False
    for raw in (text or "").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line:
            continue
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            category = "notes"
            for cat, pattern in _HEADING_CATEGORY:
                if pattern.search(heading):
                    category = cat
                    break
            continue
        if _LIST_PREFIX.match(line):
            content = _clean(_LIST_PREFIX.sub("", line).replace("**", ""))
            content = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", content)
            if 3 <= len(content) <= 300:
                item = _candidate(content, "agents", "Markdown 列表")
                item["category"] = category
                candidates.append(item)
    return _dedupe(candidates)


# ---------- 文件入口（zip / json / md / txt） ----------

def _detect_json_source(data) -> str:
    text = json.dumps(data, ensure_ascii=False)[:200000]
    if '"chat_messages"' in text:
        return "claude"
    if '"mapping"' in text:
        return "chatgpt"
    return "chatgpt"


def parse_bytes(raw: bytes, filename: str = "", source: str = "auto") -> list[dict]:
    """解析上传/导入文件的字节内容，返回待确认候选列表。"""
    name = (filename or "").lower()
    if source == "auto":
        if zipfile.is_zipfile(io.BytesIO(raw)):
            return _parse_zip(raw)
        if name.endswith((".md", ".markdown")):
            return parse_agents_markdown(raw.decode("utf-8", "replace"))
        if name.endswith(".json"):
            data = _load_json_bytes(raw)
            detected = _detect_json_source(data)
            return parse_claude(data) if detected == "claude" else parse_chatgpt(data)
        return parse_text(raw.decode("utf-8", "replace"))
    if source in ("chatgpt", "claude"):
        if zipfile.is_zipfile(io.BytesIO(raw)):
            return _parse_zip(raw, forced=source)
        data = _load_json_bytes(raw)
        return parse_chatgpt(data) if source == "chatgpt" else parse_claude(data)
    if source == "agents":
        return parse_agents_markdown(raw.decode("utf-8", "replace"))
    return parse_text(raw.decode("utf-8", "replace"))


def _load_json_bytes(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MemoryPortError(
            "这个文件读不懂：它看起来不是有效的导出文件。"
            "请确认选的是 ChatGPT/Claude 导出的 zip 或 conversations.json。"
        ) from exc


def _parse_zip(raw: bytes, forced: str | None = None) -> list[dict]:
    candidates: list[dict] = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise MemoryPortError("这个压缩包打不开，请重新导出一次再试。") from exc
    names = archive.namelist()
    json_names = [n for n in names if n.lower().endswith(".json")]
    # 先处理 conversations.json，再扫其他 json 里的资料/指令字段
    ordered = sorted(json_names, key=lambda n: ("conversations" not in n.lower(), n))
    for name in ordered:
        try:
            data = json.loads(archive.read(name).decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError):
            continue
        source = forced or _detect_json_source(data)
        parsed = parse_claude(data) if source == "claude" else parse_chatgpt(data)
        candidates.extend(parsed)
    for name in names:
        if name.lower().endswith((".md", ".markdown")):
            text = archive.read(name).decode("utf-8", "replace")
            candidates.extend(parse_agents_markdown(text))
    return _dedupe(candidates)


def parse_file(path: str | Path, source: str = "auto") -> list[dict]:
    file = Path(path)
    if not file.is_file():
        raise MemoryPortError(f"找不到要导入的文件：{file}")
    return parse_bytes(file.read_bytes(), filename=file.name, source=source)


def import_candidates(pack: str | Path, candidates: list[dict]) -> tuple[int, int]:
    """把用户确认的候选导入记忆包。返回 (新导入条数, 跳过的重复条数)。"""
    created = skipped = 0
    for item in candidates:
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        _, is_new = add_memory(
            pack, content,
            category=str(item.get("category") or "facts"),
            tags=["导入"],
        )
        if is_new:
            created += 1
        else:
            skipped += 1
    return created, skipped
