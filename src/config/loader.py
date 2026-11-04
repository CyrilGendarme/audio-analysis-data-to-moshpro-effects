"""Configuration loader for visual effects and tonality configs."""

import importlib.util
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from ..types import AudioDataMapping, EventEnvelope, EventTrigger, Tonality

logger = logging.getLogger(__name__)

# Config folders live at the project root; resolve them from here rather than
# from the current working directory so the app can be launched from anywhere.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EFFECTS_PATH = PROJECT_ROOT / "visual_effects_configs"
DEFAULT_TONALITY_PATH = PROJECT_ROOT / "tonality_configs"


class ConfigLoader:
    """Loads configuration from Python files."""

    @staticmethod
    def load_python_module(file_path: str) -> Dict[str, Any]:
        """
        Load a Python file as a module and extract all module-level variables.

        Args:
            file_path: Path to Python file

        Returns:
            Dictionary of module variables
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Config file not found: {file_path}")

        spec = importlib.util.spec_from_file_location("config_module", file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load module from {file_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Extract all module variables (skip private and built-ins)
        config = {
            k: v for k, v in module.__dict__.items()
            if not k.startswith("_")
        }

        return config

    @staticmethod
    def load_triggers_from_config(config_data: Dict[str, Any]) -> List[EventTrigger]:
        """
        Convert config data to EventTrigger objects.

        Args:
            config_data: Dictionary with trigger definitions

        Returns:
            List of EventTrigger objects
        """
        triggers = []

        # Handle both list format and dict format
        if isinstance(config_data.get("TRIGGERS"), list):
            trigger_list = config_data["TRIGGERS"]
        elif isinstance(config_data.get("TRIGGERS"), dict):
            trigger_list = config_data["TRIGGERS"].values()
        else:
            logger.warning("No TRIGGERS found in config")
            return triggers

        for trigger_data in trigger_list:
            if isinstance(trigger_data, dict):
                try:
                    trigger = EventTrigger(**trigger_data)
                    triggers.append(trigger)
                    logger.debug(f"Loaded trigger: {trigger.event_name}")
                except TypeError as e:
                    logger.error(f"Invalid trigger config: {e}")
            elif isinstance(trigger_data, EventTrigger):
                triggers.append(trigger_data)

        return triggers

    @staticmethod
    def load_mappings_from_config(config_data: Dict[str, Any]) -> List[AudioDataMapping]:
        """
        Convert config data to AudioDataMapping objects.

        Args:
            config_data: Dictionary with mapping definitions

        Returns:
            List of AudioDataMapping objects
        """
        mappings = []

        # Handle both list and dict formats
        if isinstance(config_data.get("MAPPINGS"), list):
            mapping_list = config_data["MAPPINGS"]
        elif isinstance(config_data.get("MAPPINGS"), dict):
            mapping_list = config_data["MAPPINGS"].values()
        else:
            logger.warning("No MAPPINGS found in config")
            return mappings

        for mapping_data in mapping_list:
            if isinstance(mapping_data, AudioDataMapping):
                mappings.append(mapping_data)
                logger.debug(f"Loaded mapping: {mapping_data.analysis_field}")
            elif isinstance(mapping_data, dict):
                try:
                    mapping = AudioDataMapping(**mapping_data)
                    mappings.append(mapping)
                    logger.debug(f"Loaded mapping: {mapping.analysis_field}")
                except TypeError as e:
                    logger.error(f"Invalid mapping config: {e}")

        return mappings

    @staticmethod
    def load_envelopes_from_config(config_data: Dict[str, Any]) -> List[EventEnvelope]:
        """
        Extract EventEnvelope objects from config data.

        Args:
            config_data: Dictionary with envelope definitions

        Returns:
            List of EventEnvelope objects
        """
        envelopes = []

        # Handle both list and dict formats
        if isinstance(config_data.get("EVENT_ENVELOPES"), list):
            envelope_list = config_data["EVENT_ENVELOPES"]
        elif isinstance(config_data.get("EVENT_ENVELOPES"), dict):
            envelope_list = config_data["EVENT_ENVELOPES"].values()
        else:
            return envelopes

        for envelope_data in envelope_list:
            if isinstance(envelope_data, EventEnvelope):
                envelopes.append(envelope_data)
                logger.debug(f"Loaded envelope: {envelope_data.event_type} → {envelope_data.effect.effect_name}")
            elif isinstance(envelope_data, dict):
                try:
                    envelope = EventEnvelope(**envelope_data)
                    envelopes.append(envelope)
                    logger.debug(f"Loaded envelope: {envelope.event_type} → {envelope.effect.effect_name}")
                except TypeError as e:
                    logger.error(f"Invalid envelope config: {e}")

        return envelopes

    @staticmethod
    def load_visual_effects_config(config_name: str, base_path=DEFAULT_EFFECTS_PATH) -> Dict[str, Any]:
        """
        Load visual effects configuration for all tiers.

        Supports:
        - New AudioDataMapping format (MAPPINGS) for continuous audio data effects
        - Legacy EventTrigger format (TRIGGERS) for backwards compatibility
        - EventEnvelope format (EVENT_ENVELOPES) for event-driven pulse/impact effects

        Args:
            config_name: Configuration name (folder name)
            base_path: Base path to configs

        Returns:
            Dictionary with tier names as keys, plus "__envelopes__" for all event envelopes.
            Each tier contains triggers/mappings in the format: {"type": "mappings"/"triggers", "data": [...]}
        """
        config_path = Path(base_path) / config_name
        tiers = ["fast", "medium", "slow", "bpm_beat"]
        result = {}
        all_envelopes = []

        for tier in tiers:
            tier_file = config_path / f"{tier}.py"
            if tier_file.exists():
                try:
                    config_data = ConfigLoader.load_python_module(str(tier_file))
                    
                    # Load EVENT_ENVELOPES (event-driven effects)
                    envelopes = ConfigLoader.load_envelopes_from_config(config_data)
                    all_envelopes.extend(envelopes)
                    if envelopes:
                        logger.info(f"Loaded {len(envelopes)} event envelopes from {tier_file}")
                    
                    # Load MAPPINGS (continuous audio data effects)
                    if "MAPPINGS" in config_data and config_data["MAPPINGS"]:
                        mappings = ConfigLoader.load_mappings_from_config(config_data)
                        result[tier] = {"type": "mappings", "data": mappings}
                        logger.info(f"Loaded {len(mappings)} mappings from {tier_file}")
                    # Load TRIGGERS (legacy format for backwards compatibility)
                    elif "TRIGGERS" in config_data and config_data["TRIGGERS"]:
                        triggers = ConfigLoader.load_triggers_from_config(config_data)
                        result[tier] = {"type": "triggers", "data": triggers}
                        logger.info(f"Loaded {len(triggers)} triggers from {tier_file}")
                    else:
                        result[tier] = {"type": "empty", "data": []}
                        
                except Exception as e:
                    logger.error(f"Failed to load {tier_file}: {e}")
                    result[tier] = {"type": "error", "data": []}
            else:
                logger.debug(f"Tier config not found: {tier_file}")
                result[tier] = {"type": "missing", "data": []}

        # Store envelopes under special key
        result["__envelopes__"] = all_envelopes
        return result

    @staticmethod
    def load_tonality_config(config_name: str, base_path=DEFAULT_TONALITY_PATH) -> Dict[str, Tonality]:
        """
        Load tonality configuration with custom colors and shapes.

        Args:
            config_name: Configuration name (file name without .py)
            base_path: Base path to configs

        Returns:
            Dictionary mapping key names to Tonality objects
        """
        config_file = Path(base_path) / f"{config_name}.py"

        if not config_file.exists():
            logger.warning(f"Tonality config not found: {config_file}")
            return {}

        try:
            config_data = ConfigLoader.load_python_module(str(config_file))

            # Look for TONALITIES dict
            tonalities = {}
            if "TONALITIES" in config_data:
                tonality_data = config_data["TONALITIES"]
                for key_name, tonality_dict in tonality_data.items():
                    tonality = Tonality(**tonality_dict)
                    tonalities[key_name] = tonality

            logger.info(f"Loaded {len(tonalities)} tonalities from {config_file}")
            return tonalities

        except Exception as e:
            logger.error(f"Failed to load tonality config {config_file}: {e}")
            return {}

    @staticmethod
    def list_visual_effects_configs(base_path=DEFAULT_EFFECTS_PATH) -> List[str]:
        """
        List all available visual effects configurations.

        Args:
            base_path: Base path to configs

        Returns:
            List of configuration names
        """
        base = Path(base_path)
        if not base.exists():
            return []

        configs = [d.name for d in base.iterdir() if d.is_dir() and not d.name.startswith(("_", "."))]
        return sorted(configs)

    @staticmethod
    def list_tonality_configs(base_path=DEFAULT_TONALITY_PATH) -> List[str]:
        """
        List all available tonality configurations.

        Args:
            base_path: Base path to configs

        Returns:
            List of configuration names (without .py)
        """
        base = Path(base_path)
        if not base.exists():
            return []

        configs = [f.stem for f in base.glob("*.py") if not f.name.startswith("_")]
        return sorted(configs)

    @staticmethod
    def merge_triggers(*trigger_lists: List[EventTrigger]) -> List[EventTrigger]:
        """
        Merge multiple trigger lists with deduplication by event name.

        Args:
            trigger_lists: Variable number of trigger lists

        Returns:
            Merged list of triggers
        """
        merged = {}
        for trigger_list in trigger_lists:
            for trigger in trigger_list:
                merged[trigger.event_name] = trigger

        return list(merged.values())
