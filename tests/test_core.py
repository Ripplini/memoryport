import json
import tempfile
import unittest
from pathlib import Path

from memoryport.core import (
    MemoryPortError,
    add_memory,
    export_markdown,
    import_prompt,
    init_pack,
    list_memories,
    load_pack,
    merge_packs,
    search_memories,
    validate_pack,
)


class MemoryPortTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make_pack(self, name="pack"):
        return init_pack(self.root / name, name=name)


class TestInit(MemoryPortTestCase):
    def test_init_creates_template(self):
        pack = self.make_pack()
        self.assertTrue((pack / "manifest.json").is_file())
        self.assertTrue((pack / "memories.json").is_file())
        self.assertTrue((pack / "memory.md").is_file())
        manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "memoryport")
        for category in ("profile", "preferences", "facts", "projects"):
            self.assertIn(category, manifest["categories"])
        self.assertEqual(validate_pack(pack), [])

    def test_init_refuses_nonempty_dir(self):
        pack = self.make_pack()
        with self.assertRaises(MemoryPortError):
            init_pack(pack)
        init_pack(pack, force=True)  # --force 可以覆盖


class TestAddListSearch(MemoryPortTestCase):
    def test_add_and_list(self):
        pack = self.make_pack()
        entry, created = add_memory(
            pack, "喜欢简洁的界面", category="preferences", tags=["界面"]
        )
        self.assertTrue(created)
        self.assertEqual(entry["category"], "preferences")
        entries = list_memories(pack)
        self.assertEqual(len(entries), 1)
        # Markdown 同步生成
        md = (pack / "memory.md").read_text(encoding="utf-8")
        self.assertIn("喜欢简洁的界面", md)
        self.assertIn("#界面", md)

    def test_add_duplicate_is_skipped(self):
        pack = self.make_pack()
        add_memory(pack, "时区是北京时间", category="facts")
        _, created = add_memory(pack, "时区是北京时间", category="facts")
        self.assertFalse(created)
        self.assertEqual(len(list_memories(pack)), 1)

    def test_add_custom_category_registers(self):
        pack = self.make_pack()
        add_memory(pack, "台式机是 Ryzen 5", category="hardware")
        _, manifest, _ = load_pack(pack)
        self.assertIn("hardware", manifest["categories"])
        self.assertEqual(validate_pack(pack), [])

    def test_add_empty_content_rejected(self):
        pack = self.make_pack()
        with self.assertRaises(MemoryPortError):
            add_memory(pack, "   ")

    def test_list_filter_by_category_and_tag(self):
        pack = self.make_pack()
        add_memory(pack, "喜欢像素艺术", category="preferences", tags=["美术"])
        add_memory(pack, "正在做桌宠", category="projects", tags=["开发"])
        self.assertEqual(len(list_memories(pack, category="projects")), 1)
        self.assertEqual(len(list_memories(pack, tag="美术")), 1)
        self.assertEqual(len(list_memories(pack, category="facts")), 0)

    def test_search_matches_content_category_tag(self):
        pack = self.make_pack()
        add_memory(pack, "Use Python for tools", category="preferences", tags=["语言"])
        add_memory(pack, "喜欢月亮", category="facts")
        self.assertEqual(len(search_memories(pack, "python")), 1)
        self.assertEqual(len(search_memories(pack, "preferences")), 1)
        self.assertEqual(len(search_memories(pack, "语言")), 1)
        self.assertEqual(len(search_memories(pack, "不存在")), 0)


class TestExportAndPrompt(MemoryPortTestCase):
    def setUp(self):
        super().setUp()
        self.pack = self.make_pack()
        add_memory(self.pack, "用简体中文交流", category="preferences", tags=["语言"])
        add_memory(self.pack, "项目叫 MoonPet", category="projects")

    def test_export_is_single_markdown_with_all_entries(self):
        text = export_markdown(self.pack)
        self.assertIn("# 我的长期记忆", text)
        self.assertIn("用简体中文交流", text)
        self.assertIn("项目叫 MoonPet", text)
        self.assertIn("共 2 条", text)

    def test_import_prompt_per_platform(self):
        for platform in ("chatgpt", "claude", "codex", "generic"):
            text = import_prompt(self.pack, platform=platform)
            self.assertIn("用简体中文交流", text)
        self.assertIn("AGENTS.md", import_prompt(self.pack, platform="codex"))
        with self.assertRaises(MemoryPortError):
            import_prompt(self.pack, platform="unknown")


class TestValidate(MemoryPortTestCase):
    def test_validate_missing_dir(self):
        self.assertTrue(validate_pack(self.root / "nope"))

    def test_validate_detects_broken_entry(self):
        pack = self.make_pack()
        add_memory(pack, "一条记忆", category="facts")
        entries = json.loads((pack / "memories.json").read_text(encoding="utf-8"))
        entries.append(dict(entries[0]))  # 重复 id
        entries.append({"id": "x", "category": "ghost", "content": "幽灵分类"})
        (pack / "memories.json").write_text(
            json.dumps(entries, ensure_ascii=False), encoding="utf-8"
        )
        problems = validate_pack(pack)
        self.assertTrue(any("重复" in p for p in problems))
        self.assertTrue(any("ghost" in p for p in problems))


class TestMerge(MemoryPortTestCase):
    def test_merge_dedupes_and_unions_tags(self):
        a = self.make_pack("a")
        b = self.make_pack("b")
        add_memory(a, "喜欢安静的机器", category="preferences", tags=["硬件"])
        add_memory(a, "只在 A 里", category="facts")
        add_memory(b, "喜欢安静的机器", category="preferences", tags=["低噪音"])
        add_memory(b, "只在 B 里", category="projects")
        out, total, duplicates = merge_packs(a, b, self.root / "merged")
        self.assertEqual(total, 3)
        self.assertEqual(duplicates, 1)
        self.assertEqual(validate_pack(out), [])
        merged_entry = search_memories(out, "安静")[0]
        self.assertEqual(set(merged_entry["tags"]), {"硬件", "低噪音"})


if __name__ == "__main__":
    unittest.main()
