"""Vulture whitelist: names that look unused but are kept on purpose.

The CI vulture command names this file, so it must exist even without entries.
Format: ``_.name`` (vulture's attribute-style whitelist syntax).
"""

# AddReferenceLineInput.custom_value: the input is ignored by a bug; remove this entry once #45
# is merged.
_.custom_value
