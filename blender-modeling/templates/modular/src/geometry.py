"""Assemble the subject from its parts, slot by slot.

PARTS is the base: slot -> the component in components/ that builds it, in
build order. A variant swaps or drops slots in its own variant.py. Keep one
part per slot and per module, so any of them can be replaced on its own.
"""

import variants

PARTS = {
    "body": "placeholder",
}


def build(subject, variant):
    return variants.build_parts(variant, PARTS, subject)
