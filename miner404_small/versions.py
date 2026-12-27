from .pipeline import Draft, StagePlan, Step

ACTIVE_PLAN = StagePlan(
    drafts=(

        Draft(start='plain', model='gpt-6.2-sol', effort='high'),
    ),
    steps=(
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), focus=('materials', 'shape'), fallback=('gpt-6.2-sol', 'high'), info=('gate',)),
        Step(rewrites=(('gpt-6-astra', 'high'),), focus=('materials', 'shape'), fallback=('gpt-6.2-sol', 'xhigh'), info=('gate',)),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',)),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',)),
        Step(rewrites=(('gpt-6-astra', 'high'),), fallback=('gpt-6.2-sol', 'xhigh'), info=('gate',)),
        Step(rewrites=(('gpt-6.2-sol', 'max'),), fallback=('gpt-6.2-sol', 'xhigh'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6-astra', 'high'),), fallback=('gpt-6.2-sol', 'xhigh'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),

        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), gate_views=1, nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), gate_views=1, nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), gate_views=1, nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
        Step(rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'), patch=True, info=('gate',), gate_views=1, nudge=' Before anything else, compare the reference photo with the current model for small visible details that the model leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and colours as they are.'),
    ),
    draft_keep=1,
    fill=0.999,
    render_cap=76,
    keep_dark=True,
)



from dataclasses import replace as _replace
from .prompts import PLAYBOOK as _PLAYBOOK
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_replace(step, nudge=step.nudge + _PLAYBOOK) if index in (2, 4) else step
                                               for index, step in enumerate(ACTIVE_PLAN.steps)))





ACTIVE_PLAN = _replace(ACTIVE_PLAN, tail=(ACTIVE_PLAN.steps[-1],) * 2)


_LA_NUDGE = ' This is a careful edit, not a rebuild: never remove, merge or simplify any part the module has now; every part that exists before this edit must still exist after it. Fix the details part by part where the module differs from the photo (small part shapes, edges and rims, holes, joints, trims, text and surface detail), each with a small SEARCH/REPLACE edit.'
_LA = list(ACTIVE_PLAN.steps)
for _i in (6, 8):
    assert _LA[_i].rewrites and _LA[_i].nudge, _i
    _LA[_i] = _replace(_LA[_i], rewrites=(("gpt-6.2-astra", "high"),), fallback=None, patch=True,
                       nudge=_LA_NUDGE + _LA[_i].nudge)
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_LA))


_P14 = 14
assert len(ACTIVE_PLAN.steps) >= _P14
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=ACTIVE_PLAN.steps[:_P14])


_R25 = list(ACTIVE_PLAN.steps)
for _i in (1, 4):
    assert _R25[_i].rewrites[0][0] == 'gpt-6-astra', _i
    _R25[_i] = _replace(_R25[_i], rewrites=(('gpt-6.2-sol', 'xhigh'),), fallback=('gpt-6.2-sol', 'high'))
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_R25))


_SKC = list(ACTIVE_PLAN.steps)
assert _SKC[0].focus and _SKC[0].focus[0] == 'materials', _SKC[0].focus
_SKC[0] = _replace(_SKC[0], focus=('shapekc',))
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_SKC))


_RL = (" Also make every raised decoration the photo shows (sculpted figures, reliefs, embossing, carved patterns, feathers"
       " and other attached pieces) as real 3D geometry, not a texture, with its size and height as in the photo.")
_FS = list(ACTIVE_PLAN.steps)
assert "small visible details" in _FS[8].nudge and "raised decoration" not in _FS[8].nudge
_FS[8] = _replace(_FS[8], nudge=_FS[8].nudge + _RL)
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_FS))



_VP = "\n\n" + "The current module is checked work, not a draft. Change a part only when you can name what is wrong with it against the photo. Copy every other part as it is, with its code, numbers, colours and textures unchanged: do not re-estimate, re-tune or re-write it on the way. A part the judge's notes say both versions capture, or name as better in the current module, counts as right unless the same notes or the photo show a fault in it. This limits nothing you fix: any part the photo or the notes show wrong, simplified or missing you may change, rebuild or add as boldly as the fix needs."
_VPS = list(ACTIVE_PLAN.steps)
assert _VPS[5].rewrites and not _VPS[5].patch and _VPS[5].rewrites[0][1] == 'max' and _VP not in _VPS[5].nudge
_VPS[5] = _replace(_VPS[5], nudge=_VPS[5].nudge + _VP)
ACTIVE_PLAN = _replace(ACTIVE_PLAN, steps=tuple(_VPS))


_LE = list(ACTIVE_PLAN.steps)
assert len(_LE) == 14 and _LE[9].gate_views == 2 and not _LE[9].patch and _LE[5].rewrites[0][1] == 'max'
_PARTS = (" Before anything else, compare the reference photo with the current model part by part and find what a viewer would see"
          " as wrong at first glance. Fix these, the ones that cover the most of the picture first: a part the photo shows that the"
          " model lacks or only hints at with a stub or a plain block; a part whose colour or material plainly differs from the"
          " photo; a part with the wrong shape or size, or in the wrong place; a plain surface where the photo shows a pattern, a"
          " print or relief. Finish the two or three biggest of them completely, with real geometry where the photo shows depth,"
          " instead of many tiny touches. Do not add a part the photo does not show. Keep the pose, the overall proportions and"
          " every part that already matches as they are.")
ACTIVE_PLAN = _replace(ACTIVE_PLAN, full=tuple(_LE), steps=tuple(_LE[:5]) + (
    _replace(_LE[9], rewrites=(("gpt-6.3-astra", "high"),), fallback=None, patch=True, nudge=_PARTS),) * 9)


_MATERIALS = (" Give every material that shows a surface pattern, print, grain, weave or label in the photo a colour map that"
              " reproduces it: a small DataTexture drawn in code on the right face, with UVs on that geometry. Keep a flat color"
              " only where the photo shows a plain surface."
              " Set each material's metalness and roughness from the photo: keep metal where a part looks metallic and gloss where"
              " it shines, and make a part matte only where the photo shows a matte surface.")
_LAST = (
    "",
    ("\n\nA strict evaluator will see the photo and the module from each of these four cameras and answer one question: which model is"
     " the more faithful 3D reproduction of the reference? 0 is a perfect match, 3 is slight shape differences or missing small"
     " details, 5 is wrong style or significant details missing. For each of the four close-ups name the one thing that would make"
     " this evaluator prefer another model, and correct those four things in this reply."),
    _MATERIALS,
    (" In this pass be a strict judge first. Name to yourself the ten largest visible differences between the photo and the module,"
     " of any kind, and correct all ten in this reply, largest first. A correction has to be visible at a glance."),
)
_DETAILS = (" Before anything else, compare the reference photo with the current model for small visible details that the model"
            " leaves out or simplifies, and add or sharpen the most visible of them, keeping the overall shape, proportions, pose and"
            " colours as they are.")
_MOST_VISIBLE = (" Write the edit blocks in the order of how much they change the picture, the most visible one first, wherever they are in"
                 " the code, and keep the whole reply under 12,000 tokens: when that is too little for everything, leave the smallest"
                 " changes out.")
_WIDE = tuple(Step(rewrites=(('gpt-6-luna', 'xhigh'),), patch=True, nudge=nudge) for nudge in _LAST * 2)


def _close(nudge, *efforts):
    return tuple(Step(rewrites=(('gpt-6.1-terra', effort),), patch=True, nudge=nudge + _MOST_VISIBLE, close=True) for effort in efforts)


_LAST_EDITS = dict(
    last=(*_WIDE, *_close(_DETAILS, *('xhigh',) * 4, 'high', 'high'), *_close(_LAST[1], 'xhigh'), *_close(_MATERIALS, 'xhigh')),
    last_large=(*_WIDE, *_close(_DETAILS, *('high',) * 3, *('xhigh',) * 3)),
    last_held=3)
LAST_LUNA = 24  # so many last edits, all by gpt-6-luna with the four texts in turn; 0 = the table above
if LAST_LUNA:
    _LAST_EDITS |= dict.fromkeys(("last", "last_large"), tuple(_WIDE[k % len(_WIDE)] for k in range(LAST_LUNA)))
LAST_EDITS = True  # False: the finished module goes out as it is, its money goes to the edits before
if LAST_EDITS:
    ACTIVE_PLAN = _replace(ACTIVE_PLAN, **_LAST_EDITS)


DRAFT_EFFORT = "high"  # thinking of the draft by gpt-6.3-astra
DRAFT_CAP = 32000  # its output cap, thinking included
LARGE_DRAFT = ("xhigh", 36000)  # thinking and output cap of the draft on a photo of pipeline.LARGE_PHOTO pixels or more
SHORT_LATE = True  # from the second large edit on: high effort already when 7,000 output tokens fit, the most important changes first
_KEEP = " Keep the pose, the overall proportions and every part that already matches as they are."
assert _PARTS.endswith(_KEEP)
_BIG = "Finish the two or three biggest of them completely, with real geometry where the photo shows depth, instead of many tiny touches."
assert _PARTS.count(_BIG) == 1
_FIRST = (_PARTS.removesuffix(_KEEP).replace(_BIG, "Finish the biggest of them first, each completely, with real geometry where the photo shows depth.")
          + " Then go over the photo once more from top to bottom for the smaller elements anybody can see in it, such as windows, bolts, handles,"
          " leaves, spots, stripes, letters or seams: count them, add the ones the model lacks, bring their number and places to those of the photo,"
          " and give every surface that is now one plain colour the pattern the photo shows there. The current module is a first draft. Its overall"
          " proportions may stay as they are unless the outline is plainly wrong: small differences in width or height matter less than a missing"
          " part or a missing pattern. Where a part is wrong as a whole, replace all of its lines with a new part instead of tuning its numbers."
          " Keep every part that already matches as it is. Send all of this as edits: do not return the complete module."
          + _PLAYBOOK)
FORM = False  # from the second edit by gpt-6.3-astra on: crude forms, even patterns and wrong materials first
LARGE_FORM = True  # the same text, on photos of pipeline.LARGE_PHOTO pixels or more alone
DENSE_FROM = 800_000  # credits spent before the first large edit from which on the module is sent without its layout and the edits are typed that way; 0 = never
SHORT_TEXT = True  # a large edit with little room is told so
_FORM = (" Nearly every part the photo shows is in the model by now; what still gives the model away is how its parts are made. Before anything else,"
         " compare the reference photo with the current model part by part and find what a viewer would see as made too simply or drawn by a computer."
         " Fix these, the ones that cover the most of the picture first: a part that is only a thin strip, a slab, a bead, a stub or a smooth lump where"
         " the photo shows a true form: rebuild it with real geometry, with the thickness, facets, rounding, joints and depth of the photo; a pattern"
         " that is too even, such as equal dots, straight dashes, parallel scratches, neat rings or identical copies: draw it as the photo has it,"
         " uneven, in its own scale and number, gathered where the photo has it gathered; a surface of the wrong material: clear where the photo is"
         " clear, polished, velvety, wet or dull where the photo shows that, deep colours without a pale or grey veil. If a part the photo shows is"
         " still missing, add it. Finish each of them completely before the next one. Do not add a part the photo does not show." + _KEEP)
_EDIT = _replace(ACTIVE_PLAN.steps[-1], nudge=_FORM) if FORM else ACTIVE_PLAN.steps[-1]
ACTIVE_PLAN = _replace(ACTIVE_PLAN, drafts=(Draft(start='plain', model='gpt-6.3-astra', effort=DRAFT_EFFORT, cap=DRAFT_CAP),),
                       steps=(_replace(_EDIT, nudge=_FIRST),) + (_EDIT,) * 13, late_first=0, usual=ACTIVE_PLAN,
                       short_late=SHORT_LATE, large_draft=LARGE_DRAFT, dense_from=DENSE_FROM,
                       large_form=_FORM if LARGE_FORM else "", short_text=SHORT_TEXT)


SOL_START = True  # every photo begins with the draft by gpt-6.2-sol and its first SOL_ROUNDS whole rounds; the edits by gpt-6.3-astra above follow; False: the plan above
SOL_ROUNDS = 1
SOL_DENSE = 1  # dense_from of this plan; 1 = every photo, 0 = never
FIRST_LONG = ("xhigh", 29000)  # thinking and output cap of the first large edit where the money holds the whole cap; () = as the later ones
if SOL_START:
    _SHORT = _replace(ACTIVE_PLAN, drafts=ACTIVE_PLAN.usual.drafts, large_draft=None, steps=(ACTIVE_PLAN.usual.steps[:SOL_ROUNDS] + ACTIVE_PLAN.steps)[:len(ACTIVE_PLAN.steps)],
                      late_first=SOL_ROUNDS, dense_from=SOL_DENSE, sol_first=True, first_long=FIRST_LONG, usual=None)
    ACTIVE_PLAN = _replace(_SHORT, usual=_SHORT)  # a refused draft, or one that draws nothing, is made once more
