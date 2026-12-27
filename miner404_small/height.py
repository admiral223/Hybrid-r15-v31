"""Leans a standing object toward the viewer as far as the camera of the photo looks down on it.

Two short questions after the last edit: the height of the camera from the photo alone, and from the photo beside the finished
model drawn from twelve heights. An answer that is missing or out of form leaves the model as it is."""
from __future__ import annotations

import base64
import io
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import lean
from .budget import exact_case

ACTIVE = True
SMALL = True  # smaller photos are asked about too; there the leaned module goes out only when the picker finds it closer
IDS = (29963, 29964)  # above LINE_REPAIR_OFFSET: a call that fails for good counts as no answer and the photo goes on
ANSWER = (2000, 3500)  # output tokens at most
PREVIEWS = 4
WIDE = 1200  # pixels of the photo's shorter side; in smaller photos the object itself often lies or leans, which no height of the camera explains
LOWEST = 0.5  # height by width; what is flatter has its own question (lean.py)
DROP, WHOLE, EVEN = 7, 22, 12  # degrees taken off the height, as low photos look steeper beside the model than they are; evenly less over the EVEN degrees before WHOLE, nothing from there on
SPLIT = 20  # degrees: answers further apart than this are no lean
LEAST, MOST = 3, 38  # a smaller lean is none
SIDE = 768
STEP, COUNT, COLUMNS, TILE = 5, 12, 4, 256
FILLS = (0.6, 1.6)  # the leaned object fills this much of what it filled before, in every view
SYSTEM = "You work out where the camera of a product photo stood and answer in the JSON format asked for."
ALONE = (
    "From how high was this photo taken? Give the angle in degrees between the line from the camera to the object and the level ground the object stands on: "
    "0 = the camera is as high as the object and a flat top is only a line, 90 = it looks straight down, below 0 = it looks up and undersides show.\n"
    "Take the angle from shapes in the picture, not from what such photos usually look like. A round rim, wheel or plate that lies level appears as an ellipse: its height divided by its width is the sine of the angle. "
    "A level square top appears shorter from front to back by the same factor. On the ground, look how far the back feet or the back edge of the base stand above the front ones. "
    "Parts that slope by themselves, such as roofs, prove nothing.\n"
    "Give up to three such clues with the numbers you read, then the angle and the lowest and highest angle you hold possible.")
BESIDE = (
    "The first image is a photo. The second is a sheet with twelve pictures of a 3D model of the same object. In picture 1 the camera is level with the object; from picture to picture it climbs by 5 degrees, up to 55 degrees above in picture 12.\n"
    "Which picture looks down on the object as steeply as the photo does? Compare only what the height of the camera changes: how far level rims, tops, floors, steps and wheels open up, how far the back edge of the base stands above its front edge, "
    "how much of the top or of an underside shows, how much upright parts are shortened. Ignore colours, materials, faults of the model, its size in the picture, and whether it is turned a little to the left or right.\n"
    "Give up to three such clues: what the photo shows and between which two pictures the model shows the same. Then name the best picture (a value between two pictures such as 4.5 is allowed) and the lowest and the highest picture you hold possible.")


def held() -> float:
    """Credits both questions cost at most, their text priced as dense as code."""
    return sum(exact_case("gpt-6.2-sol", 3 * (len(SYSTEM) + len(text)) // 2, images, most)
               for text, images, most in ((ALONE, 1, ANSWER[0]), (BESIDE, 2, ANSWER[1])))


def wide(photo: bytes) -> bool:
    """Whether the photo is large enough for the questions."""
    with Image.open(io.BytesIO(photo)) as image:
        return min(image.size) >= WIDE


def chosen(photo: bytes) -> bool:
    """Whether the picker decides about the lean of this photo."""
    return ACTIVE and SMALL and not wide(photo)


def hold(pipeline) -> None:
    """Keeps the money for both questions back wherever the pipeline prices an edit; step() gives it free again."""
    if ACTIVE and (SMALL or wide(pipeline.image)):
        before, both = pipeline.lean_held, held()
        later = lambda: getattr(pipeline, "small_hold", 0.0) + getattr(pipeline, "last_money", 0.0)  # what cheap last edits still need
        pipeline.lean_held = lambda: max(before(), later() + both)


def _box(tile: np.ndarray) -> tuple[int, int] | None:
    ys, xs = np.nonzero((tile < 245).any(-1))
    return (int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1)) if ys.size else None


def stands(sheet: bytes) -> bool:
    """Whether the object is neither flat nor thin, by its pictures from the front and from the side."""
    with Image.open(io.BytesIO(sheet)) as image:
        if image.size != (512, 256):
            return False
        pair = np.asarray(lean._visible(image))
    boxes = [_box(pair[:, i * 256:(i + 1) * 256]) for i in range(2)]
    if None in boxes:
        return False
    wide, narrow = max(b[1] for b in boxes), min(b[1] for b in boxes)
    return narrow >= lean.THIN * wide and max(b[0] for b in boxes) >= LOWEST * wide


def _url(image: Image.Image) -> dict:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return {"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"), "detail": "high"}


def numbered(grid: bytes) -> Image.Image:
    """The twelve pictures in rows of four, each with its number."""
    with Image.open(io.BytesIO(grid)) as image:
        raw = lean._visible(image)
    across = raw.size[0] // TILE
    if raw.size[0] % TILE or raw.size[1] % TILE or across * (raw.size[1] // TILE) < COUNT:
        raise ValueError("wrong sheet dimensions")
    sheet = Image.new("RGB", (COLUMNS * TILE, -(-COUNT // COLUMNS) * TILE), "white")
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default(26)
    for k in range(COUNT):
        left, top = (k % across) * TILE, (k // across) * TILE
        x, y = (k % COLUMNS) * TILE, (k // COLUMNS) * TILE
        sheet.paste(raw.crop((left, top, left + TILE, top + TILE)), (x, y))
        draw.rectangle((x, y, x + TILE - 1, y + TILE - 1), outline=(170, 170, 170))
        draw.text((x + 6, y + 3), str(k + 1), fill=(200, 0, 0), font=font)
    return sheet


def _schema(name: str, value: str) -> dict:
    number = {"type": "number"}
    return {"format": {"type": "json_schema", "name": name, "strict": True, "schema": {
        "type": "object", "additionalProperties": False, "required": ["clues", value, "lowest", "highest"],
        "properties": {"clues": {"type": "array", "items": {"type": "string"}}, value: number, "lowest": number, "highest": number}}}}


def questions(photo: bytes, sheet: Image.Image) -> list[tuple]:
    """Text, pictures and form of answer of both questions."""
    with Image.open(io.BytesIO(photo)) as image:
        target = image.convert("RGB")
    target.thumbnail((SIDE, SIDE))
    shown = _url(target)
    return [([{"type": "input_text", "text": ALONE}, shown], _schema("camera_height", "angle")),
            ([{"type": "input_text", "text": BESIDE}, shown, _url(sheet)], _schema("same_height", "picture"))]


def _value(reply: str, name: str, least: float, most: float) -> float | None:
    data = json.loads(reply)
    low, seen, high = (data[k] for k in ("lowest", name, "highest"))
    if any(type(v) not in (int, float) for v in (low, seen, high)) or not low <= seen <= high or not least <= seen <= most:
        return None
    return float(seen)


def degrees(alone: str, beside: str) -> int:
    """The lean in whole degrees by both answers, 0 for none."""
    camera, picture = _value(alone, "angle", -90, 90), _value(beside, "picture", 1, COUNT)
    if camera is None or picture is None:
        return 0
    seen = (picture - 1) * STEP
    if abs(camera - seen) > SPLIT:
        return 0
    height = (camera + seen) / 2
    goal = min(MOST, height - DROP * min(1, max(0, (WHOLE - height) / EVEN)))
    return round(goal) if goal >= LEAST else 0


def leaned(source: str, angle: int) -> str | None:
    """The finished module leaned by so many degrees, None when its last lines are not the known ones or it is leaned already."""
    base = lean.at_angle(source, 15)
    line = "root.rotation.x = 15 * Math.PI / 180;"
    at = base.rfind(line) if base else -1
    return base[:at] + f"root.rotation.x = {int(angle)} * Math.PI / 180;" + base[at + len(line):] if at >= 0 else None


def _filled(sheet: bytes) -> list[int]:
    with Image.open(io.BytesIO(sheet)) as image:
        pixels = np.asarray(lean._visible(image))
    half = pixels.shape[0] // 2
    return [int((pixels[y:y + half, x:x + half] < 245).any(-1).sum()) for y in (0, half) for x in (0, half)]


def step(pipeline, source: str | None, image: bytes) -> str | None:
    """The finished module leaned like the photo, or as it was."""
    if not ACTIVE or not (SMALL or wide(image)):
        return source
    from dataclasses import replace

    from . import pipeline as own
    pipeline.lean_held = lambda: 0.0  # the last step: nothing else has to be paid any more
    pipeline.budget.safety = min(pipeline.budget.safety, own.CLOSE_ROOM)
    renderer = pipeline.renderer
    try:
        level = lean.at_angle(source, 0) if source else None
        if level is None or renderer.by_view or renderer.over(PREVIEWS - 1):
            return source
        if not stands(renderer.render(level, own.LEAN_SIZE_VIEW)):
            return source
        climb = replace(own.FRONT_JUDGE, thetas=(0,) * COUNT, phis=tuple(-STEP * k for k in range(COUNT)), img_size=TILE)
        sheet = numbered(renderer.render(level, climb))
        asks = [own.Call(number, own.SOL, SYSTEM, content, "high", most, text=form)
                for number, most, (content, form) in zip(IDS, ANSWER, questions(image, sheet), strict=True)]
        if not pipeline.budget.allows([pipeline.lean_held(), *(pipeline.worst(ask, ask.max_output_tokens) for ask in asks)]):
            return source
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="miner404") as pool:
            replies = pipeline.run_stage(pool, asks)
        if any(reply is None or reply.status != "completed" for reply in replies):
            return source
        angle = degrees(*(reply.output_text for reply in replies))
        after = leaned(source, angle) if angle else None
        if after is None:
            return source
        upright, now = renderer.render(source, own.FRONT_JUDGE), renderer.render(after, own.FRONT_JUDGE)
        lean.check_sheet(now, own.FRONT_JUDGE.img_size)
        if any(not FILLS[0] * a <= b <= FILLS[1] * a for a, b in zip(_filled(upright), _filled(now), strict=True)):
            return source
        if chosen(image) and (pipeline.compared(own.judge_shots(upright), own.judge_shots(now)) or 0) <= 0:
            return source  # no word, or one against it
        return after
    except (own.APIConnectionError, own.CallFailed, own.WitnessError, own.ExchangePending, own.RenderUnavailable, own.picker.PickerError, *own._TD_TRANSPORT):
        raise
    except Exception as error:
        if isinstance(error, MemoryError) or isinstance(error, OSError) and "memory" in str(error).lower() or "start new thread" in str(error):
            raise  # the machine was short of something: the photo starts again
        return source
