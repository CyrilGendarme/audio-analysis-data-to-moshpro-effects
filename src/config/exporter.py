r"""
Export visual effects configurations to MoshPro preset files (.pmpreset).

Generates YAML-formatted .pmpreset files that can be imported into MoshPro.
Preset files are saved to: C:\Users\User\AppData\Roaming\Mosh-Pro\Presets\Special Configs\
"""

import yaml
import time
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class MidiModulator:
    """MIDI modulator configuration for an effect parameter."""
    enabled: bool = True
    shape: str = "midi"  # MIDI shape
    speed: int = 1
    modMax: int = 1
    modMin: int = 0
    loop: bool = True
    chance: float = 1.0
    start: float = 0.0
    end: float = 1.0
    seed: float = None
    midiCC: int = None
    midiDeviceId: str = "Audio Analysis To Moshpro"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, removing None values."""
        result = {
            'modulatorEnabled': self.enabled,
            'shape': self.shape,
            'speed': self.speed,
            'modMax': self.modMax,
            'modMin': self.modMin,
            'loop': self.loop,
            'chance': self.chance,
            'start': self.start,
            'end': self.end,
            'seed': self.seed if self.seed is not None else 0,
            'midiCC': self.midiCC,
            'midiDeviceId': self.midiDeviceId,
        }
        return result


@dataclass
class EffectUniform:
    """Effect parameter/uniform configuration."""
    name: str
    value: Any  # Can be int, float, str, bool
    midi_cc: Optional[int] = None
    modulator_enabled: bool = False
    
    def to_dict(self, seed: float = None) -> Dict[str, Any]:
        """Convert to YAML format."""
        result = {'value': self.value}
        
        if self.modulator_enabled and self.midi_cc is not None:
            result.update({
                'modulatorEnabled': True,
                'shape': 'midi',
                'speed': 1,
                'modMax': 1,
                'modMin': 0,
                'loop': True,
                'chance': 1.0,
                'start': 0.0,
                'end': 1.0,
                'seed': seed if seed is not None else 0,
                'midiCC': self.midi_cc,
                'midiDeviceId': 'Audio Analysis To Moshpro'
            })
        
        return result


@dataclass
class MoshProEffectConfig:
    """MoshPro effect configuration."""
    name: str
    enabled: bool = True
    locked: bool = True
    expanded: bool = False
    uniforms: Dict[str, Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.uniforms is None:
            self.uniforms = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to YAML-compatible dictionary."""
        # Generate unique ID based on name and timestamp
        unique_id = f"{self.name}_{int(time.time() * 1000)}"
        
        return {
            'name': self.name,
            'uniqueName': unique_id,
            'enabled': self.enabled,
            'locked': self.locked,
            'expanded': self.expanded,
            'uniforms': self.uniforms,
        }


class MoshProPresetExporter:
    """Handles export of effect configurations to MoshPro preset files."""
    
    MOSHPRO_PRESETS_DIR = Path.home() / "AppData" / "Roaming" / "Mosh-Pro" / "Presets" / "Special Configs"
    
    # Mapping of effect names to their default MIDI CCs and parameters
    EFFECT_DEFAULTS = {
        "Bleach": {
            "midi_cc": 12,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 12, "modulator_enabled": True}
            }
        },
        "Grain": {
            "midi_cc": 15,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 15, "modulator_enabled": True},
                "RGB": {"value": True},
                "blendMode": {"value": "softlight"},
                "seed": {"value": 0}
            }
        },
        "Half Tone": {
            "midi_cc": 17,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 17, "modulator_enabled": True},
                "scale": {"value": 0.7},
                "cmyk": {"value": False}
            }
        },
        "Hue Cycle": {
            "midi_cc": 1,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 1, "modulator_enabled": True},
                "hue": {"value": 0, "midi_cc": 26, "modulator_enabled": True},
                "speed": {"value": 1},
                "seed": {"value": 0}
            }
        },
        "Posterize": {
            "midi_cc": 16,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 16, "modulator_enabled": True},
                "levels": {"value": 4}
            }
        },
        "RGB Shift": {
            "midi_cc": 25,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 25, "modulator_enabled": True},
                "angle": {"value": 0},
                "mode": {"value": 0}
            }
        },
        "Solarize": {
            "midi_cc": 11,
            "uniforms": {
                "amount": {"value": 0, "midi_cc": 11, "modulator_enabled": True},
                "centerBrightness": {"value": 0.5},
                "powerCurve": {"value": 2},
                "colorize": {"value": 0}
            }
        },
        "Wobble": {
            "midi_cc": 5,
            "uniforms": {
                "strength": {"value": 0, "midi_cc": 5, "modulator_enabled": True},
                "size": {"value": 0.5},
                "speed": {"value": 1},
                "seed": {"value": 0}
            }
        },
    }
    
    @classmethod
    def export_config(
        cls, 
        config_name: str, 
        effects_list: List[str],
        output_filename: Optional[str] = None
    ) -> Path:
        """
        Export configuration to MoshPro preset file.
        
        Args:
            config_name: Name of the configuration
            effects_list: List of effect names to include
            output_filename: Custom filename (default: {config_name}.pmpreset)
            
        Returns:
            Path to exported file
            
        Raises:
            FileNotFoundError: If MoshPro presets directory doesn't exist
            ValueError: If invalid effect names provided
        """
        # Ensure MoshPro directory exists
        if not cls.MOSHPRO_PRESETS_DIR.exists():
            try:
                cls.MOSHPRO_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
                logger.info(f"Created MoshPro presets directory: {cls.MOSHPRO_PRESETS_DIR}")
            except Exception as e:
                raise FileNotFoundError(
                    f"Cannot create MoshPro presets directory: {cls.MOSHPRO_PRESETS_DIR}\n{e}"
                )
        
        # Build effects configuration
        effects_config = []
        seed_counter = 0
        
        for effect_name in effects_list:
            if effect_name not in cls.EFFECT_DEFAULTS:
                logger.warning(f"Unknown effect: {effect_name}, skipping")
                continue
            
            effect_def = cls.EFFECT_DEFAULTS[effect_name]
            
            # Build uniforms with MIDI modulator info
            uniforms = {}
            for uniform_name, uniform_config in effect_def.get("uniforms", {}).items():
                uniform_dict = {
                    "value": uniform_config["value"]
                }
                
                # Add MIDI modulator if enabled
                if uniform_config.get("modulator_enabled"):
                    midi_cc = uniform_config.get("midi_cc")
                    if midi_cc is not None:
                        seed = 1232.1415165727076 if "seed" in uniform_name.lower() else seed_counter
                        seed_counter += 0.001
                        
                        uniform_dict.update({
                            'modulatorEnabled': True,
                            'shape': 'midi',
                            'speed': 1,
                            'modMax': 1,
                            'modMin': 0,
                            'loop': True,
                            'chance': 1.0,
                            'start': 0.0,
                            'end': 1.0,
                            'seed': seed,
                            'midiCC': midi_cc,
                            'midiDeviceId': 'Audio Analysis To Moshpro'
                        })
                
                uniforms[uniform_name] = uniform_dict
            
            # Create effect config
            unique_id = f"{effect_name}_{int(time.time() * 1000000 + seed_counter)}"
            effect_config = {
                'name': effect_name,
                'uniqueName': unique_id,
                'enabled': True,
                'locked': True,
                'expanded': False,
                'uniforms': uniforms,
            }
            
            effects_config.append(effect_config)
        
        if not effects_config:
            raise ValueError("No valid effects provided for export")
        
        # Determine output filename
        if output_filename is None:
            output_filename = f"{config_name}.pmpreset"
        
        # Ensure .pmpreset extension
        if not output_filename.endswith('.pmpreset'):
            output_filename += '.pmpreset'
        
        output_path = cls.MOSHPRO_PRESETS_DIR / output_filename
        
        # Write YAML file
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(effects_config, f, default_flow_style=False, allow_unicode=True)
            
            logger.info(f"Preset exported to: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Failed to export preset: {e}")
            raise
    
    @classmethod
    def get_available_effects(cls) -> List[str]:
        """Get list of available effects for export."""
        return sorted(list(cls.EFFECT_DEFAULTS.keys()))
    
    @classmethod
    def verify_export_path(cls) -> bool:
        """Verify that the MoshPro directory is accessible."""
        try:
            return cls.MOSHPRO_PRESETS_DIR.exists() or (
                cls.MOSHPRO_PRESETS_DIR.parent.exists()
            )
        except Exception:
            return False
