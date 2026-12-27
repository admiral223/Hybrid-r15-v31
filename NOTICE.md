# Third-party notices

This repository holds two packages: `miner404` for photos of 1200 pixels or more on the longer side, `miner404_small` for smaller
ones. `miner404_small` uses the comparison of `miner404` (`compare.py`, `nets.py`, `picker.py` and `weights`); each of its own files is
the file of the same name in `miner404` or a variant of it. What is said below of a file in `miner404` holds for the file of the same
name in `miner404_small` too.

`miner404/patch.py` and the SEARCH/REPLACE edit request text in `miner404/prompts.py` come from a
project released under the MIT License below (kaito0311/3d-gen-sub, as the README of bujhmml/forge3d-r14a-1 names it).

MIT License

Copyright (c) 2026 The authors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

---

From https://github.com/bottleneck-earbud/sanderling-tarn-wick, commit 47c7f428b44c9eb15eadbf9d4b66ae8888a49755. That repository
carries the notice above for `miner404/patch.py` and the edit request text, and states no licence for its other files.

- The same bytes: `requirements.txt` and, in `miner404`, `__init__.py`, `angle.py`, `fallback.py`, `geometry.py`,
  `js_rules.md`, `lean.py`, `pitch_view.py`, `powfix.py`, `pricing.json` and `tilt.py`.
- Derived from the file of the same name, with changes: `main.py` and, in `miner404`, `budget.py`, `codefix.py`, `factory.js`, `geocost.py`,
  `images.py`, `measure_own.py`, `patch.py`, `photo.py`, `pipeline.py`, `prompts.py`, `stretch.py`, `texcost.py` and `versions.py`.

An older project of the same author, https://github.com/bottleneck-earbud/wheatear-tarn-knowe, already has many of these files,
`fallback.py` and `js_rules.md` with the same bytes. It carries the same notice and states no licence for its other files either.

---

From https://github.com/bujhmml/forge3d-r14a-1, commit e347cc280f1a95e25468c403d36875b279895c9e. That repository states no
licence for its own files.

- Copied without a change: `miner404/compare.py`, `miner404/lenient.py` and everything in `miner404/weights`; `miner404/nets.py`
  (`miner404/picker.py` there) with a lower `WORK_LIMIT`, an added function `product` (with its constant `PIECE`), which
  multiplies large matrices in pieces, and a count of the work left that leaves out what was read before.
- Copied in part or adapted: the ranking of the versions in `miner404/picker.py` (from `miner404/chooser.py`); the last edits of
  the finished module in `miner404/pipeline.py` (`last_version`, `last_edits`, `last_codes`, `last_child`, `shown`, `unwrapped`,
  `near_photo`, `_empty`; from `miner404/pipeline.py`); `object_quarters` in `miner404/images.py`; the two texts on the quarters
  in `miner404/prompts.py`; the texts and the order of the last edits in `miner404/versions.py`;
  `miner404/height.py`: the way to lean an object by the height of the photo's camera, its formula with the numbers in it, the sheet
  of numbered views and the sense of the two questions (from `miner404/camera.py`), written anew.

The weights in `miner404/weights` were trained from DINOv2 (https://github.com/facebookresearch/dinov2), Copyright (c) Meta
Platforms, Inc. and affiliates, licensed under the Apache License, Version 2.0, and were changed by training; a copy of the
license is in `miner404/weights/LICENSE`. In a part of the training they learned to predict the outputs of the vision part of
GLM-4.6V-Flash (https://huggingface.co/zai-org/GLM-4.6V-Flash, MIT License); no weights or code of that model are included.
After that, says the README of that repository, its authors trained them on the results of duels: the published ones of earlier
rounds, and duels they ran with a local copy of the judge, the same open model, between close versions of one module (other tilts,
later edits, parts taken back or damaged). They saw no photo and no duel of round 14, it says. We use these weights as they are and
have not trained them further. They choose between versions of a module; they change no module.

---

Lines that are the same in earlier public submissions, which state no licence for their own changes:

- https://github.com/yzhang-master/sn17-miner-r12a, commit b81e6268: the review of the draft (`draft_review_notes` and
  `draft_notes_each` in `miner404/pipeline.py`, the `DRAFT_REVIEW` texts in `miner404/prompts.py`) and two sentences on textures
  and matte parts in `miner404/versions.py`.
- https://github.com/morphozhub/dusklantern, commit 20bd4750: the check from four cameras (`ask_call`, `check_model`,
  `GATE_ANGLES` and the order of the pictures in `judge_pick` in `miner404/pipeline.py`).
