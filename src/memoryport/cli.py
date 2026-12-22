"""MemoryPort 命令行入口。"""

from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .importers import SOURCES, import_candidates, parse_bytes, parse_file
from .core import (
    PLATFORMS,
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


def _ensure_utf8_stdio() -> None:
    """Windows 控制台默认编码（cp1252/GBK）打不出中文和 emoji，先切到 UTF-8。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _print_entries(entries: list[dict]) -> None:
    if not entries:
        print("（无匹配记忆）")
        return
    for entry in entries:
        tags = " ".join(f"#{t}" for t in entry.get("tags", []))
        suffix = f"  {tags}" if tags else ""
        print(f"[{entry['category']}] {entry['content']}{suffix}")


def _write_or_print(text: str, output: str | None, done_msg: str) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"{done_msg}：{output}")
    else:
        sys.stdout.write(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memoryport",
        description="MemoryPort：把 AI 记住的偏好/事实打包成开放格式，搬到另一个 AI。",
    )
    parser.add_argument("--version", action="version", version=f"memoryport {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("serve", help="启动本地网页界面（默认打开浏览器）")
    p.add_argument("--host", default="127.0.0.1", help="监听地址")
    p.add_argument("--port", type=int, default=8766, help="监听端口")
    p.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")

    p = sub.add_parser("init", help="生成记忆包模板")
    p.add_argument("path", help="记忆包目录")
    p.add_argument("--name", help="记忆包名称（默认用目录名）")
    p.add_argument("--force", action="store_true", help="覆盖非空目录")

    p = sub.add_parser("add", help="添加一条记忆")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("content", nargs="+", help="记忆内容")
    p.add_argument("-c", "--category", default="facts",
                   help="分类：profile/preferences/facts/projects/people/notes 或自定义")
    p.add_argument("-t", "--tags", default="", help="标签，逗号分隔，如：语言,界面")

    p = sub.add_parser("list", help="列出记忆")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("-c", "--category", help="只看某个分类")
    p.add_argument("-t", "--tag", help="只看某个标签")

    p = sub.add_parser("search", help="搜索记忆")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("query", help="关键词")

    p = sub.add_parser("export", help="导出为单个 Markdown（可粘贴给任何 AI）")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("-o", "--output", help="输出文件（默认打印到终端）")

    p = sub.add_parser("import-prompt", help="生成针对某平台的导入提示词")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("--platform", choices=PLATFORMS, default="generic",
                   help="目标平台：chatgpt/claude/codex/generic")
    p.add_argument("-o", "--output", help="输出文件（默认打印到终端）")

    p = sub.add_parser("validate", help="校验记忆包结构")
    p.add_argument("pack", help="记忆包目录")

    p = sub.add_parser("import", help="从旧 AI 的导出文件自动导入记忆（待确认后入库）")
    p.add_argument("pack", help="记忆包目录")
    p.add_argument("file", help="导出文件：zip / conversations.json / .md / .txt（- 表示从标准输入读文本）")
    p.add_argument("--from", dest="source", choices=SOURCES, default="auto",
                   help="来源：auto/chatgpt/claude/text/agents（默认自动识别）")
    p.add_argument("--yes", action="store_true", help="跳过确认，提取到的全部导入")

    p = sub.add_parser("merge", help="合并两个记忆包（去重）")
    p.add_argument("pack_a", help="第一个记忆包")
    p.add_argument("pack_b", help="第二个记忆包")
    p.add_argument("-o", "--output", required=True, help="合并后输出目录")
    p.add_argument("--name", help="合并包名称")
    p.add_argument("--force", action="store_true", help="覆盖非空输出目录")

    return parser


def cmd_serve(host: str = "127.0.0.1", port: int = 8766,
              open_browser: bool = True) -> int:
    from .web import serve

    server = serve(host=host, port=port)
    url = f"http://{host}:{port}"
    print(f"MemoryPort 界面已启动：{url}")
    print("按 Ctrl+C 退出。")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n再见，记忆都在本地好好存着 🌙")
    return 0


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    if args.command is None:
        # 无参数（双击 exe）：直接启动界面并打开浏览器
        return cmd_serve()
    try:
        if args.command == "serve":
            return cmd_serve(host=args.host, port=args.port,
                             open_browser=not args.no_browser)
        if args.command == "init":
            pack = init_pack(args.path, name=args.name, force=args.force)
            print(f"记忆包已创建：{pack}")
            print("下一步：memoryport add <目录> \"你的第一条记忆\" -c preferences")
        elif args.command == "add":
            tags = [t for t in args.tags.split(",") if t.strip()]
            entry, created = add_memory(
                args.pack, " ".join(args.content), category=args.category, tags=tags
            )
            if created:
                print(f"已添加 [{entry['category']}] {entry['content']}")
            else:
                print(f"已存在，未重复添加 [{entry['category']}] {entry['content']}")
        elif args.command == "list":
            _print_entries(
                list_memories(args.pack, category=args.category, tag=args.tag)
            )
        elif args.command == "search":
            _print_entries(search_memories(args.pack, args.query))
        elif args.command == "export":
            _write_or_print(export_markdown(args.pack), args.output, "已导出")
        elif args.command == "import-prompt":
            _write_or_print(
                import_prompt(args.pack, platform=args.platform),
                args.output,
                f"已生成 {args.platform} 导入提示词",
            )
        elif args.command == "validate":
            problems = validate_pack(args.pack)
            if problems:
                print("校验未通过：")
                for problem in problems:
                    print(f"- {problem}")
                return 1
            _, manifest, entries = load_pack(args.pack)
            print(
                f"校验通过：记忆包「{manifest.get('name', '')}」共 {len(entries)} 条记忆。"
            )
        elif args.command == "import":
            if args.file == "-":
                candidates = parse_bytes(sys.stdin.buffer.read(),
                                         source=args.source if args.source != "auto" else "text")
            else:
                candidates = parse_file(args.file, source=args.source)
            if not candidates:
                print("没提取到记忆。规则提取只认「记住…」「以后都…」「我叫/我喜欢…」这类明确信号，"
                      "隐含偏好可能漏掉；也可以在界面里手动补充。")
                return 0
            print(f"提取到 {len(candidates)} 条待确认记忆（规则提取，可能有误报，请核对）：")
            for i, item in enumerate(candidates, 1):
                detail = f"（{item['detail']}）" if item.get("detail") else ""
                print(f"  {i}. [{item['category']}] {item['content']}{detail}")
            if args.yes:
                chosen = candidates
            elif sys.stdin.isatty():
                answer = input("输入要导入的编号（逗号分隔），all 全部导入，q 取消：").strip().lower()
                if answer in ("", "q"):
                    print("已取消，未导入。")
                    return 0
                if answer == "all":
                    chosen = candidates
                else:
                    chosen = []
                    for part in answer.replace("，", ",").split(","):
                        part = part.strip()
                        if part.isdigit() and 1 <= int(part) <= len(candidates):
                            chosen.append(candidates[int(part) - 1])
                    if not chosen:
                        print("没有有效的编号，未导入。")
                        return 0
            else:
                print("非交互环境：加 --yes 全部导入，或在网页界面里勾选确认。")
                return 0
            created, skipped = import_candidates(args.pack, chosen)
            print(f"导入完成：新导入 {created} 条，跳过重复 {skipped} 条。")
        elif args.command == "merge":
            out, total, duplicates = merge_packs(
                args.pack_a, args.pack_b, args.output,
                name=args.name, force=args.force,
            )
            print(f"合并完成：{out}，共 {total} 条，去掉重复 {duplicates} 条。")
    except MemoryPortError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
