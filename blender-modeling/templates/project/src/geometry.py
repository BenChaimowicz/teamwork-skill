"""Assemble the subject from its components.

Keep each component in its own module under components/ so it can be rebuilt
and inspected on its own. Add 3D landmarks here, next to the geometry they
describe, so they move when the geometry moves.
"""

from components import placeholder


def build(subject):
    placeholder.build(subject)
