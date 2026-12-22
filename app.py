"""PyInstaller 打包入口：双击 MemoryPort.exe 即启动网页界面。

Entry point for the packaged executable. Double-clicking runs with no
arguments, which starts the web UI and opens the browser.
"""

from memoryport.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
