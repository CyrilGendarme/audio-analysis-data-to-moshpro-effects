"""
File I/O operations for the effects configuration GUI.

Reads/writes tier files and edits their top-level lists (MAPPINGS,
EVENT_ENVELOPES, ...) in place. List items are split with a small scanner that
understands brackets, strings and comments, so multi-line entries such as an
AudioDataMapping with nested EffectMapping lists survive a round-trip intact.
"""

import ast
import logging
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from ..effects import available as available_moshpro_effects
from ..types import AudioDataMapping, ControlTarget, EventEnvelope, MoshProEffect

logger = logging.getLogger(__name__)

TYPES_MODULE = "src.types"
EFFECTS_MODULE = "src.effects.available"
TYPE_NAMES = ("AudioDataMapping", "EffectMapping", "EventEnvelope")

_OPEN = "([{"
_CLOSE = ")]}"


def _effect_constants() -> Dict[str, MoshProEffect]:
    """Constant name -> first MoshProEffect, for every effect list in available.py."""
    constants = {}
    for name in dir(available_moshpro_effects):
        value = getattr(available_moshpro_effects, name)
        if name.isupper() and isinstance(value, list) and value and isinstance(value[0], MoshProEffect):
            constants[name] = value[0]
    return constants


def effect_constant_name(effect: MoshProEffect) -> Optional[str]:
    """Name of the available.py constant defining ``effect``, if any."""
    for name, candidate in _effect_constants().items():
        if candidate == effect:
            return name
    return None


def _scan_list(content: str, open_index: int) -> Tuple[List[Tuple[int, int]], int]:
    """Scan the list whose '[' is at ``open_index``.

    Returns (item spans, index of the matching ']'). Commas inside nested
    brackets, strings or comments do not split items.
    """
    items: List[Tuple[int, int]] = []
    depth = 0
    i = open_index + 1
    item_start = i
    n = len(content)
    while i < n:
        ch = content[i]
        if ch == "#":
            newline = content.find("\n", i)
            i = n if newline == -1 else newline
            continue
        if ch in "'\"":
            quote = content[i:i + 3] if content[i:i + 3] in ('"""', "'''") else ch
            j = i + len(quote)
            while j < n:
                if content[j] == "\\":
                    j += 2
                    continue
                if content.startswith(quote, j):
                    break
                j += 1
            i = j + len(quote)
            continue
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            if depth == 0:
                items.append((item_start, i))
                return items, i
            depth -= 1
        elif ch == "," and depth == 0:
            items.append((item_start, i))
            item_start = i + 1
        i += 1
    raise ValueError("Unterminated list")


class ConfigFileOperations:
    """Handles all file I/O operations for configurations."""

    @staticmethod
    def read_tier_file(config_path: Path, config_name: str, tier: str) -> str:
        """Read the content of a tier file (a template if it doesn't exist yet)."""
        tier_file = Path(config_path) / config_name / f"{tier}.py"
        if tier_file.exists():
            return tier_file.read_text(encoding="utf-8")
        return f'"""{tier} features configuration."""\n\nMAPPINGS = []\nEVENT_ENVELOPES = []\nTRIGGERS = []\n'

    @staticmethod
    def write_tier_file(config_path: Path, config_name: str, tier: str, content: str):
        """Write content to a tier file, refusing content that isn't valid Python."""
        ast.parse(content)  # Never write a config the app can't load
        tier_file = Path(config_path) / config_name / f"{tier}.py"
        tier_file.parent.mkdir(parents=True, exist_ok=True)
        tier_file.write_text(content, encoding="utf-8")

    @staticmethod
    def parse_list_content(file_content: str, list_name: str) -> Tuple[str, List[str], str]:
        """
        Split a file around a top-level ``NAME = [...]`` list.

        Returns: (before, items, after) where ``before`` ends right before
        ``NAME =``, ``items`` are the list entries (stripped source text, comments
        included) and ``after`` starts right after the closing ``]``. When the list
        doesn't exist, ``before`` is the whole file and ``after`` a newline.
        """
        match = re.search(rf"^{re.escape(list_name)}\s*=\s*\[", file_content, re.MULTILINE)
        if not match:
            return file_content.rstrip() + "\n\n", [], "\n"

        spans, close_index = _scan_list(file_content, match.end() - 1)
        items = [file_content[a:b].strip() for a, b in spans]
        return file_content[:match.start()], [item for item in items if item], file_content[close_index + 1:]

    @staticmethod
    def _indent_item(item: str) -> str:
        """Indent an entry by 4 spaces, normalising its continuation lines.

        Entries parsed from a file keep their original continuation indent while
        generated ones start at column 0; dedenting continuation lines to their
        common minimum handles both.
        """
        first, *rest = item.strip().split("\n")
        indents = [len(line) - len(line.lstrip()) for line in rest if line.strip()]
        cut = min(indents) if indents else 0
        lines = [f"    {first}"] + [f"    {line[cut:]}" if line.strip() else "" for line in rest]
        return "\n".join(lines)

    @staticmethod
    def build_list(list_name: str, items: Iterable[str]) -> str:
        """Source for ``NAME = [...]`` with one entry per item (comment-only entries get no comma)."""
        body = ""
        for item in items:
            comment_only = all(line.strip().startswith("#") for line in item.strip().split("\n") if line.strip())
            body += ConfigFileOperations._indent_item(item) + ("\n" if comment_only else ",\n")
        return f"{list_name} = [\n{body}]"

    @staticmethod
    def replace_list(file_content: str, list_name: str, items: Iterable[str]) -> str:
        """Rewrite (or append) the ``NAME = [...]`` list with ``items``."""
        before, _, after = ConfigFileOperations.parse_list_content(file_content, list_name)
        return before + ConfigFileOperations.build_list(list_name, items) + after

    @staticmethod
    def add_imports_to_file(file_content: str, effect_names: Optional[List[str]] = None) -> str:
        """Ensure the type imports and the given effects' imports are present.

        ``effect_names`` may be available.py constant names (``"WOBBLE"``) or
        effect display names (``"Wobble"``). Existing imports are merged, not
        duplicated. Content that doesn't parse is returned unchanged.
        """
        try:
            tree = ast.parse(file_content)
        except SyntaxError:
            return file_content

        constants = _effect_constants()
        by_display_name = {effect.effect_name: name for name, effect in constants.items()}
        wanted_effects = []
        for name in effect_names or []:
            const = name if name in constants else by_display_name.get(name)
            if const and const not in wanted_effects:
                wanted_effects.append(const)

        lines = file_content.split("\n")
        edits = []  # (start_line, end_line, new_text) 0-based, end exclusive
        insert_after = 0
        if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(getattr(tree.body[0], "value", None), ast.Constant):
            insert_after = tree.body[0].end_lineno  # After the module docstring

        missing_inserts = []
        for module, names in ((TYPES_MODULE, list(TYPE_NAMES)), (EFFECTS_MODULE, wanted_effects)):
            if not names:
                continue
            node = next(
                (n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == module and n.level == 0),
                None,
            )
            if node is None:
                missing_inserts.append(ConfigFileOperations._import_line(module, names))
                continue
            existing = [alias.name for alias in node.names]
            merged = existing + [name for name in names if name not in existing]
            if merged != existing:
                edits.append((node.lineno - 1, node.end_lineno, ConfigFileOperations._import_line(module, merged)))

        for start, end, text in sorted(edits, reverse=True):
            lines[start:end] = text.split("\n")
        if missing_inserts:
            # Edits above never touch lines before the docstring end, so insert_after holds
            block = missing_inserts + ([""] if insert_after == 0 else [])
            lines[insert_after:insert_after] = ([""] if insert_after else []) + block
        return "\n".join(lines)

    @staticmethod
    def _import_line(module: str, names: List[str]) -> str:
        line = f"from {module} import {', '.join(names)}"
        if len(line) <= 88:
            return line
        return f"from {module} import (\n" + "".join(f"    {name},\n" for name in names) + ")"


class ConfigCodeGenerator:
    """Generates Python code for configuration objects."""

    @staticmethod
    def get_tier_from_feature(feature_name: str) -> str:
        """Determine which tier file a feature belongs to."""
        for tier in ("fast", "medium", "slow"):
            if feature_name.startswith(f"{tier}."):
                return tier
        if feature_name.startswith(("bpm_consensus.", "bpm_estimates.")):
            return "bpm_beat"
        return "fast"

    @staticmethod
    def effect_to_code(effect: MoshProEffect) -> str:
        """Expression referencing ``effect`` (its available.py constant when there is one)."""
        if isinstance(effect, ControlTarget):  # e.g. VIDEO.WOBBLE (from src.outputs.targets)
            group, _, control = effect.name.partition(".")
            return f"{group.upper()}.{control.upper()}"
        name = effect_constant_name(effect)
        if name:
            return f"{name}[0]"
        return (
            f"MoshProEffect(effect_name={effect.effect_name!r}, "
            f"channel={effect.channel}, midi_code={effect.midi_code})"
        )

    @staticmethod
    def mapping_to_code(mapping: AudioDataMapping, config_name: str = "") -> str:
        """Convert AudioDataMapping to Python code string."""
        code = "AudioDataMapping(\n"
        code += f"    analysis_field={mapping.analysis_field!r},\n"
        code += "    possible_effects=[\n"
        for effect_mapping in mapping.possible_effects:
            code += "        EffectMapping(\n"
            code += f"            min_value={effect_mapping.min_value},\n"
            code += f"            max_value={effect_mapping.max_value},\n"
            code += "            effect=[\n"
            for effect in effect_mapping.effect:
                code += f"                {ConfigCodeGenerator.effect_to_code(effect)},\n"
            code += "            ],\n"
            if effect_mapping.threshold is not None:
                code += f"            threshold={effect_mapping.threshold},\n"
            code += f"            randomness={effect_mapping.randomness},\n"
            if effect_mapping.midi_min != 0:
                code += f"            midi_min={effect_mapping.midi_min},\n"
            if effect_mapping.midi_max != 127:
                code += f"            midi_max={effect_mapping.midi_max},\n"
            code += "        ),\n"
        code += "    ],\n"
        code += ")"
        return code

    @staticmethod
    def envelope_to_code(envelope: EventEnvelope) -> str:
        """Convert EventEnvelope to Python code string."""
        return (
            "EventEnvelope(\n"
            f"    event_type={envelope.event_type!r},\n"
            f"    effect={ConfigCodeGenerator.effect_to_code(envelope.effect)},\n"
            f"    midi_min={envelope.midi_min},\n"
            f"    midi_max={envelope.midi_max},\n"
            f"    duration_ms={envelope.duration_ms},\n"
            ")"
        )


def item_matches_field(item: str, analysis_field: str) -> bool:
    """Whether a MAPPINGS entry's source targets ``analysis_field`` (either quote style)."""
    return re.search(rf"analysis_field\s*=\s*['\"]{re.escape(analysis_field)}['\"]", item) is not None


def item_matches_envelope(item: str, event_type: str, effect_name: str) -> bool:
    """Whether an EVENT_ENVELOPES entry's source is for ``event_type`` and ``effect_name``.

    ``effect_name`` may be the effect's display name or its constant name.
    """
    if re.search(rf"event_type\s*=\s*['\"]{re.escape(event_type)}['\"]", item) is None:
        return False
    if effect_name in item:
        return True
    for const, effect in _effect_constants().items():
        if effect.effect_name == effect_name and re.search(rf"\b{const}\b", item):
            return True
    return False
