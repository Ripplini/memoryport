"""生成一个示例记忆包（虚构数据），用于体验 MemoryPort。

用法：python examples/make_example_pack.py [输出目录]
默认输出到 examples/demo-pack。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from memoryport.core import add_memory, init_pack  # noqa: E402

DEMO_ENTRIES = [
    ("profile", "昵称是小月，住在海边城市", ["基本信息"]),
    ("preferences", "用简体中文交流，回复简洁直接", ["语言", "沟通"]),
    ("preferences", "喜欢像素艺术和磨砂玻璃界面", ["设计"]),
    ("facts", "时区是北京时间（UTC+8）", ["基本信息"]),
    ("projects", "正在做一个桌面宠物项目", ["开发"]),
    ("people", "搭档叫阿澈，负责美术", ["团队"]),
    ("notes", "夜猫子，上午不要安排会议", ["作息"]),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "demo-pack"
    pack = init_pack(out, name="示例记忆包", force=True)
    for category, content, tags in DEMO_ENTRIES:
        add_memory(pack, content, category=category, tags=tags)
    print(f"示例记忆包已生成：{pack}（{len(DEMO_ENTRIES)} 条虚构记忆）")
    print(f"试试：memoryport export {pack}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
