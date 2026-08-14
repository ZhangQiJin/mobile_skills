#!/usr/bin/env python3
"""Compare browser/Flutter screenshots without external Python packages.

Supports 8-bit RGB/RGBA/grayscale PNGs and browser JPEG/WebP screenshot bytes,
including bytes saved with a `.png` filename. On macOS, `sips` converts
non-PNG screenshots to a temporary PNG for decoding. It writes diff PNGs plus
JSON and Markdown reports.
"""

from __future__ import annotations

import argparse
import binascii
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Iterable


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def chunks(data: bytes) -> Iterable[tuple[bytes, bytes]]:
    offset = 8
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8]
        payload = data[offset + 8 : offset + 8 + length]
        offset += length + 12
        yield kind, payload
        if kind == b"IEND":
            break


def paeth(a: int, b: int, c: int) -> int:
    estimate = a + b - c
    pa = abs(estimate - a)
    pb = abs(estimate - b)
    pc = abs(estimate - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} is not a PNG")
    width = height = bit_depth = color_type = interlace = None
    palette: bytes | None = None
    alpha_palette: bytes | None = None
    compressed: list[bytes] = []
    for kind, payload in chunks(data):
        if kind == b"IHDR":
            width, height, bit_depth, color_type, compression, filter_method, interlace = struct.unpack(">IIBBBBB", payload)
            if compression != 0 or filter_method != 0:
                raise ValueError(f"Unsupported PNG compression/filter in {path}")
        elif kind == b"PLTE":
            palette = payload
        elif kind == b"tRNS":
            alpha_palette = payload
        elif kind == b"IDAT":
            compressed.append(payload)
    if width is None or height is None or bit_depth != 8 or interlace != 0:
        raise ValueError(f"{path} requires non-interlaced 8-bit PNG")
    if color_type not in {0, 2, 3, 4, 6}:
        raise ValueError(f"Unsupported PNG color type {color_type} in {path}")
    bytes_per_pixel = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    raw = zlib.decompress(b"".join(compressed))
    stride = width * bytes_per_pixel
    expected = height * (stride + 1)
    if len(raw) < expected:
        raise ValueError(f"Truncated PNG data in {path}")
    rows: list[bytes] = []
    previous = bytearray(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        encoded = raw[offset : offset + stride]
        offset += stride
        current = bytearray(stride)
        for index, value in enumerate(encoded):
            left = current[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            up = previous[index]
            upper_left = previous[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            if filter_type == 0:
                result = value
            elif filter_type == 1:
                result = (value + left) & 255
            elif filter_type == 2:
                result = (value + up) & 255
            elif filter_type == 3:
                result = (value + ((left + up) // 2)) & 255
            elif filter_type == 4:
                result = (value + paeth(left, up, upper_left)) & 255
            else:
                raise ValueError(f"Unsupported PNG filter {filter_type} in {path}")
            current[index] = result
        rows.append(bytes(current))
        previous = current

    rgb = bytearray()
    for row in rows:
        if color_type == 2:
            rgb.extend(row)
        elif color_type == 6:
            for index in range(0, len(row), 4):
                red, green, blue, alpha = row[index : index + 4]
                rgb.extend(((red * alpha + 255 * (255 - alpha)) // 255, (green * alpha + 255 * (255 - alpha)) // 255, (blue * alpha + 255 * (255 - alpha)) // 255))
        elif color_type == 0:
            for value in row:
                rgb.extend((value, value, value))
        elif color_type == 4:
            for index in range(0, len(row), 2):
                value, alpha = row[index : index + 2]
                value = (value * alpha + 255 * (255 - alpha)) // 255
                rgb.extend((value, value, value))
        elif color_type == 3:
            if palette is None:
                raise ValueError(f"Palette PNG has no PLTE chunk: {path}")
            for palette_index in row:
                start = palette_index * 3
                if start + 3 > len(palette):
                    raise ValueError(f"Invalid palette index in {path}")
                red, green, blue = palette[start : start + 3]
                alpha = alpha_palette[palette_index] if alpha_palette and palette_index < len(alpha_palette) else 255
                rgb.extend(((red * alpha + 255 * (255 - alpha)) // 255, (green * alpha + 255 * (255 - alpha)) // 255, (blue * alpha + 255 * (255 - alpha)) // 255))
    return width, height, bytes(rgb)


def decode_image(path: Path) -> tuple[int, int, bytes]:
    """Decode PNG bytes or convert a non-PNG screenshot through macOS sips."""
    if path.read_bytes().startswith(PNG_SIGNATURE):
        return decode_png(path)
    with tempfile.TemporaryDirectory(prefix="html-prototype-diff-") as temporary_dir:
        converted = Path(temporary_dir) / "converted.png"
        result = subprocess.run(
            ["sips", "-s", "format", "png", "--out", str(converted), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not converted.exists():
            detail = result.stderr.strip() or result.stdout.strip() or "unsupported image format"
            raise ValueError(f"Cannot decode screenshot {path}: {detail}")
        return decode_png(converted)


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF)


def encode_png(width: int, height: int, rgb: bytes) -> bytes:
    raw = bytearray()
    stride = width * 3
    for row in range(height):
        raw.append(0)
        raw.extend(rgb[row * stride : (row + 1) * stride])
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return PNG_SIGNATURE + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + png_chunk(b"IEND", b"")


def canvas(width: int, height: int, source_width: int, source_height: int, source: bytes) -> bytearray:
    result = bytearray([255]) * (width * height * 3)
    for row in range(min(height, source_height)):
        start = row * source_width * 3
        end = start + min(width, source_width) * 3
        result[row * width * 3 : row * width * 3 + (end - start)] = source[start:end]
    return result


def compare_pair(reference: Path, actual: Path, output: Path, pixel_tolerance: int) -> dict[str, object]:
    reference_width, reference_height, reference_rgb = decode_image(reference)
    actual_width, actual_height, actual_rgb = decode_image(actual)
    width = max(reference_width, actual_width)
    height = max(reference_height, actual_height)
    reference_canvas = canvas(width, height, reference_width, reference_height, reference_rgb)
    actual_canvas = canvas(width, height, actual_width, actual_height, actual_rgb)
    diff = bytearray(width * height * 3)
    total_error = 0
    changed_pixels = 0
    max_error = 0
    for index in range(0, len(diff), 3):
        red = abs(reference_canvas[index] - actual_canvas[index])
        green = abs(reference_canvas[index + 1] - actual_canvas[index + 1])
        blue = abs(reference_canvas[index + 2] - actual_canvas[index + 2])
        current_max = max(red, green, blue)
        max_error = max(max_error, current_max)
        total_error += red + green + blue
        if current_max > pixel_tolerance:
            changed_pixels += 1
        diff[index : index + 3] = (min(255, red * 4), min(255, green * 4), min(255, blue * 4))
    pixel_count = width * height
    mean_error = total_error / (pixel_count * 3 * 255) if pixel_count else 0
    changed_ratio = changed_pixels / pixel_count if pixel_count else 0
    dimension_match = reference_width == actual_width and reference_height == actual_height
    safe_name = output.with_suffix(".png")
    safe_name.parent.mkdir(parents=True, exist_ok=True)
    safe_name.write_bytes(encode_png(width, height, bytes(diff)))
    return {
        "reference": reference.as_posix(),
        "actual": actual.as_posix(),
        "diff": safe_name.as_posix(),
        "reference_size": [reference_width, reference_height],
        "actual_size": [actual_width, actual_height],
        "dimension_match": dimension_match,
        "mean_absolute_error": round(mean_error, 6),
        "changed_pixel_ratio": round(changed_ratio, 6),
        "max_channel_error": max_error,
    }


def image_files(root: Path) -> dict[str, Path]:
    return {
        path.relative_to(root).as_posix(): path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--reference-dir", type=Path)
    group.add_argument("--reference", type=Path)
    parser.add_argument("--actual-dir", type=Path)
    parser.add_argument("--actual", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pixel-tolerance", type=int, default=16)
    parser.add_argument("--max-mean-error", type=float, default=0.05)
    parser.add_argument("--max-changed-ratio", type=float, default=0.18)
    parser.add_argument("--strict", action="store_true", help="Exit 1 when any pair is missing or over threshold")
    args = parser.parse_args()
    if args.reference_dir and not args.actual_dir or args.actual_dir and not args.reference_dir:
        parser.error("--reference-dir and --actual-dir must be supplied together")
    if args.reference and not args.actual or args.actual and not args.reference:
        parser.error("--reference and --actual must be supplied together")
    if args.pixel_tolerance < 0 or args.pixel_tolerance > 255:
        parser.error("--pixel-tolerance must be between 0 and 255")

    output = args.output.expanduser().resolve()
    diff_dir = output / "images"
    pairs: list[tuple[str, Path | None, Path | None]] = []
    if args.reference_dir:
        reference_files = image_files(args.reference_dir.expanduser().resolve())
        actual_files = image_files(args.actual_dir.expanduser().resolve())
        for name in sorted(set(reference_files) | set(actual_files)):
            pairs.append((name, reference_files.get(name), actual_files.get(name)))
    else:
        pairs.append((args.reference.name, args.reference.expanduser().resolve(), args.actual.expanduser().resolve()))

    results: list[dict[str, object]] = []
    failures: list[str] = []
    for name, reference, actual in pairs:
        if reference is None or actual is None:
            results.append({"name": name, "status": "missing", "reference": str(reference) if reference else None, "actual": str(actual) if actual else None})
            failures.append(name)
            continue
        try:
            item = compare_pair(reference, actual, diff_dir / name, args.pixel_tolerance)
        except (OSError, ValueError, zlib.error) as exc:
            results.append({"name": name, "status": "error", "error": str(exc)})
            failures.append(name)
            continue
        passed = item["dimension_match"] and item["mean_absolute_error"] <= args.max_mean_error and item["changed_pixel_ratio"] <= args.max_changed_ratio
        item["name"] = name
        item["status"] = "pass" if passed else "needs_review"
        if not passed:
            failures.append(name)
        results.append(item)

    summary = {
        "pair_count": len(results),
        "pass_count": sum(item.get("status") == "pass" for item in results),
        "needs_review_count": sum(item.get("status") == "needs_review" for item in results),
        "missing_or_error_count": sum(item.get("status") in {"missing", "error"} for item in results),
        "thresholds": {
            "pixel_tolerance": args.pixel_tolerance,
            "max_mean_error": args.max_mean_error,
            "max_changed_ratio": args.max_changed_ratio,
        },
    }
    report = {"summary": summary, "results": results}
    output.mkdir(parents=True, exist_ok=True)
    (output / "diff-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Screenshot diff report",
        "",
        f"- Pairs: `{summary['pair_count']}`",
        f"- Pass: `{summary['pass_count']}`",
        f"- Needs review: `{summary['needs_review_count']}`",
        f"- Missing/error: `{summary['missing_or_error_count']}`",
        f"- Thresholds: mean error <= `{args.max_mean_error}`, changed pixels <= `{args.max_changed_ratio}`, tolerance `{args.pixel_tolerance}`",
        "",
        "| State image | Status | Size | Mean error | Changed pixels | Diff |\n|---|---|---|---:|---:|---|",
    ]
    for item in results:
        name = str(item["name"])
        status = str(item["status"])
        if status in {"missing", "error"}:
            lines.append(f"| `{name}` | **{status}** | — | — | — | — |")
            continue
        size = f"{item['actual_size'][0]}×{item['actual_size'][1]}"
        diff_path = Path(str(item["diff"])).relative_to(output).as_posix()
        lines.append(f"| `{name}` | **{status}** | {size} | {item['mean_absolute_error']} | {item['changed_pixel_ratio']} | `{diff_path}` |")
    (output / "diff-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 1 if args.strict and failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
