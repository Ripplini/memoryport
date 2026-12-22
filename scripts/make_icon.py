"""Generate assets/icon.ico (moon icon) before building the exe.

Pure standard library: embeds a pre-rendered 256x256 PNG and wraps it
in an ICO container, so the build needs no Pillow. The .ico itself is
not committed to the repository.
"""

import base64
import struct
from pathlib import Path

_PNG_B64 = (
    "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"
    "RK5CYII="
)


def make_icon(path: Path) -> Path:
    png = base64.b64decode(_PNG_B64)
    # ICO header + one directory entry pointing at the PNG payload.
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack(
        "<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), len(header) + 16
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entry + png)
    return path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"
    print(f"icon generated: {make_icon(out)}")
