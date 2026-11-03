"""
GUI for configuring visual effects and audio-to-MIDI mappings.

Allows users to:
- Select/create visual effects configurations
- Map audio features to MoshPro effects
- Configure continuous mappings (AudioDataMapping)
- Configure event-driven effects (EventEnvelope)
- Save and load configurations
"""

import logging
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Dict, List, Optional

from src.config import ConfigLoader, MoshProPresetExporter
from src.effects import available as available_moshpro_effects
from src.effects import get_all_channel_code_pairs
from src.gui import (AUDIO_FEATURES, ConfigCodeGenerator, ConfigFileOperations,
                     EnvelopesTabBuilder, ExportTabBuilder, MappingsTabBuilder)
from src.types import (AudioDataMapping, EffectMapping, EventEnvelope,
                       EventFeatures, FastFeatures, MediumFeatures,
                       MoshProEffect, SlowFeatures)

logger = logging.getLogger(__name__)


class EffectsConfigGUI:
    """Main GUI for effects configuration."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Visual Effects Configuration")
        self.root.geometry("1200x800")
        
        # Load available MoshPro effects
        self.moshpro_effects = self._load_moshpro_effects()
        
        self.current_config_name = tk.StringVar()
        self.config_path = Path("visual_effects_configs")
        
        self._build_ui()
        self._load_config_list()

    def _build_ui(self):
        """Build the main UI."""
        # Top frame: Config selection and management
        top_frame = ttk.Frame(self.root)
        top_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        ttk.Label(top_frame, text="Config:").pack(side=tk.LEFT, padx=5)
        self.config_combo = ttk.Combobox(top_frame, textvariable=self.current_config_name, width=30)
        self.config_combo.pack(side=tk.LEFT, padx=5)
        self.config_combo.bind("<<ComboboxSelected>>", self._on_config_selected)
        
        ttk.Button(top_frame, text="New Config", command=self._create_new_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_frame, text="Delete Config", command=self._delete_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_frame, text="Reload", command=self._load_config_list).pack(side=tk.LEFT, padx=2)

        # Main content: Notebook with tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Tab 1: Continuous Mappings
        self.mappings_frame = ttk.Frame(notebook)
        notebook.add(self.mappings_frame, text="Continuous Mappings")
        self.mappings_widgets = MappingsTabBuilder.build_tab(self.mappings_frame, self.moshpro_effects)
        self._bind_mappings_handlers()
        
        # Tab 2: Event Envelopes
        self.envelopes_frame = ttk.Frame(notebook)
        notebook.add(self.envelopes_frame, text="Event Envelopes")
        self.envelopes_widgets = EnvelopesTabBuilder.build_tab(self.envelopes_frame, self.moshpro_effects)
        self._bind_envelopes_handlers()
        
        # Tab 3: Export to MoshPro
        self.export_frame = ttk.Frame(notebook)
        notebook.add(self.export_frame, text="Export to MoshPro")
        self.export_widgets = ExportTabBuilder.build_tab(self.export_frame)
        self._bind_export_handlers()

    def _build_mappings_tab(self):
        """Build the continuous mappings configuration tab."""
        # Left panel: Available features
        left_frame = ttk.LabelFrame(self.mappings_frame, text="Audio Features", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(left_frame, text="Select feature to map:").pack()
        
        self.features_tree = ttk.Treeview(left_frame, height=20)
        self.features_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.features_tree.bind("<<TreeviewSelect>>", self._on_feature_selected)
        
        # Populate feature tree
        for tier, features in self.AUDIO_FEATURES.items():
            tier_id = self.features_tree.insert("", tk.END, text=tier, open=True)
            for feature_name, feature_desc in features.items():
                if tier != "EventFeatures":  # Skip event features in mappings
                    full_name = f"{tier.lower().split('features')[0]}.{feature_name}"
                    self.features_tree.insert(tier_id, tk.END, text=f"{feature_name}\n  {feature_desc}", 
                                            values=(full_name,))
        
        # Middle panel: Effect mapping configuration
        middle_frame = ttk.LabelFrame(self.mappings_frame, text="Configure Mapping", padding=10)
        middle_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(middle_frame, text="Selected Feature:").pack()
        self.selected_feature_label = ttk.Label(middle_frame, text="(None)", foreground="blue")
        self.selected_feature_label.pack()
        
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        
        # Audio value range
        ttk.Label(middle_frame, text="Audio Value Range:").pack()
        range_frame = ttk.Frame(middle_frame)
        range_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(range_frame, text="Min:").pack(side=tk.LEFT)
        self.mapping_min_val = tk.DoubleVar(value=0.0)
        ttk.Entry(range_frame, textvariable=self.mapping_min_val, width=10).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(range_frame, text="Max:").pack(side=tk.LEFT)
        self.mapping_max_val = tk.DoubleVar(value=1.0)
        ttk.Entry(range_frame, textvariable=self.mapping_max_val, width=10).pack(side=tk.LEFT, padx=5)
        
        # Threshold
        ttk.Label(middle_frame, text="Threshold (optional):").pack()
        self.mapping_threshold = tk.DoubleVar()
        ttk.Entry(middle_frame, textvariable=self.mapping_threshold, width=10).pack(padx=5, pady=5)
        
        # Randomness
        ttk.Label(middle_frame, text="Randomness (0-1):").pack()
        self.mapping_randomness = tk.DoubleVar(value=0.0)
        ttk.Entry(middle_frame, textvariable=self.mapping_randomness, width=10).pack(padx=5, pady=5)
        
        # Effects selection
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Label(middle_frame, text="Associated Effects:").pack()
        
        self.mapping_effects_tree = ttk.Treeview(middle_frame, height=8)
        self.mapping_effects_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        effects_btn_frame = ttk.Frame(middle_frame)
        effects_btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(effects_btn_frame, text="Add Effect", command=self._add_mapping_effect).pack(side=tk.LEFT, padx=2)
        ttk.Button(effects_btn_frame, text="Remove Effect", command=self._remove_mapping_effect).pack(side=tk.LEFT, padx=2)
        
        # Save mapping
        ttk.Button(middle_frame, text="Save Mapping", command=self._save_mapping).pack(pady=10)
        
        # Right panel: Existing mappings
        right_frame = ttk.LabelFrame(self.mappings_frame, text="Saved Mappings", padding=10)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.mappings_list = tk.Listbox(right_frame, height=20)
        self.mappings_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.mappings_list.bind("<<ListboxSelect>>", self._on_mapping_selected)
        
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="Remove Mapping", command=self._remove_mapping).pack(side=tk.LEFT, padx=2)

    def _build_envelopes_tab(self):
        """Build the event envelopes configuration tab."""
        # Left panel: Event types
        left_frame = ttk.LabelFrame(self.envelopes_frame, text="Event Types", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(left_frame, text="Available Events:").pack()
        
        self.events_tree = ttk.Treeview(left_frame, height=10)
        self.events_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        events_id = self.events_tree.insert("", tk.END, text="Events", open=True)
        self.events_tree.insert(events_id, tk.END, text="onset - Percussive attack", values=("onset",))
        self.events_tree.insert(events_id, tk.END, text="beat - Musical beat", values=("beat",))
        
        self.events_tree.bind("<<TreeviewSelect>>", self._on_event_selected)
        
        # Middle panel: Envelope configuration
        middle_frame = ttk.LabelFrame(self.envelopes_frame, text="Configure Envelope", padding=10)
        middle_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(middle_frame, text="Selected Event:").pack()
        self.selected_event_label = ttk.Label(middle_frame, text="(None)", foreground="blue")
        self.selected_event_label.pack()
        
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        
        # Effect selection
        ttk.Label(middle_frame, text="Effect:").pack()
        self.envelope_effect_var = tk.StringVar()
        self.envelope_effect_combo = ttk.Combobox(middle_frame, textvariable=self.envelope_effect_var, width=40)
        self.envelope_effect_combo['values'] = list(self.moshpro_effects.keys())
        self.envelope_effect_combo.pack(padx=5, pady=5, fill=tk.X)
        
        # MIDI value range
        ttk.Label(middle_frame, text="MIDI Value Range:").pack()
        range_frame = ttk.Frame(middle_frame)
        range_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(range_frame, text="Min:").pack(side=tk.LEFT)
        self.envelope_min_val = tk.IntVar(value=0)
        ttk.Spinbox(range_frame, from_=0, to=127, textvariable=self.envelope_min_val, width=10).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(range_frame, text="Max:").pack(side=tk.LEFT)
        self.envelope_max_val = tk.IntVar(value=127)
        ttk.Spinbox(range_frame, from_=0, to=127, textvariable=self.envelope_max_val, width=10).pack(side=tk.LEFT, padx=5)
        
        # Duration
        ttk.Label(middle_frame, text="Duration (ms):").pack()
        self.envelope_duration = tk.DoubleVar(value=100.0)
        ttk.Entry(middle_frame, textvariable=self.envelope_duration, width=10).pack(padx=5, pady=5)
        
        # Save envelope
        ttk.Button(middle_frame, text="Save Envelope", command=self._save_envelope).pack(pady=10)
        
        # Right panel: Existing envelopes
        right_frame = ttk.LabelFrame(self.envelopes_frame, text="Saved Envelopes", padding=10)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.envelopes_list = tk.Listbox(right_frame, height=20)
        self.envelopes_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.envelopes_list.bind("<<ListboxSelect>>", self._on_envelope_selected)
        
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="Remove Envelope", command=self._remove_envelope).pack(side=tk.LEFT, padx=2)

    def _load_moshpro_effects(self) -> Dict[str, MoshProEffect]:
        """Load all available MoshPro effects."""
        effects = {}
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and isinstance(attr[0], MoshProEffect):
                effect = attr[0]
                effects[effect.effect_name] = effect
        return effects

    def _get_tier_from_feature(self, feature_name: str) -> str:
        """Determine which tier file a feature belongs to."""
        if feature_name.startswith("fast."):
            return "fast"
        elif feature_name.startswith("medium."):
            return "medium"
        elif feature_name.startswith("slow."):
            return "slow"
        else:
            return "fast"  # Default to fast

    def _effect_to_code(self, effect: MoshProEffect) -> str:
        """Convert MoshProEffect to importable code string."""
        # Find which module contains this effect
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and attr[0] == effect:
                return f"from ..available_moshpro_effects import {attr_name}\n{attr_name}[0]"
        return f"MoshProEffect(effect_name='{effect.effect_name}', midi_cc={effect.midi_cc})"

    def _read_tier_file(self, config_name: str, tier: str) -> str:
        """Read the content of a tier file."""
        tier_file = self.config_path / config_name / f"{tier}.py"
        if tier_file.exists():
            return tier_file.read_text(encoding='utf-8')
        return f'"""{tier} features configuration."""\n\nMAPPINGS = []\nEVENT_ENVELOPES = []\nTRIGGERS = []\n'

    def _write_tier_file(self, config_name: str, tier: str, content: str):
        """Write content to a tier file."""
        tier_file = self.config_path / config_name / f"{tier}.py"
        tier_file.write_text(content, encoding='utf-8')

    def _parse_list_content(self, file_content: str, list_name: str) -> Tuple[str, List[str], str]:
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

    def _mapping_to_code(self, mapping: AudioDataMapping, config_name: str) -> str:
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

    def _envelope_to_code(self, envelope: EventEnvelope) -> str:
        """Convert EventEnvelope to Python code string."""
        code = "EventEnvelope(\n"
        code += f"    event_type='{envelope.event_type}',\n"
        
        # Get effect variable name
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and attr[0] == envelope.effect:
                code += f"    effect={attr_name}[0],\n"
                break
        
        code += f"    midi_min={envelope.midi_min},\n"
        code += f"    midi_max={envelope.midi_max},\n"
        code += f"    duration_ms={envelope.duration_ms},\n"
        code += ")"
        return code

    def _add_imports_to_file(self, file_content: str, effect_names: Optional[List[str]] = None) -> str:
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

    def _load_config_list(self):
        """Load list of available configurations."""
        configs = []
        if self.config_path.exists():
            for folder in self.config_path.iterdir():
                if folder.is_dir():
                    configs.append(folder.name)
        
        self.config_combo['values'] = sorted(configs)

    def _on_config_selected(self, event=None):
        """Load selected configuration."""
        config_name = self.current_config_name.get()
        if not config_name:
            return
        
        try:
            config_data = ConfigLoader.load_visual_effects_config(config_name)
            self._display_config(config_data)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {e}")

    def _display_config(self, config_data: Dict[str, Any]):
        """Display configuration in the UI."""
        # Display mappings
        self.mappings_list.delete(0, tk.END)
        for mapping in config_data.get("mappings", []):
            if isinstance(mapping, AudioDataMapping):
                self.mappings_list.insert(tk.END, f"{mapping.analysis_field}")
        
        # Display envelopes
        self.envelopes_list.delete(0, tk.END)
        for envelope in config_data.get("__envelopes__", []):
            if isinstance(envelope, EventEnvelope):
                self.envelopes_list.insert(
                    tk.END, 
                    f"{envelope.event_type} → {envelope.effect.effect_name} ({envelope.duration_ms}ms)"
                )

    def _create_new_config(self):
        """Create a new configuration."""
        dialog = tk.Toplevel(self.root)
        dialog.title("New Configuration")
        dialog.geometry("300x100")
        
        ttk.Label(dialog, text="Config Name:").pack(padx=10, pady=5)
        name_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=name_var, width=30).pack(padx=10, pady=5)
        
        def create():
            name = name_var.get().strip()
            if not name:
                messagebox.showwarning("Error", "Config name cannot be empty")
                return
            
            config_dir = self.config_path / name
            if config_dir.exists():
                messagebox.showwarning("Error", "Config already exists")
                return
            
            config_dir.mkdir(parents=True, exist_ok=True)
            
            # Create tier files
            for tier in ["fast", "medium", "slow", "bpm_beat"]:
                tier_file = config_dir / f"{tier}.py"
                tier_file.write_text(f'"""{tier} features configuration."""\n\nMAPPINGS = []\nEVENT_ENVELOPES = []\nTRIGGERS = []\n')
            
            messagebox.showinfo("Success", f"Config '{name}' created")
            self._load_config_list()
            self.current_config_name.set(name)
            self._on_config_selected()
            dialog.destroy()
        
        ttk.Button(dialog, text="Create", command=create).pack(padx=10, pady=10)

    def _delete_config(self):
        """Delete selected configuration."""
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        if messagebox.askyesno("Confirm", f"Delete '{config_name}'?"):
            import shutil
            config_dir = self.config_path / config_name
            shutil.rmtree(config_dir)
            self._load_config_list()
            messagebox.showinfo("Success", "Config deleted")

    def _on_feature_selected(self, event=None):
        """Handle feature selection."""
        selection = self.features_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.features_tree.item(item, 'values')
        if values:
            feature_name = values[0]
            self.selected_feature_label.config(text=feature_name)

    def _add_mapping_effect(self):
        """Add an effect to the current mapping."""
        effect_name = simpledialog.askstring(
            "Add Effect",
            "Enter effect name:",
            parent=self.root
        )
        if effect_name and effect_name in self.moshpro_effects:
            self.mapping_effects_tree.insert("", tk.END, text=effect_name)

    def _remove_mapping_effect(self):
        """Remove selected effect from mapping."""
        selection = self.mapping_effects_tree.selection()
        if selection:
            self.mapping_effects_tree.delete(selection[0])

    def _save_mapping(self):
        """Save the current mapping configuration to file."""
        feature_name = self.selected_feature_label.cget("text")
        if feature_name == "(None)":
            messagebox.showwarning("Error", "No feature selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        # Get effects from tree
        effects = []
        effect_names = []
        for item in self.mapping_effects_tree.get_children():
            effect_name = self.mapping_effects_tree.item(item, 'text')
            if effect_name in self.moshpro_effects:
                effects.append(self.moshpro_effects[effect_name])
                effect_names.append(effect_name)
        
        if not effects:
            messagebox.showwarning("Error", "No effects selected")
            return
        
        # Create mapping
        mapping = AudioDataMapping(
            analysis_field=feature_name,
            possible_effects=[
                EffectMapping(
                    min_value=self.mapping_min_val.get(),
                    max_value=self.mapping_max_val.get(),
                    effect=effects,
                    threshold=self.mapping_threshold.get() if self.mapping_threshold.get() else None,
                    randomness=self.mapping_randomness.get(),
                )
            ]
        )
        
        # Determine which tier file to write to
        tier = self._get_tier_from_feature(feature_name)
        
        try:
            # Read current tier file
            file_content = self._read_tier_file(config_name, tier)
            
            # Ensure imports (passing effect names that were used)
            file_content = self._add_imports_to_file(file_content, effect_names)
            
            # Parse MAPPINGS list
            before, items, after = self._parse_list_content(file_content, "MAPPINGS")
            
            # Convert mapping to code
            mapping_code = self._mapping_to_code(mapping, config_name)
            
            # Add new mapping if not duplicate
            new_items = items + [mapping_code]
            
            # Reconstruct file
            new_content = f"{before}MAPPINGS = [\n"
            for i, item in enumerate(new_items):
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            # Write back to file
            self._write_tier_file(config_name, tier, new_content)
            
            messagebox.showinfo("Success", f"Mapping saved for {feature_name}")
            
            # Clear and reload
            self.mapping_effects_tree.delete(*self.mapping_effects_tree.get_children())
            self.mapping_min_val.set(0.0)
            self.mapping_max_val.set(1.0)
            self.mapping_threshold.set("")
            self.mapping_randomness.set(0.0)
            self.selected_feature_label.config(text="(None)")
            
            # Reload config display
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving mapping: {e}")
            messagebox.showerror("Error", f"Failed to save mapping: {e}")

    def _remove_mapping(self):
        """Remove selected mapping."""
        selection = self.mappings_list.curselection()
        if not selection:
            messagebox.showwarning("Error", "No mapping selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        try:
            # Get selected mapping feature name
            selected_text = self.mappings_list.get(selection[0])
            feature_name = selected_text.strip()
            
            # Determine tier
            tier = self._get_tier_from_feature(feature_name)
            
            # Read current tier file
            file_content = self._read_tier_file(config_name, tier)
            
            # Parse MAPPINGS list
            before, items, after = self._parse_list_content(file_content, "MAPPINGS")
            
            # Remove matching mapping
            filtered_items = []
            for item in items:
                if f"analysis_field='{feature_name}'" not in item:
                    filtered_items.append(item)
            
            # Reconstruct file
            new_content = f"{before}MAPPINGS = [\n"
            for item in filtered_items:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            # Write back to file
            self._write_tier_file(config_name, tier, new_content)
            
            messagebox.showinfo("Success", f"Mapping removed for {feature_name}")
            
            # Reload config display
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error removing mapping: {e}")
            messagebox.showerror("Error", f"Failed to remove mapping: {e}")

    def _on_event_selected(self, event=None):
        """Handle event selection."""
        selection = self.events_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.events_tree.item(item, 'values')
        if values:
            event_type = values[0]
            self.selected_event_label.config(text=event_type)

    def _save_envelope(self):
        """Save the current envelope configuration to file."""
        event_type = self.selected_event_label.cget("text")
        if event_type == "(None)":
            messagebox.showwarning("Error", "No event selected")
            return
        
        effect_name = self.envelope_effect_var.get()
        if not effect_name or effect_name not in self.moshpro_effects:
            messagebox.showwarning("Error", "No valid effect selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        try:
            envelope = EventEnvelope(
                event_type=event_type,
                effect=self.moshpro_effects[effect_name],
                min_value=self.envelope_min_val.get(),
                max_value=self.envelope_max_val.get(),
                duration_ms=self.envelope_duration.get(),
            )
            
            # Envelopes typically go in bpm_beat.py for consistency
            tier = "bpm_beat"
            
            # Read current tier file
            file_content = self._read_tier_file(config_name, tier)
            
            # Ensure imports (passing effect name)
            file_content = self._add_imports_to_file(file_content, [effect_name])
            
            # Parse EVENT_ENVELOPES list
            before, items, after = self._parse_list_content(file_content, "EVENT_ENVELOPES")
            
            # Convert envelope to code
            envelope_code = self._envelope_to_code(envelope)
            
            # Add new envelope
            new_items = items + [envelope_code]
            
            # Reconstruct file
            new_content = f"{before}EVENT_ENVELOPES = [\n"
            for i, item in enumerate(new_items):
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            # Write back to file
            self._write_tier_file(config_name, tier, new_content)
            
            messagebox.showinfo("Success", f"Envelope saved for {event_type} event")
            
            # Clear and reload
            self.envelope_effect_var.set("")
            self.envelope_min_val.set(0)
            self.envelope_max_val.set(127)
            self.envelope_duration.set(100.0)
            self.selected_event_label.config(text="(None)")
            
            # Reload config display
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving envelope: {e}")
            messagebox.showerror("Error", f"Failed to save envelope: {e}")

    def _remove_envelope(self):
        """Remove selected envelope."""
        selection = self.envelopes_list.curselection()
        if not selection:
            messagebox.showwarning("Error", "No envelope selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        try:
            # Get selected envelope description
            selected_text = self.envelopes_list.get(selection[0])
            # Format: "onset → RGB_SHIFT (150ms)"
            parts = selected_text.split(" → ")
            if len(parts) < 2:
                messagebox.showwarning("Error", "Could not parse envelope")
                return
            
            event_type = parts[0].strip()
            effect_part = parts[1].split("(")[0].strip()
            
            tier = "bpm_beat"
            
            # Read current tier file
            file_content = self._read_tier_file(config_name, tier)
            
            # Parse EVENT_ENVELOPES list
            before, items, after = self._parse_list_content(file_content, "EVENT_ENVELOPES")
            
            # Remove matching envelope
            filtered_items = []
            for item in items:
                if f"event_type='{event_type}'" not in item or effect_part not in item:
                    filtered_items.append(item)
            
            # Reconstruct file
            new_content = f"{before}EVENT_ENVELOPES = [\n"
            for item in filtered_items:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            # Write back to file
            self._write_tier_file(config_name, tier, new_content)
            
            messagebox.showinfo("Success", f"Envelope removed")
            
            # Reload config display
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error removing envelope: {e}")
            messagebox.showerror("Error", f"Failed to remove envelope: {e}")

    def _on_mapping_selected(self, event=None):
        """Handle mapping selection."""
        pass

    def _on_envelope_selected(self, event=None):
        """Handle envelope selection."""
        pass

    def _build_export_tab(self):
        """Build the export to MoshPro tab."""
        # Top info frame
        info_frame = ttk.LabelFrame(self.export_frame, text="Export Information", padding=10)
        info_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        info_text = (
            "Export your visual effects configuration to a MoshPro preset file (.pmpreset).\n"
            "The file will be saved to: C:\\Users\\[User]\\AppData\\Roaming\\Mosh-Pro\\Presets\\Special Configs\\\n"
            "Select which effects to include in your preset:"
        )
        ttk.Label(info_frame, text=info_text, justify=tk.LEFT).pack()
        
        # Check MoshPro directory
        if not MoshProPresetExporter.verify_export_path():
            warning_text = "⚠️ Warning: MoshPro presets directory not found. Make sure MoshPro is installed."
            ttk.Label(info_frame, text=warning_text, foreground="red").pack()
        
        # Effects selection frame
        selection_frame = ttk.LabelFrame(self.export_frame, text="Select Effects to Export", padding=10)
        selection_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(selection_frame, text="Available Effects:").pack()
        
        # Effects list with checkboxes
        self.export_effects_vars = {}
        self.export_effects_frame = ttk.Frame(selection_frame)
        self.export_effects_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        scrollbar = ttk.Scrollbar(self.export_effects_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        canvas = tk.Canvas(self.export_effects_frame, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=canvas.yview)
        
        effects_container = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=effects_container, anchor=tk.NW)
        
        # Get available effects and create checkboxes
        available_effects = MoshProPresetExporter.get_available_effects()
        for effect_name in available_effects:
            var = tk.BooleanVar(value=True)  # Default to checked
            self.export_effects_vars[effect_name] = var
            ttk.Checkbutton(
                effects_container, 
                text=effect_name, 
                variable=var
            ).pack(anchor=tk.W, padx=10, pady=2)
        
        # Update canvas scroll region
        effects_container.update_idletasks()
        canvas.config(scrollregion=canvas.bbox("all"))
        
        # Buttons frame
        buttons_frame = ttk.LabelFrame(self.export_frame, text="Export Options", padding=10)
        buttons_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(buttons_frame, text="Preset Filename (without .pmpreset):").pack()
        self.export_filename_var = tk.StringVar()
        self.export_filename_entry = ttk.Entry(buttons_frame, textvariable=self.export_filename_var, width=30)
        self.export_filename_entry.pack(padx=5, pady=5)
        
        # Select All / Deselect All buttons
        select_frame = ttk.Frame(buttons_frame)
        select_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(select_frame, text="Select All", command=self._select_all_effects).pack(side=tk.LEFT, padx=2)
        ttk.Button(select_frame, text="Deselect All", command=self._deselect_all_effects).pack(side=tk.LEFT, padx=2)
        
        # Export button
        ttk.Button(buttons_frame, text="Export to MoshPro", command=self._export_to_moshpro).pack(pady=10)
        
        # Status label
        self.export_status_label = ttk.Label(buttons_frame, text="Ready to export", foreground="blue")
        self.export_status_label.pack(pady=5)
    
    def _select_all_effects(self):
        """Select all effects."""
        for var in self.export_effects_vars.values():
            var.set(True)
    
    def _deselect_all_effects(self):
        """Deselect all effects."""
        for var in self.export_effects_vars.values():
            var.set(False)
    
    def _export_to_moshpro(self):
        """Export configuration to MoshPro preset file."""
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No configuration selected")
            return
        
        # Get selected effects
        selected_effects = [name for name, var in self.export_effects_vars.items() if var.get()]
        if not selected_effects:
            messagebox.showwarning("Error", "Please select at least one effect to export")
            return
        
        # Get output filename
        output_filename = self.export_filename_var.get().strip()
        if not output_filename:
            output_filename = config_name
        
        try:
            # Export to MoshPro
            export_path = MoshProPresetExporter.export_config(
                config_name=config_name,
                effects_list=selected_effects,
                output_filename=output_filename
            )
            
            # Show success message
            self.export_status_label.config(
                text=f"✓ Exported to: {export_path.name}",
                foreground="green"
            )
            messagebox.showinfo(
                "Export Successful",
                f"Preset exported successfully!\n\nFile: {export_path}\n\n"
                f"Saved {len(selected_effects)} effects to your MoshPro presets.\n"
                f"You can now import this preset in MoshPro."
            )
            
        except FileNotFoundError as e:
            self.export_status_label.config(text="Export failed - directory not found", foreground="red")
            messagebox.showerror("Export Error", f"MoshPro presets directory not found:\n{e}")
        except ValueError as e:
            self.export_status_label.config(text="Export failed - invalid effects", foreground="red")
            messagebox.showerror("Export Error", f"Invalid effects selected:\n{e}")
        except Exception as e:
            self.export_status_label.config(text=f"Export failed: {str(e)}", foreground="red")
            logger.exception("Error exporting to MoshPro")
            messagebox.showerror("Export Error", f"Failed to export preset:\n{e}")


def launch_effects_config_gui():
    """Launch the effects configuration GUI."""
    root = tk.Tk()
    app = EffectsConfigGUI(root)
    root.mainloop()


if __name__ == "__main__":
    launch_effects_config_gui()
