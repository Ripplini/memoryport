"""MemoryPort 核心逻辑：AI 记忆包的创建、读写、导出与合并。

记忆包是一个普通目录，包含三个文件：
- manifest.json：包的元信息（名称、格式版本、分类列表）
- memories.json：结构化记忆条目（机器可读的唯一数据源）
- memory.md：由 memories.json 自动生成的可读 Markdown（给人看）

全部本地处理，格式开放，不依赖任何云服务。
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

FORMAT_NAME = "memoryport"
FORMAT_VERSION = 1
MANIFEST_FILE = "manifest.json"
MEMORIES_FILE = "memories.json"
MARKDOWN_FILE = "memory.md"

DEFAULT_CATEGORIES = ["profile", "preferences", "facts", "projects", "people", "notes"]

CATEGORY_LABELS = {
    "profile": "个人资料 Profile",
    "preferences": "偏好 Preferences",
    "facts": "事实 Facts",
    "projects": "项目 Projects",
    "people": "人物 People",
    "notes": "备注 Notes",
}

PLATFORMS = ("chatgpt", "claude", "codex", "generic")


class MemoryPortError(Exception):
    """记忆包相关错误，消息可直接展示给用户。"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_category(category: str) -> str:
    category = re.sub(r"\s+", "-", category.strip().lower())
    if not category:
        raise MemoryPortError("分类不能为空。")
    return category


def normalize_content(content: str) -> str:
    return re.sub(r"\s+", " ", content.strip()).casefold()


def entry_id(category: str, content: str) -> str:
    """由分类+内容派生的稳定 ID：同一条记忆重复添加不会产生副本。"""
    raw = f"{category}\n{normalize_content(content)}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:12]


def _write_json(path: Path, data) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise MemoryPortError(f"找不到文件：{path}") from None
    except json.JSONDecodeError as exc:
        raise MemoryPortError(f"JSON 解析失败：{path}（{exc}）") from None


def init_pack(path: str | Path, name: str | None = None, force: bool = False) -> Path:
    """在 path 处创建一个空的记忆包模板。"""
    pack = Path(path)
    if pack.exists() and any(pack.iterdir()) and not force:
        raise MemoryPortError(
            f"目录已存在且非空：{pack}（如需覆盖请加 --force）"
        )
    pack.mkdir(parents=True, exist_ok=True)
    manifest = {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "name": name or pack.name,
        "created_at": _now(),
        "updated_at": _now(),
        "categories": list(DEFAULT_CATEGORIES),
    }
    _write_json(pack / MANIFEST_FILE, manifest)
    _write_json(pack / MEMORIES_FILE, [])
    _sync_markdown(pack, manifest, [])
    return pack


def load_pack(path: str | Path) -> tuple[Path, dict, list[dict]]:
    """读取记忆包，返回 (目录, manifest, 条目列表)。"""
    pack = Path(path)
    if not pack.is_dir():
        raise MemoryPortError(f"记忆包目录不存在：{pack}")
    manifest = _read_json(pack / MANIFEST_FILE)
    entries = _read_json(pack / MEMORIES_FILE)
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT_NAME:
        raise MemoryPortError(f"不是有效的 MemoryPort 记忆包：{pack}")
    if not isinstance(entries, list):
        raise MemoryPortError(f"{MEMORIES_FILE} 应为条目数组：{pack}")
    return pack, manifest, entries


def _save(pack: Path, manifest: dict, entries: list[dict]) -> None:
    manifest["updated_at"] = _now()
    _write_json(pack / MANIFEST_FILE, manifest)
    _write_json(pack / MEMORIES_FILE, entries)
    _sync_markdown(pack, manifest, entries)


def _sync_markdown(pack: Path, manifest: dict, entries: list[dict]) -> None:
    (pack / MARKDOWN_FILE).write_text(
        render_markdown(manifest, entries), encoding="utf-8"
    )


def add_memory(
    path: str | Path,
    content: str,
    category: str = "facts",
    tags: list[str] | None = None,
) -> tuple[dict, bool]:
    """添加一条记忆。返回 (条目, 是否新添加)；重复内容不重复添加。"""
    content = content.strip()
    if not content:
        raise MemoryPortError("记忆内容不能为空。")
    category = normalize_category(category)
    tags = sorted({t.strip() for t in (tags or []) if t.strip()})
    pack, manifest, entries = load_pack(path)
    eid = entry_id(category, content)
    for entry in entries:
        if entry.get("id") == eid:
            return entry, False
    entry = {
        "id": eid,
        "category": category,
        "content": content,
        "tags": tags,
        "created_at": _now(),
        "updated_at": _now(),
    }
    entries.append(entry)
    categories = manifest.setdefault("categories", list(DEFAULT_CATEGORIES))
    if category not in categories:
        categories.append(category)
    _save(pack, manifest, entries)
    return entry, True


def delete_memory(path: str | Path, entry_id_value: str) -> bool:
    """按 id 删除一条记忆。返回是否真的删掉了。"""
    pack, manifest, entries = load_pack(path)
    kept = [e for e in entries if e.get("id") != entry_id_value]
    if len(kept) == len(entries):
        return False
    _save(pack, manifest, kept)
    return True


def pack_info(path: str | Path) -> dict:
    """记忆包概览：名称、条目数、分类。"""
    pack, manifest, entries = load_pack(path)
    return {
        "path": str(pack),
        "name": manifest.get("name", ""),
        "count": len(entries),
        "categories": list(manifest.get("categories", DEFAULT_CATEGORIES)),
        "category_labels": CATEGORY_LABELS,
    }


def list_memories(
    path: str | Path,
    category: str | None = None,
    tag: str | None = None,
) -> list[dict]:
    _, _, entries = load_pack(path)
    result = entries
    if category:
        category = normalize_category(category)
        result = [e for e in result if e.get("category") == category]
    if tag:
        result = [e for e in result if tag in e.get("tags", [])]
    return result


def search_memories(path: str | Path, query: str) -> list[dict]:
    """在内容、分类、标签中做不区分大小写的子串搜索。"""
    query = query.strip().casefold()
    if not query:
        raise MemoryPortError("搜索关键词不能为空。")
    _, _, entries = load_pack(path)
    return [
        e
        for e in entries
        if query in str(e.get("content", "")).casefold()
        or query in str(e.get("category", "")).casefold()
        or any(query in str(t).casefold() for t in e.get("tags", []))
    ]


def _grouped(manifest: dict, entries: list[dict]) -> list[tuple[str, list[dict]]]:
    order = list(manifest.get("categories", DEFAULT_CATEGORIES))
    for entry in entries:
        if entry.get("category") not in order:
            order.append(entry.get("category"))
    return [
        (cat, [e for e in entries if e.get("category") == cat]) for cat in order
    ]


def _entry_line(entry: dict) -> str:
    line = f"- {entry['content']}"
    if entry.get("tags"):
        line += "  " + " ".join(f"#{t}" for t in entry["tags"])
    return line


def render_markdown(manifest: dict, entries: list[dict]) -> str:
    """生成包内 memory.md：给人读的版本。"""
    lines = [f"# {manifest.get('name', 'MemoryPort')} · 记忆包", ""]
    if not entries:
        lines += ["（暂无记忆，用 `memoryport add` 添加第一条。）", ""]
    for category, items in _grouped(manifest, entries):
        if not items:
            continue
        lines += [f"## {CATEGORY_LABELS.get(category, category)}", ""]
        lines += [_entry_line(e) for e in items]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def export_markdown(path: str | Path) -> str:
    """导出为单个 Markdown：可直接粘贴给任何 AI 的导入文本。"""
    _, manifest, entries = load_pack(path)
    lines = [
        "# 我的长期记忆（MemoryPort 导出）",
        "",
        "下面是关于我的长期记忆，请在之后的对话中记住并自然地运用它们：",
        "偏好类信息优先于你的默认假设；如果与我当前说的话冲突，以我当前说的为准；",
        "不要逐条复述这份清单，除非我问起。",
        "",
    ]
    if not entries:
        lines += ["（暂无记忆条目。）", ""]
    for category, items in _grouped(manifest, entries):
        if not items:
            continue
        lines += [f"## {CATEGORY_LABELS.get(category, category)}", ""]
        lines += [_entry_line(e) for e in items]
        lines.append("")
    lines += [
        "---",
        f"由 MemoryPort 导出 · 记忆包「{manifest.get('name', '')}」· 共 {len(entries)} 条",
        "",
    ]
    return "\n".join(lines)


_PLATFORM_INTRO = {
    "chatgpt": (
        "请把下面关于我的长期记忆保存到你的记忆中（如果当前环境支持记忆功能），"
        "并在之后的对话中运用。保存后只需回复「已记住」和条数，不要逐条复述。"
    ),
    "claude": (
        "请把下面关于我的长期记忆作为我的个人资料记住，"
        "在之后的对话中自然运用。确认后只需回复「已记住」和条数，不要逐条复述。"
    ),
    "codex": (
        "下面是我的长期记忆与工作偏好。请把它们写入当前项目的 AGENTS.md"
        "（如已存在则合并、不要覆盖无关内容），之后的工作都遵循这些偏好。"
        "完成后简要说明你写入了什么。"
    ),
    "generic": (
        "请记住下面关于我的长期记忆，并在之后的对话中自然运用。"
        "确认后只需回复「已记住」和条数，不要逐条复述。"
    ),
}


def import_prompt(path: str | Path, platform: str = "generic") -> str:
    """针对不同平台生成导入提示词文本（粘贴到对应 AI 即可）。"""
    platform = platform.strip().lower()
    if platform not in PLATFORMS:
        raise MemoryPortError(
            f"未知平台：{platform}（可选：{', '.join(PLATFORMS)}）"
        )
    _, manifest, entries = load_pack(path)
    lines = [_PLATFORM_INTRO[platform], ""]
    if not entries:
        lines += ["（暂无记忆条目。）", ""]
    for category, items in _grouped(manifest, entries):
        if not items:
            continue
        lines += [f"## {CATEGORY_LABELS.get(category, category)}", ""]
        lines += [_entry_line(e) for e in items]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def validate_pack(path: str | Path) -> list[str]:
    """校验记忆包结构，返回问题列表；空列表表示通过。"""
    pack = Path(path)
    problems: list[str] = []
    if not pack.is_dir():
        return [f"目录不存在：{pack}"]
    for filename in (MANIFEST_FILE, MEMORIES_FILE):
        if not (pack / filename).is_file():
            problems.append(f"缺少文件：{filename}")
    if problems:
        return problems
    try:
        manifest = _read_json(pack / MANIFEST_FILE)
        entries = _read_json(pack / MEMORIES_FILE)
    except MemoryPortError as exc:
        return [str(exc)]
    if not isinstance(manifest, dict):
        return ["manifest.json 应为 JSON 对象。"]
    if manifest.get("format") != FORMAT_NAME:
        problems.append(f"manifest.format 应为 \"{FORMAT_NAME}\"。")
    if manifest.get("version") != FORMAT_VERSION:
        problems.append(
            f"manifest.version 应为 {FORMAT_VERSION}，实际为 {manifest.get('version')!r}。"
        )
    categories = manifest.get("categories")
    if not isinstance(categories, list) or not categories:
        problems.append("manifest.categories 应为非空数组。")
        categories = []
    if not isinstance(entries, list):
        problems.append("memories.json 应为条目数组。")
        return problems
    seen_ids: set[str] = set()
    for i, entry in enumerate(entries):
        where = f"memories[{i}]"
        if not isinstance(entry, dict):
            problems.append(f"{where} 应为对象。")
            continue
        for field in ("id", "category", "content"):
            if not str(entry.get(field, "")).strip():
                problems.append(f"{where} 缺少非空字段：{field}。")
        if entry.get("id") in seen_ids:
            problems.append(f"{where} 的 id 重复：{entry.get('id')}。")
        seen_ids.add(entry.get("id"))
        if categories and entry.get("category") not in categories:
            problems.append(
                f"{where} 的分类不在 manifest.categories 中：{entry.get('category')}。"
            )
        if "tags" in entry and not isinstance(entry["tags"], list):
            problems.append(f"{where}.tags 应为数组。")
    if not (pack / MARKDOWN_FILE).is_file():
        problems.append(f"缺少文件：{MARKDOWN_FILE}（可由 add/merge 重新生成）。")
    return problems


def merge_packs(
    path_a: str | Path,
    path_b: str | Path,
    out: str | Path,
    name: str | None = None,
    force: bool = False,
) -> tuple[Path, int, int]:
    """合并两个记忆包到新目录，按（分类+内容）去重。

    返回 (输出目录, 合并后条数, 去掉的重复条数)。
    """
    _, manifest_a, entries_a = load_pack(path_a)
    _, manifest_b, entries_b = load_pack(path_b)
    merged: dict[str, dict] = {}
    duplicates = 0
    for entry in list(entries_a) + list(entries_b):
        key = entry_id(entry["category"], entry["content"])
        if key in merged:
            duplicates += 1
            existing = merged[key]
            existing["tags"] = sorted(
                set(existing.get("tags", [])) | set(entry.get("tags", []))
            )
            continue
        copied = dict(entry)
        copied["id"] = key
        copied["tags"] = sorted(set(entry.get("tags", [])))
        merged[key] = copied
    categories = list(manifest_a.get("categories", DEFAULT_CATEGORIES))
    for category in manifest_b.get("categories", []):
        if category not in categories:
            categories.append(category)
    for entry in merged.values():
        if entry["category"] not in categories:
            categories.append(entry["category"])
    out_pack = init_pack(out, name=name or Path(out).name, force=force)
    manifest = {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "name": name or Path(out).name,
        "created_at": _now(),
        "updated_at": _now(),
        "categories": categories,
    }
    entries = list(merged.values())
    _save(out_pack, manifest, entries)
    return out_pack, len(entries), duplicates
