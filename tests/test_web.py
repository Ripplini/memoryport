"""网页 UI 接口测试。"""

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from memoryport.web import serve


class WebTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pack = str(Path(self.tmp.name) / "my-memory")
        self.server = serve(host="127.0.0.1", port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
            return r.status, r.read().decode("utf-8")

    def post(self, path, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_page_and_full_flow(self):
        status, html = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("MemoryPort", html)
        # 小白化文案与三步引导
        self.assertIn("不用重新教新 AI", html)
        self.assertIn("把导出文件拖到这里", html)
        self.assertIn("勾选要搬走的记忆", html)
        self.assertIn("手动补几条", html)
        self.assertIn("粘贴给新 AI", html)
        self.assertIn("一键复制，粘贴给新 AI", html)
        self.assertIn("还没有记忆，写下第一条吧", html)
        self.assertIn("我的偏好", html)
        # 主界面可见文案不出现术语（JS 代码里的 JSON 不算）
        visible = html.split("<script>")[0]
        for jargon in ("manifest", "JSON", "记忆包", "路径", "Markdown"):
            self.assertNotIn(jargon, visible)

        info = self.post("/api/open", {"path": self.pack})
        self.assertEqual(info["count"], 0)
        self.assertIn("preferences", info["categories"])

        added = self.post("/api/add", {
            "pack": self.pack, "content": "用简体中文交流",
            "category": "preferences", "tags": ["语言"],
        })
        self.assertTrue(added["created"])
        entry_id = added["entry"]["id"]

        dup = self.post("/api/add", {
            "pack": self.pack, "content": "用简体中文交流",
            "category": "preferences", "tags": [],
        })
        self.assertFalse(dup["created"])

        _, body = self.get(f"/api/list?pack={self.pack}")
        entries = json.loads(body)["entries"]
        self.assertEqual(len(entries), 1)

        _, body = self.get(f"/api/export?pack={self.pack}")
        self.assertIn("用简体中文交流", json.loads(body)["markdown"])

        _, body = self.get(f"/api/prompt?pack={self.pack}&platform=codex")
        self.assertIn("AGENTS.md", json.loads(body)["prompt"])

        # 自动导入：上传样本 -> 待确认 -> 勾选导入 -> 去重
        import base64 as b64
        sample = json.dumps([{
            "title": "介绍",
            "mapping": {"a": {"message": {"author": {"role": "user"},
                "content": {"parts": ["记住我叫小明。以后都用简体中文回复。"]}}}},
        }], ensure_ascii=False).encode()
        preview = self.post("/api/import-preview", {
            "filename": "conversations.json",
            "data_base64": b64.b64encode(sample).decode(),
        })
        candidates = preview["candidates"]
        self.assertGreaterEqual(len(candidates), 2)
        confirmed = self.post("/api/import-confirm",
                              {"pack": self.pack, "items": candidates})
        self.assertEqual(confirmed["created"], len(candidates))
        again = self.post("/api/import-confirm",
                          {"pack": self.pack, "items": candidates})
        self.assertEqual(again["created"], 0)
        self.assertEqual(again["skipped"], len(candidates))
        # 粘贴文本导入
        pasted = self.post("/api/import-preview", {"text": "我喜欢像素风\n养了一只猫"})
        self.assertEqual(len(pasted["candidates"]), 2)

        deleted = self.post("/api/delete", {"pack": self.pack, "id": entry_id})
        self.assertTrue(deleted["deleted"])
        _, body = self.get(f"/api/list?pack={self.pack}")
        # 手动添加的那条已删，自动导入的还在
        remaining = json.loads(body)["entries"]
        self.assertEqual(len(remaining), len(candidates))
        self.assertFalse(any(e["id"] == entry_id for e in remaining))


if __name__ == "__main__":
    unittest.main()
