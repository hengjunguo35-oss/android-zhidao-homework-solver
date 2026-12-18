#!/usr/bin/env python3
"""Find likely option-row centers in a 知到/智慧树 quiz screenshot.

The quiz renders each option as a full-width card.  This helper scans one
vertical line near the right edge and reports runs of the card background
color, which are usually the option cards.  It is only a locator: always
cross-check the labels with the screenshot/OCR before tapping.

Usage:
    python find_options.py work/q1.png
    python find_options.py work/q1.png --bg 245,248,251 --x-frac 0.92
"""
from __future__ import annotations

import argparse
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def parse_rgb(value: str) -> tuple[int, int, int]:
    cleaned = value.strip().replace("#", "")
    if "," not in cleaned and len(cleaned) == 6:
        parts = [cleaned[0:2], cleaned[2:4], cleaned[4:6]]
    else:
        parts = cleaned.split(",")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("颜色格式应为 R,G,B 或 #RRGGBB")
    try:
        rgb = tuple(int(part.strip(), 16 if len(part.strip()) == 2 else 10) for part in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("无法解析颜色: " + value) from exc
    if any(channel < 0 or channel > 255 for channel in rgb):
        raise argparse.ArgumentTypeError("RGB 分量必须在 0..255 之间")
    return rgb  # type: ignore[return-value]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="在答题截图中定位选项卡片中心。")
    parser.add_argument("image", help="截图路径")
    parser.add_argument(
        "--bg",
        default="245,248,251",
        type=parse_rgb,
        help="选项卡片的背景色，默认 245,248,251",
    )
    parser.add_argument(
        "--x-frac",
        type=float,
        default=0.92,
        help="扫描线所在宽度比例，默认 0.92（避开选项文字）",
    )
    parser.add_argument(
        "--y-min",
        type=int,
        default=None,
        help="开始扫描的像素 Y；默认约 10%% 高度",
    )
    parser.add_argument(
        "--y-max",
        type=int,
        default=None,
        help="结束扫描的像素 Y；默认约 96%% 高度",
    )
    parser.add_argument(
        "--min-run",
        type=int,
        default=40,
        help="最小连续颜色段高度，默认 40 像素",
    )
    args = parser.parse_args(argv)

    try:
        from PIL import Image
    except ImportError:
        print("需要 Pillow：请先运行 pip install -r scripts/requirements.txt", file=sys.stderr)
        return 2

    try:
        image = Image.open(args.image).convert("RGB")
    except Exception as exc:
        print(f"无法打开图片: {args.image}: {exc}", file=sys.stderr)
        return 2

    width, height = image.size
    x = int(width * args.x_frac)
    y_min = args.y_min if args.y_min is not None else int(height * 0.10)
    y_max = args.y_max if args.y_max is not None else int(height * 0.96)
    y_min = max(0, min(height, y_min))
    y_max = max(y_min, min(height, y_max))

    runs: list[tuple[int, int, int]] = []
    start: int | None = None
    for y in range(y_min, y_max):
        color = image.getpixel((x, y))
        is_bg = sum(abs(color[i] - args.bg[i]) for i in range(3)) < 12
        if is_bg and start is None:
            start = y
        elif not is_bg and start is not None:
            if y - start > args.min_run:
                runs.append((start, y - 1, (start + y - 1) // 2))
            start = None
    if start is not None and y_max - start > args.min_run:
        runs.append((start, y_max - 1, (start + y_max - 1) // 2))

    if not runs:
        print(
            "NO_OPTION_ROWS_FOUND; 请用截图确认，或调整 --bg / --x-frac。",
            file=sys.stderr,
        )
        return 1

    for index, (top, bottom, center) in enumerate(runs):
        letter = chr(ord("A") + index)
        print(f"{letter}: top={top} bottom={bottom} center={center}")
    print(
        f"image={width}x{height} scan_x={x} rows={len(runs)}; "
        "请在点击前用截图/OCR核对每个中心对应哪一项。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
