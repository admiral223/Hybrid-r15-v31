"""Leans a standing object toward the viewer as far as the camera of the photo looks down on it.

Two short questions: the height of the camera from the photo alone, and from the photo beside the finished model drawn from
twelve heights. The first may be asked before the draft (low()), with a third one for the side the photo was taken from, and
the draft then knows whether it shows a corner from low down; none is asked twice. An answer that is missing or out of form leaves the model as it is."""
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
IDS = (29963, 29964, 29965)  # above LINE_REPAIR_OFFSET: a call that fails for good counts as no answer and the photo goes on
ANSWER = (2000, 3500, 2000)  # output tokens at most
PREVIEWS = 4
WIDE = 1200  # pixels of the photo's shorter side; in smaller photos the object itself often lies or leans, which no height of the camera explains
LOWEST = 0.5  # height by width; what is flatter has its own question (lean.py)
DROP, WHOLE, EVEN = 7, 22, 12  # degrees taken off the height, as low photos look steeper beside the model than they are; evenly less over the EVEN degrees before WHOLE, nothing from there on
SPLIT = 20  # degrees: answers further apart than this are no lean
LOW = 18  # degrees, as the photo question answers them: a photo from higher up than this shows the object from above, and it stays square
CORNER = 35  # degrees, as the answers give them: a photo from less far to the side than this shows the object from its front, and it stays square
LEAST, MOST = 3, 38  # a smaller lean is none
FROM = 20  # degrees, mean of both answers: a photo from lower down gets no lean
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
ASIDE = (
    "From how far to the side was this photo taken? Take the side of the object that is seen best, its front if it has one, and look at everything from above: 0 = the camera stands straight in front of that side and no other side shows, "
    "45 = it looks at the corner, so that this side and the next one are turned away equally. Give the angle in degrees between the direction that side points to and the direction to the camera, always as a plus number, whether the camera stands left or right of it.\n"
    "Take the angle from shapes in the picture, not from what such photos usually look like. Of a box-shaped object the well-seen side appears shortened by the cosine of the angle and the next one by its sine: compare both with the lengths you would expect. "
    "A round dial, rim or wheel on that side appears as an upright ellipse: its width divided by its height is the cosine of the angle. For a person, an animal or armour look how far the middle line of chest and face lies from the middle of the outline. "
    "An object that is round from all sides, such as a bottle or a fruit, gets 0 unless something on it points to one side.\n"
    "Give up to three such clues with the numbers you read, then the angle and the lowest and highest angle you hold possible.")
BESIDE = (
    "The first image is a photo. The second is a sheet with twelve pictures of a 3D model of the same object. In picture 1 the camera is level with the object; from picture to picture it climbs by 5 degrees, up to 55 degrees above in picture 12.\n"
    "Which picture looks down on the object as steeply as the photo does? Compare only what the height of the camera changes: how far level rims, tops, floors, steps and wheels open up, how far the back edge of the base stands above its front edge, "
    "how much of the top or of an underside shows, how much upright parts are shortened. Ignore colours, materials, faults of the model, its size in the picture, and whether it is turned a little to the left or right.\n"
    "Give up to three such clues: what the photo shows and between which two pictures the model shows the same. Then name the best picture (a value between two pictures such as 4.5 is allowed) and the lowest and the highest picture you hold possible.")


def held() -> tuple[float, ...]:
    """Credits either question of the lean costs at most, its text priced as dense as code."""
    return tuple(exact_case("gpt-6.2-sol", 3 * (len(SYSTEM) + len(text)) // 2, images, most)
                 for text, images, most in ((ALONE, 1, ANSWER[0]), (BESIDE, 2, ANSWER[1])))


def wide(photo: bytes) -> bool:
    """Whether the photo is large enough for the questions."""
    with Image.open(io.BytesIO(photo)) as image:
        return min(image.size) >= WIDE


def hold(pipeline) -> None:
    """Keeps the money for both questions back wherever the pipeline prices an edit, less what was asked before the draft; step() gives it free again."""
    pipeline.camera_asked, pipeline.camera, pipeline.camera_paid = False, None, 0.0
    if ACTIVE and wide(pipeline.image):
        before, (first, second) = pipeline.lean_held, held()
        later = lambda: getattr(pipeline, "small_hold", 0.0) + getattr(pipeline, "last_money", 0.0)  # what cheap last edits still need
        pipeline.lean_held = lambda: max(before(), later() + max(first - pipeline.camera_paid, 0.0) + second)


def low(pipeline, pool) -> bool:
    """Before the draft: whether the photo was taken from low down and, asked only then, from a corner. No clear height = no; no clear side = yes."""
    if not wide(pipeline.image):
        return False
    from . import pipeline as own
    before, seen = pipeline.budget.credits, False
    pipeline.camera_asked = True
    try:
        content, form = questions(pipeline.image)[0]
        reply = pipeline.run_stage(pool, [own.Call(IDS[0], own.SOL, SYSTEM, content, "high", ANSWER[0], text=form)])[0]
        pipeline.camera_paid = pipeline.budget.credits - before
        if reply is None or reply.status != "completed":
            return False
        pipeline.camera = reply.output_text
        camera = _value(pipeline.camera, "angle", -90, 90)
        if camera is None or camera > LOW:
            return False
        seen = True
        reply = pipeline.run_stage(pool, [own.Call(IDS[2], own.SOL, SYSTEM, [{"type": "input_text", "text": ASIDE}, content[1]], "high", ANSWER[2],
                                                   text=_schema("camera_side", "angle"))])[0]
        pipeline.camera_paid = pipeline.budget.credits - before
        return reply is None or reply.status != "completed" or not front(reply.output_text)
    except (own.APIConnectionError, own.CallFailed, own.WitnessError, own.ExchangePending, own.RenderUnavailable, *own._TD_TRANSPORT):
        raise
    except Exception as error:
        if _short(error):
            raise  # the machine was short of something: the photo starts again
        return seen


def front(reply: str) -> bool:
    """Whether the answer says that the photo was taken from the front or from a little to the side. An answer out of form says nothing."""
    try:
        side = _value(reply, "angle", 0, 90)
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
    return side is not None and side < CORNER


def _short(error: Exception) -> bool:
    return isinstance(error, MemoryError) or isinstance(error, OSError) and "memory" in str(error).lower() or "start new thread" in str(error)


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


def questions(photo: bytes, sheet: Image.Image | None = None) -> list[tuple]:
    """Text, pictures and form of answer of both questions, of the first alone without a sheet."""
    with Image.open(io.BytesIO(photo)) as image:
        target = image.convert("RGB")
    target.thumbnail((SIDE, SIDE))
    shown = _url(target)
    alone = ([{"type": "input_text", "text": ALONE}, shown], _schema("camera_height", "angle"))
    if sheet is None:
        return [alone]
    return [alone, ([{"type": "input_text", "text": BESIDE}, shown, _url(sheet)], _schema("same_height", "picture"))]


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
    height = (camera + seen) / 2
    if abs(camera - seen) > SPLIT or height < FROM:
        return 0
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
    known = getattr(pipeline, "camera_asked", False)  # the first question was asked before the draft
    if not ACTIVE or not wide(image) or known and pipeline.camera is None:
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
                for number, most, (content, form) in zip(IDS[:2], ANSWER[:2], questions(image, sheet), strict=True)][known:]
        if not pipeline.budget.allows([pipeline.lean_held(), *(pipeline.worst(ask, ask.max_output_tokens) for ask in asks)]):
            return source
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="miner404") as pool:
            replies = pipeline.run_stage(pool, asks)
        if any(reply is None or reply.status != "completed" for reply in replies):
            return source
        angle = degrees(*([pipeline.camera] if known else []), *(reply.output_text for reply in replies))
        after = leaned(source, angle) if angle else None
        if after is None:
            return source
        upright, now = renderer.render(source, own.FRONT_JUDGE), renderer.render(after, own.FRONT_JUDGE)
        lean.check_sheet(now, own.FRONT_JUDGE.img_size)
        if any(not FILLS[0] * a <= b <= FILLS[1] * a for a, b in zip(_filled(upright), _filled(now), strict=True)):
            return source
        return after
    except (own.APIConnectionError, own.CallFailed, own.WitnessError, own.ExchangePending, own.RenderUnavailable, *own._TD_TRANSPORT):
        raise
    except Exception as error:
        if _short(error):
            raise  # the machine was short of something: the photo starts again
        return source
