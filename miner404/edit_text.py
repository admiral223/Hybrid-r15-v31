"""A shorter request for a large edit of a finished module.

A draft needs the whole reference; an edit starts from code that already keeps the rules. Kept: every rule an edit can break
and every function of the library. A text without the known headings is returned as it is, so nothing can be cut by mistake."""
from __future__ import annotations

ACTIVE = True

_START = "# Three.js Generation — Rules Reference"
_END = "## How the asset is judged"
RULES = """# Rules for the code

A validator rejects a module that breaks one of these. The current module keeps them all, so keep its frame as it is: the one
synchronous `export default function generate(THREE)`, what it returns, and its helper functions.

- `THREE` exists only as a parameter of exactly that name. Never use it at top level, never rename, copy, spread or store it,
  never write `THREE[...]`; a new helper that needs it takes a parameter called `THREE`. No `import`, no `require`, nothing from outside.
- Of THREE only these exist here. Geometry: BufferGeometry with BufferAttribute or the typed ones (Float32BufferAttribute ...),
  and Box, Sphere, Cylinder, Capsule, Cone, Torus, TorusKnot, Plane, Circle, Ring, Tetrahedron, Octahedron, Dodecahedron,
  Icosahedron, Polyhedron, Extrude, Lathe, Shape, Tube, Edges, Wireframe (each + Geometry). Materials: MeshStandardMaterial,
  MeshPhysicalMaterial, MeshBasicMaterial on meshes, PointsMaterial on Points, LineBasicMaterial and LineDashedMaterial on lines.
  Textures: DataTexture only. Objects: Object3D, Group, Mesh, InstancedMesh, Line, LineSegments, Points. Math: Vector2, Vector3,
  Vector4, Matrix3, Matrix4, Quaternion, Euler, Box2, Box3, Sphere, Plane, Ray, Line3, Triangle, Spherical, Cylindrical, Color,
  MathUtils without seededRandom and generateUUID. Curves: Shape, Path, CurvePath and all 2D and 3D curve classes. The constants
  for color space, side, blending, filters, wrapping, formats and types.
- Never write these names, not even as your own variables: `eval`, `Function`, `setTimeout`, `setInterval`, `setImmediate`,
  `queueMicrotask`, `fetch`, `XMLHttpRequest`, `WebSocket`, `document`, `window`, `navigator`, `localStorage`, `sessionStorage`,
  `indexedDB`, `OffscreenCanvas`, `HTMLCanvasElement`, `crypto`, `Date`, `performance`, `Proxy`, `Reflect`, `WeakRef`,
  `FinalizationRegistry`, `SharedArrayBuffer`, `Atomics`, `Worker`, `process`, `module`, `global`, `globalThis`, `self`,
  `require`, `import`. No `.constructor`, no `.__proto__`, no `__defineGetter__` and the like.
- The same result in every run: no `Math.random()`; vary by index or position.
- Limits for the whole module: 250,000 vertices, 200 draw calls, 50,000 instances, 32 levels of groups, 4 MB of texture data
  (width x height x 4 bytes each), 50 KB of literals (strings, numbers and templates together, so no typed-out vertex data),
  5 seconds to run on a busy server.
- Your own DataTexture needs `needsUpdate = true`, a color map also `colorSpace = THREE.SRGBColorSpace`, and the geometry that
  wears it a `uv` attribute (the ready-made geometries have one, your own BufferGeometry does not).

"""
_CUTS = (  # (first words, last words, what stands there instead)
    ("- Be thorough: a complete module is usually 6,000 to 8,000 tokens of code. Spend that on what the photo shows: every\n",
     "so the length goes into detail and not repetition.\n",
     "- Give every distinct part the photo shows its accurate profile, bevels, rims, seams, handles, holes, feet, and printed\n"
     "  patterns or labels (a small DataTexture on the right face). Use helper functions and loops, not repetition.\n"),
    ("\nExample opening:\n```\n", "  return root;\n}\n```", ""),
    ("- Fully deterministic code only.", "only.", ""),
)


def edit_instructions(text: str) -> str:
    """The instructions of a large edit: the reference in its short form, the rest word for word but for _CUTS."""
    if not ACTIVE or text.count(_START) != 1 or text.count(_END) != 1 or text.index(_START) > text.index(_END):
        return text
    out = text[:text.index(_START)] + RULES + text[text.index(_END):]
    for first, last, instead in _CUTS:
        at = out.find(first)
        end = out.find(last, at) if at >= 0 else -1
        if at >= 0 and end >= 0:
            out = out[:at] + instead + out[end + len(last):]
    return out
