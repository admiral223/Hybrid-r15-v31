





from __future__ import annotations

import difflib
import hashlib
import io
import json
import math
import random
import re
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Any, Protocol, Unpack, cast

import numpy as np
from PIL import Image
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError
from openai.types.responses import Response, ResponseInputParam
from openai.types.responses.response_create_params import ResponseCreateParamsBase
from witness_client import ExchangePending, RenderOptions, RenderRejected, RenderUnavailable, WitnessError
try:
    import httpx as _td_httpx
    _TD_TRANSPORT: tuple[type[BaseException], ...] = (_td_httpx.TransportError, ConnectionError, TimeoutError)
except ImportError:
    _TD_TRANSPORT = (ConnectionError, TimeoutError)
TD_WAITS = (5, 10, 20)

from miner404 import picker  # one comparison, one set of weights in memory for both packages

from . import edit_text, lean, pitch_view, geometry, angle, geocost, measure_own, patch, photo, prompts, texcost
from . import height, layout
from .codefix import fix_module
from .powfix import fix_unary_pow
from .budget import (CALL_LIMIT, CHARS_PER_TOKEN, CLOSE_ROOM, CREDIT_LIMIT, LOW_BUDGET, PRICING, RESERVE_OUTPUT, SAFETY, Budget, call_credits,
                     exact_case, worst_case)
from .fallback import TEMPLATE, fallback_module
from .images import data_url, object_closeup, object_quarters, object_square, photo_background, side_by_side, png_data_url, to_jpeg, view_sheet, zoomed_views
from .stretch import stretches_by_edits, stretches_whole_object
from . import lenient

SOL = "gpt-6.2-sol"
ASTRA = "gpt-6-astra"
SELECT_EFFORT = "medium"
GATE_EFFORT = "high"
GATE_MAX_OUTPUT = 16384
GENERATE_MAX_OUTPUT = 32768
SELECT_MAX_OUTPUT = 8192
GARBAGE_PENALTY = 2.0
ASTRA_MAX_OUTPUT = 22000
EFFORT_MAX_OUTPUT = {"xhigh": 44000, "max": 64000}
WALL_CAP = 46000


WALL_RESEND_OFFSET = 7000
GRID_WEIGHT = 0.25
PARENT_MARGIN = 0.25
JOIN_ATTEMPTS = 6
RENDER_WAITS = (5, 10, 20, 30)
BALL_WAITS = (5, 10, 20, 40, 60, 60)  # for a renderer that is down
RENDER_GATEWAY_WAITS = (5, 10, 15, 20)
RENDER_THROTTLE_RETRIES = 60
SLOW_PREVIEWS = 6  # different previews of one photo that may end without a picture; after that nothing new is drawn
CHAIN_ROOM = 18
LATE_TRIES = 24  # renders that look for the line edits of a rejected reply that do work
OPTIONAL_ROOM = 6
DRAFT_ID = 1
OPENING_ID = 2  # the draft of a plan that has a usual plan behind it
REDRAFT_ID = 50
REWRITE_BASE = 100
REPAIR_OFFSET = 5000
LINE_REPAIR_OFFSET = 20000
LINE_REPAIR_EFFORT = "medium"
LINE_REPAIR_MAX_OUTPUT = 4000
LINE_REPAIR_KEEPS = 0.97  # share of the module's length that has to be left after its line edits
SLIPS = {"PARSE_ERROR", "IDENTIFIER_NOT_ALLOWED", "EXECUTION_THREW"}  # syntax, names declared twice or never, errors of a run
SELECT_ID = 9000
FINAL_SELECT_ID = 9800
TEXT_READ_ID = 9985
TEXT_CHECK_ID = 9984
FACE_ON_ID = 9960
FO_FLAT = 0.21
FO_STAND = 0.5
FO_PHOTO = 0.6
CHECK_ID = 9950
CRITIQUE_ID = 9400
JUDGE_DRAW = 0.7
PICK_LEVEL = 0  # a new version stays in from this word of the picker on
PHOTO_ONCE = True  # a large edit gets the photo beside its first view only; it has the whole photo as a picture of its own
HIGH_ONLY = False  # a later edit by LATE only where the money allows high effort; medium effort is left out
SAME_SIZE = (0.7, 1.5)  # the picker's yes counts, and an edit without a check stays in, when the object fills this much of what it filled before, in every close-up
PICK_ALONE = 2  # from this edit by LATE on (0 = the first) no check is paid: hardly an edit follows that could read its notes
CHECK_SEVERITY = 5
GATE_ANGLES = ("slightly left of the front", "slightly right of the front", "the front, from slightly below",
               "the front, from slightly above")
FOUR_VIEW_MODEL = "gpt-6.1-terra"
JUDGE_DRAW_FOUR = 0.25
TAIL_MAX_OUTPUT = 20000
TAIL_ASK_MAX_OUTPUT = 2000
TAIL_KEEP_CALLS = 2
VERTEX_LIMIT = 250000
VERTEX_GOAL = 240000
VERTEX_EFFORT = "high"
SPEED_REPAIR_ID = 9770
SPEED_HINTS = 4
SPEED_FALLBACKS = 24
WALK_RENDERS = 4
LUNA = "gpt-6-luna"
LAST_ID = 9710  # the cheap last edits of the finished module
LAST_CAP = {LUNA: 22000, "gpt-6.1-terra": 6000}  # their output caps, thinking included
LAST_TRIES = 4  # an edit that does not draw is tried again without its largest blocks
LAST_ROOM, CHOICE_ROOM = 8, 6  # previews that must be left before the last edits and before one more version; the lean after them needs four
LAST_SLOW = SLOW_PREVIEWS - 4  # the last edits are left out after more slow previews than this: one slow version takes two, two stay in reserve
_HOOKS = re.compile(r"onBefore(?:Render|Compile|Shadow)|onAfter(?:Render|Shadow)|\bSprite|ShaderMaterial|\.lookAt\s*\(\s*camera")
LAST_WIDE = 1200  # pixels of the longer side from which on a photo gets the last edits of a large one

GATE_LOW_MAX_OUTPUT = 2048


SIZED_EXTRA = {"high": 8000, "xhigh": 20000, "max": 30000}
PATCH_HELD = {"high": 9000, "xhigh": 26000, "max": 26000}
LATE_STEPS = (16, 15, 14, 13, 12, 11, 10, 9, 8)
MID_STEPS = (7, 6, 5, 4)
EARLY_STEPS = (3, 2, 1)
ASTRA_STEPS = (6, 4, 1)













ASTRA62 = "gpt-6.2-astra"
LATE = "gpt-6.3-astra"
RECORDED_FAILURES = ("Recorded witness capture failed", "Unusable provider response")
LATE_FIRST = 5  # the step from which on a plan edits with LATE, unless the plan says otherwise
LATE_LOSSES = 2  # edits by LATE of one photo that may get lost before the full schedule takes over
OTHER_LOSSES = 1  # stages of a photo with a working module that may go on without a call refused by a model that has not answered yet;
# more point to the account. A model that has answered refuses the request, not the account
LATE_THINKING = 5500
LATE_NEED = 11500
LARGE_PHOTO = 1200  # pixels of the longer side from which the first draft thinks longer; 0 = every photo
SHORT_NEED = 7000  # output tokens from which on a later edit by LATE still gets high effort (plan.short_late)
LIGHT_NEED = 3500
DENSE_CODE = 2.0  # characters per token of the densest code
EMPTY_VIEW = 140  # a front close-up, 256 x 256, with no more pixels of an object than this shows nothing; thin objects take up ten times as many
LATE_ASK = 1024
LA_CAP = 8000
P12_EFFORT = "high"
P12_STEP = -1
P12_MAX_OUTPUT = 6000
P12_MIN_OUTPUT = 2000
P12_ASK_MAX_OUTPUT = GATE_LOW_MAX_OUTPUT

TC_FLOOR = 20000
TC_FLOOR_PATCH = 10000
P12_ROOM = 5000
P12_CHARS_PER_TOKEN = 2.5
P12_TOKENS_PER_IMAGE = 1500

LEAN_ID = 9962
LEAN_MAX_OUTPUT = 4096
LEAN_MIN_OUTPUT = LEAN_MAX_OUTPUT // 2
LEAN_HELD_IMAGES = 1 + len(lean.ANGLES)
LEVEL_VIEW = RenderOptions(thetas=(0,), phis=(0,), img_size=384, gap=0, bg_color="ffffff", lighting="neutral")

FRONT_JUDGE = RenderOptions(thetas=(30, 330, 0, 0), phis=(0, 0, 15, -30), img_size=1024, gap=0, bg_color="ffffff",
                            lighting="neutral")
LEAN_VIEW = replace(FRONT_JUDGE, img_size=512)
LEAN_SIZE_VIEW = RenderOptions(thetas=(0, 90), phis=(0, 0), img_size=256, cam_radius=80.0, cam_fov_deg=0.93, gap=0, bg_color="ffffff",
                               lighting="neutral")
GRID_VIEW = RenderOptions(lighting="neutral")

WRAPPER = """
function __drawCalls404(root) {
  let count = 0;
  root.traverse(function (node) { if (node.isMesh || node.isLine || node.isPoints) count += 1; });
  return count;
}

function __mergeByMaterial404(THREE, root) {
  root.updateMatrixWorld(true);
  const byMaterial = new Map();
  const groups = [];
  root.traverse(function (node) {
    if (!node.isMesh || node.isInstancedMesh || !node.visible || node.children.length || Array.isArray(node.material)) return;
    const geometry = node.geometry;
    if (!geometry || !geometry.attributes.position) return;
    if (geometry.morphAttributes && Object.keys(geometry.morphAttributes).length) return;
    const names = Object.keys(geometry.attributes).sort();
    const key = names.map(function (n) { return n + ':' + geometry.attributes[n].itemSize; }).join(',');
    if (!byMaterial.has(node.material)) byMaterial.set(node.material, new Map());
    const byLayout = byMaterial.get(node.material);
    if (!byLayout.has(key)) { const group = { names: names, meshes: [] }; byLayout.set(key, group); groups.push(group); }
    byLayout.get(key).meshes.push(node);
  });
  const vector = new THREE.Vector3();
  const normalMatrix = new THREE.Matrix3();
  const merged = [];
  for (const group of groups) {
    const meshes = group.meshes;
    if (meshes.length < 2) continue;
    let vertexCount = 0;
    let indexCount = 0;
    for (const mesh of meshes) {
      const geometry = mesh.geometry;
      vertexCount += geometry.attributes.position.count;
      indexCount += geometry.index ? geometry.index.count : geometry.attributes.position.count;
    }
    const arrays = {};
    for (const name of group.names) arrays[name] = new Float32Array(vertexCount * meshes[0].geometry.attributes[name].itemSize);
    const index = vertexCount > 65535 ? new Uint32Array(indexCount) : new Uint16Array(indexCount);
    let vertexOffset = 0;
    let indexOffset = 0;
    for (const mesh of meshes) {
      const geometry = mesh.geometry;
      const matrix = mesh.matrixWorld;
      normalMatrix.getNormalMatrix(matrix);
      const count = geometry.attributes.position.count;
      for (const name of group.names) {
        const attribute = geometry.attributes[name];
        const size = attribute.itemSize;
        const out = arrays[name];
        for (let i = 0; i < count; i++) {
          const base = (vertexOffset + i) * size;
          if (name === 'position' || name === 'normal') {
            vector.fromBufferAttribute(attribute, i);
            if (name === 'position') vector.applyMatrix4(matrix); else vector.applyNormalMatrix(normalMatrix);
            out[base] = vector.x; out[base + 1] = vector.y; out[base + 2] = vector.z;
          } else {
            out[base] = attribute.getX(i);
            if (size > 1) out[base + 1] = attribute.getY(i);
            if (size > 2) out[base + 2] = attribute.getZ(i);
            if (size > 3) out[base + 3] = attribute.getW(i);
          }
        }
      }
      const flip = matrix.determinant() < 0;
      const triangles = geometry.index ? geometry.index.count : count;
      for (let i = 0; i < triangles; i++) {
        const source = flip ? i - (i % 3) + [0, 2, 1][i % 3] : i;
        index[indexOffset + i] = (geometry.index ? geometry.index.getX(source) : source) + vertexOffset;
      }
      vertexOffset += count;
      indexOffset += triangles;
    }
    const combined = new THREE.BufferGeometry();
    for (const name of group.names) {
      combined.setAttribute(name, new THREE.BufferAttribute(arrays[name], meshes[0].geometry.attributes[name].itemSize));
    }
    combined.setIndex(new THREE.BufferAttribute(index, 1));
    for (const mesh of meshes) mesh.parent.remove(mesh);
    merged.push(new THREE.Mesh(combined, meshes[0].material));
  }
  for (const mesh of merged) root.add(mesh);
}

function __finite404(THREE, root) {
  const whole404 = function (part) { return part.toArray().slice(0, 4).every(function (v) { return typeof v !== 'number' || Number.isFinite(v); }); };
  root.traverse(function (node) {
    if (!whole404(node.position)) node.position.set(0, 0, 0);
    if (!whole404(node.quaternion)) node.quaternion.identity();
    if (!whole404(node.scale)) node.scale.set(1, 1, 1);
    const geometry = node.geometry;
    let position = geometry && geometry.attributes && geometry.attributes.position;
    if (!position) return;
    if (position.itemSize < 3) {
      const wide = new THREE.BufferAttribute(new Float32Array(3 * position.count), 3);
      for (let i = 0; i < position.count; i++) wide.setXYZ(i, position.getX(i), position.itemSize > 1 ? position.getY(i) : 0, 0);
      geometry.setAttribute('position', wide);
      geometry.boundingBox = null;
      geometry.boundingSphere = null;
      position = wide;
    }
    const valid = function (i) { return Number.isFinite(position.getX(i) + position.getY(i) + position.getZ(i)); };
    let good = -1;
    let bad = 0;
    for (let i = 0; i < position.count; i++) {
      if (!valid(i)) bad += 1; else if (good < 0) good = i;
    }
    if (bad) {
      const index = geometry.index;
      const corners = index ? index.count : position.count;
      const corner = function (k) { return index ? index.getX(k) : k; };
      const x = good < 0 ? 0 : position.getX(good);
      const y = good < 0 ? 0 : position.getY(good);
      const z = good < 0 ? 0 : position.getZ(good);
      const folded = [];
      if (node.isMesh) for (let k = 0; k + 2 < corners; k += 3) {
        if (!valid(corner(k)) || !valid(corner(k + 1)) || !valid(corner(k + 2))) folded.push(k, k + 1, k + 2);
      }
      for (const k of folded) if (index) index.setX(k, Math.max(good, 0)); else position.setXYZ(k, x, y, z);
      for (let i = 0; i < position.count; i++) if (!valid(i)) position.setXYZ(i, x, y, z);
      position.needsUpdate = true;
      if (index) index.needsUpdate = true;
      geometry.boundingBox = null;
      geometry.boundingSphere = null;
    }
    if (!node.isInstancedMesh) return;
    const places = node.instanceMatrix.array;
    const whole = function (i) {
      let sum = 0;
      for (let j = 0; j < 16; j++) sum += places[16 * i + j];
      return Number.isFinite(sum);
    };
    const lost = [];
    let first = -1;
    for (let i = 0; i < node.count; i++) {
      if (!whole(i)) lost.push(i); else if (first < 0) first = i;
    }
    if (!lost.length) return;
    for (const i of lost) for (let j = 0; j < 16; j++) {
      places[16 * i + j] = j === 15 ? 1 : j > 11 && first >= 0 ? places[16 * first + j] : 0;
    }
    node.instanceMatrix.needsUpdate = true;
    node.boundingBox = null;
    node.boundingSphere = null;
  });
}

function __vertices404(root) {
  let count = 0;
  root.traverse(function (node) {
    if ((node.isMesh || node.isLine || node.isPoints) && node.geometry && node.geometry.attributes && node.geometry.attributes.position) {
      count += node.geometry.attributes.position.count;
    }
  });
  return count;
}

function __like404(array, size) {
  return array instanceof Float32Array ? new Float32Array(size)
    : array instanceof Uint16Array ? new Uint16Array(size)
    : array instanceof Uint32Array ? new Uint32Array(size)
    : array instanceof Uint8Array ? new Uint8Array(size)
    : array instanceof Int8Array ? new Int8Array(size)
    : array instanceof Int16Array ? new Int16Array(size)
    : array instanceof Int32Array ? new Int32Array(size)
    : array instanceof Uint8ClampedArray ? new Uint8ClampedArray(size)
    : array instanceof Float64Array ? new Float64Array(size) : null;
}

function __weld404(THREE, root) {
  const bits = new Float32Array(1);
  const word = new Uint32Array(bits.buffer);
  const done = new Set();
  root.traverse(function (node) {
    if (!(node.isMesh || node.isLine || node.isPoints)) return;
    const geometry = node.geometry;
    if (!geometry || !geometry.attributes || !geometry.attributes.position || done.has(geometry)) return;
    done.add(geometry);
    if (geometry.morphAttributes && Object.keys(geometry.morphAttributes).length) return;
    const count = geometry.attributes.position.count;
    const parts = [];
    for (const name of Object.keys(geometry.attributes)) {
      const attribute = geometry.attributes[name];
      const shared = attribute.isInterleavedBufferAttribute ? attribute.data : null;
      const array = shared ? shared.array : attribute.array;
      const size = attribute.itemSize;
      if (attribute.count !== count || !__like404(array, 0) || !(size >= 1)) return;
      parts.push({ name: name, attribute: attribute, array: array, size: size,
        stride: shared ? shared.stride : size, offset: shared ? attribute.offset : 0 });
    }
    const old = geometry.index ? geometry.index.array : null;
    const length = old ? geometry.index.count : count;
    if (old) for (let j = 0; j < length; j++) if (!(old[j] < count)) return;
    let capacity = 16;
    while (capacity < count * 2) capacity *= 2;
    const mask = capacity - 1;
    const table = new Int32Array(capacity).fill(-1);
    const keep = new Uint32Array(count);
    const remap = new Uint32Array(count);
    let unique = 0;
    for (let i = 0; i < count; i++) {
      let h = 0x2545f491;
      for (const part of parts) {
        const base = i * part.stride + part.offset;
        for (let k = 0; k < part.size; k++) {
          bits[0] = part.array[base + k] + 0;
          h = Math.imul(h ^ word[0], 0x9e3779b1);
          h ^= h >>> 15;
        }
      }
      h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
      h ^= h >>> 13;
      let slot = h & mask;
      for (;;) {
        const found = table[slot];
        if (found < 0) {
          table[slot] = unique;
          keep[unique] = i;
          remap[i] = unique;
          unique += 1;
          break;
        }
        const first = keep[found];
        let same = true;
        for (const part of parts) {
          const a = first * part.stride + part.offset;
          const b = i * part.stride + part.offset;
          for (let k = 0; k < part.size && same; k++) same = part.array[a + k] === part.array[b + k];
          if (!same) break;
        }
        if (same) { remap[i] = found; break; }
        slot = (slot + 1) & mask;
      }
    }
    if (unique === count) return;
    for (const part of parts) {
      const out = __like404(part.array, unique * part.size);
      for (let j = 0; j < unique; j++) {
        const from = keep[j] * part.stride + part.offset;
        for (let k = 0; k < part.size; k++) out[j * part.size + k] = part.array[from + k];
      }
      geometry.setAttribute(part.name, new THREE.BufferAttribute(out, part.size, part.attribute.normalized));
    }
    const index = unique > 65535 ? new Uint32Array(length) : new Uint16Array(length);
    for (let j = 0; j < length; j++) index[j] = remap[old ? old[j] : j];
    geometry.setIndex(new THREE.BufferAttribute(index, 1));
  });
}

function __textures404(root) {
  const found = new Map();
  root.traverse(function (node) {
    const materials = node.material ? [].concat(node.material) : [];
    for (const material of materials) {
      for (const key of Object.keys(material)) {
        const value = material[key];
        if (value && value.isDataTexture && value.image && value.image.data) {
          if (!found.has(value)) found.set(value, []);
          found.get(value).push([material, key]);
        }
      }
    }
  });
  return found;
}

function __shrinkTextures404(THREE, root, limit) {
  for (let pass = 0; pass < 8; pass++) {
    const found = __textures404(root);
    let total = 0;
    let largest = null;
    for (const texture of found.keys()) {
      total += texture.image.data.byteLength;
      if (!largest || texture.image.data.byteLength > largest.image.data.byteLength) largest = texture;
    }
    if (total <= limit || !largest || largest.image.width < 16 || largest.image.height < 16) return;
    const width = largest.image.width;
    const height = largest.image.height;
    const data = largest.image.data;
    const channels = Math.round(data.length / (width * height));
    const halfWidth = Math.floor(width / 2);
    const halfHeight = Math.floor(height / 2);
    const size = halfWidth * halfHeight * channels;
    const out = data instanceof Float32Array ? new Float32Array(size)
      : data instanceof Uint16Array ? new Uint16Array(size) : new Uint8Array(size);
    for (let y = 0; y < halfHeight; y++) {
      for (let x = 0; x < halfWidth; x++) {
        for (let c = 0; c < channels; c++) {
          const a = ((2 * y) * width + 2 * x) * channels + c;
          const b = a + channels;
          const d = a + width * channels;
          out[(y * halfWidth + x) * channels + c] = (data[a] + data[b] + data[d] + data[d + channels]) / 4;
        }
      }
    }
    const smaller = new THREE.DataTexture(out, halfWidth, halfHeight, largest.format, largest.type);
    smaller.wrapS = largest.wrapS;
    smaller.wrapT = largest.wrapT;
    smaller.magFilter = largest.magFilter;
    smaller.minFilter = largest.minFilter;
    smaller.generateMipmaps = largest.generateMipmaps;
    smaller.colorSpace = largest.colorSpace;
    smaller.flipY = largest.flipY;
    smaller.repeat.copy(largest.repeat);
    smaller.offset.copy(largest.offset);
    smaller.needsUpdate = true;
    for (const [material, key] of found.get(largest)) material[key] = smaller;
  }
}

export default function generate(THREE) {
  const root = new THREE.Group();
  root.add(__asset404(THREE));
  __finite404(THREE, root);
  if (__drawCalls404(root) > 200) __mergeByMaterial404(THREE, root);
  if (__vertices404(root) > 250000) __weld404(THREE, root);
  __shrinkTextures404(THREE, root, 4100000);
  const box = new THREE.Box3().setFromObject(root);
  const size = box.getSize(new THREE.Vector3());
  const extent = Math.max(size.x, size.y, size.z);
  if (extent > 0 && Number.isFinite(extent)) {
    const center = box.getCenter(new THREE.Vector3());
    const scale = 0.95 / extent;
    root.scale.setScalar(scale);
    root.position.set(-center.x * scale, -center.y * scale, -center.z * scale);
  }
  return root;
}
"""
_FIT = "  const box = new THREE.Box3().setFromObject(root);\n"


_TILT = """  const __low = new THREE.Box3().setFromObject(root, true).getSize(new THREE.Vector3());
  if (__low.y < 0.5 * Math.max(__low.x, __low.z) && Math.min(__low.x, __low.z) >= 0.25 * Math.max(__low.x, __low.z)) root.rotation.x = 15 * Math.PI / 180;
  if (root.rotation.x > 0 && __low.y < 0.2 * Math.max(__low.x, __low.z)) root.rotation.x = Math.max(root.rotation.x, 30 * Math.PI / 180);
"""


_EXPORT_LINE = "export default function generate(THREE) {\n"
_OUTLINE_FUNCTION = """
function __bake404(THREE, root) {
  root.updateMatrixWorld(true);
  let vertices = 0;
  root.traverse(function (node) {
    if (node.geometry && node.geometry.attributes.position && !node.isInstancedMesh) vertices += node.geometry.attributes.position.count;
  });
  if (vertices > 250000) return;
  const instance = new THREE.Matrix4();
  const offset = new THREE.Matrix4();
  const places = new Map();
  const reversed = function (geometry) {
    const count = geometry.index ? geometry.index.count : geometry.attributes.position.count;
    const order = new Uint32Array(count - (count % 3));
    for (let i = 0; i < order.length; i++) {
      const corner = i - (i % 3) + [0, 2, 1][i % 3];
      order[i] = geometry.index ? geometry.index.getX(corner) : corner;
    }
    geometry.setIndex(new THREE.BufferAttribute(order, 1));
    return geometry;
  };
  root.traverse(function (node) {
    const isShape = node.isMesh || node.isLine || node.isPoints;
    if (!isShape || !node.geometry || !node.geometry.attributes.position) return;
    const place = new THREE.Vector3().setFromMatrixPosition(node.matrixWorld);
    places.set(node, place);
    offset.makeTranslation(-place.x, -place.y, -place.z);
    if (node.isInstancedMesh) {
      for (let i = 0; i < node.count; i++) {
        node.getMatrixAt(i, instance);
        node.setMatrixAt(i, instance.premultiply(node.matrixWorld).premultiply(offset));
      }
      node.instanceMatrix.needsUpdate = true;
      node.boundingBox = null;
      node.boundingSphere = null;
      if (node.matrixWorld.determinant() < 0) node.geometry = reversed(node.geometry.clone());
      return;
    }
    let geometry = node.geometry.clone();
    geometry.applyMatrix4(node.matrixWorld);
    geometry.applyMatrix4(offset);
    if (node.isMesh && node.matrixWorld.determinant() < 0) geometry = reversed(geometry);
    node.geometry = geometry;
  });
  root.traverse(function (node) {
    const place = places.get(node);
    let up = new THREE.Vector3();
    for (let p = node.parent; p && p !== root.parent; p = p.parent) {
      const q = places.get(p);
      if (q) { up = q; break; }
    }
    if (place) node.position.copy(place).sub(up); else node.position.set(0, 0, 0);
    node.quaternion.identity();
    node.scale.set(1, 1, 1);
  });
  root.updateMatrixWorld(true);
}
"""
_BAKE_RESET = "    node.scale.set(1, 1, 1);\n  });\n  root.updateMatrixWorld(true);\n}\n"
_BAKE_RESET_FIXED = "    node.scale.set(1, 1, 1);\n    node.updateMatrix();\n  });\n  root.updateMatrixWorld(true);\n}\n"


def chain_wrapper(fill: float, outline_fit: bool = False) -> str:
    wrapper = WRAPPER.replace(_FIT, _TILT + _FIT, 1).replace("0.95 / extent", f"{fill} / extent", 1)
    if outline_fit:
        bake = _OUTLINE_FUNCTION.replace(_BAKE_RESET, _BAKE_RESET_FIXED, 1)
        wrapper = wrapper.replace(_FIT, "  __bake404(THREE, root);\n" + _FIT, 1).replace(_EXPORT_LINE, bake + "\n" + _EXPORT_LINE, 1)
    return wrapper


_WELD = "  if (__vertices404(root) > 250000) __weld404(THREE, root);\n"
# A module refused for its vertex count alone is tried once more in this form. A part whose stored normals are only its flat
# faces' own normals gets a flat-shaded material, which draws the same faces, and its corners are stored once; after that
# the corners that lie closer together than a small part of a picture point are joined, a little more freely each time, in
# every part that loses no visible surface by it (fine hair stays as it is)
_FLAT_FUNCTION = """
function __faceted404(THREE, geometry, least) {
  const position = geometry.attributes.position;
  const normal = geometry.attributes.normal;
  const index = geometry.index;
  const length = index ? index.count : position.count;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const n = new THREE.Vector3();
  const corner = [0, 0, 0];
  for (let i = 0; i + 2 < length; i += 3) {
    for (let k = 0; k < 3; k++) corner[k] = index ? index.getX(i + k) : i + k;
    a.fromBufferAttribute(position, corner[0]);
    b.fromBufferAttribute(position, corner[1]).sub(a);
    c.fromBufferAttribute(position, corner[2]).sub(a);
    b.cross(c);
    const area = b.length();
    if (!(area > least)) continue;
    b.multiplyScalar(1 / area);
    for (let k = 0; k < 3; k++) {
      n.fromBufferAttribute(normal, corner[k]);
      const size = n.length();
      if (!(size > 0) || !(n.dot(b) > 0.9995 * size)) return false;
    }
  }
  return true;
}

function __groups404(columns, count) {
  let capacity = 16;
  while (capacity < count * 2) capacity *= 2;
  const mask = capacity - 1;
  const table = new Int32Array(capacity).fill(-1);
  const first = new Uint32Array(count);
  const group = new Uint32Array(count);
  let unique = 0;
  for (let i = 0; i < count; i++) {
    let h = 0x2545f491;
    for (const column of columns) {
      h = Math.imul(h ^ (column[i] | 0), 0x9e3779b1);
      h ^= h >>> 15;
    }
    h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
    h ^= h >>> 13;
    let slot = h & mask;
    for (;;) {
      const found = table[slot];
      if (found < 0) {
        table[slot] = unique;
        first[unique] = i;
        group[i] = unique;
        unique += 1;
        break;
      }
      let same = true;
      for (const column of columns) if (column[first[found]] !== column[i]) { same = false; break; }
      if (same) { group[i] = found; break; }
      slot = (slot + 1) & mask;
    }
  }
  return { first: first, group: group };
}

function __corners404(THREE, geometry, steps) {
  const count = geometry.attributes.position.count;
  const parts = [];
  const columns = [];
  let places = null;
  for (const name of Object.keys(geometry.attributes)) {
    if (name === "normal" && !steps.normal) continue;
    const attribute = geometry.attributes[name];
    const shared = attribute.isInterleavedBufferAttribute ? attribute.data : null;
    const array = shared ? shared.array : attribute.array;
    if (attribute.count !== count || !__like404(array, 0) || !(steps[name] > 0)) return false;
    const stride = shared ? shared.stride : attribute.itemSize;
    const offset = shared ? attribute.offset : 0;
    parts.push({ name: name, attribute: attribute, array: array, size: attribute.itemSize, stride: stride, offset: offset });
    const own = [];
    for (let k = 0; k < attribute.itemSize; k++) {
      const column = new Float64Array(count);
      for (let i = 0; i < count; i++) {
        const value = attribute.getComponent(i, k);
        if (!Number.isFinite(value)) return false;
        column[i] = Math.round(value / steps[name]);
      }
      own.push(column);
      columns.push(column);
    }
    if (name === "position") places = __groups404(own, count);
  }
  const old = geometry.index ? geometry.index.array : null;
  const length = old ? geometry.index.count : count;
  if (old) for (let j = 0; j < length; j++) if (!(old[j] < count)) return false;
  const all = __groups404(columns, count);
  const slots = new Int32Array(count).fill(-1);
  const keep = [];
  const order = [];
  const p = new THREE.Vector3();
  const q = new THREE.Vector3();
  const r = new THREE.Vector3();
  let surface = 0;
  let lost = 0;
  for (let j = 0; j + 2 < length; j += 3) {
    const a = old ? old[j] : j;
    const b = old ? old[j + 1] : j + 1;
    const c = old ? old[j + 2] : j + 2;
    const gone = places.group[a] === places.group[b] || places.group[b] === places.group[c] || places.group[a] === places.group[c];
    if (steps.normal) {
      p.fromBufferAttribute(geometry.attributes.position, a);
      q.fromBufferAttribute(geometry.attributes.position, b).sub(p);
      r.fromBufferAttribute(geometry.attributes.position, c).sub(p);
      const size = q.cross(r).length();
      surface += size;
      if (gone) lost += size;
    }
    if (gone) continue;
    for (const corner of [a, b, c]) {
      const group = all.group[corner];
      if (slots[group] < 0) {
        slots[group] = keep.length;
        keep.push(all.first[group]);
      }
      order.push(slots[group]);
    }
  }
  const unique = keep.length;
  if (!(unique > 0) || !(unique < count) || lost > 0.002 * surface) return false;
  if (!steps.normal) geometry.deleteAttribute("normal");
  for (const part of parts) {
    const out = __like404(part.array, unique * part.size);
    for (let j = 0; j < unique; j++) {
      const vertex = part.name === "position" ? places.first[places.group[keep[j]]] : keep[j];
      const from = vertex * part.stride + part.offset;
      for (let k = 0; k < part.size; k++) out[j * part.size + k] = part.array[from + k];
    }
    geometry.setAttribute(part.name, new THREE.BufferAttribute(out, part.size, part.attribute.normalized));
  }
  geometry.clearGroups();
  geometry.setIndex(new THREE.BufferAttribute(unique > 65535 ? new Uint32Array(order) : new Uint16Array(order), 1));
  return true;
}

function __flat404(THREE, root) {
  const users = new Map();
  root.traverse(function (node) {
    if (!(node.isMesh || node.isLine || node.isPoints) || !node.geometry) return;
    if (!users.has(node.geometry)) users.set(node.geometry, []);
    users.get(node.geometry).push(node);
  });
  const parts = [];
  for (const [geometry, nodes] of users) {
    const attributes = geometry.attributes;
    if (!attributes || !attributes.position || !attributes.normal || attributes.tangent || attributes.position.count < 600) continue;
    if (geometry.morphAttributes && Object.keys(geometry.morphAttributes).length) continue;
    if (geometry.drawRange && (geometry.drawRange.start !== 0 || geometry.drawRange.count !== Infinity)) continue;
    const plain = nodes.every(function (node) {
      const material = node.material;
      return node.isMesh && !node.isSkinnedMesh && material && !Array.isArray(material)
        && (material.isMeshStandardMaterial || material.isMeshPhongMaterial || material.isMeshLambertMaterial);
    });
    if (plain) parts.push(geometry);
  }
  parts.sort(function (p, q) { return q.attributes.position.count - p.attributes.position.count; });
  const flat = new Map();
  const smooth = [];
  for (const geometry of parts) {
    if (__vertices404(root) <= 250000) return;
    const nodes = users.get(geometry);
    const drawn = nodes.every(function (node) { return node.material.flatShading; });
    const size = new THREE.Box3().setFromBufferAttribute(geometry.attributes.position).getSize(new THREE.Vector3()).length();
    if (!(size > 0)) continue;
    const steps = { position: 1e-6 * size, uv: 1e-4, uv1: 1e-4, uv2: 1e-4, color: 1e-3 };
    if (!drawn && !__faceted404(THREE, geometry, 1e-9 * size * size)) {
      if (!nodes.some(function (node) { return node.material.flatShading; })) smooth.push(geometry);
      continue;
    }
    if (!__corners404(THREE, geometry, steps)) continue;
    for (const node of nodes) {
      if (node.material.flatShading) continue;
      if (!flat.has(node.material)) {
        const material = node.material.clone();
        material.flatShading = true;
        flat.set(node.material, material);
      }
      node.material = flat.get(node.material);
    }
  }
  root.updateMatrixWorld(true);
  const whole = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3());
  const extent = Math.max(whole.x, whole.y, whole.z);
  if (!(extent > 0) || !Number.isFinite(extent)) return;
  const matrix = new THREE.Matrix4();
  for (const fine of [4000, 2000, 1400]) {
    for (const geometry of smooth) {
      if (__vertices404(root) <= 250000) return;
      let scale = 0;
      for (const node of users.get(geometry)) {
        const own = node.matrixWorld.getMaxScaleOnAxis();
        if (!node.isInstancedMesh) scale = Math.max(scale, own);
        else for (let i = 0; i < node.count; i++) {
          node.getMatrixAt(i, matrix);
          scale = Math.max(scale, own * matrix.getMaxScaleOnAxis());
        }
      }
      if (!(scale > 0) || !Number.isFinite(scale)) continue;
      __corners404(THREE, geometry, { position: extent / fine / scale, normal: 0.25, uv: 1 / 64, uv1: 1 / 64, uv2: 1 / 64, color: 1 / 32 });
    }
  }
}
"""


def flat_wrapper(wrapper: str) -> str:
    """The wrapper with the flat form (_FLAT_FUNCTION), used only for modules that are over the vertex cap without it."""
    return wrapper.replace(_EXPORT_LINE, _FLAT_FUNCTION + "\n" + _EXPORT_LINE, 1).replace(
        _WELD, _WELD + "  if (__vertices404(root) > 250000) __flat404(THREE, root);\n", 1)


_EXPORT = re.compile(r"export\s+default\s+function\s*(?:[A-Za-z_$][\w$]*\s*)?\(")



_WS_ARG = r"([^,()]+(?:\([^()]*\))?[^,()]*)"


def _nonuniform_scales(raw: str) -> int:

    n = 0
    for m in re.finditer(r"\.scale(?:\.set)?\(\s*" + _WS_ARG + r"\s*,\s*" + _WS_ARG + r"\s*,\s*" + _WS_ARG + r"\s*\)", raw or ""):
        n += len({x.strip() for x in m.group(1, 2, 3)}) > 1
    n += len(re.findall(r"\.scale\.[xyz]\s*\*?=", raw or ""))
    return n




FACTORY_JS = (__import__("pathlib").Path(__file__).with_name("factory.js").read_text(encoding="utf-8").strip() + "\n\n")
_CURVES = (re.compile(r"\bnew\s+THREE\s*\.\s*CatmullRomCurve3\s*\("), re.compile(r"\bF\s*\.\s*tube\s*\("))


def safe_curves(raw: str, errors: str) -> str | None:
    """The module with curves that leave out invalid points, if its error is one such points cause and it has curves; else None."""
    if not re.search(r"of undefined \(reading '(0|x|y|z|isVector3)'\)", errors):
        return None
    out = _CURVES[1].sub("F.tubeSafe(", _CURVES[0].sub("curve404(THREE, ", raw))
    return out if out != raw else None


FACTORY_LINES = FACTORY_JS.count("\n")
_LINE_REF = __import__("re").compile(r"\bline (\d+)(?![\d.])|\((\d+)(?=:\d+\))")


def library_lines_removed(errors: str) -> str:

    def back(m):
        n = int(m.group(1) or m.group(2))
        if n <= FACTORY_LINES:
            return m.group(0)
        return f"line {n - FACTORY_LINES}" if m.group(1) else f"({n - FACTORY_LINES}"
    return _LINE_REF.sub(back, errors)


class ModelCalls(Protocol):
    def create(self, *, request_id: int = 0, **params: Unpack[ResponseCreateParamsBase]) -> Response: ...


class Renderer(Protocol):
    def render(self, source: str, options: RenderOptions) -> bytes: ...


def grid_of(tiles: list[bytes], options: RenderOptions) -> bytes:


    count = len(tiles)
    cols = math.ceil(math.sqrt(count))
    rows = math.ceil(count / cols)
    size, gap = options.img_size, options.gap
    sheet = Image.new("RGBA", (cols * size + (cols - 1) * gap, rows * size + (rows - 1) * gap), (0, 0, 0, 255))
    for index, tile in enumerate(tiles):
        image = Image.open(io.BytesIO(tile)).convert("RGBA")
        sheet.paste(image, ((index % cols) * (size + gap), (index // cols) * (size + gap)))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG")
    return buffer.getvalue()


def _preview_key(source: str, options: RenderOptions) -> str:
    return hashlib.sha256(json.dumps([options.query(), source], sort_keys=True).encode()).hexdigest()


def short_of_memory(error: Exception) -> bool:
    """A fault of this machine that another attempt may not meet, so nothing may be decided from it. Pillow can name it an OSError."""
    return isinstance(error, MemoryError) or isinstance(error, OSError) and "memory" in str(error).lower()


class PatientRenderer:
    def __init__(self, renderer: Renderer) -> None:
        self._renderer = renderer
        self.gateway_codes: tuple[int, ...] = (500, 502, 504)
        self.cap = 0
        self.room = 0
        self.rendered: set[str] = set()
        self.drawn: set[str] = set()  # every preview asked for, also the measuring views of face_on and stands
        self.refused = 0
        self.exceeded = 0
        self.give_ups = 0
        self.slow: set[str] = set()  # previews that ended without a picture
        self.overlong: dict[str, str] = {}  # modules whose run took too long, with the refusal, which is final for them
        self.by_view = False  # a grid was too slow: draw view by view from then on
        self.whole: set[str] = set()  # grids drawn in one piece, which stay so

    def render(self, source: str, options: RenderOptions, room: int = 0) -> bytes:
        return self._counted(source, options, room)

    def over(self, room: int) -> bool:
        return len(self.slow) >= SLOW_PREVIEWS or (self.cap > 0 and len(self.rendered) >= self.cap - room)

    def spent(self, room: int) -> bool:
        """Like over(), with the measuring views that over() leaves out; a grid drawn view by view needs four."""
        one = 4 if self.by_view else 1
        return self.over(room) or (self.cap > 0 and len(self.drawn) + one + max(room, one) > self.cap)

    @contextmanager
    def reserving(self, room: int) -> Iterator[None]:
        saved = self.room
        self.room = max(saved, room)
        try:
            yield
        finally:
            self.room = saved

    def _counted(self, source: str, options: RenderOptions, room: int) -> bytes:
        parts = self._parts(source, options)
        keys = [_preview_key(source, part) for part in parts]
        new = sum(key not in self.rendered for key in keys)
        if new and self.over(max(room, self.room) + new - 1):
            self.refused += 1
            raise _render_capped()
        if len(parts) > 1:
            tiles = []
            for part, key in zip(parts, keys, strict=True):
                tiles.append(self._patient(source, part))
                self.rendered.add(key)
            return grid_of(tiles, options)
        try:
            image = self._patient(source, options)
        except RenderRejected as rejection:
            if len(options.thetas) < 2 or "RENDER_TIMEOUT:" not in rejection.detail_json:
                raise
            self.by_view = True
            self.whole.discard(keys[0])
            return self._counted(source, options, room)
        if len(options.thetas) > 1:
            self.whole.add(keys[0])
        self.rendered.add(keys[0])
        return image

    def _parts(self, source: str, options: RenderOptions) -> list[RenderOptions]:
        """The previews that are asked for: the grid in one piece, or its views one by one once a grid was too slow."""
        if len(options.thetas) < 2 or not self.by_view or _preview_key(source, options) in self.whole:
            return [options]
        return [replace(options, thetas=(theta,), phis=(phi,)) for theta, phi in zip(options.thetas, options.phis, strict=True)]

    def _too_slow(self, source: str, options: RenderOptions) -> RenderRejected:
        self.give_ups += 1
        self.slow.add(_preview_key(source, options))
        return _render_timeout()

    def _prove(self, error: Exception, source: str, options: RenderOptions) -> bool:
        """Passes on the error of a preview that brought no picture when the renderer is down: when it does not draw a plain ball
        either. If it does, the preview is asked for once more; lost again while the ball comes at once, it counts as too slow."""
        at_once = self._draws(source, options)
        if at_once is not None:
            return at_once
        if isinstance(error, RenderUnavailable):
            raise error
        raise RenderUnavailable(f"Renderer request failed: {error}") from error

    def _draws(self, slow: str, asked: RenderOptions) -> bool | None:
        """Whether a plain ball is drawn at once, None = not at all: one small view, from an angle of its own for each slow preview."""
        view = replace(FRONT_JUDGE, thetas=(int(_preview_key(slow, asked)[:8], 16) % 360,), phis=(0,), img_size=256)
        at_once, tries = True, 0
        while True:
            try:
                self._renderer.render(TEMPLATE % "808080", view)
                return at_once
            except (ExchangePending, WitnessError):
                raise
            except RenderRejected:
                return at_once
            except Exception as error:
                if short_of_memory(error):
                    raise MemoryError(str(error)) from error
                at_once = False
                response = getattr(error, "response", None) or getattr(error.__cause__, "response", None)
                if getattr(response, "status_code", None) == 503:
                    time.sleep(10)
                    continue
                tries += 1
                if tries > len(BALL_WAITS):
                    return None
                time.sleep(BALL_WAITS[tries - 1])

    def _patient(self, source: str, options: RenderOptions) -> bytes:
        if _preview_key(source, options) in self.slow:  # one answer for a preview, however often it is asked for
            raise _render_timeout()
        module = hashlib.sha256(source.encode()).hexdigest()
        if module in self.overlong:
            self.exceeded += 1
            raise RenderRejected(self.overlong[module])
        self.drawn.add(_preview_key(source, options))
        waits = iter(RENDER_WAITS)
        throttled = 0
        gateway = 0
        busy = 2
        proved = False
        while True:
            try:
                return self._renderer.render(source, options)
            except RenderRejected as rejection:
                if "TIMEOUT_EXCEEDED" in rejection.detail_json:
                    self.exceeded += 1
                    self.overlong[module] = rejection.detail_json
                raise
            except RenderUnavailable as error:
                response = getattr(error.__cause__, "response", None)
                if getattr(response, "status_code", None) in self.gateway_codes:
                    gateway += 1
                    if gateway > len(RENDER_GATEWAY_WAITS):
                        if self._prove(error, source, options) and proved:
                            raise self._too_slow(source, options) from error
                        proved = True
                        continue
                    time.sleep(RENDER_GATEWAY_WAITS[gateway - 1])
                    continue
                if getattr(response, "status_code", None) == 503:
                    time.sleep(busy)
                    busy = min(busy * 2, 10)
                    continue
                if getattr(response, "status_code", None) == 429:
                    throttled += 1
                    if throttled > RENDER_THROTTLE_RETRIES:
                        raise
                    time.sleep(busy)
                    busy = min(busy * 2, 10)
                    continue
                wait = next(waits, None)
                if wait is None:
                    if getattr(response, "status_code", None) is not None:
                        raise
                    if self._prove(error, source, options) and proved:
                        raise self._too_slow(source, options) from error
                    proved = True
                    continue
                time.sleep(wait)
            except (ExchangePending, WitnessError):
                raise
            except Exception as error:
                status = getattr(getattr(error, "response", None), "status_code", None)
                if status == 429:
                    throttled += 1
                    if throttled > RENDER_THROTTLE_RETRIES:
                        raise
                    time.sleep(busy)
                    busy = min(busy * 2, 10)
                    continue
                if status not in self.gateway_codes:
                    raise
                gateway += 1
                if gateway > len(RENDER_GATEWAY_WAITS):
                    if self._prove(error, source, options) and proved:
                        raise self._too_slow(source, options) from error
                    proved = True
                    continue
                time.sleep(RENDER_GATEWAY_WAITS[gateway - 1])


def _empty(sheet: bytes) -> bool:
    low, high = Image.open(io.BytesIO(sheet)).convert("L").getextrema()
    return high - low < 3


def _render_capped() -> RenderRejected:
    return RenderRejected(json.dumps({"error": "RENDER_CAP: the per-image preview render allowance is spent."}))


def _render_timeout() -> RenderRejected:
    detail = "RENDER_TIMEOUT: the renderer could not finish this module in time. Make it lighter: "
    return RenderRejected(json.dumps({"error": detail + "fewer meshes, fewer vertices, lower segment counts."}))


OVERLOAD_WAITS = (5, 10, 15, 20)



OVERLOADED = ("Unusable provider response", "Recorded witness capture failed", "currently overloaded", "server_is_overloaded",
              "HTTP 408", "HTTP 429",
              "Error code: 500", "Error code: 502", "Error code: 503", "Error code: 504", "Bad Gateway", "Gateway Timeout",
              "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")
CREDENTIAL_SIGNS = ("credential", "subscription")


def recorded_failure(error: APIError) -> bool:
    """Whether a replay of the round meets the same failure: one the witness recorded, or the provider's own error status
    (not a login or usage limit, which another attempt can pass)."""
    if isinstance(error, APIStatusError):
        return error.status_code in (400, 404) or error.status_code >= 500
    return any(sign in str(error) for sign in RECORDED_FAILURES)


def refused_request(error: APIError) -> bool:
    """Whether the provider refused this very request, so that a new attempt gets the same answer. Any other failure can pass then."""
    return isinstance(error, APIStatusError) and error.status_code in (400, 404)


class CallFailed(Exception):
    pass


@dataclass
class Candidate:
    name: str
    source: str
    front: bytes
    sides: bytes
    raw: str = ""
    views: list[bytes] = field(default_factory=list)
    parent: Candidate | None = None
    fixes: list[str] = field(default_factory=list)
    notes: str = ""
    shots: list[bytes] = field(default_factory=list)
    paints: list[bytes] = field(default_factory=list)


@dataclass
class Judgement:
    score: float
    fixes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Draft:
    start: str
    model: str
    effort: str
    cap: int = 0  # output cap; 0: the usual one of its model and effort


@dataclass(frozen=True)
class Step:
    rewrites: tuple[tuple[str, str], ...] = ()
    focus: tuple[str, ...] = ()
    fallback: tuple[str, str] | None = None
    patch: bool = False
    info: tuple[str, ...] = ()
    nudge: str = ""
    close: bool = False  # a last edit that also sees the photo in four enlarged quarters
    gate_views: int = 2
    short: int = 0  # a later edit by LATE: output tokens from which on it keeps high effort, with the text for little room under LATE_NEED


@dataclass(frozen=True)
class StagePlan:
    drafts: tuple[Draft, ...]
    steps: tuple[Step, ...]
    draft_keep: int = 0
    fill: float = 0.99
    keep_dark: bool = False
    merge_call: tuple[str, str] = (SOL, "high")
    merge_others: int = 2
    merge_rounds: int = 1
    render_cap: int = 0
    last: tuple[Step, ...] = ()  # cheap edits of the finished module, each from the same one; the picker takes the best version
    last_large: tuple[Step, ...] = ()  # the same on a photo of LAST_WIDE pixels a side or more
    last_held: int = 0  # for how many of them money is kept back
    tail: tuple[Step, ...] = ()
    full: tuple[Step, ...] = ()
    draft_review: bool = False  # one review of the chosen draft's renders; its weaknesses go to round 1
    late_first: int = LATE_FIRST
    short_late: bool = False  # from the second edit by LATE on, high effort already when SHORT_NEED output tokens fit
    large_draft: tuple[str, int] | None = None  # thinking and output cap of the drafts on a photo of LARGE_PHOTO pixels a side or more
    dense_from: int = 0  # credits spent before the first edit by LATE from which on it and the later ones are typed dense; 0 = never
    large_form: str = ""  # the text of the later edits by LATE on a photo of LARGE_PHOTO pixels a side or more; "" = the step's own
    short_text: bool = True  # an edit with little room is told so
    first_long: tuple[str, int] | tuple[()] = ()  # thinking and output cap of the first edit by LATE where the money holds that whole cap; () = as the others
    sol_first: bool = False  # the edits by LATE follow a draft and whole rounds by another model: each gets the text of the first until one of them is in the module
    usual: StagePlan | None = None  # takes over from its own draft on when this plan's draft gives no module


@dataclass
class Call:
    request_id: int
    model: str
    instructions: str
    content: list[dict[str, Any]]
    effort: str
    max_output_tokens: int
    text: dict[str, Any] | None = None
    estimate: float = 0.0
    reserve_output: int = 0
    hard: bool = False
    asks: tuple[float, ...] = ()
    lined: bool = False  # an edit by line numbers
    spare: bool = False  # the photo goes on without its answer


OC_SLOPE, OC_MARGIN, OC_FLOOR = 1.2, 6000, 12000


def sized_output(model: str, effort: str, patch_edit: bool, parent_tokens: float, cap: int) -> int:


    standard = RESERVE_OUTPUT.get((model, cap), cap)
    if model != SOL or effort not in SIZED_EXTRA:
        return standard
    return min(standard, PATCH_HELD[effort] if patch_edit else int(parent_tokens) + SIZED_EXTRA[effort])


def extract_source(text: str) -> str | None:
    text = text.strip()
    blocks = [b for b in re.findall(r"```(?:javascript|js|mjs)?[^\n]*\n([\s\S]*?)```", text) if _EXPORT.search(b)]
    if blocks:
        text = blocks[-1].strip()
    return text if _EXPORT.search(text) else None


_EXP_OPERAND = r"(?:\d+(?:\.\d+)?|[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*|\[[^\[\]\n]*\])*(?:\([^()\n]*\))?|\([^()\n]*\))"
_UNARY_POW = re.compile(r"-\s*(" + _EXP_OPERAND + r")\s*\*\*\s*(-?\s*" + _EXP_OPERAND + r")")
_PREFIX_WORDS = ("return", "typeof", "case", "yield", "void", "in", "of", "else", "do")


def exponent_safe(source: str) -> str:


    out, last = [], 0
    for m in _UNARY_POW.finditer(source):
        before = source[:m.start()].rstrip()
        prev = before[-1:] if before else ""
        word = re.search(r"[A-Za-z_$][\w$]*$", before)
        if prev and (prev.isalnum() or prev in "_$)]}\"'`") and not (word and word.group(0) in _PREFIX_WORDS):
            continue
        out += [source[last:m.start()], f"-({m.group(1)} ** {m.group(2)})"]
        last = m.end()
    return "".join(out) + source[last:] if out else source

def pow_safe(source: str) -> str:

    source = exponent_safe(source)
    try:
        return fix_unary_pow(source)
    except MemoryError:
        raise
    except Exception:
        return source


def normalize(source: str, wrapper: str = WRAPPER) -> str:
    source = pow_safe(source)
    match = _EXPORT.search(source)
    if match is None:
        return source
    inner = source[: match.start()] + "function __asset404(" + source[match.end():]
    return inner + "\n" + wrapper


class Pipeline:
    def __init__(self, image: bytes, seed: int, calls: ModelCalls, renderer: Renderer) -> None:
        self.image = image
        self.seed = seed
        self.history: list[tuple[int, str, bool]] = []
        self.changes: list[tuple[int, str, bool]] = []
        self.calls = calls
        self.renderer = PatientRenderer(renderer)
        self.budget = Budget()
        self.target = {"type": "input_image", "image_url": png_data_url(image), "detail": "high"}
        self.digest = hashlib.sha256(image).hexdigest()
        self.best_so_far: str | None = None
        self.wrapper = WRAPPER
        self.flat: set[str] = set()  # modules that keep within the vertex cap only in the flat form (flat_wrapper)
        self.closeup: list[dict[str, Any]] = []
        self.quarters: list[dict[str, Any]] | None = None  # the photo in four enlarged quarters, for the closer last edits
        self.instructions = prompts.GENERATE_CHAIN
        self.fo_pending = False
        self.slant_routed = False
        try:
            if photo.slanted_long_object(image):
                self.instructions = prompts.GENERATE_CHAIN_SLANT
                self.slant_routed = True
        except Exception as error:
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
        if prompts.SMALL_TURN and self.large():
            self.instructions = prompts.small_turn(self.instructions)
        self.instructions = self.instructions + prompts.FAC_DOC
        self.astra_cap = ASTRA_MAX_OUTPUT
        self.late_cap = ASTRA_MAX_OUTPUT
        self.late = False
        self.unasked = False  # the last check could not be paid; a large edit stays in then
        self.decided = "nobody decided"  # who decided between the last two versions, for the log
        self.late_base = 0  # length of the module the last large edit was asked on
        self.late_meter: tuple[int, int, int, int] | None = None  # its request: text length, images, module length, input tokens
        self.last_money = 0.0  # kept back for the last edits
        self.last_sent: list[int] = []  # their requests
        self.last_read = 0  # answers of theirs with at least one edit that could be placed
        self.lean_free: bool | None = None  # True: too tall for the lean question, nothing is held for it
        self.dense = False  # the module goes out without its layout and the edits by LATE are asked to be typed that way
        self.late_losses = 0
        self.edited = False  # the module holds an edit by LATE
        self.late_cut = False  # an answer by LATE ended at its output cap with nothing to use
        self.full_used = False
        self.gate_estimate = None
        self.rewrite_usage = {}
        self.patch_ratios: list[float] = []
        self.end_reserve = 0.0
        self.oc_prev: dict[str, int] = {}
        self.gate_notes = ""
        self.heavy = 0  # vertices of a module refused for them, until a later rewrite was told
        self.cut = False
        self.p12_done = False

        self.plan = StagePlan(drafts=(), steps=())
        self.salt = 0
        self.end_others: list[Candidate] = []
        self.background = photo_background(image)
        self.square = object_square(image)
        self.capped: set[int] = set()
        self.other_losses = 0
        self.answered: set[str] = set()  # models that have answered, up to the last finished stage
        self.failed: list[int] = []  # calls of the running stage that the provider refused and that are gone without

    def wrap(self, raw: str, wrapper: str | None = None) -> str:
        wrapper = self.wrapper if wrapper is None else wrapper
        return FACTORY_JS + normalize(raw, flat_wrapper(wrapper) if raw in self.flat else wrapper)

    def merge_call(self, request_id: int, parent: Candidate, child: Candidate) -> Call:
        image = lambda b: {"type": "input_image", "image_url": data_url(b), "detail": "high"}
        return self.module_call(request_id, SOL, "high", [
            {"type": "input_text", "text": "CURRENT version: close-ups from the judge's four front cameras (30 degrees left, 30 degrees right, from slightly below, from above), then its grid:"},
            *[image(v) for v in parent.views], image(parent.sides),
            {"type": "input_text", "text": "NEW version (its latest rewrite): the same views:"},
            *[image(v) for v in child.views], image(child.sides),
            {"type": "input_text", "text": prompts.MERGE_ROUND.format(current=parent.raw, new=child.raw)}])

    def checked(self, pool: ThreadPoolExecutor, winner: Candidate) -> Candidate:
        if not winner.raw or not winner.views:
            return winner
        views = [{"type": "input_image", "image_url": data_url(view), "detail": "high"} for view in winner.views]
        call = Call(CHECK_ID, SOL, prompts.CHECK_SYSTEM, [self.target, *views, {"type": "input_text", "text": prompts.CHECK_USER}],
                    SELECT_EFFORT, SELECT_MAX_OUTPUT, text=prompts.check_schema())
        reply = self.run_stage(pool, [call])[0]
        try:
            found = json.loads(reply.output_text) if reply is not None else {}
            faults, severity = [str(f) for f in found.get("faults", [])][:6], int(found.get("severity", 0))
        except (ValueError, TypeError, AttributeError):
            return winner
        if not faults or severity < CHECK_SEVERITY:
            return winner
        note = prompts.CHECK_NOTE.format(faults="\n".join(f"- {fault}" for fault in faults))
        child = self.modules(pool, [self.rewrite_call(CHECK_ID + 10, SOL, "high", winner, "", note)], ["checked"])[0]
        if child is None:
            return winner
        return self.select(pool, [child, winner], {winner.name}, 1, CHECK_ID + 20)[0]

    def merged_pick(self, pool: ThreadPoolExecutor, drafts: list[Candidate], picked: Candidate, offset: int = 0) -> Candidate:
        if len(drafts) < 2:
            return picked
        labels = [chr(65 + i) for i in range(len(drafts))]
        by = dict(zip(labels, drafts, strict=True))
        image = lambda b: {"type": "input_image", "image_url": data_url(b), "detail": "high"}
        content: list[dict[str, Any]] = [{"type": "input_text", "text": "TARGET:"}, self.target, *self.closeup]
        for label, draft in by.items():
            content += [{"type": "input_text", "text": f"CANDIDATE {label} FRONT VIEWS:"}, image(draft.front),
                        {"type": "input_text", "text": f"CANDIDATE {label} GRID:"}, image(draft.sides)]
        content.append({"type": "input_text", "text": prompts.CRITIQUE_USER})
        reply = self.run_stage(pool, [Call(CRITIQUE_ID + offset, SOL, prompts.CRITIQUE_SYSTEM, content, "high", 16384,
                                           text=prompts.critique_schema(labels))])[0]
        try:
            critique = json.loads(reply.output_text) if reply is not None else None
            notes = {entry["label"]: entry for entry in critique["candidates"] if entry.get("label") in by}
            base = critique["base"] if critique.get("base") in by else labels[drafts.index(picked)]
        except (ValueError, TypeError, KeyError, AttributeError):
            return picked
        others = sorted((label for label in labels if label != base),
                        key=lambda label: -len(notes.get(label, {}).get("strengths", [])))[:self.plan.merge_others]
        notes.update(self.draft_notes_each(pool, by, [base, *others], offset))

        def block(label: str, role: str) -> str:
            note = notes.get(label, {})
            return (f"{role} MODULE (candidate {label})\nStrengths: " + "; ".join(note.get("strengths", [])) + "\nWeaknesses: "
                    + "; ".join(note.get("weaknesses", [])) + f"\n```javascript\n{by[label].raw}\n```")

        text = prompts.MERGE_PICK + "\n\n" + block(base, "BASE") + "".join("\n\n" + block(label, "OTHER") for label in others)
        model, effort = self.plan.merge_call
        cap = LA_CAP if model == ASTRA62 else self.astra_cap if model == ASTRA else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT)
        views: list[dict[str, Any]] = []
        for label, role in ((base, "BASE"), *((label, "OTHER") for label in others)):
            views += [{"type": "input_text", "text": f"{role} MODULE (candidate {label}) FRONT VIEWS:"}, image(by[label].front),
                      {"type": "input_text", "text": f"{role} MODULE (candidate {label}) GRID:"}, image(by[label].sides)]
        call = Call(CRITIQUE_ID + 10 + offset, model, self.instructions,
                    [{"type": "input_text", "text": text}, self.target, *self.closeup, *views], effort, cap)
        merged = self.modules(pool, [call], ["dm" if not offset else f"dm{offset // 20 + 1}"])[0]
        return merged if merged is not None else picked

    def late_tokens(self, chars: int, images: int) -> int | None:
        """Input tokens of a large edit from the measured size of the one before: the same request form, the module alone changed."""
        if self.late_meter is None or self.late_meter[1] < images:  # fewer pictures than before: at most the measured size
            return None
        before, _, _, measured = self.late_meter
        return int(measured * 1.01 + max(0, chars - before) / DENSE_CODE) + 300

    def close_books(self, module: Candidate) -> None:
        """From the second large edit on every price is known, so little has to stay unused; the lean question's money is held
        only for a module low enough to be asked about."""
        self.budget.safety = min(self.budget.safety, CLOSE_ROOM)
        if self.renderer.over(0):
            return
        try:
            level = lean.at_angle(self.wrap(module.raw, chain_wrapper(self.plan.fill, True)), 0) if module.raw else None
            self.lean_free = level is not None and not lean.angles(self.renderer.render(level, LEAN_SIZE_VIEW))
        except (ExchangePending, WitnessError, RenderUnavailable):
            raise
        except Exception as error:  # not measurable: the money stays held
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
            self.lean_free = False

    def late_room(self, module: Candidate, index: int = 0, most: int = ASTRA_MAX_OUTPUT) -> tuple[int, int]:
        """(output cap the credits still allow for one edit by LATE with its four gate asks, output cap such an edit needs)."""
        from .budget import CHARS_PER_TOKEN, TOKENS_PER_IMAGE
        weights = PRICING["models"][LATE]
        if self.late and self.late_meter is not None:
            self.close_books(module)
            chars, images, base, _ = self.late_meter
            tokens = self.late_tokens(chars + len(module.raw) - base + 600, images)
        else:
            text = len(self.instructions) + len(module.raw) + len(prompts.REWRITE_PATCH) + 3000
            tokens = text / CHARS_PER_TOKEN + 8 * TOKENS_PER_IMAGE
        self.late_base = len(module.raw)
        left = (CREDIT_LIMIT * (1 - self.budget.safety) - self.end_reserve - self.budget.credits
                - self.lean_held() - (0 if self.alone(index) else len(GATE_ANGLES)) * worst_case(FOUR_VIEW_MODEL, 900, 3, LATE_ASK)
                - tokens * weights["input_credits_per_token"])
        need = min(LATE_NEED, int(len(module.raw) / MODULE_CHARS_PER_TOKEN) + LATE_THINKING)
        return min(most, int(left // weights["output_credits_per_token"])), need

    def large(self) -> bool:
        return max(Image.open(io.BytesIO(self.image)).size) >= LARGE_PHOTO

    def fit_rest(self, base: list[Step], index: int, module: Candidate) -> list[Step]:
        """Rounds before late_first follow the full schedule. After them come edits by LATE while the credits allow one.
        A photo with no room for a first edit keeps the full schedule to its end."""
        if self.plan.full:
            if index >= self.plan.late_first:
                raw = not self.edited if self.plan.sol_first else not self.plan.late_first and module.parent is None
                if raw:  # no edit is in yet: this one gets the text of the first
                    base[index] = base[self.plan.late_first]
                effort, most = self.plan.first_long if raw and self.plan.first_long else ("", ASTRA_MAX_OUTPUT)
                cap, need = self.late_room(module, index, max(most, ASTRA_MAX_OUTPUT))
                if effort and cap >= most:  # the first edit thinks longer, but only where the money holds its whole cap
                    base[index] = replace(base[index], rewrites=((LATE, effort),))
                else:
                    cap = min(cap, ASTRA_MAX_OUTPUT)
                again = self.late
                cut = raw and self.late_cut  # the first edit cost its whole cap: rounds of the full schedule are cheaper
                if self.late_losses < LATE_LOSSES and not cut and (cap >= need or self.late):
                    self.late, self.late_cap = True, cap
                    if self.plan.short_late and again:
                        need = min(need, SHORT_NEED)
                        base[index] = replace(base[index], short=need)
                    edit = base[index] if cap >= need else replace(base[index], rewrites=())
                    if again and LIGHT_NEED <= cap < need and base[index].rewrites and not HIGH_ONLY:
                        edit = replace(base[index], rewrites=((LATE, "medium"),), fallback=None, short=0)
                    return [edit, *(replace(step, rewrites=()) for step in base[index + 1:])]
                self.late = False
                self.plan, self.full_used = replace(self.plan, steps=self.plan.full, full=()), True
                base = list(self.plan.steps)
            else:  # the rounds from late_first on give way to the edits: no money is saved for them
                base = [step if k < self.plan.late_first else replace(step, rewrites=()) for k, step in enumerate(self.plan.full)]
        elif self.full_used:
            base = list(self.plan.steps)
        if LOW_BUDGET:
            return self.fit_rest_low(base, index, module)
        rest = list(base[index:])
        chars = len(module.raw) * (1 + (MODULE_GROWTH - 1) * len(rest) / 9)
        size = chars / MODULE_CHARS_PER_TOKEN
        ratio = min(1.0, max(PATCH_FLOOR, sum(self.patch_ratios) / len(self.patch_ratios))) if self.patch_ratios else PATCH_PRIOR
        usable = CREDIT_LIMIT * (1 - SAFETY) - self.end_reserve
        text = int(len(self.instructions) + chars + len(prompts.REWRITE_PATCH) + 400)
        judge = worst_case(SOL, 4000, 9, SELECT_MAX_OUTPUT)

        def rewrite_cost(step: Step) -> float:
            model, effort = step.rewrites[0]
            from .budget import CHARS_PER_TOKEN, TOKENS_PER_IMAGE
            cap = self.astra_cap if model == ASTRA else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT)
            reasoning = self.rewrite_usage.get((model, effort), cap // 4)
            other = (text - chars) / CHARS_PER_TOKEN + 7 * TOKENS_PER_IMAGE
            weights = PRICING["models"][model]
            return (weights["input_credits_per_token"] * (other + size)
                    + weights["output_credits_per_token"] * (reasoning + size * (ratio if step.patch else 1.0)))


        def fits() -> bool:
            spent = self.budget.credits
            for step in rest:
                if not step.rewrites:
                    continue
                model, effort = step.rewrites[0]
                cap = LA_CAP if model == ASTRA62 else self.astra_cap if model == ASTRA else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT)
                if spent + worst_case(model, text, 7, cap) > usable:
                    return False
                spent += rewrite_cost(step)
                if spent + 2 * judge > usable:
                    return False
                spent += 2 * (self.gate_estimate or judge)
            return True

        xhigh = [i for i in range(len(rest) - 1, -1, -1) if rest[i].rewrites and rest[i].rewrites[0] == (SOL, "xhigh")]
        astra = [i for i in range(len(rest) - 1, -1, -1) if rest[i].rewrites and rest[i].rewrites[0][0] == ASTRA]
        lowered = len(xhigh) // 2
        moves = ([("high", i) for i in xhigh[:lowered]]
                 + [("xhigh", i) for i in astra] + [("high", i) for i in xhigh[lowered:]])
        for kind, i in moves:
            if fits():
                break
            rest[i] = replace(rest[i], rewrites=((SOL, kind),))
        return rest

    def fit_rest_low(self, base: Sequence[Step], index: int, module: Candidate) -> Sequence[Step]:











        rest = list(base[index:])
        chars = len(module.raw) * (1 + (MODULE_GROWTH - 1) * len(rest) / 9)
        size = chars / MODULE_CHARS_PER_TOKEN
        ratio = min(1.0, max(PATCH_FLOOR, sum(self.patch_ratios) / len(self.patch_ratios))) if self.patch_ratios else PATCH_PRIOR
        usable = CREDIT_LIMIT * (1 - SAFETY) - self.end_reserve
        ceiling = CREDIT_LIMIT * (1 - SAFETY) - self.lean_held()
        text = int(len(self.instructions) + chars + len(prompts.REWRITE_PATCH) + 400)
        asks_by_views = {views: self.gate_reserve(views) for views in {step.gate_views for step in rest}}

        def rewrite_cost(step: Step) -> float:
            model, effort = step.rewrites[0]
            from .budget import CHARS_PER_TOKEN, TOKENS_PER_IMAGE
            cap = self.astra_cap if model == ASTRA else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT)
            reasoning = self.rewrite_usage.get((model, effort), cap // 4)
            other = (text - chars) / CHARS_PER_TOKEN + 7 * TOKENS_PER_IMAGE
            weights = PRICING["models"][model]
            return (weights["input_credits_per_token"] * (other + size)
                    + weights["output_credits_per_token"] * (reasoning + size * (ratio if step.patch else 1.0)))

        def fits() -> bool:
            spent = self.budget.credits
            for step in rest:
                if not step.rewrites:
                    continue
                model, effort = step.rewrites[0]
                cap = LA_CAP if model == ASTRA62 else self.astra_cap if model == ASTRA else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT)
                if model == SOL and effort != "max":
                    cap = self.oc_cap("patch" if step.patch else "whole", cap)
                asks = sum(asks_by_views[step.gate_views])
                held = exact_case(model, text, 7, sized_output(model, effort, step.patch, size, cap))
                if spent + held + asks > usable or spent + exact_case(model, text, 7, cap) > ceiling:
                    return False
                spent += rewrite_cost(step)
                if spent + asks > usable:
                    return False
                # gate_estimate is one SOL ask; four FOUR_VIEW_MODEL asks cost about two of them
                spent += min(step.gate_views, 2) * self.gate_estimate if self.gate_estimate else asks
            return True

        at = lambda steps: [k - index for k in steps if index <= k < index + len(rest)]
        moves = ([("high", i) for i in at(LATE_STEPS)] + [("xhigh", i) for i in at(ASTRA_STEPS) if rest[i].rewrites[:1]
                  and rest[i].rewrites[0][0] == ASTRA] + [("drop", i) for i in at(LATE_STEPS) if i]
                 + [("xhigh", i) for i in at(MID_STEPS)] + [("high", i) for i in at(MID_STEPS)]
                 + [("drop", i) for i in at(MID_STEPS) if i]
                 + [("xhigh", i) for i in at(EARLY_STEPS)] + [("high", i) for i in at(EARLY_STEPS)])
        moves = [(kind, i) for kind, i in moves if kind != "high" or base[index + i].rewrites[:1] != ((SOL, "max"),)]
        for kind, i in moves:
            if fits():
                break
            if not rest[i].rewrites:
                continue
            now = rest[i].rewrites[0]
            if kind == "drop":
                rest[i] = replace(rest[i], rewrites=())
            elif kind == "xhigh" and (now[0] == ASTRA or now == (SOL, "max")):
                rest[i] = replace(rest[i], rewrites=((SOL, "xhigh"),), fallback=(SOL, "high"))
            elif kind == "high" and now in ((SOL, "xhigh"), (SOL, "max")) or kind == "high" and now[0] == ASTRA:
                rest[i] = replace(rest[i], rewrites=((SOL, "high"),), fallback=None)
        return rest

    def draft_review_notes(self, pool: ThreadPoolExecutor, draft: Candidate) -> str:
        """One review of the draft's front views and grid against the photo; its weaknesses, most important first,
        as notes for round 1 (empty when the review gives none)."""
        found = self.draft_notes_each(pool, {draft.name: draft}, [draft.name], 0, prompts.DRAFT_REVIEW_USER).get(draft.name) or {}
        lines = [f"- {text.strip()[:300]}" for text in found.get("weaknesses", []) if text.strip()]
        return prompts.DRAFT_REVIEW.format(notes="\n".join(lines)) if lines else ""

    def draft_notes_each(self, pool: ThreadPoolExecutor, by: dict[str, Candidate], chosen: list[str], offset: int,
                         user: str = prompts.DRAFT_NOTES_USER) -> dict[str, dict]:
        image = lambda b: {"type": "input_image", "image_url": data_url(b), "detail": "high"}
        calls = [Call(CRITIQUE_ID + offset + 1 + k, SOL, prompts.DRAFT_NOTES_SYSTEM,
                      [{"type": "input_text", "text": "TARGET:"}, self.target, *self.closeup,
                       {"type": "input_text", "text": "CANDIDATE FRONT VIEWS:"}, image(by[label].front),
                       {"type": "input_text", "text": "CANDIDATE GRID:"}, image(by[label].sides),
                       {"type": "input_text", "text": user}],
                      "medium", SELECT_MAX_OUTPUT, text=prompts.DRAFT_NOTES_SCHEMA)
                 for k, label in enumerate(chosen)]
        found = {}
        for label, reply in zip(chosen, self.run_stage(pool, calls), strict=True):
            try:
                answer = json.loads(reply.output_text) if reply is not None else None
                found[label] = {"label": label, "strengths": [str(x) for x in answer["strengths"]][:6],
                                "weaknesses": [str(x) for x in answer["weaknesses"]][:6]}
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
        return found

    def ask_call(self, request_id: int, first: bytes, second: bytes, angle: str, max_output: int = GATE_MAX_OUTPUT,
                 model: str = SOL) -> Call:
        image = lambda b: {"type": "input_image", "image_url": data_url(b), "detail": "high"}
        return Call(request_id, model, prompts.JUDGE_SYSTEM, [
            {"type": "input_text", "text": "Reference image (target object):"}, self.target,
            {"type": "input_text", "text": "3D model 1:"}, image(first),
            {"type": "input_text", "text": "3D model 2:"}, image(second),
            {"type": "input_text", "text": prompts.JUDGE_USER.format(angle_desc=angle)}], GATE_EFFORT, max_output,
            text=prompts.judge_schema())

    def gate_reserve(self, views: int = 2) -> tuple[float, ...]:


        return tuple(self.worst(self.ask_call(0, b"", b"", angle, LATE_ASK if self.late else GATE_LOW_MAX_OUTPUT, check_model(views)))
                     for angle in GATE_ANGLES[:views])

    def alone(self, index: int) -> bool:
        """Whether no check is asked, and no money held for one, after this step. Counted from the first edit by LATE; the
        rounds of the full schedule keep their check."""
        return self.late and index >= self.plan.late_first + PICK_ALONE

    def compared(self, before: list[bytes], after: list[bytes]) -> int | None:
        """The picker's word. A fault of this machine stops the photo like a lost renderer, and it is run again: without the
        word the next requests would be other ones."""
        try:
            return picker.compare(self.image, before, after)
        except picker.PickerError as error:
            raise RenderUnavailable(f"Picker: {error}") from error

    def judge_pick(self, pool: ThreadPoolExecutor, parent: Candidate, child: Candidate, request_id: int, index: int = 0,
                   views: int = 2, max_output: int = GATE_MAX_OUTPUT) -> bool:
        if len(parent.shots) < max(2, views) or len(child.shots) < max(2, views):
            return False
        if self.fo_pending and self.stands(child.source) and draws(child):
            self.fo_pending = False
            self.gate_notes = ""
            return True
        score = self.compared(parent.shots, child.shots)
        word = None if score is None else score >= PICK_LEVEL  # None: the answers of the check decide
        resized = bool(word) and not same_size(parent, child)
        if resized:  # turned, or a part is gone: the check tells which, and without one the version before stays
            word = None
        if word is not None:
            self.decided = f"picker decided ({score:+d})"
        if self.alone(index):
            self.gate_notes = ""
            return word is not False and same_size(parent, child)  # without a word the new version stays, as the check would nearly always say
        if LOW_BUDGET:
            max_output = min(max_output, LATE_ASK if self.late else GATE_LOW_MAX_OUTPUT)
        p12 = LOW_BUDGET and self.p12_done
        if p12:
            max_output = min(max_output, P12_ASK_MAX_OUTPUT)
        asks = ((parent.shots[0], child.shots[0], GATE_ANGLES[0], True),
                (child.shots[1], parent.shots[1], GATE_ANGLES[1], False),
                (parent.shots[2], child.shots[2], GATE_ANGLES[2], True),
                (child.shots[3], parent.shots[3], GATE_ANGLES[3], False))[:views if word is None else min(views, 2)]  # else only those whose notes are read
        calls = [self.ask_call(request_id + offset, first, second, angle, max_output, check_model(views))
                 for offset, (first, second, angle, _) in enumerate(asks)]
        if p12:
            for call in calls:
                call.reserve_output, call.p12 = call.max_output_tokens, True
            if not self.p12_fits([self.p12_cost(call) for call in calls]):
                self.gate_notes = ""
                self.cut = True
                return bool(word)


        if LOW_BUDGET and not p12 and not (self.budget.allows([self.worst(call) for call in calls])
                                           and self.budget.allows([self.lean_held(), *(self.worst(call, call.max_output_tokens) for call in calls)])):
            self.gate_notes = ""
            self.cut, self.unasked = True, word is None
            return bool(word)
        gaps = []
        notes = []
        for (_, _, angle, parent_first), reply in zip(asks, self.run_stage(pool, calls), strict=True):
            try:
                answer = json.loads(reply.output_text) if reply is not None else None
                one, two = float(answer["penalty_1"]), float(answer["penalty_2"])
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            gaps.append(one - two if parent_first else two - one)
            if angle in GATE_ANGLES[:2]:  # the next rewrite reads the two side views' notes
                notes.append((f"from {angle}", parent_first, str(answer.get("issues", ""))))
        if gaps:
            self.decided = f"{self.decided if word is not None else 'check decided'} (check {sum(gaps) / len(gaps):+.2f})"
        if not gaps and self.failed and word is None:  # as when it could not be paid
            self.unasked = True
        draw = 0.0 if resized else JUDGE_DRAW_FOUR if views >= 4 else JUDGE_DRAW
        kept = word if word is not None else bool(gaps) and sum(gaps) / len(gaps) >= -draw
        self.gate_notes = gate_notes(notes, kept)
        return kept

    def log_step(self, index: int, kept: bool) -> None:
        print(f"{hashlib.sha256(self.image).hexdigest()[:8]} step {index + 1}: {self.decided}, {'new version' if kept else 'version before'} stays",
              file=sys.stderr, flush=True)
        self.decided = "nobody decided"

    def lean_held(self) -> float:
        """Credits of the LP call at its lower output cap."""
        if self.lean_free:
            return self.last_money
        chars = len(lean.SYSTEM) + len(lean.USER + "\nPhoto:") + len(lean.ANGLES) * len("Sheet A:")
        return self.last_money + exact_case(SOL, chars, LEAN_HELD_IMAGES, LEAN_MIN_OUTPUT)

    def hold_last(self, raw: str) -> None:
        """Keeps money back for the last edits of a module of this size."""
        chars = len(self.instructions) + int(1.2 * len(raw)) + 12000
        self.last_money = self.plan.last_held * exact_case(LUNA, chars, 9, LAST_CAP[LUNA]) if self.plan.last else 0.0

    def worst(self, call: Call, output: int = 0) -> float:



        text_chars = len(call.instructions) + sum(len(c.get("text", "")) for c in call.content)
        images = sum(1 for c in call.content if c["type"] == "input_image")
        if call.model == LATE and (tokens := self.late_tokens(text_chars, images)) is not None:
            return call_credits(call.model, tokens, output or min(call.reserve_output or call.max_output_tokens, call.max_output_tokens))
        if self.budget.safety < SAFETY:  # little is kept back now, so the text is priced as if it were all dense code
            text_chars = int(text_chars * CHARS_PER_TOKEN / DENSE_CODE)
        if output or call.reserve_output:
            return exact_case(call.model, text_chars, images, output or min(call.reserve_output, call.max_output_tokens))
        return worst_case(call.model, text_chars, images, call.max_output_tokens)

    def fits(self, call: Call, held: tuple[float, ...] = (), asks: tuple[float, ...] = ()) -> bool:


        return self.budget.allows([*held, self.worst(call)], keep_calls=len(asks), keep_credits=sum(asks))

    def fits_hard(self, call: Call, full: tuple[float, ...] = ()) -> bool:


        return not LOW_BUDGET or self.budget.allows([self.lean_held(), *full, self.worst(call, call.max_output_tokens)])

    def under_limit(self, calls: Sequence[Call]) -> tuple[bool, ...]:


        if not LOW_BUDGET:
            return (True,) * len(calls)
        full = []
        sendable = []
        for call in calls:
            cost = self.worst(call, call.max_output_tokens)
            sendable.append(self.budget.allows([*full, cost, *(() if call.request_id == LEAN_ID else (self.lean_held(),))]))
            if sendable[-1]:
                full.append(cost)
        return tuple(sendable)

    def run_stage(self, pool: ThreadPoolExecutor, calls: list[Call]) -> list[Response | None]:



        admitted: list[Call | None] = []
        for call, sendable in zip(calls, self.under_limit(calls), strict=True):
            call.estimate = self.worst(call)
            if getattr(call, "p12", False):
                call.estimate = self.p12_cost(call)
                admitted.append(call if self.p12_reserve(call.estimate) else None)
                continue
            reserve = self.budget.reserve_hard if call.hard else self.budget.reserve
            admitted.append(call if sendable and reserve(call.estimate) else None)
        self.failed = []
        futures = [pool.submit(self._dispatch, call) if call is not None else None for call in admitted]
        replies = [future.result() if future is not None else None for future in futures]
        self.answered |= {call.model for call, reply in zip(calls, replies, strict=True) if reply is not None}
        self.other_losses += any(call.request_id in self.failed and call.model not in self.answered for call in calls)
        for call, reply in zip(admitted, replies, strict=True):
            if call is None or reply is None:
                continue
            usage = reply.usage
            inp = getattr(usage, "input_tokens", 0)
            out = getattr(usage, "output_tokens", 0)
            if not inp or not out:
                continue
            if call.model == LATE and self.late:  # an edit; a draft is another kind of request
                self.late_meter = (len(call.instructions) + sum(len(c.get("text", "")) for c in call.content),
                                   sum(1 for c in call.content if c["type"] == "input_image"), self.late_base, inp)
            if call.instructions == prompts.JUDGE_SYSTEM:
                if call.model == SOL:
                    self.gate_estimate = call_credits(call.model, inp, out)
            elif hasattr(call, "oc_kind"):
                reasoning = getattr(getattr(usage, "output_tokens_details", None), "reasoning_tokens", None)
                if reasoning is not None:
                    self.rewrite_usage[call.model, call.effort] = reasoning
        return replies

    def oc_cap(self, kind: str, cap: int) -> int:

        prev = self.oc_prev.get(kind)
        return cap if not prev else min(cap, max(OC_FLOOR, int(OC_SLOPE * prev + OC_MARGIN)))

    def _dispatch(self, call: Call) -> Response | None:
        usage = None
        lost = False
        params: dict[str, Any] = {
            "model": call.model,
            "store": False,
            "service_tier": "default",
            "reasoning": {"effort": call.effort},
            "max_output_tokens": min(call.max_output_tokens, WALL_CAP),
            "instructions": call.instructions,
            "input": cast(ResponseInputParam, [{"role": "user", "content": call.content}]),
        }
        if call.text is not None:
            params["text"] = call.text
        try:
            result = self._create(call.request_id, params)
            usage = result.usage
            if usage is None:
                raise CallFailed(f"call {call.request_id}: reply without usage")
            if result.status == "incomplete" and getattr(result.incomplete_details, "reason", None) == "max_output_tokens":
                self.capped.add(call.request_id)
                if hasattr(call, "oc_kind"):
                    self.oc_prev.pop(call.oc_kind, None)
            elif hasattr(call, "oc_kind") and call.model == SOL and call.effort != "max":
                self.oc_prev[call.oc_kind] = int(getattr(usage, "output_tokens", 0) or 0)
            if result.status == "completed":
                return result
            if call.request_id not in self.capped:
                return None
            # an edit cut at its output cap keeps the blocks that are finished
            finished = (patch.finished_lines(result.output_text) if call.model == LATE or call.lined
                        else getattr(call, "oc_kind", "") == "patch" and patch.blocks(result.output_text))
            self.late_cut |= call.model == LATE and self.late and not finished
            return result if finished else None
        except APIError as error:
            if (call.model == LATE or call.lined or call.request_id == OPENING_ID or call.request_id >= LINE_REPAIR_OFFSET or call.spare) and recorded_failure(error):
                lost = True  # it comes back on every attempt and the round charges nothing for it: on to the next edit or the whole repair
                self.late_losses += call.model == LATE
                return None
            if refused_request(error) and (call.request_id in (TEXT_READ_ID, TEXT_CHECK_ID) or call.model in self.answered
                                           or self.best_so_far is not None and self.other_losses < OTHER_LOSSES):
                lost = True  # the working module stays, the next draft begins, or the photo is drawn without its text read; the round charges nothing for it
                if call.request_id not in (TEXT_READ_ID, TEXT_CHECK_ID):
                    self.failed.append(call.request_id)
                return None
            if isinstance(error, APIConnectionError):
                raise
            raise CallFailed(f"call {call.request_id}: {error}") from error
        except ValueError as error:
            if not any(sign in str(error).lower() for sign in CREDENTIAL_SIGNS):
                raise
            raise CallFailed(f"call {call.request_id}: {error}") from error
        finally:
            if lost:
                self.budget.release(call.estimate)
            else:
                self.budget.settle(call.estimate, call.model, usage, self.worst(call, call.max_output_tokens) if call.reserve_output else None)

    def _create(self, request_id: int, params: dict[str, Any]) -> Response:
        waits = iter(OVERLOAD_WAITS)
        drops = iter(TD_WAITS)
        attempts = JOIN_ATTEMPTS + len(OVERLOAD_WAITS) + len(TD_WAITS)
        for attempt in range(attempts):
            last = attempt == attempts - 1
            try:
                return self.calls.create(request_id=request_id + self.salt, **params)
            except APITimeoutError:
                if attempt == JOIN_ATTEMPTS - 1 or last:
                    raise
            except _TD_TRANSPORT:
                drop = next(drops, None)
                if drop is None or last:
                    raise
                time.sleep(drop)
            except APIError as error:
                wait = next(waits, None)
                if wait is None or last or not any(sign in str(error) for sign in OVERLOADED):
                    raise
                time.sleep(wait)
        raise AssertionError("unreachable")

    def module_call(self, request_id: int, model: str, effort: str, extra: list[dict[str, Any]],
                    start: str = "plain") -> Call:
        target = prompts.TARGET_INVENTORY if start == "inventory" else prompts.TARGET_PROPORTIONS if start == "proportions" else prompts.TARGET
        content = [{"type": "input_text", "text": target}, self.target, *self.closeup, *extra]
        cap = (self.late_cap if model == LATE else LA_CAP if model == ASTRA62 else self.astra_cap if model == ASTRA
               else EFFORT_MAX_OUTPUT.get(effort, GENERATE_MAX_OUTPUT))
        return Call(request_id, model, self.instructions, content, effort, cap)

    def mtg_focus(self, focus: str) -> str:


        if focus != "materials":
            return focus
        if not hasattr(self, "_mtg_fail"):
            try:
                self._mtg_fail = measure_own.photo_mask(self.image) is None
            except Exception as error:
                if short_of_memory(error):
                    raise MemoryError(str(error)) from error
                self._mtg_fail = False
        return "materials_m" if self._mtg_fail else focus

    def rewrite_call(self, request_id: int, model: str, effort: str, parent: Candidate, focus: str = "", extra: str = "",
                     patch_edit: bool = False) -> Call:
        painted = len(parent.paints) == len(parent.views) and bool(parent.paints)
        shown = parent.paints if painted else parent.views
        try:
            once = PHOTO_ONCE and patch_edit and model == LATE
            shown = [side_by_side(self.square, view) if not once or at == 0 else view for at, view in enumerate(shown)]
            paired = True
        except Exception as error:
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
            paired = False
        views = [{"type": "input_image", "image_url": data_url(view), "detail": "high"} for view in shown]
        note = (" These four close-ups are drawn on the photo's own background colour so that tones and pale parts compare "
                "directly with the photo; the judge's first stage shows the same views on white.") if painted else ""
        call = self.module_call(request_id, model, effort, [
            {"type": "input_text", "text": "Current module, in order: 30 degrees left, 30 degrees right, from slightly below, from above; then the second-stage grid." + note
             + ("" if not paired else
                " In the first close-up the target photo, cropped to the object, is on the left and the module is on the right at the same "
                "size; the other three show the module alone, at that size too. Compare each of them with the photo part by part." if once else
                " In each of the four close-ups the target photo, cropped to the object, is on the left and the module from that camera is on "
                "the right at the same size, so compare them part by part.")},
            *views,
            {"type": "input_image", "image_url": data_url(parent.sides), "detail": "high"},
            {"type": "input_text", "text": prompts.rewrite_template("lines" if patch_edit and model == LATE else "patch" if patch_edit else "full", self.plan.keep_dark,
                                                                                self.dense and patch_edit and model == LATE).format(
                source=patch.numbered(parent.raw) if patch_edit and model == LATE else parent.raw, focus=prompts.REWRITE_FOCUS[self.mtg_focus(focus)] + extra)},
        ])
        if patch_edit:
            call.instructions = (prompts.lines_instructions(edit_text.edit_instructions(self.instructions)) if model == LATE
                                 else prompts.patch_instructions(self.instructions))
        call.oc_kind = "patch" if patch_edit else "whole"
        if LOW_BUDGET and model == SOL and effort != "max":
            call.max_output_tokens = self.oc_cap(call.oc_kind, call.max_output_tokens)
        if LOW_BUDGET:
            call.reserve_output = sized_output(model, effort, patch_edit, len(parent.raw) / MODULE_CHARS_PER_TOKEN,
                                               call.max_output_tokens)
        return call

    def vertex_note(self) -> str:
        """One sentence for the next rewrite after a module was refused for its vertex count; empty without such a refusal."""
        return prompts.VERTEX_NOTE.format(count=self.heavy, limit=VERTEX_LIMIT) if self.heavy else ""

    def vertex_call(self, request_id: int, raw: str, count: int) -> Call:


        call = self.module_call(request_id, SOL, VERTEX_EFFORT, [
            {"type": "input_text", "text": prompts.vertex_repair(count, VERTEX_LIMIT, VERTEX_GOAL, raw)}])
        call.instructions = prompts.patch_instructions(self.instructions)
        return call

    def repair_call(self, call: Call, raw: str, errors: str) -> Call:
        """Asks for the rejected module of `call` again, complete and corrected; one that is only over the vertex cap gets edits."""
        count = vertex_count(errors)
        effort = "high" if call.request_id < 100 else call.effort  # a draft's own effort may be another one
        repair = (self.vertex_call(call.request_id + REPAIR_OFFSET, raw, count) if count else
                  self.module_call(call.request_id + REPAIR_OFFSET, SOL, effort, [
                      {"type": "input_text", "text": prompts.REPAIR.format(errors=library_lines_removed(errors), source=raw)}]))
        if LOW_BUDGET:
            repair.reserve_output = sized_output(repair.model, repair.effort, bool(count), len(raw) / MODULE_CHARS_PER_TOKEN,
                                                 repair.max_output_tokens)
        repair.spare = call.model == LATE and self.best_so_far is not None  # an edit's: lost for good, the version before it goes on
        return repair

    def line_repairs(self, pool: ThreadPoolExecutor, calls: list[Call], names: list[str], rejected: list[tuple[int, str, str]],
                     held: list[float]) -> dict[int, Candidate]:
        """The modules with a small slip that a few line edits correct, a small part of the price of a new module. The money of
        the whole repair stays held meanwhile: what does not render after the edits, or lost a part to them, goes on to it. A
        module that is only over the vertex cap once its slip is gone takes its old place in `rejected`."""
        sent: list[tuple[int, Call]] = []
        for at, (index, raw, errors) in enumerate(rejected):
            if not small_slip(errors) or self.renderer.over(CHAIN_ROOM):
                continue
            ask = Call(calls[index].request_id + LINE_REPAIR_OFFSET, SOL, prompts.LINE_REPAIR_SYSTEM, [
                self.target, {"type": "input_text", "text": prompts.LINE_REPAIR.format(
                    errors=library_lines_removed(errors), source=patch.numbered(raw))}], LINE_REPAIR_EFFORT, LINE_REPAIR_MAX_OUTPUT)
            whole, need, lines = self.repair_call(calls[index], raw, errors), calls[index].asks, self.worst(ask)
            if self.fits(whole, (*held, lines), need) and self.fits_hard(whole, (lines,)):
                held = [*held, lines, self.worst(whole), *need]
            elif not (self.fits(whole, tuple(held), need) and self.fits_hard(whole)) and self.fits(ask, tuple(held), need):
                held = [*held, lines, *need]  # no money for the whole repair anyway
            else:
                continue
            sent.append((at, ask))
        done: dict[int, Candidate] = {}
        for (at, _), reply in zip(sent, self.run_stage(pool, [ask for _, ask in sent]), strict=True):
            index, raw, _ = rejected[at]
            skipped: list[str] = []
            edits = patch.line_edits(raw, reply.output_text, skipped) if reply is not None else []
            mended = fix_module(patch.put_lines(raw, edits)) if edits and not skipped else ""
            complete = len(mended) >= LINE_REPAIR_KEEPS * len(raw) and mended.count(".add(") >= raw.count(".add(")
            if complete and _EXPORT.search(mended):
                outcome = self.render_module(names[index], self.wrap(mended), mended)
                if isinstance(outcome, Candidate):
                    done[index] = outcome
                elif vertex_count(outcome[1]):
                    rejected[at] = (index, mended, outcome[1])
        return done

    def render_module(self, name: str, source: str, raw: str = "") -> Candidate | tuple[str, str]:
        try:
            front = self.renderer.render(source, FRONT_JUDGE)
            views = zoomed_views(front)
            grid = to_jpeg(self.renderer.render(source, GRID_VIEW))
        except RenderRejected as rejection:
            if raw and raw not in self.flat and vertex_count(rejection.detail_json) and source == self.wrap(raw):
                self.flat.add(raw)  # over the vertex cap and nothing else: once more in the flat form
                outcome = self.render_module(name, self.wrap(raw), raw)
                if isinstance(outcome, Candidate):
                    return outcome
                self.flat.discard(raw)
            safe = safe_curves(raw, rejection.detail_json) if raw and source == self.wrap(raw) else None
            if safe is not None:  # an invalid point stopped a curve: the same module once more without that point
                outcome = self.render_module(name, self.wrap(safe), safe)
                if isinstance(outcome, Candidate):
                    return outcome
            self.heavy = vertex_count(rejection.detail_json) or self.heavy
            return source, rejection.detail_json
        candidate = Candidate(name, source, view_sheet(views), grid, raw, views)
        if self.background and not self.renderer.over(CHAIN_ROOM + 6):
            try:
                painted = self.renderer.render(source, replace(FRONT_JUDGE, bg_color=self.background))
                candidate.paints = zoomed_views(front, paint=painted)
            except (ExchangePending, WitnessError, RenderUnavailable):
                raise
            except Exception as error:
                if short_of_memory(error):
                    raise MemoryError(str(error)) from error
                candidate.paints = []
        candidate.shots = judge_shots(front)
        return candidate

    def working_edits(self, name: str, base: str, reply: Response) -> Candidate | None:
        """The module of a large edit without the edits that keep it from rendering: the reply's halves, then their halves,
        each added to what renders so far; the ones left out are tried once more at the end."""
        edits = patch.line_edits(base, reply.output_text)
        good: list[patch.Edit] = []
        before: list[patch.Edit] = []  # what rendered before the last edits joined it
        left: list[patch.Edit] = []
        tries = 0
        slow = 0

        def renders(keep: list[patch.Edit]) -> bool:
            nonlocal tries, slow
            tries += 1
            try:
                self.renderer.render(self.wrap(fix_module(patch.put_lines(base, keep))), FRONT_JUDGE)
            except RenderRejected as rejection:
                slow += "RENDER_TIMEOUT:" in rejection.detail_json
                return False
            return True

        def grow(chunk: list[patch.Edit]) -> None:
            nonlocal good, before
            if tries >= LATE_TRIES or slow >= 2 or self.renderer.over(CHAIN_ROOM):
                return
            if renders(good + chunk):
                before, good = good, good + chunk
            elif len(chunk) > 1:
                grow(chunk[:len(chunk) // 2])
                grow(chunk[len(chunk) // 2:])
            else:
                left.extend(chunk)

        if len(edits) < 2:
            return None
        grow(edits[:len(edits) // 2])
        grow(edits[len(edits) // 2:])
        if good and len(left) > 1:
            again, left = left, []
            grow(again)
        if not good:
            return None
        for keep in (good, before):
            raw = fix_module(patch.put_lines(base, keep))
            outcome = self.render_module(name, self.wrap(raw), raw) if keep else None
            if isinstance(outcome, Candidate):
                outcome.notes = reply.output_text.split("<<<<<")[0].strip()[:2000]
                return outcome
            if outcome is None or "TIMEOUT_EXCEEDED" not in outcome[1]:
                return None
        return None

    def modules(self, pool: ThreadPoolExecutor, calls: list[Call], names: list[str],
                bases: dict[int, str] | None = None, hold: list[float] | None = None) -> list[Candidate | None]:
        results: list[Candidate | None] = [None] * len(calls)
        rejected: list[tuple[int, str, str]] = []
        waiting = []
        lined: dict[int, Response] = {}  # replies whose line edits can be tried one by one
        over: dict[int, str] = {}  # why their modules were rejected
        for index, reply in enumerate(self.run_stage(pool, calls)):
            if reply is not None and bases is not None and index in bases:
                if calls[index].model == LATE and patch.line_edits(bases[index], reply.output_text):
                    lined[index] = reply
                applied = (patch.apply_lines if calls[index].model == LATE else patch.apply)(bases[index], reply.output_text, extract_source)
                raw = applied.code if applied.code is not None and _EXPORT.search(applied.code) else None
                if raw is not None:
                    self.patch_ratios.append(1.0 if applied.full else _visible_tokens(reply) / max(1.0, len(bases[index]) / MODULE_CHARS_PER_TOKEN))
            else:
                raw = extract_source(reply.output_text) if reply is not None else None
            if raw is None:
                continue
            raw = fix_module(raw)
            outcome = self.render_module(names[index], self.wrap(raw), raw)
            if isinstance(outcome, Candidate):
                outcome.notes = reply.output_text.split("```")[0].strip()[:2000]
                results[index] = outcome
                waiting += calls[index].asks
            else:
                rejected.append((index, raw, outcome[1]))
                over[index] = outcome[1]
        for item in list(rejected):  # line edits that do not render keep the ones that do; a module that is only over the
            # vertex cap is first repaired as any module, so that all its edits stay
            index, _, errors = item
            if index in lined and not vertex_count(errors):
                results[index] = self.working_edits(names[index], bases[index], lined[index])
                if results[index] is not None:
                    waiting += calls[index].asks
                    rejected.remove(item)
        for index, outcome in self.line_repairs(pool, calls, names, rejected, [*waiting, *(hold or ())]).items():
            if index in lined:
                outcome.notes = lined[index].output_text.split("<<<<<")[0].strip()[:2000]
            results[index] = outcome
            waiting += calls[index].asks
        rejected = [item for item in rejected if results[item[0]] is None]
        if self.renderer.over(CHAIN_ROOM):
            rejected = []
        repairs = [self.repair_call(calls[index], raw, errors) for index, raw, errors in rejected]
        if LOW_BUDGET:



            held = [*waiting]
            sent = []
            for item, repair in zip(rejected, repairs, strict=True):
                need = calls[item[0]].asks
                if self.fits(repair, tuple(held), need) and self.fits_hard(repair):
                    held += [self.worst(repair), *need]
                    sent.append((item, repair))
            rejected, repairs = [item for item, _ in sent], [repair for _, repair in sent]
        if hold is not None:
            admitted: list[tuple[tuple[int, str, str], Call]] = []
            for item, call in zip(rejected, repairs, strict=True):
                if self.budget.allows([*(estimate(c) for _, c in admitted), estimate(call), *hold], keep_calls=TAIL_KEEP_CALLS,
                                      keep_credits=self.end_reserve):
                    admitted.append((item, call))
            rejected, repairs = [item for item, _ in admitted], [call for _, call in admitted]
        for (index, rejected_raw, errors), reply in zip(rejected, self.run_stage(pool, repairs), strict=True):
            if reply is not None and vertex_count(errors):
                applied = patch.apply(rejected_raw, reply.output_text, extract_source)
                raw = applied.code if applied.code is not None and _EXPORT.search(applied.code) else None
            else:
                raw = extract_source(reply.output_text) if reply is not None else None
            if raw is not None:
                raw = fix_module(raw)
                outcome = self.render_module(names[index], self.wrap(raw), raw)
                if isinstance(outcome, Candidate):
                    results[index] = outcome
        for index, reply in lined.items():
            if results[index] is None and vertex_count(over.get(index, "")):
                results[index] = self.working_edits(names[index], bases[index], reply)
        return results

    @staticmethod
    def parse_judgement(labels: dict[str, Candidate], replies: list[Response | None]) -> dict[str, Judgement]:
        scores: dict[str, list[float]] = {}
        fixes: dict[str, list[str]] = {}
        for reply in replies:
            if reply is None:
                continue
            try:
                entries = json.loads(reply.output_text)["candidates"]
            except (ValueError, KeyError, TypeError):
                continue
            seen = set()
            for entry in entries:
                label = entry.get("label")
                if label not in labels or label in seen:
                    continue
                seen.add(label)
                penalties = [entry[k] for k in ("front_left", "front_right", "front_below", "front_above")]
                score = sum(min(10, max(0, int(p))) for p in penalties) / 4
                if int(entry["garbage_sides"]) >= 3:
                    score += GARBAGE_PENALTY
                if "grid" in entry:
                    score += GRID_WEIGHT * min(10, max(0, int(entry["grid"])))
                scores.setdefault(label, []).append(score)
                fixes.setdefault(label, []).extend(str(f) for f in entry.get("fixes", [])[:6])
        return {
            labels[label].name: Judgement(sum(values) / len(values), list(dict.fromkeys(fixes[label]))[:8])
            for label, values in scores.items()
        }

    def scores(self, pool: ThreadPoolExecutor, candidates: list[Candidate], request_id: int,
               instructions: str = prompts.SELECT_CLOSE) -> dict[str, Judgement]:
        ordered = candidates.copy()
        random.Random(f"{self.seed}:{self.digest}:{request_id}").shuffle(ordered)
        labels = {chr(65 + i): candidate for i, candidate in enumerate(ordered)}
        maps = [labels, labels]
        sequences = [list(labels), list(reversed(labels))]
        calls = []
        for offset, (labels, order) in enumerate(zip(maps, sequences, strict=True)):
            content: list[dict[str, Any]] = [{"type": "input_text", "text": "TARGET:"}, self.target, *self.closeup]
            for label in order:
                content += [
                    {"type": "input_text", "text": f"CANDIDATE {label} FRONT VIEWS:"},
                    {"type": "input_image", "image_url": data_url(labels[label].front), "detail": "high"},
                    {"type": "input_text", "text": f"CANDIDATE {label} GRID:"},
                    {"type": "input_image", "image_url": data_url(labels[label].sides), "detail": "high"},
                ]
            calls.append(Call(request_id + offset, SOL, instructions, content, SELECT_EFFORT, SELECT_MAX_OUTPUT,
                              text=prompts.select_close_schema(list(labels))))
        replies = self.run_stage(pool, calls)
        judgements = self.parse_judgement(maps[0], replies)
        for candidate in candidates:
            if candidate.name in judgements:
                candidate.fixes = judgements[candidate.name].fixes
        return judgements

    def select(self, pool: ThreadPoolExecutor, candidates: list[Candidate], parents: set[str], keep: int,
               request_id: int) -> list[Candidate]:
        if len(candidates) <= keep:
            return candidates
        judgements = self.scores(pool, candidates, request_id)
        if not judgements and parents:
            return ([c for c in candidates if c.name in parents] + [c for c in candidates if c.name not in parents])[:keep]

        def rank(item: tuple[int, Candidate]) -> tuple[float, int]:
            index, candidate = item
            judgement = judgements.get(candidate.name)
            score = judgement.score if judgement else 99.0
            return (score + (PARENT_MARGIN if candidate.name in parents else 0.0), index)

        return [candidate for _, candidate in sorted(enumerate(candidates), key=rank)[:keep]]


    def read_text(self, pool: ThreadPoolExecutor) -> str:


        content = [{"type": "input_text", "text": prompts.TR_USER}, self.target, *self.closeup]
        call = Call(TEXT_READ_ID, SOL, prompts.TR_SYSTEM, content, "high", 16384, text=prompts.tr_schema())
        try:
            reply = self.run_stage(pool, [call])[0]
            items = json.loads(reply.output_text)["texts"] if reply is not None else []
        except (ValueError, TypeError, KeyError, AttributeError):
            return ""
        agreed = None
        if any(readable(item.get("text", "")) for item in items[:12]):
            check = Call(TEXT_CHECK_ID, SOL, prompts.TR_SYSTEM, content, "max", 16384, text=prompts.tr_schema())
            try:
                second = self.run_stage(pool, [check])[0]
                agreed = {text_key(c.get("text", "")) for c in json.loads(second.output_text)["texts"]} if second is not None else None
            except (ValueError, TypeError, KeyError, AttributeError):
                agreed = None
        lines = []
        for item in items[:12]:
            text = str(item.get("text", "")).strip()
            if agreed is not None and text_key(text) not in agreed:
                continue
            if readable(text):
                lines.append(f'- "{text}" on {item.get("where", "")}; colour: {item.get("colour", "")}; style: '
                             f'{item.get("style", "")}; size: {item.get("size", "")}')
        if not lines:
            return ""
        return ("\n\nVISIBLE TEXT IN THE PHOTO (read once from the photo, letter by letter): reproduce every item below exactly as "
                "written here, letter by letter (keep unusual spellings), in the same place, colour, style and size, and keep all "
                "of it in every version of the module; never drop text that another version had.\n" + "\n".join(lines))

    def run_stages(self, plan: StagePlan) -> str:
        if not self.slant_routed:
            plan = without_playbook(plan)
        self.plan = plan
        self.renderer.cap = plan.render_cap
        self.wrapper = chain_wrapper(plan.fill)
        self.end_reserve = 2 * worst_case(SOL, 4000, 11, SELECT_MAX_OUTPUT)
        if LOW_BUDGET and plan.draft_keep <= 1:
            self.end_reserve = 0.0
        closeup = object_closeup(self.image)
        if closeup is not None:
            self.closeup = [{"type": "input_image", "image_url": data_url(closeup), "detail": "high"}]
        with ThreadPoolExecutor(max_workers=8, thread_name_prefix="miner404") as pool:
            block = self.read_text(pool)
            if block:
                self.instructions = self.instructions + block
            survivors = self.drafted(pool, plan, OPENING_ID if plan.usual else DRAFT_ID)
            if plan.usual:  # a draft that draws nothing is no start: the usual plan begins with one of its own
                survivors = [draft for draft in survivors if draws(draft)]
            if not survivors and plan.usual:
                plan = self.plan = plan.usual
                self.late_losses = self.heavy = 0
                survivors = self.drafted(pool, plan, DRAFT_ID)
            routed = list(plan.steps)
            if not survivors:
                guard = [{"type": "input_text", "text": prompts.DRAFT_GUARD}]
                calls = [self.module_call(REDRAFT_ID + i, SOL, "high", guard, draft.start)
                         for i, draft in enumerate(plan.drafts[:3])]
                survivors = [c for c in self.modules(pool, calls, [f"e{i}" for i in range(len(calls))]) if c is not None]
            if not survivors:
                calls = [self.module_call(REDRAFT_ID + 5, SOL, "xhigh", guard, plan.drafts[0].start)]
                survivors = [c for c in self.modules(pool, calls, ["e5"]) if c is not None]
            if not survivors:
                return fallback_module(self.image)
            self.best_so_far = survivors[0].source
            drafts = survivors
            survivors = self.drafts_kept(pool, survivors, plan)
            kept = list(survivors)
            survivors = [self.merged_pick(pool, drafts, survivors[0]), *survivors[1:]]
            for round_index in range(1, plan.merge_rounds):
                merged = survivors[0]
                survivors[0] = self.merged_pick(pool, [merged, *drafts], merged, 20 * round_index)
            self.best_so_far = survivors[0].source
            self.face_on(pool, survivors[0])
            if plan.draft_review:  # round 1 gets the reviewed weaknesses of the chosen draft
                self.gate_notes = self.draft_review_notes(pool, survivors[0])
            steps = list(routed)
            survivors = self.run_steps(pool, survivors, routed, steps, 0, len(steps))
            survivors = self.run_tail(pool, survivors)
            winner = self.select(pool, survivors, set(), 1, FINAL_SELECT_ID)[0]
            self.last_money = 0.0  # a repair of the finished module comes before the last edits
            winner = self.unstretched(pool, winner)
            shipped = self.unflagged(winner, [*survivors, *kept, *drafts])
            if shipped is None:
                return fallback_module(self.image)
            winner = shipped
            self.best_so_far = winner.source
            self.end_others = [*survivors, *kept, *drafts]
            with self.renderer.reserving(OPTIONAL_ROOM):
                winner = self.speed_guard(pool, winner, self.end_others)
                self.best_so_far = winner.source
                source = self.fitted_last(winner, plan)
            return source

    def drafted(self, pool: ThreadPoolExecutor, plan: StagePlan, first_id: int) -> list[Candidate]:
        """The drafts of `plan` that give a module that renders."""
        calls = [self.module_call(first_id + i, draft.model, draft.effort, [], draft.start) for i, draft in enumerate(plan.drafts)]
        for call, draft in zip(calls, plan.drafts, strict=True):
            call.max_output_tokens = draft.cap or call.max_output_tokens
            if plan.large_draft and self.large():
                call.effort, call.max_output_tokens = plan.large_draft
        return [c for c in self.modules(pool, calls, [f"d{i}" for i in range(len(calls))]) if c is not None]

    def run_steps(self, pool: ThreadPoolExecutor, survivors: list[Candidate], routed: list[Step], steps: list[Step],
                  start: int, stop: int) -> list[Candidate]:
        plan = self.plan
        for index in range(start, stop):
            if self.renderer.over(CHAIN_ROOM):
                break
            if plan.dense_from and index == plan.late_first and (plan.sol_first or not index):
                self.dense = self.budget.credits >= plan.dense_from
            if self.dense:
                self.bare(survivors[0])
            if index or not plan.late_first:
                steps[index:] = self.fit_rest(list(routed), index, survivors[0])
            step = steps[index]
            if plan.large_form and self.late and index > plan.late_first and (self.edited if plan.sol_first else survivors[0].parent is not None) and self.large():
                step = replace(step, nudge=plan.large_form)
            survivors = self.advance(pool, survivors, step, index)
            self.best_so_far = survivors[0].source
        return survivors

    def bare(self, module: Candidate) -> None:
        """Takes the layout out of the module's text; what is remembered of the text goes over to the new one."""
        raw, module.raw = module.raw, layout.bare(module.raw)
        if raw in self.flat:
            self.flat.add(module.raw)

    def run_tail(self, pool: ThreadPoolExecutor, survivors: list[Candidate]) -> list[Candidate]:







        if LOW_BUDGET and (self.cut or self.late):
            return survivors
        for number, step in enumerate(self.plan.tail):
            index = len(self.plan.steps) + number
            if self.renderer.over(CHAIN_ROOM) or any(_flagged(candidate.raw) for candidate in survivors):
                break
            calls: list[Call] = []
            bases: dict[int, str] = {}
            for position, parent in enumerate(survivors):
                request_id = REWRITE_BASE * (index + 1) + 10 * position
                extra = self.vertex_note() + (self.gate_notes if "gate" in step.info else "") + step.nudge
                call = self.rewrite_call(request_id, *step.rewrites[0], parent, "", extra, step.patch)
                call.max_output_tokens = TAIL_MAX_OUTPUT
                if step.fallback and not (self.fits(call) and self.fits_hard(call)):
                    call = self.rewrite_call(request_id, *step.fallback, parent, "", extra, step.patch)
                    call.max_output_tokens = TAIL_MAX_OUTPUT
                if step.patch:
                    bases[position] = parent.raw
                calls.append(call)
            asks = [estimate(self.ask_call(0, b"", b"", angle, TAIL_ASK_MAX_OUTPUT))
                    for _ in survivors for angle in GATE_ANGLES[:step.gate_views]]
            if not self.budget.allows([*(estimate(call) for call in calls), *asks], keep_calls=TAIL_KEEP_CALLS,
                                      keep_credits=self.end_reserve):
                break
            if LOW_BUDGET and not self.budget.allows([self.lean_held(), *(self.worst(call, call.max_output_tokens) for call in calls), *asks]):
                break
            told, self.heavy = self.heavy, 0
            children = self.modules(pool, calls, [f"r{index}.{position}.0" for position in range(len(survivors))],
                                    bases if step.patch else None, hold=asks)
            if all(child is None for child in children):  # nothing came of it: the next rewrite is told again
                self.heavy = self.heavy or told
            kept = list(survivors)
            for position, child in enumerate(children):
                if child is None:
                    continue
                child.parent = survivors[position]
                if not _flagged(child.raw) and self.judge_pick(pool, survivors[position], child,
                                                               SELECT_ID + 10 * (index + 1) + 2 * position, index,
                                                               step.gate_views, TAIL_ASK_MAX_OUTPUT):
                    kept[position] = child
                self.history.append((index, child.notes, kept[position] is child))
                self.changes.append((index, code_changes(survivors[position].raw, child.raw), kept[position] is child))
                self.log_step(index, kept[position] is child)
            survivors = kept
            self.best_so_far = survivors[0].source
        return survivors

    def unstretched(self, pool: ThreadPoolExecutor, winner: Candidate) -> Candidate:


        if not stretches_whole_object(winner.raw):
            return winner
        for request_id, text in ((9790, 'In this step change only how the proportions are made. The module scales the whole object, or the group that holds it, by different amounts along different axes. Remove that scale and build the same proportions into the parts by changing the numbers that define them: the size arguments of each geometry (widths, heights, depths, radii, lengths), the points of profiles, shapes and paths, and the positions of the parts. Do not move the stretch into another scale: no scale.set, scale.x, scale.y, scale.z or geometry.scale with different values along different axes for this. Keep every other part, color and material as it is.'), (9791, "This step has one job. The module stretches the whole object, or the group that holds all of it, with a scale that differs between the axes (a scale.set with unequal values, or a scale.x, scale.y or scale.z set on that object). Remove that scale and give the object the same final proportions through the parts themselves:\n1. Work out the factor the stretch applies along X, along Y and along Z.\n2. Change every part's own size parameters by those factors: widths, heights and depths, radii and lengths, profile and path points, extrusion depths.\n3. Move every part by the same factors: multiply each position along X, Y and Z, nested groups and instances included.\n4. For a rotated part, apply the factors along the object's axes, not along the part's own axes.\n5. Use no scale call with different values along different axes for this, on any object or geometry.\nThen check the renders against the target: the overall width, height and depth must match it as before. Keep every color, material, texture, count and detail, and the structure of the code, exactly as they are; change only the numbers this needs.")):
            call = self.rewrite_call(request_id, SOL, "xhigh", winner, "", " " + text)
            if LOW_BUDGET:


                call.reserve_output, call.hard = call.max_output_tokens, True
                if not self.budget.allows([self.lean_held(), self.worst(call)], keep_calls=2):
                    break
            else:
                text_chars = len(call.instructions) + sum(len(c.get("text", "")) for c in call.content)
                images = sum(1 for c in call.content if c["type"] == "input_image")
                if not self.budget.allows([worst_case(call.model, text_chars, images, call.max_output_tokens)], keep_calls=2):
                    break
            fixed = self.modules(pool, [call], [f"fx{request_id}"])[0]
            if fixed is not None and not stretches_whole_object(fixed.raw) and not stretches_by_edits(fixed.raw) and \
                    _nonuniform_scales(fixed.raw) <= _nonuniform_scales(winner.raw):
                fixed.parent = winner.parent
                return fixed
        clean = winner.parent
        while clean is not None and (stretches_whole_object(clean.raw) or stretches_by_edits(clean.raw)):
            clean = clean.parent
        return clean if clean is not None else winner

    @staticmethod
    def unflagged(winner: Candidate, others: list[Candidate]) -> Candidate | None:




        seen: set[int] = set()
        for start in (winner, *others):
            node = start
            while node is not None and id(node) not in seen:
                seen.add(id(node))
                if not stretches_whole_object(node.raw) and not stretches_by_edits(node.raw):
                    return node
                node = node.parent
        return None

    def speed_guard(self, pool: ThreadPoolExecutor, winner: Candidate, others: list[Candidate]) -> Candidate:







        if not winner.raw:
            return winner
        work = texcost.texture_work(winner.raw)
        if work is None or work.ms < texcost.LIMIT_MS:
            cost = geocost.geometry_work(winner.raw)
            if cost is None or cost.ms < geocost.LIMIT_MS:
                return winner
            return self.lighter(winner, others) or winner
        fast = self.speed_repair(pool, winner, work)
        if fast is not None:
            return fast
        return self.lighter(winner, others) or winner

    @staticmethod
    def lighter(winner: Candidate, others: list[Candidate]) -> Candidate | None:



        seen = {id(winner)}
        checked = 0
        for start in (winner.parent, *others):
            node = start
            while node is not None and id(node) not in seen and checked < SPEED_FALLBACKS:
                seen.add(id(node))
                if node.raw and not _flagged(node.raw):
                    checked += 1
                    if _light(node.raw):
                        return node
                node = node.parent
        return None

    def speed_repair(self, pool: ThreadPoolExecutor, winner: Candidate, work: texcost.Work) -> Candidate | None:






        call = self.module_call(SPEED_REPAIR_ID, SOL, "high", [
            {"type": "input_text", "text": prompts.speed_repair(work.heaviest(SPEED_HINTS), winner.raw)}])
        call.instructions = prompts.patch_instructions(self.instructions)
        call.max_output_tokens = TAIL_MAX_OUTPUT
        if LOW_BUDGET:
            call.reserve_output, call.hard = call.max_output_tokens, True
            if not self.budget.allows([self.lean_held(), self.worst(call)]):
                return None
        elif not self.budget.allows([self.worst(call)]):
            return None
        reply = self.run_stage(pool, [call])[0]
        if reply is None:
            return None
        applied = patch.apply(winner.raw, reply.output_text, extract_source)
        raw = applied.code if applied.code is not None and _EXPORT.search(applied.code) else None
        raw = fix_module(raw) if raw is not None else None
        if raw is None or _flagged(raw) or _nonuniform_scales(raw) > _nonuniform_scales(winner.raw):
            return None
        if not _light(raw):
            return None
        source = self.wrap(raw)
        try:
            self.renderer.render(source, FRONT_JUDGE)
        except RenderRejected:
            return None
        return Candidate(f"{winner.name}.fast", source, b"", b"", raw, parent=winner)

    def fitted_last(self, winner: Candidate, plan: StagePlan) -> str:
        if not winner.raw:
            return winner.source
        wrapper = chain_wrapper(plan.fill, True)
        exceeded = self.renderer.exceeded
        source = self.wrap(winner.raw, wrapper)
        try:
            self.renderer.render(source, FRONT_JUDGE)
        except RenderRejected:
            if self.renderer.exceeded == exceeded:
                return winner.source
            return self.walk_back(winner, wrapper)
        shipped = self.angled(source)
        if self.renderer.exceeded == exceeded:
            return shipped
        return self.walk_back(winner, wrapper)

    def walk_back(self, winner: Candidate, wrapper: str) -> str:
        """An older version when the winner's last form took too long to run: the first one whose own last form is drawn in time.
        When none is, the nearest one as it was drawn in its round."""
        tried = {winner.raw}
        rendered = 0
        nearest = ""
        seen = {id(winner)}
        for start in (winner.parent, *self.end_others):
            node = start
            while node is not None and id(node) not in seen and rendered < WALK_RENDERS:
                seen.add(id(node))
                if node.raw and node.raw not in tried and not _flagged(node.raw) and _light(node.raw):
                    tried.add(node.raw)
                    rendered += 1
                    nearest = nearest or node.source
                    exceeded = self.renderer.exceeded
                    source = self.wrap(node.raw, wrapper)
                    try:
                        self.renderer.render(source, FRONT_JUDGE)
                    except RenderRejected:
                        if self.renderer.exceeded == exceeded:
                            return node.source
                        node = node.parent
                        continue
                    shipped = self.angled(source)
                    if self.renderer.exceeded == exceeded:
                        return shipped
                node = node.parent
        return nearest or winner.source

    def angled(self, source: str) -> str:


        try:
            best, _ = angle.best_angle(self.image, source, lambda s: self.renderer.render(s, LEVEL_VIEW))
            if best == angle.DEFAULT:
                return source
            turned = angle.with_angle(source, best)
            self.renderer.render(turned, FRONT_JUDGE)
            return turned
        except (ExchangePending, WitnessError, RenderUnavailable):
            raise
        except Exception as error:
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
            return source

    def face_on(self, pool: ThreadPoolExecutor, draft: Candidate) -> bool:


        try:
            if self.slant_routed or prompts.FO_OLD not in self.instructions or _TILT not in draft.source:
                return False
            level = draft.source.replace(_TILT, "", 1)
            boxes = []


            saved = (set(self.renderer.rendered), self.renderer.give_ups, self.renderer.refused)
            try:
                for theta in (0, 90):
                    png = self.renderer.render(level, replace(LEVEL_VIEW, thetas=(theta,)))
                    rgb = Image.open(io.BytesIO(png)).convert("RGB").resize((measure_own.S, measure_own.S), Image.BILINEAR)
                    mask = measure_own.render_mask(np.asarray(rgb).astype(np.float32))
                    if mask.sum() <= 20:
                        return False
                    ys, xs = np.nonzero(mask)
                    boxes.append((int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1)))
            except (ExchangePending, WitnessError, RenderUnavailable):
                raise
            except Exception as error:
                if short_of_memory(error):
                    raise MemoryError(str(error)) from error
                return False
            finally:
                self.renderer.rendered, self.renderer.give_ups, self.renderer.refused = saved
            (h0, w0), (h90, w90) = boxes
            if max(h0, h90) >= FO_FLAT * max(w0, w90):
                return False
            rgb = measure_own.rgb256(self.image)
            bg, noise, band = measure_own._plane(rgb)
            outline = None
            for k in (1.0, 0.75, 0.5):
                outline = measure_own._seg(rgb, bg, noise, band, k)
                if outline is not None:
                    break
            if outline is None or 1.0 / measure_own.aspect(outline) < FO_PHOTO:
                return False
            ask = Call(FACE_ON_ID, SOL, prompts.FO_SYSTEM, [{"type": "input_text", "text": prompts.FO_USER}, self.target],
                       "high", GATE_LOW_MAX_OUTPUT, text=prompts.fo_schema())
            reply = self.run_stage(pool, [ask])[0]
            if reply is None or json.loads(reply.output_text).get("answer") != "yes":
                return False
        except (ExchangePending, WitnessError, RenderUnavailable):
            raise
        except Exception as error:
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
            return False
        self.instructions = self.instructions.replace(prompts.FO_OLD, prompts.FO_NEW, 1)
        self.fo_pending = True
        return True

    def stands(self, source: str) -> bool:


        try:
            level = source.replace(_TILT, "", 1)
            boxes = []
            saved = (set(self.renderer.rendered), self.renderer.give_ups, self.renderer.refused)
            try:
                for theta in (0, 90):
                    png = self.renderer.render(level, replace(LEVEL_VIEW, thetas=(theta,)))
                    rgb = Image.open(io.BytesIO(png)).convert("RGB").resize((measure_own.S, measure_own.S), Image.BILINEAR)
                    mask = measure_own.render_mask(np.asarray(rgb).astype(np.float32))
                    if mask.sum() <= 20:
                        return False
                    ys, xs = np.nonzero(mask)
                    boxes.append((int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1)))
            finally:
                self.renderer.rendered, self.renderer.give_ups, self.renderer.refused = saved
            (h0, w0), (h90, w90) = boxes
            return max(h0, h90) >= FO_STAND * max(w0, w90)
        except (ExchangePending, WitnessError, RenderUnavailable):
            raise
        except Exception as error:
            if short_of_memory(error):
                raise MemoryError(str(error)) from error
            return False

    def drafts_kept(self, pool: ThreadPoolExecutor, drafts: list[Candidate], plan: StagePlan) -> list[Candidate]:
        ordered = self.select(pool, drafts, set(), len(drafts) - 1 if len(drafts) > plan.draft_keep else plan.draft_keep, SELECT_ID)
        if len(drafts) <= plan.draft_keep:
            return ordered
        kept, starts = [], set()
        for draft in ordered:
            start = plan.drafts[int(draft.name[1:])].start
            if start not in starts:
                starts.add(start)
                kept.append(draft)
        kept += [draft for draft in ordered if draft not in kept]
        return kept[:plan.draft_keep]

    def advance(self, pool: ThreadPoolExecutor, survivors: list[Candidate], step: Step, index: int) -> list[Candidate]:
        self.hold_last(survivors[0].raw)
        if self.p12_done:
            self.cut = True
            return survivors
        select_id = SELECT_ID + 10 * (index + 1)
        calls, names, owners = [], [], []
        made: list[tuple[Candidate, str, str]] = []
        bases: dict[int, str] = {}
        asks = tuple(self.gate_reserve(step.gate_views)) if LOW_BUDGET and not self.alone(index) else ()
        held = []
        full = []
        for position, parent in enumerate(survivors):
            focus = step.focus[position % len(step.focus)] if step.focus else ""
            for number, (model, effort) in enumerate(step.rewrites):
                request_id = REWRITE_BASE * (index + 1) + 10 * position + number
                extra = self.vertex_note() + (self.gate_notes if "gate" in step.info else "") + step.nudge
                call = self.rewrite_call(request_id, model, effort, parent, focus, extra, step.patch)
                if step.fallback and not (self.fits(call, tuple(held), asks) and self.fits_hard(call, tuple(full))):
                    call = self.rewrite_call(request_id, *step.fallback, parent, focus, extra, step.patch)
                if LOW_BUDGET:
                    floor = LIGHT_NEED if call.model == LATE else TC_FLOOR_PATCH if step.patch else TC_FLOOR
                    while (floor < call.max_output_tokens
                           and not (self.fits(call, tuple(held), asks) and self.fits_hard(call, tuple(full)))):
                        call.max_output_tokens = max(floor, call.max_output_tokens - 1000)
                    if step.short and call.max_output_tokens < LATE_NEED:
                        call = self.short_edit(request_id, parent, focus, extra, step, lambda one: (
                            self.fits(one, tuple(held), asks) and self.fits_hard(one, tuple(full))))
                    if not (self.fits(call, tuple(held), asks) and self.fits_hard(call, tuple(full))):
                        continue
                    if step.patch and index == P12_STEP and not self.p12_done:
                        call = self.p12_swap(call, request_id, parent, focus, extra, len(asks), tuple(full))
                    held += [self.worst(call), *asks]
                    full.append(self.worst(call, call.max_output_tokens))
                    call.asks = asks
                if step.patch:
                    bases[len(calls)] = parent.raw
                calls.append(call)
                names.append(f"r{index}.{position}.{number}")
                made.append((parent, focus, extra))
                owners.append(position)
        if any(getattr(one, "p12", False) for one in calls):
            self.p12_done = True
        sent = self.budget.calls
        told, self.heavy = self.heavy, 0
        children = self.modules(pool, calls, names, bases if step.patch else None)
        if self.p12_done and all(child is None for child, one in zip(children, calls, strict=True) if getattr(one, "p12", False)):
            self.p12_done = False
        if LOW_BUDGET and (self.budget.calls == sent or any((one.model, one.effort) not in self.plan.steps[index].rewrites
                                                             for one in calls)):
            self.cut = True
        for k, call in enumerate(calls):


            if (children[k] is not None or call.request_id not in self.capped or call.effort != "max" or step.patch
                    or not step.fallback or step.fallback[1] == "max"):
                continue
            parent, focus, extra = made[k]
            again = self.rewrite_call(call.request_id + WALL_RESEND_OFFSET, *step.fallback, parent, focus, extra, step.patch)
            if LOW_BUDGET:
                waiting = tuple(ask for child, one in zip(children, calls, strict=True) if child is not None for ask in one.asks)
                if not (self.fits(again, waiting, asks) and self.fits_hard(again)):
                    continue
                again.asks = asks
                self.cut = True
            children[k] = self.modules(pool, [again], [names[k]])[0]
        if all(child is None for child in children):  # nothing came of it: the next rewrite is told again
            self.heavy = self.heavy or told
        for owner, child in zip(owners, children, strict=True):
            if child is not None:
                child.parent = survivors[owner]
        kept = list(survivors)
        for owner, child in zip(owners, children, strict=True):
            if child is not None:
                large = calls[owners.index(owner)].model == LATE
                if large:  # the edit is paid, so the money kept back until now may pay for its check
                    self.budget.safety = min(self.budget.safety, CLOSE_ROOM)
                self.unasked = False
                if self.judge_pick(pool, survivors[owner], child, select_id + max(2, step.gate_views) * owner, index, step.gate_views) or (
                        large and self.unasked and same_size(survivors[owner], child)):
                    kept[owner] = child
                    self.edited |= large
                self.history.append((index, child.notes, kept[owner] is child))
                self.changes.append((index, code_changes(survivors[owner].raw, child.raw), kept[owner] is child))
                self.log_step(index, kept[owner] is child)
        return kept

    def short_edit(self, request_id: int, parent: Candidate, focus: str, extra: str, step: Step, fits: Callable[[Call], bool]) -> Call:
        """A later edit by LATE with room for less than LATE_NEED output tokens: at high effort and asked for the most important
        changes first while step.short tokens fit, so that an answer cut at its cap loses the least; else at medium effort."""
        told = extra + prompts.SHORT_LATE if self.plan.short_text else extra
        for effort, text, floor in (("high", told, step.short), ("medium", extra, LIGHT_NEED))[:1 if HIGH_ONLY else 2]:
            call = self.rewrite_call(request_id, LATE, effort, parent, focus, text, step.patch)
            call.max_output_tokens = min(call.max_output_tokens, LATE_NEED - 1)
            while floor < call.max_output_tokens and not fits(call):
                call.max_output_tokens = max(floor, call.max_output_tokens - 250)
            if call.max_output_tokens >= floor and fits(call):
                break
        return call

    def p12_swap(self, call: Call, request_id: int, parent: Candidate, focus: str, extra: str, views: int,
                 full: tuple[float, ...]) -> Call:








        astra = self.rewrite_call(request_id, ASTRA62, P12_EFFORT, parent, focus, extra, True)
        astra.max_output_tokens = P12_MAX_OUTPUT
        astra.reserve_output, astra.p12 = P12_MAX_OUTPUT, True
        asks = [self.ask_call(0, b"", b"", angle, P12_ASK_MAX_OUTPUT)
                for angle in GATE_ANGLES[:views]]
        if not self.p12_fits([*full, self.p12_estimate(astra), *map(self.p12_estimate, asks)]):
            return call
        held = [*full, *map(self.p12_cost, asks)]
        cap = self.p12_cap(astra, held)
        if cap < P12_MIN_OUTPUT:
            return call
        astra.max_output_tokens = astra.reserve_output = cap
        return astra if self.p12_fits([*held, self.p12_cost(astra)]) else call

    def p12_cap(self, call: Call, others: Sequence[float]) -> int:



        call.max_output_tokens = P12_MAX_OUTPUT
        cost = self.p12_cost(call) + sum(others)
        with self.budget._lock:
            over = self.budget.credits + self.budget._reserved_credits + cost - (CREDIT_LIMIT - P12_ROOM)
        if over <= 0:
            return P12_MAX_OUTPUT
        weights = PRICING["models"][call.model]
        return P12_MAX_OUTPUT - math.ceil(over / min(weights["output_credits_per_token"],
                                                     weights["long_output_credits_per_token"]))

    def p12_estimate(self, call: Call) -> float:



        text_chars = len(call.instructions) + sum(len(c.get("text", "")) for c in call.content)
        images = sum(1 for c in call.content if c["type"] == "input_image")
        return call_credits(call.model, int(text_chars / P12_CHARS_PER_TOKEN) + images * P12_TOKENS_PER_IMAGE,
                            call.max_output_tokens)

    def p12_cost(self, call: Call) -> float:



        return max(self.p12_estimate(call), self.worst(call, call.max_output_tokens))

    def p12_fits(self, estimates: Sequence[float]) -> bool:


        with self.budget._lock:
            return (self.budget.calls + self.budget._reserved_calls + len(estimates) <= CALL_LIMIT
                    and self.budget.credits + self.budget._reserved_credits + sum(estimates) <= CREDIT_LIMIT - P12_ROOM)

    def p12_reserve(self, estimate: float) -> bool:

        with self.budget._lock:
            if (self.budget.calls + self.budget._reserved_calls + 1 > CALL_LIMIT
                    or self.budget.credits + self.budget._reserved_credits + estimate > CREDIT_LIMIT - P12_ROOM):
                return False
            self.budget._reserved_calls += 1
            self.budget._reserved_credits += estimate
            return True

    def last_version(self, source: str | None) -> str | None:
        """The finished module or the best of its cheap last edits, by the picker's word alone."""
        self.last_money, self.lean_free = 0.0, True
        if not self.last_steps():
            return source
        room = not self.renderer.spent(LAST_ROOM) and len(self.renderer.slow) <= LAST_SLOW
        parts = self.unwrapped(source) if source and room else None
        front = self.shown(source) if parts is not None else None
        name = hashlib.sha256(self.image).hexdigest()[:8]
        if front is None:
            print(f"{name} last edits: none, {'no module' if not source else 'no room' if not room else 'no picture' if parts else 'unknown wrapper'}", file=sys.stderr, flush=True)
            return source
        shots = judge_shots(front)
        readable = picker.left(self.image, shots) - (2 * picker.FIRST if height.chosen(self.image) else 0)  # the lean compares two larger close-ups
        most = next((n for n in range(len(self.last_steps()), 0, -1) if picker.FIRST + n + 2 * min(n, picker.GLANCE_KEPT) <= readable), 0)
        made = self.last_edits(source, parts, most) if most else []
        won, lead = picker.best(self.image, [(source, shots), *((one, judge_shots(seen)) for one, seen, _, _ in made)],
                                lambda one: _light(next(raw for other, _, raw, _ in made if other == one)))
        best, writer = (made[won - 1][0], made[won - 1][3]) if won else (source, "")
        if won:
            try:
                self.renderer.render(best, FRONT_JUDGE)
            except RenderRejected:
                best, writer = source, ""
        print(f"{name} last edits: {len(self.last_sent)} asked, {self.last_read} with edits, {len(made)} drawn, "
              f"{f'{writer} stays' if writer else 'the module before them stays'} ({lead:+.3f})", file=sys.stderr, flush=True)
        return best

    def slowed(self) -> int:
        """Previews and modules of this photo that took too long."""
        return len(self.renderer.slow) + self.renderer.exceeded

    def last_steps(self) -> tuple[Step, ...]:
        return self.plan.last_large if max(Image.open(io.BytesIO(self.image)).size) >= LAST_WIDE else self.plan.last

    def shown(self, source: str) -> bytes | None:
        try:
            front = self.renderer.render(source, LEAN_VIEW)
        except RenderRejected:
            return None
        return None if _empty(front) else front

    def unwrapped(self, source: str) -> tuple[str, str] | None:
        """The module and the wrapper that a finished source is made of; None when they do not give the same source again."""
        at = source.rfind(WRAPPER[:33])
        raw, wrapper = source[len(FACTORY_JS):at - 1].replace("function __asset404(", "export default function generate(", 1), source[at:]
        return (raw, wrapper) if at > 0 and self.wrap(raw, wrapper) == source else None

    def last_edits(self, source: str, parts: tuple[str, str], most: int) -> list[tuple[str, bytes, str, str]]:
        """Up to `most` versions that draw: source, close-ups, module and writer of each. The first one that is too slow to draw ends
        them all: each such preview takes minutes, here and in a replay."""
        raw, self.wrapper = parts
        parent = self.render_module("last", source, raw)
        if not isinstance(parent, Candidate):
            return []
        waiting, made, before = list(enumerate(self.last_steps()[:most])), [], self.slowed()
        with ThreadPoolExecutor(max_workers=8, thread_name_prefix="miner404") as pool:
            while waiting and self.slowed() == before and not self.renderer.spent(LAST_ROOM):
                calls: list[Call] = []
                for number, step in waiting:
                    call = self.last_call(LAST_ID + number, step, parent)
                    if not self.fits_hard(call, tuple(self.worst(one, one.max_output_tokens) for one in calls)):
                        break
                    calls.append(call)
                if not calls:
                    break
                waiting = waiting[len(calls):]
                self.last_sent += [call.request_id for call in calls]
                for call, reply in zip(calls, self.run_stage(pool, calls), strict=True):
                    codes = [] if reply is None else list(self.last_codes(raw, reply.output_text))
                    self.last_read += bool(codes)
                    child = None
                    for code in codes:
                        child = child or (self.last_child(parent, code) if self.slowed() == before else None)
                    if child is not None and child[0] not in [one[0] for one in made]:
                        made.append((*child, f"{call.model} {call.effort} no. {call.request_id - LAST_ID}"))
        return made

    def last_call(self, request_id: int, step: Step, parent: Candidate) -> Call:
        """The request of a small edit, but answered by line numbers; with step.close it also shows the photo in quarters."""
        near = self.near_photo() if step.close else []
        extra = step.nudge + (prompts.QUARTERS_FOCUS if near else "")
        call = self.rewrite_call(request_id, *step.rewrites[0], parent, "", extra, True)
        call.content[-1] = {"type": "input_text", "text": prompts.rewrite_template("lines", self.plan.keep_dark).format(
            source=patch.numbered(parent.raw), focus=prompts.REWRITE_FOCUS[self.mtg_focus("")] + extra)}
        after = 2 + len(self.closeup)
        call.content[after:after] = near
        call.instructions = prompts.lines_instructions(self.instructions)
        call.lined = call.hard = True
        call.max_output_tokens = call.reserve_output = LAST_CAP[call.model]
        return call

    def near_photo(self) -> list[dict[str, Any]]:
        if self.quarters is None:
            shown = [{"type": "input_image", "image_url": data_url(part), "detail": "high"} for part in object_quarters(self.image)]
            self.quarters = [{"type": "input_text", "text": prompts.QUARTERS_NOTE}, *shown] if shown else []
        return self.quarters

    @staticmethod
    def last_codes(raw: str, reply: str) -> Iterator[str]:
        """The module with all edits of the reply, then without one of them, the largest first."""
        found = lenient.blocks(raw, reply)
        largest = sorted(range(len(found)), key=lambda at: -sum(map(len, found[at][2])))
        for without in ([-1, *largest] if len(found) > 1 else [-1] * len(found))[:LAST_TRIES]:
            yield lenient.applied(raw, found, without)

    def last_child(self, parent: Candidate, code: str) -> tuple[str, bytes, str] | None:
        raw = fix_module(code) if _EXPORT.search(code) else parent.raw
        if (raw == parent.raw or _flagged(raw) or _nonuniform_scales(raw) > _nonuniform_scales(parent.raw)
                or len(_HOOKS.findall(raw)) > len(_HOOKS.findall(parent.raw)) or self.renderer.spent(CHOICE_ROOM)):
            return None
        source = self.wrap(raw)
        front = self.shown(source)
        return None if front is None else (source, front, raw)

    @staticmethod
    def best(candidates: list[Candidate], judgements: dict[str, Judgement]) -> Candidate:
        def key(item: tuple[int, Candidate]) -> tuple[float, int]:
            index, candidate = item
            judgement = judgements.get(candidate.name)
            return (judgement.score if judgement else 99.0, index)

        return min(enumerate(candidates), key=key)[1]


def fit_lean_call(pipeline: Pipeline, ask: Call) -> bool:

    def fits(cap: int) -> bool:
        return pipeline.budget.allows([pipeline.worst(ask, cap)])

    high = ask.max_output_tokens
    if fits(high):
        return True
    low = LEAN_MIN_OUTPUT
    if low >= high or not fits(low):
        return False
    while high - low > 1:
        mid = (low + high) // 2
        if fits(mid):
            low = mid
        else:
            high = mid
    ask.max_output_tokens = low
    return True


def lean_pick(pipeline: Pipeline, source: str | None, image: bytes) -> str | None:


    renderer = pipeline.renderer
    try:
        level = lean.at_angle(source, 0) if source else None
        if level is None or renderer.over(0) or not pipeline.budget.allows([], keep_calls=1):
            return source
        options = lean.angles(renderer.render(level, LEAN_SIZE_VIEW))
        if not options:
            return source
        if options == (0, 15):
            mild = lean.at_angle(source, 15)
            if not mild or renderer.over(3):
                return source
            with renderer.reserving(1):
                zero = renderer.render(level, LEAN_VIEW)
                lean.check_sheet(zero, LEAN_VIEW.img_size)
                current = renderer.render(source, LEAN_VIEW)
                lean.check_sheet(current, LEAN_VIEW.img_size)
                if not geometry.matches(zero, current):
                    return source
                proposed = renderer.render(mild, LEAN_VIEW)
                lean.check_sheet(proposed, LEAN_VIEW.img_size)
                if not geometry.prefer_mild(image, zero, proposed):
                    return source
            lean.check_sheet(renderer.render(mild, FRONT_JUDGE), FRONT_JUDGE.img_size)
            return mild
        if not pipeline.budget.allows([pipeline.lean_held()]):
            return source
        options = lean.order(source, options)
        modules = {a: lean.at_angle(source, a) for a in options}
        if any(not module for module in modules.values()) or renderer.over(len(options)):
            return source
        with renderer.reserving(1):
            sheets = []
            for a in options:
                sheet = renderer.render(modules[a], LEAN_VIEW)
                lean.check_sheet(sheet, LEAN_VIEW.img_size)
                sheets.append(sheet)
        top = max(options)
        ask = Call(LEAN_ID, SOL, lean.SYSTEM, lean.content(image, sheets), "high", LEAN_MAX_OUTPUT, text=lean.schema(len(options)), hard=False)
        if not fit_lean_call(pipeline, ask):
            return source
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="miner404") as pool:
            reply = pipeline.run_stage(pool, [ask])[0]
        if reply is None or reply.status != "completed":
            return source
        picked = modules[pitch_view.choose(lean, reply.output_text, options, top)]
        selected = next(a for a, module in modules.items() if module is picked)
        if not renderer.over(1) and geometry.check_increase(image, options, sheets, selected):
            with renderer.reserving(1):
                prior = renderer.render(source, LEAN_VIEW)
                lean.check_sheet(prior, LEAN_VIEW.img_size)
            matches = [a for a, b in zip(options, sheets, strict=True)
                       if geometry.matches(prior, b)]
            if matches == [15]:
                return source
        ordinary = lean.choose(reply.output_text, options, top)
        if ordinary == 15 and selected == 22 and geometry.prefer_plain(
                image, sheets[options.index(ordinary)], sheets[options.index(selected)]):
            picked = modules[ordinary]
        lean.check_sheet(renderer.render(picked, FRONT_JUDGE), FRONT_JUDGE.img_size)
        return picked
    except (APIConnectionError, CallFailed, WitnessError, ExchangePending, RenderUnavailable, *_TD_TRANSPORT):
        raise
    except Exception as error:
        if short_of_memory(error):
            raise
        return source


def run(image: bytes, seed: int, calls: ModelCalls, renderer: Renderer, plan: StagePlan) -> str | None:
    try:
        source = made(image, seed, calls, renderer, plan)
        return source
    finally:
        picker.forget(image)


def made(image: bytes, seed: int, calls: ModelCalls, renderer: Renderer, plan: StagePlan) -> str | None:
    pipeline = Pipeline(image, seed, calls, renderer)
    height.hold(pipeline)
    pipeline.compared([], [])  # reads the picker's weights, so that a fault shows before the first paid call
    try:
        source = pipeline.run_stages(plan)
    except (APIConnectionError, CallFailed, WitnessError, ExchangePending, RenderUnavailable, *_TD_TRANSPORT):
        raise
    except Exception as error:
        if short_of_memory(error):
            raise
        shipped = pipeline.best_so_far
        if shipped and not stretches_whole_object(shipped) and not stretches_by_edits(shipped):
            return shipped
        return fallback_module(image)
    pipeline.last_money = 0.0
    source = lean_pick(pipeline, source, image)
    try:
        return height.step(pipeline, pipeline.last_version(source), image)
    except (APIConnectionError, CallFailed, WitnessError, ExchangePending, RenderUnavailable, *_TD_TRANSPORT):
        raise
    except picker.PickerError as error:  # a fault of this machine: the photo is run again
        raise RenderUnavailable(f"Picker: {error!r}") from error
    except Exception as error:
        if short_of_memory(error) or "start new thread" in str(error):
            raise RenderUnavailable(f"Last edits: {error!r}") from error
        print(f"{hashlib.sha256(image).hexdigest()[:8]} last edits: stopped by {error!r}"[:300], file=sys.stderr, flush=True)
        return source

MODULE_GROWTH = 1.15


from .budget import CHARS_PER_TOKEN as MODULE_CHARS_PER_TOKEN
PATCH_FLOOR = 0.4
PATCH_PRIOR = 0.6


def without_playbook(plan: StagePlan) -> StagePlan:
    """The plan without the short guide, which is for long objects that slant across the photo."""
    bare = lambda steps: tuple(replace(step, nudge=step.nudge.replace(prompts.PLAYBOOK, "")) for step in steps)
    return replace(plan, steps=bare(plan.steps), full=bare(plan.full), usual=plan.usual and without_playbook(plan.usual))


def readable(text: object) -> bool:

    text = str(text).strip()
    return bool(text) and "illegible" not in text.lower() and not (text.startswith("[") and text.endswith("]"))


def text_key(text: object) -> str:

    return "".join(str(text).split()).casefold()


def check_model(views: int) -> str:
    """The model a step gate asks: FOUR_VIEW_MODEL for four views, else SOL."""
    return FOUR_VIEW_MODEL if views >= 4 else SOL


def draws(module: Candidate) -> bool:
    """Whether a front close-up of the module shows an object: a module can render without a fault and still be empty."""
    try:
        return not module.shots or any(measure_own.render_mask(measure_own.rgb256(shot)).sum() > EMPTY_VIEW for shot in module.shots[:2])
    except Exception as error:  # not measurable: as if it did
        if short_of_memory(error):
            raise MemoryError(str(error)) from error
        return True


def same_size(before: Candidate, after: Candidate) -> bool:
    """Whether the object is still there: a late edit changes its size in a close-up by a tenth at most, one that hides it
    or a large part of it changes it by far more."""
    try:
        old, new = ([int(measure_own.render_mask(measure_own.rgb256(shot)).sum()) for shot in one.shots] for one in (before, after))
        return any(new) and all(SAME_SIZE[0] * a <= b <= SAME_SIZE[1] * a for a, b in zip(old, new) if a)
    except Exception as error:  # not measurable: as if it were
        if short_of_memory(error):
            raise MemoryError(str(error)) from error
        return True


def judge_shots(front: bytes) -> list[bytes]:
    image = Image.open(io.BytesIO(front)).convert("RGB")
    width, height = image.size
    shots = []
    for x, y in ((0, 0), (width // 2, 0), (0, height // 2), (width // 2, height // 2)):
        buffer = io.BytesIO()
        image.crop((x, y, x + width // 2, y + height // 2)).save(buffer, "PNG")
        shots.append(buffer.getvalue())
    return shots


def gate_notes(asks: list[tuple[str, bool, str]], kept_child: bool) -> str:
    other = "the version before it" if kept_child else "a rewrite the judge rejected"
    lines = []
    for where, parent_first, issues in asks:
        issues = issues.strip()
        if not issues:
            continue
        current = 1 if parent_first != kept_child else 2
        lines.append(f"- {where}: Model {current} is the current module, Model {3 - current} is {other}. {issues[:900]}")
    return prompts.GATE_NOTES.format(notes="\n".join(lines)) if lines else ""


def _visible_tokens(reply: object) -> int:
    usage = getattr(reply, "usage", None)
    if usage is None:
        return 0
    get = (lambda obj, key: obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None))
    out = get(usage, "output_tokens") or 0
    details = get(usage, "output_tokens_details")
    reasoning = (get(details, "reasoning_tokens") or 0) if details is not None else 0
    return max(0, int(out) - int(reasoning))


def code_changes(old: str, new: str, limit: int = 10) -> str:
    lines = [line for line in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
             if line[:1] in "+-" and not line.startswith(("+++", "---")) and line[1:].strip()]
    shown = [f"  {line[0]} {line[1:].strip()[:110]}" for line in lines[:limit]]
    if len(lines) > limit:
        shown.append(f"  ... and {len(lines) - limit} more changed lines")
    return "\n".join(shown) if shown else "  (no code change)"


def vertex_count(errors: str) -> int:


    try:
        found = json.loads(errors)
        rules = {str(failure["rule"]) for failure in found["failures"]}
        count = (found.get("metrics") or {}).get("vertices")
        if not isinstance(count, int):
            count = int(str(found["failures"][0]["detail"]).split(">")[0].strip())
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        return 0
    return count if rules == {"VERTEX_LIMIT_EXCEEDED"} and count > VERTEX_LIMIT else 0


def small_slip(errors: str) -> bool:
    """Whether a module was rejected only for errors that a few changed lines can correct."""
    try:
        rules = {str(failure["rule"]) for failure in json.loads(errors)["failures"]}
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
    return bool(rules) and rules <= SLIPS


def estimate(call: Call) -> float:

    text_chars = len(call.instructions) + sum(len(c.get("text", "")) for c in call.content)
    images = sum(1 for c in call.content if c["type"] == "input_image")
    return worst_case(call.model, text_chars, images, call.max_output_tokens)


def _flagged(raw: str) -> bool:

    return stretches_whole_object(raw) or stretches_by_edits(raw)


def _light(raw: str) -> bool:


    work = texcost.texture_work(raw)
    if work is None or work.ms >= texcost.LIMIT_MS:
        return False
    cost = geocost.geometry_work(raw)
    return cost is None or cost.ms < geocost.LIMIT_MS
