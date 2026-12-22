"""自动导入测试：虚构的 ChatGPT/Claude 导出样本（符合真实格式）。"""

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from memoryport.core import init_pack, list_memories
from memoryport.importers import (
    extract_from_user_text,
    import_candidates,
    parse_agents_markdown,
    parse_bytes,
    parse_chatgpt,
    parse_claude,
    parse_text,
)

CHATGPT_EXPORT = [
    {
        "title": "自我介绍",
        "create_time": 1700000000,
        "mapping": {
            "a": {"message": {"author": {"role": "user"}, "content": {
                "content_type": "text",
                "parts": ["你好，记住我叫小明，住在上海。以后都用简体中文回复我。"]}}},
            "b": {"message": {"author": {"role": "assistant"}, "content": {
                "content_type": "text", "parts": ["好的，我记住你叫小明了。"]}}},
            "c": {"message": {"author": {"role": "user"}, "content": {
                "content_type": "text",
                "parts": ["帮我写个排序算法", "我喜欢像素艺术，不喜欢太花哨的界面"]}}},
        },
    },
    {
        "title": "闲聊",
        "mapping": {
            "a": {"message": {"author": {"role": "user"}, "content": {
                "content_type": "text", "parts": ["今天天气怎么样？"]}}},
        },
    },
]

CLAUDE_EXPORT = [
    {
        "uuid": "x1",
        "name": "偏好设置",
        "chat_messages": [
            {"sender": "human", "text": "记住：我养了一只猫叫团团。回复我的时候简洁直接一点。"},
            {"sender": "assistant", "text": "记住了。"},
            {"sender": "human", "content": [
                {"type": "text", "text": "我正在做一个桌面宠物项目"}]},
        ],
    }
]


def make_zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data if isinstance(data, str)
                       else json.dumps(data, ensure_ascii=False))
    return buf.getvalue()


class TestExtract(unittest.TestCase):
    def test_remember_and_signals(self):
        found = extract_from_user_text(
            "记住我叫小明。以后都用中文回复。我喜欢像素风。今天天气不错。")
        self.assertIn("我叫小明", found)
        self.assertTrue(any("以后都用中文" in f for f in found))
        self.assertTrue(any("喜欢像素风" in f for f in found))
        self.assertFalse(any("天气" in f for f in found))

    def test_english(self):
        found = extract_from_user_text(
            "Please remember that my name is Ming. I prefer short answers.")
        self.assertTrue(any("my name is Ming" in f for f in found))
        self.assertTrue(any("prefer short" in f for f in found))


class TestChatGPT(unittest.TestCase):
    def test_parse_conversations(self):
        items = parse_chatgpt(CHATGPT_EXPORT)
        contents = [i["content"] for i in items]
        self.assertTrue(any("小明" in c for c in contents))
        self.assertTrue(any("简体中文" in c for c in contents))
        self.assertTrue(any("像素艺术" in c for c in contents))
        # 助手说的话不提取，闲聊不提取
        self.assertFalse(any("天气" in c for c in contents))
        self.assertTrue(all(i["source"] == "chatgpt" for i in items))
        self.assertTrue(all(i["detail"] for i in items))

    def test_zip_with_custom_instructions(self):
        raw = make_zip({
            "conversations.json": CHATGPT_EXPORT,
            "user.json": {"id": "u1", "custom_instructions": {
                "about_user_message": "我是产品经理\n时区是北京时间",
                "about_model_message": "回复简洁一点"}},
        })
        items = parse_bytes(raw, filename="export.zip")
        contents = [i["content"] for i in items]
        self.assertTrue(any("产品经理" in c for c in contents))
        self.assertTrue(any("小明" in c for c in contents))

    def test_dedupe(self):
        items = parse_chatgpt(CHATGPT_EXPORT + CHATGPT_EXPORT)
        contents = [i["content"] for i in items]
        self.assertEqual(len(contents), len(set(contents)))


class TestClaude(unittest.TestCase):
    def test_parse_conversations(self):
        items = parse_claude(CLAUDE_EXPORT)
        contents = [i["content"] for i in items]
        self.assertTrue(any("团团" in c for c in contents))
        self.assertTrue(any("简洁直接" in c for c in contents))
        self.assertTrue(any("桌面宠物" in c for c in contents))

    def test_auto_detect_json(self):
        raw = json.dumps(CLAUDE_EXPORT, ensure_ascii=False).encode()
        items = parse_bytes(raw, filename="conversations.json")
        self.assertTrue(items)
        self.assertTrue(all(i["source"] == "claude" for i in items))


class TestTextAndAgents(unittest.TestCase):
    def test_parse_text(self):
        items = parse_text("# 标题\n- 我喜欢中文\n* 养了一只猫\n\n普通一行也算\n")
        contents = [i["content"] for i in items]
        self.assertEqual(len(contents), 3)
        self.assertIn("我喜欢中文", contents)

    def test_parse_agents(self):
        md = """# AGENTS.md
## 偏好
- 回复简洁直接
- **用简体中文**
## 项目
- 正在做桌面宠物 MoonPet
```bash
- 这行在代码块里，不该提取
```
普通段落不提取。
"""
        items = parse_agents_markdown(md)
        by_content = {i["content"]: i["category"] for i in items}
        self.assertEqual(by_content.get("回复简洁直接"), "preferences")
        self.assertEqual(by_content.get("用简体中文"), "preferences")
        self.assertEqual(by_content.get("正在做桌面宠物 MoonPet"), "projects")
        self.assertFalse(any("代码块" in c for c in by_content))


class TestImportIntoPack(unittest.TestCase):
    def test_import_and_dedupe(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = init_pack(Path(tmp) / "pack")
            candidates = parse_chatgpt(CHATGPT_EXPORT)
            created, skipped = import_candidates(pack, candidates)
            self.assertEqual(created, len(candidates))
            self.assertEqual(skipped, 0)
            created2, skipped2 = import_candidates(pack, candidates)
            self.assertEqual(created2, 0)
            self.assertEqual(skipped2, len(candidates))
            self.assertEqual(len(list_memories(pack)), len(candidates))


if __name__ == "__main__":
    unittest.main()
