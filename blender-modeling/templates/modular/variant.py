"""What this variant changes from the shared base (see src/variants.py).

Leave both empty for a variant that is exactly the base.
"""

# slot -> another module of src/components/, "own:<file in this folder, without .py>", or None for an empty slot
PARTS = {}

# The skeleton of model-config.json this variant is built on. Needed once the project has more than
# one skeleton; None for a variant without a rig. Write it as a plain string: the tools read this line.
# SKELETON = "<name>"

# name in src/config.py -> value. Dicts are merged into the base's; anything else replaces it.
OVERRIDES = {}
