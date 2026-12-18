"""Skeleton and skin weights. Runs after the geometry is built.

In src/main.py:

    import rig                      # with the other imports
    rig.build(subject)              # after geometry.build(subject) and materials.apply()

This starter rigs the template's placeholder with a three-bone spine, so the
project poses and exports straight away. Replace the bone list and the rules
with the model's own, one part at a time, looking at a pose sheet after each.

Bones are placed from the same numbers that built the model (config.py), and
each object gets a weight rule (see rig_utils.py): a bone name for a rigid
part, a Chain for a part that bends, or a function (index, position) ->
{bone: weight} for anything else.

"Left" is the character's own left: +X for a subject that faces -Y.
"""

import config
import rig_utils as ru

FRONT = (0.0, -1.0, 0.0)        # bones' local Z faces the front: "x" steps then bend forward and back


def _bones():
    """[(name, parent, head, tail, up)], parents first. Left* bones get a Right* twin."""
    h = config.DIMENSIONS["height"]
    at = lambda f: (0.0, 0.0, f * h)
    return ru.mirrored([
        ("Root", None, at(0.0), at(0.08), FRONT),
        ("Hips", "Root", at(0.0), at(0.35), FRONT),
        ("Spine", "Hips", at(0.35), at(0.70), FRONT),
        ("Chest", "Spine", at(0.70), at(1.0), FRONT),
    ])


def _rules():
    """Object name -> weight rule. Every mesh of the subject needs one."""
    h = config.DIMENSIONS["height"]
    body = ru.Chain([("Hips", (0, 0, 0)), ("Spine", (0, 0, 0.35 * h)), ("Chest", (0, 0, 0.70 * h))],
                    end=(0, 0, h), blend=0.10 * h)
    return {
        "Placeholder": body,
        # "Hat": "Head",                                        a rigid part: one bone
        # "Buttons": ru.per_face(obj, ru.from_surface(coat)),   a detail that rides on a skinned surface
    }


def build(subject):
    arm = ru.build_armature("Armature", _bones(), subject)
    rules = _rules()
    for obj in [o for o in subject.objects if o.type == "MESH"]:
        if obj.name not in rules:
            raise ValueError("rig.py has no weight rule for %s" % obj.name)
        ru.skin(obj, arm, rules[obj.name])
    print("rig: %d bones" % len(arm.data.bones))
    return arm
