"""Reads the writing of a scan or a photo on this computer: nothing is sent anywhere.

Two small networks do the work (PP-OCRv6 of PaddleOCR, Apache-2.0 licence): one finds where there is writing, the other copies it. What comes out is the page as
rows of text placed like on the paper. The reader of printed pages then proves it with the sums of the invoice, like any other page.

Runs in a separate process, like every file received: on standard input, one line of JSON, then the file. On standard output, the two copies of each page as JSON.
"""

from __future__ import annotations

import io
import json
import math
import re
import sys
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

FINDER, COPIER = "PP-OCRv6_det_small.onnx", "PP-OCRv6_rec_small.onnx"
LONG, SHORT = 1600, 736  # pixels of the page while the writing is searched
HEIGHT = 48  # pixels of a row while it is copied
WIDER, NARROWER = 1.35, 1.0  # small print is copied better when it is stretched; the two widths make two independent copies
BATCH = 6
DPI = 300
SIDE = 4200  # pixels
# The network also learnt Chinese: wide signs become ours, and a drawing taken for an ideogram stays a drawing.
_PLAIN = {0xFF01 + k: 0x21 + k for k in range(94)} | {0x3002: ".", 0x3001: ",", 0xFFE1: "£", 0xFFE5: "¥"} | dict.fromkeys((*range(0x3040, 0x3100), *range(0x3400, 0xA000)), "□")


@dataclass(slots=True)
class Zone:
    """A piece of writing: a rectangle that may be tilted, then what is written in it."""

    x: float  # the middle
    y: float
    width: float
    height: float
    angle: float = 0.0  # radians, positive when it goes down to the right
    text: str = ""
    sure: float = 0.0  # of its least certain character, from 0 to 1
    level: float = 0.0  # its height on a page made flat

    @property
    def left(self) -> float:
        return self.x - self.width / 2

    @property
    def right(self) -> float:
        return self.x + self.width / 2


class Reader:
    def __init__(self, folder: Path, threads: int = 2) -> None:
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads, options.inter_op_num_threads, options.log_severity_level, options.enable_cpu_mem_arena = threads, 1, 3, False
        self.finder, self.copier = (onnxruntime.InferenceSession(str(folder / name), options, providers=["CPUExecutionProvider"]) for name in (FINDER, COPIER))
        self.signs = ["", *self.copier.get_modelmeta().custom_metadata_map["character"].splitlines(), " "]

    def find(self, page: Image.Image) -> list[Zone]:
        """Where there is writing."""
        scale = max(min(LONG / max(page.size), 1.0), min(SHORT / min(page.size), 2.0 * LONG / max(page.size)))
        width, height = (max(32, round(side * scale / 32) * 32) for side in page.size)
        chances = self.finder.run(None, {"x": _pixels(page.resize((width, height), Image.Resampling.BILINEAR))[None]})[0][0, 0]
        across, down = page.width / width, page.height / height
        return [Zone((x + 0.5) * across, (y + 0.5) * down, w * across, h * down, angle) for x, y, w, h, angle in rectangles(chances)]

    def copy(self, page: Image.Image, zones: list[Zone], stretch: float = WIDER, turned: bool = False) -> list[Zone]:
        """The same zones with what is written in them. `turned`: read them upside down."""
        crops = [_cut(page, zone, stretch) for zone in zones]
        copied: dict[int, Zone] = {}
        order = sorted(range(len(zones)), key=lambda k: crops[k].width)
        for start in range(0, len(order), BATCH):
            group = order[start : start + BATCH]
            sheet = np.zeros((len(group), 3, HEIGHT, max(320, crops[group[-1]].width)), np.float32)
            for row, k in enumerate(group):
                crop = crops[k].transpose(Image.Transpose.ROTATE_180) if turned else crops[k]
                sheet[row, :, :, : crop.width] = _pixels(crop)
            chances = self.copier.run(None, {"x": sheet})[0]
            best, sure = chances.argmax(2).tolist(), chances.max(2).tolist()
            for row, k in enumerate(group):
                text, least = self._spell(best[row], sure[row])
                old = zones[k]
                copied[k] = Zone(old.x, old.y, old.width, old.height, old.angle, text, least)
        return [copied[k] for k in range(len(zones))]

    def _spell(self, best: list[int], sure: list[float]) -> tuple[str, float]:
        """The characters seen from the left to the right, with the spaces the network forgot between a number and a word."""
        signs: list[tuple[str, float, float]] = []  # character, place, certainty
        k = 0
        while k < len(best):
            end = k + 1
            while end < len(best) and best[end] == best[k]:
                end += 1
            if best[k]:
                signs.append((self.signs[best[k]], (k + end) / 2, max(sure[k:end])))
            k = end
        while signs and signs[-1][0] == " ":
            signs.pop()
        if not signs:
            return "", 0.0
        return _spaced([s.translate(_PLAIN) for s, _, _ in signs], [p for _, p, _ in signs]), min(c for s, _, c in signs if s != " ")


def _spaced(signs: list[str], places: list[float]) -> str:
    """Two columns copied in one go get two spaces; a number glued to a word gets one."""
    gaps = sorted(b - a for a, b in zip(places, places[1:], strict=False))
    if len(gaps) < 3:
        return "".join(signs)
    usual, text = gaps[len(gaps) // 2], signs[0]
    for k in range(1, len(signs)):
        a, b, gap = signs[k - 1], signs[k], places[k] - places[k - 1]
        if a == " " and k > 1:
            text += " " if places[k] - places[k - 2] > 3.6 * usual + 1 else ""
        elif b != " " and (a.isdigit() or b.isdigit()) and gap >= max(1.75 * usual, usual + 2):
            text += "  " if gap > 3.6 * usual + 1 else " " if a.isdigit() != b.isdigit() else ""
        text += b
    return text


def _pixels(image: Image.Image) -> np.ndarray:
    """From -1 to 1, blue first, as the networks were taught."""
    return (np.asarray(image, np.float32)[:, :, ::-1].transpose(2, 0, 1) / 127.5 - 1).astype(np.float32)


def _cut(page: Image.Image, zone: Zone, stretch: float) -> Image.Image:
    """The piece of the page, straightened."""
    w, h = max(1.0, zone.width), max(1.0, zone.height)
    size = max(8, math.ceil(w * HEIGHT / h * stretch)), HEIGHT
    cos, sin = math.cos(zone.angle), math.sin(zone.angle)
    if abs(sin) * w < 1.5:
        box = max(0.0, zone.left), max(0.0, zone.y - h / 2), min(page.width, zone.right), min(page.height, zone.y + h / 2)
        return page.resize(size, Image.Resampling.BICUBIC, box=box)
    wide, high = max(1, round(w)), max(1, round(h))
    turn = (cos * w / wide, -sin * h / high, zone.x - cos * w / 2 + sin * h / 2, sin * w / wide, cos * h / high, zone.y - sin * w / 2 - cos * h / 2)
    return page.transform((wide, high), Image.Transform.AFFINE, turn, Image.Resampling.BICUBIC, fillcolor="white").resize(size, Image.Resampling.BICUBIC)


# --- spots of ink ------------------------------------------------------------------------------------------------------------


def rectangles(chances: np.ndarray) -> list[tuple[float, float, float, float, float]]:
    """The smallest rectangle around each spot of a map of chances, a little enlarged: middle, width, height, angle."""
    mask = chances > 0.3
    mask[:, 1:] |= mask[:, :-1].copy()
    mask[1:] |= mask[:-1].copy()
    edges = np.diff(np.pad(mask, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    rows, starts = np.nonzero(edges == 1)
    ends = np.nonzero(edges == -1)[1] - 1
    sums = np.pad(np.cumsum(chances, axis=1, dtype=np.float64), ((0, 0), (1, 0)))
    weight = (sums[rows, ends + 1] - sums[rows, starts]).tolist()
    first = np.searchsorted(rows, np.arange(mask.shape[0] + 1)).tolist()
    row, start, end = rows.tolist(), starts.tolist(), ends.tolist()
    found = []
    for runs in _spots(first, start, end):
        pixels = sum(end[k] - start[k] + 1 for k in runs)
        if pixels < 12 or sum(weight[k] for k in runs) < 0.55 * pixels:
            continue
        x, y, w, h, angle = smallest([(side, row[k] + half) for k in runs for side in (start[k] - 0.5, end[k] + 0.5) for half in (-0.5, 0.5)])
        if min(w, h) >= 3:
            more = 1.6 * w * h / (w + h)
            found.append((x, y, w + more, h + more, angle))
    return found


def _spots(first: list[int], start: list[int], end: list[int]) -> list[list[int]]:
    """Runs of pixels that touch from one row to the next belong to the same spot."""
    parent = list(range(len(start)))

    def root(k: int) -> int:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for row in range(1, len(first) - 1):
        a, b = first[row - 1], first[row]
        while a < first[row] and b < first[row + 1]:
            if start[a] <= end[b] + 1 and start[b] <= end[a] + 1:
                parent[root(b)] = root(a)
            if end[a] < end[b]:
                a += 1
            else:
                b += 1
    spots: dict[int, list[int]] = {}
    for k in range(len(parent)):
        spots.setdefault(root(k), []).append(k)
    return list(spots.values())


def smallest(points: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """The smallest rectangle around the points: middle, width, height, and an angle between -45 and 45 degrees."""
    points = sorted(set(points))
    corners: list[tuple[float, float]] = []
    for way in (points, points[::-1]):  # the outline, one half after the other
        half: list[tuple[float, float]] = []
        for p in way:
            while len(half) > 1 and (half[-1][0] - half[-2][0]) * (p[1] - half[-2][1]) <= (half[-1][1] - half[-2][1]) * (p[0] - half[-2][0]):
                half.pop()
            half.append(p)
        corners += half[:-1]
    outline = np.array(corners)
    sides = np.roll(outline, -1, axis=0) - outline
    angles = np.unique(np.round(np.arctan2(sides[:, 1], sides[:, 0]) % (math.pi / 2), 5))
    along, across = outline @ np.stack([np.cos(angles), np.sin(angles)]), outline @ np.stack([-np.sin(angles), np.cos(angles)])
    widths, heights = np.ptp(along, axis=0), np.ptp(across, axis=0)
    k = int(np.argmin(widths * heights))
    angle, w, h = float(angles[k]), float(widths[k]), float(heights[k])
    u, v = float(along[:, k].min()) + w / 2, float(across[:, k].min()) + h / 2
    x, y = u * math.cos(angle) - v * math.sin(angle), u * math.sin(angle) + v * math.cos(angle)
    return (x, y, h, w, angle - math.pi / 2) if angle > math.pi / 4 else (x, y, w, h, angle)


# --- the page as rows of text ------------------------------------------------------------------------------------------------


def layout(zones: list[Zone], size: tuple[int, int]) -> str:
    """The page as a person sees it: what is on the same row is on the same line of text, in the same columns."""
    zones = [z for z in zones if z.text.strip()]
    if not zones:
        return ""
    flatten(zones, size)
    letter = float(np.median([(z.width - 0.6 * z.height) / len(z.text) for z in zones if len(z.text) > 3] or [size[0] / 100]))
    lines = []
    for row in rows(zones):
        line, before = "", None
        for z in row:
            start = z.left + 0.3 * z.height
            if before is not None and start - (before.right - 0.3 * before.height) < 0.45 * z.height:
                line += " "
            else:
                line = (line + "  " if line else "").ljust(round(start / letter))
            line += z.text
            before = z
        lines.append(line.rstrip())
    return "\n".join(lines)


def flatten(zones: list[Zone], size: tuple[int, int]) -> None:
    """Paper seen from the side, tilted or slightly curved has rows that are not level. The long pieces of writing say by how much, and where;
    then those that stand side by side, because they are further apart. One column of long pieces cannot tell flat paper from curved paper:
    both are tried, and what puts the most pieces side by side is kept."""
    long = [(z.x, z.y, z.width, math.tan(z.angle)) for z in zones if z.width > 3 * z.height]
    found = []
    for curved in (False, True):
        slope = _slope(long, size, curved)
        for _ in range(3):
            _level(zones, slope, size)
            slope = _slope(long + _side_by_side(zones), size)
        _level(zones, slope, size)
        found.append((len(_side_by_side(zones)), not curved, slope))
    _level(zones, max(found, key=lambda f: f[:2])[2], size)


def _goes_down(slope: np.ndarray, x: np.ndarray, y: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    return slope[0] + slope[1] * (x / size[0] - 0.5) + slope[2] * (y / size[1] - 0.5)


def _level(zones: list[Zone], slope: np.ndarray, size: tuple[int, int]) -> None:
    """Follow each row to the left edge of the page: the height it has there."""
    if not zones:
        return
    x, y = np.array([z.x for z in zones]), np.array([z.y for z in zones])
    step = x / 8
    for _ in range(8):
        half = y - step / 2 * _goes_down(slope, x, y, size)
        y = y - step * _goes_down(slope, x - step / 2, half, size)
        x = x - step
    for z, level in zip(zones, y, strict=True):
        z.level = float(level)


def _side_by_side(zones: list[Zone]) -> list[tuple[float, float, float, float]]:
    """Each piece of writing and the next one on its row, when no other could be it: their middle, the distance between them and how much it goes down."""
    left, right, height, level = (np.array([f(z) for z in zones]) for f in (lambda z: z.left, lambda z: z.right, lambda z: z.height, lambda z: z.level))
    found = []
    for z in zones:
        gap = np.abs(level - z.level) / np.minimum(height, z.height)
        near = np.flatnonzero((gap < 0.8) & (left > z.right - 0.3 * z.height) & (right > z.right + z.height))
        if near.size:
            n = int(near[np.argmin(left[near])])
            if gap[n] < 0.3 and np.sum((gap < 0.8) & (left < right[n]) & (right > left[n])) == 1:
                other = zones[n]
                found.append(((z.x + other.x) / 2, (z.y + other.y) / 2, other.x - z.x, (other.y - z.y) / (other.x - z.x)))
    return found


def _slope(seen: list[tuple[float, float, float, float]], size: tuple[int, int], curved: bool = True) -> np.ndarray:
    """How much the rows go down: everywhere, more to the right, more to the bottom. `seen`: where, on what length, and how much."""
    slope = np.zeros(3)
    if not seen:
        return slope
    x, y, length, tilt = np.array(seen).T
    order = np.argsort(tilt)
    slope[0] = tilt[order][np.searchsorted(np.cumsum(length[order]), length.sum() / 2)]
    terms = np.stack([np.ones(len(seen)), x / size[0] - 0.5, y / size[1] - 0.5], 1)
    flat = [[0, 0 if curved else math.sqrt(0.4 * length.mean()), 0]]
    good = np.abs(tilt - slope[0]) < 0.12
    for _ in range(4):
        if good.sum() < 8:
            break
        force = np.sqrt(length * good)
        slope = np.linalg.lstsq(np.concatenate([terms * force[:, None], flat]), np.append(tilt * force, 0), rcond=None)[0]
        gap = np.abs(tilt - terms @ slope)
        good = gap < max(0.004, 3 * float(np.median(gap[good])))
    return slope


def rows(zones: list[Zone]) -> list[list[Zone]]:
    """Zones at the same height, from the left to the right."""
    found: list[list[Zone]] = []
    for zone in sorted(zones, key=lambda z: z.level):
        for row in reversed(found[-4:]):
            near = min(row, key=lambda z: abs(z.x - zone.x) - (z.width + zone.width) / 2)
            if abs(near.level - zone.level) < 0.35 * min(near.height, zone.height) and not any(_same_place(z, zone) for z in row):
                row.append(zone)
                break
        else:
            found.append([zone])
    found.sort(key=lambda row: sum(z.level for z in row) / len(row))
    _bring_back(found)
    return [sorted(row, key=lambda z: z.x) for row in found if row]


def _same_place(a: Zone, b: Zone) -> bool:
    return min(a.right, b.right) - max(a.left, b.left) > 0.3 * min(a.width, b.width)


_AMOUNT = re.compile(r"[-(]?\s?[€£$]?\s?-?\d[\d .,']*[.,]\d{2}\)?\s?-?\s?(?:€|£|\$|[A-Z]{3})?")


def _bring_back(found: list[list[Zone]]) -> None:
    """An amount printed half a line lower or higher than the rest of its row, next to a second line of description or a bar code."""
    for k, row in enumerate(found):
        amounts = [z for z in row if _AMOUNT.fullmatch(z.text.strip())]
        if len(amounts) != 1 or any(re.search(r"[^\W\d_]{3}", z.text) for z in row):
            continue
        amount = amounts[0]
        for other in (found[j] for j in (k - 1, k + 1) if 0 <= j < len(found)):
            near = min(other, key=lambda z: abs(z.x - amount.x), default=None)
            if (
                near is not None and abs(near.level - amount.level) < 0.8 * amount.height and not any(z.left < amount.right and amount.left < z.right for z in other)
                and sum(bool(re.search(r"\d", z.text)) for z in other) >= 2 and any(re.search(r"[^\W\d_]{2}", z.text) for z in other)
            ):
                row.remove(amount)
                other.append(amount)
                break


# --- pages -------------------------------------------------------------------------------------------------------------------


def copied(reader: Reader, page: Image.Image) -> tuple[str, str]:
    """The page as text, copied twice at two widths."""
    page, zones = upright(reader, page)
    wide, narrow = (layout(reader.copy(page, zones, stretch), page.size) for stretch in (WIDER, NARROWER))
    return wide, narrow


def upright(reader: Reader, page: Image.Image) -> tuple[Image.Image, list[Zone]]:
    """The page turned so that it can be read, and where its writing is."""
    zones = reader.find(page)
    if sum(z.width for z in zones if z.width > 2 * z.height) < sum(z.height for z in zones if z.height > 2 * z.width):  # the writing goes up or down
        page = page.transpose(Image.Transpose.ROTATE_90)
        zones = reader.find(page)
    trial = sorted(zones, key=lambda z: -z.width / z.height)[:8]
    if trial:
        straight, turned = (sorted(z.sure for z in reader.copy(page, trial, turned=way))[len(trial) // 2] for way in (False, True))
        if turned > straight + 0.15:
            page = page.transpose(Image.Transpose.ROTATE_180)
            zones = reader.find(page)
    return page, zones


def pictures(data: bytes, kind: str, most: int) -> Iterator[Image.Image]:
    """Every page of a PDF, or the photo the right way up."""
    if kind == "pdf":
        import pypdfium2

        document = pypdfium2.PdfDocument(data)
        for k in range(min(len(document), most)):
            page = document[k]
            yield page.render(scale=min(DPI / 72, SIDE / max(page.get_size()))).to_pil().convert("RGB")
        return
    Image.MAX_IMAGE_PIXELS = 120_000_000
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
        image.thumbnail((SIDE, SIDE))
        upright = ImageOps.exif_transpose(image).convert("RGBA")
    page = Image.new("RGB", upright.size, "white")
    page.paste(upright, mask=upright.getchannel("A"))
    yield page


def main() -> None:
    if sys.platform != "win32":
        import resource

        limit = 3 * 1024 * 1024 * 1024  # it needs less than half of this
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    order = json.loads(sys.stdin.buffer.readline())
    reader = Reader(Path(order["models"]), order["threads"])
    sys.stdout.write(json.dumps([copied(reader, page) for page in pictures(sys.stdin.buffer.read(), order["kind"], order["pages"])]))


if __name__ == "__main__":
    main()
