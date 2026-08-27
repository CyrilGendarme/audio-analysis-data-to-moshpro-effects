"""
File I/O operations for effects configuration GUI.

Handles reading/writing tier files and parsing configuration lists.
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..effects import available as available_moshpro_effects
from ..effects import get_all_channel_code_pairs
from ..types import (AudioDataMapping, EffectMapping, EventEnvelope,
                     MoshProEffect)

logger = logging.getLogger(__name__)


class ConfigFileOperations:
    """Handles all file I/O operations for configurations."""
    
    @staticmethod
    def read_tier_file(config_path: Path, config_name: str, tier: str) -> str:
        """Read the content of a tier file."""
        tier_file = config_path / config_name / f"{tier}.py"
        if tier_file.exists():
            return tier_file.read_text(encoding='utf-8')
        return f'"""{tier} features configuration."""\n\nMAPPINGS = []\nEVENT_ENVELOPES = []\nTRIGGERS = []\n'

    @staticmethod
    def write_tier_file(config_path: Path, config_name: str, tier: str, content: str):
        """Write content to a tier file."""
        tier_file = config_path / config_name / f"{tier}.py"
        tier_file.write_text(content, encoding='utf-8')

    @staticmethod
    def parse_list_content(file_content: str, list_name: str) -> Tuple[str, List[str], str]:
        """
        Parse a Python file and extract a list's contents.
        
        Returns: (before_content, list_items, after_content)
        """
        pattern = rf"^{list_name}\s*=\s*\[(.*?)\n\s*\]"
        match = re.search(pattern, file_content, re.MULTILINE | re.DOTALL)
        
        if match:
            before = file_content[:match.start(list_name)]
            list_items_str = match.group(1).strip()
            after = file_content[match.end():]
            
            # Split by commas that are outside of parentheses/brackets
            items = []
            if list_items_str:
                items = [item.strip() for item in list_items_str.split(',') if item.strip()]
            
            return before, items, after
        else:
            # No list found, create one
            lines = file_content.rstrip().split('\n')
            return file_content.rstrip() + '\n\n', [], '\n'

    @staticmethod
    def add_imports_to_file(file_content: str, effect_names: Optional[List[str]] = None) -> str:
        """Ensure necessary imports are present and add effect imports if needed."""
        lines = file_content.split('\n')
        
        # Check for existing type imports
        has_types_import = any("from src.types import" in line for line in lines)
        
        # Find the docstring end
        docstring_end = 0
        in_docstring = False
        for i, line in enumerate(lines):
            if '"""' in line or "'''" in line:
                in_docstring = not in_docstring
                if not in_docstring:
                    docstring_end = i + 1
                    break
        
        # Add type imports if missing
        if not has_types_import:
            import_line = "from src.types import AudioDataMapping, EffectMapping, EventEnvelope"
            lines.insert(docstring_end, import_line)
            docstring_end += 1
        
        # Add effect imports if provided
        if effect_names:
            existing_imports = set()
            import_line_idx = docstring_end
            
            # Find existing import line for effects
            for i in range(docstring_end, min(docstring_end + 5, len(lines))):
                if "from src.available_moshpro_effects import" in lines[i]:
                    import_line_idx = i
                    # Extract existing imports
                    import_part = lines[i].split("import")[1].strip()
                    existing_imports = set(e.strip() for e in import_part.split(","))
                    break
            
            # Combine with new imports
            all_imports = existing_imports | set(effect_names)
            import_str = "from src.available_moshpro_effects import " + ", ".join(sorted(all_imports))
            
            if import_line_idx < len(lines) and "from src.available_moshpro_effects import" in lines[import_line_idx]:
                lines[import_line_idx] = import_str
            else:
                lines.insert(docstring_end + 1, import_str)
        
        return '\n'.join(lines)


class ConfigCodeGenerator:
    """Generates Python code for configuration objects."""
    
    @staticmethod
    def get_tier_from_feature(feature_name: str) -> str:
        """Determine which tier file a feature belongs to."""
        if feature_name.startswith("fast."):
            return "fast"
        elif feature_name.startswith("medium."):
            return "medium"
        elif feature_name.startswith("slow."):
            return "slow"
        else:
            return "fast"  # Default to fast

    @staticmethod
    def effect_to_code(effect: MoshProEffect) -> str:
        """Convert MoshProEffect to importable code string."""
        # Find which module contains this effect
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and attr[0] == effect:
                return f"from ..available_moshpro_effects import {attr_name}\n{attr_name}[0]"
        return f"MoshProEffect(effect_name='{effect.effect_name}', midi_cc={effect.midi_cc})"

    @staticmethod
    def mapping_to_code(mapping: AudioDataMapping, config_name: str) -> str:
        """Convert AudioDataMapping to Python code string."""
        code = "AudioDataMapping(\n"
        code += f"    analysis_field='{mapping.analysis_field}',\n"
        code += "    possible_effects=[\n"
        
        for effect_mapping in mapping.possible_effects:
            code += "        EffectMapping(\n"
            code += f"            min_value={effect_mapping.min_value},\n"
            code += f"            max_value={effect_mapping.max_value},\n"
            code += "            effect=[\n"
            for effect in effect_mapping.effect:
                # Get effect variable name
                for attr_name in dir(available_moshpro_effects):
                    attr = getattr(available_moshpro_effects, attr_name)
                    if isinstance(attr, list) and len(attr) > 0 and attr[0] == effect:
                        code += f"                {attr_name}[0],\n"
                        break
            code += "            ],\n"
            if effect_mapping.threshold is not None:
                code += f"            threshold={effect_mapping.threshold},\n"
            code += f"            randomness={effect_mapping.randomness},\n"
            code += "        ),\n"
        
        code += "    ],\n"
        code += ")"
        return code

    @staticmethod
    def envelope_to_code(envelope: EventEnvelope) -> str:
        """Convert EventEnvelope to Python code string."""
        code = "EventEnvelope(\n"
        code += f"    event_type='{envelope.event_type}',\n"
        
        # Get effect variable name
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and attr[0] == envelope.effect:
                code += f"    effect={attr_name}[0],\n"
                break
        
        code += f"    min_value={envelope.min_value},\n"
        code += f"    max_value={envelope.max_value},\n"
        code += f"    duration_ms={envelope.duration_ms},\n"
        code += ")"
        return code
