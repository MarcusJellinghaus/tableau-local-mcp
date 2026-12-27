"""Vulture whitelist: names that look unused but are kept on purpose.

The CI vulture command names this file, so it must exist even without entries.
Format: ``_.name`` (vulture's attribute-style whitelist syntax).
"""

# ApplyThemeInput.theme_name: a required label of the call; the tool writes it nowhere and its
# reply doesn't repeat inputs.
_.theme_name
