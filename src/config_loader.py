"""Configuration loader for visual effects and tonality configs."""

import os
import sys
import logging
import importlib.util
from pathlib import Path
from typing import Dict, List, Any

from .types import EventTrigger, AudioDataMapping, Tonality

logger = logging.getLogger(__name__)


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
    def load_visual_effects_config(config_name: str, base_path: str = "visual_effects_configs") -> Dict[str, Any]:
        """
        Load visual effects configuration for all tiers.

        Supports both new AudioDataMapping format (MAPPINGS) and legacy EventTrigger format (TRIGGERS).

        Args:
            config_name: Configuration name (folder name)
            base_path: Base path to configs

        Returns:
            Dictionary mapping tier name to list of mappings or triggers
        """
        config_path = Path(base_path) / config_name
        tiers = ["fast", "medium", "slow", "bpm_beat"]
        result = {}

        for tier in tiers:
            tier_file = config_path / f"{tier}.py"
            if tier_file.exists():
                try:
                    config_data = ConfigLoader.load_python_module(str(tier_file))
                    
                    # Prefer new MAPPINGS format over legacy TRIGGERS
                    if "MAPPINGS" in config_data and config_data["MAPPINGS"]:
                        mappings = ConfigLoader.load_mappings_from_config(config_data)
                        result[tier] = {"type": "mappings", "data": mappings}
                        logger.info(f"Loaded {len(mappings)} mappings from {tier_file}")
                    elif "TRIGGERS" in config_data and config_data["TRIGGERS"]:
                        triggers = ConfigLoader.load_triggers_from_config(config_data)
                        result[tier] = {"type": "triggers", "data": triggers}
                        logger.info(f"Loaded {len(triggers)} triggers from {tier_file}")
                    else:
                        logger.warning(f"No MAPPINGS or TRIGGERS found in {tier_file}")
                        result[tier] = {"type": "empty", "data": []}
                        
                except Exception as e:
                    logger.error(f"Failed to load {tier_file}: {e}")
                    result[tier] = {"type": "error", "data": []}
            else:
                logger.warning(f"Tier config not found: {tier_file}")
                result[tier] = {"type": "missing", "data": []}

        return result

    @staticmethod
    def load_tonality_config(config_name: str, base_path: str = "tonality_configs") -> Dict[str, Tonality]:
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
    def list_visual_effects_configs(base_path: str = "visual_effects_configs") -> List[str]:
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

        configs = [d.name for d in base.iterdir() if d.is_dir()]
        return sorted(configs)

    @staticmethod
    def list_tonality_configs(base_path: str = "tonality_configs") -> List[str]:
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
