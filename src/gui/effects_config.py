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
from typing import Any, Dict

from ..config import ConfigLoader, MoshProPresetExporter
from ..effects import available as available_moshpro_effects
from ..effects import get_all_channel_code_pairs
from ..types import (AudioDataMapping, EffectMapping, EventEnvelope,
                     MoshProEffect)
from .file_operations import ConfigCodeGenerator, ConfigFileOperations
from .widgets import (AUDIO_FEATURES, EnvelopesTabBuilder, ExportTabBuilder,
                      MappingsTabBuilder)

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
        mappings_frame = ttk.Frame(notebook)
        notebook.add(mappings_frame, text="Continuous Mappings")
        self.mappings_w = MappingsTabBuilder.build_tab(mappings_frame, self.moshpro_effects)
        self._bind_mappings_handlers()
        
        # Tab 2: Event Envelopes
        envelopes_frame = ttk.Frame(notebook)
        notebook.add(envelopes_frame, text="Event Envelopes")
        self.envelopes_w = EnvelopesTabBuilder.build_tab(envelopes_frame, self.moshpro_effects)
        self._bind_envelopes_handlers()
        
        # Tab 3: Export to MoshPro
        export_frame = ttk.Frame(notebook)
        notebook.add(export_frame, text="Export to MoshPro")
        self.export_w = ExportTabBuilder.build_tab(export_frame)
        self._bind_export_handlers()

    def _bind_mappings_handlers(self):
        """Bind event handlers for mappings tab."""
        w = self.mappings_w
        w['features_tree'].bind("<<TreeviewSelect>>", self._on_feature_selected)
        # Find and bind buttons
        for child in w['selected_feature_label'].master.winfo_children():
            if isinstance(child, ttk.Button) and child.cget('text') == 'Add Effect':
                child.config(command=self._add_mapping_effect)
            elif isinstance(child, ttk.Button) and child.cget('text') == 'Remove Effect':
                child.config(command=self._remove_mapping_effect)
            elif isinstance(child, ttk.Button) and child.cget('text') == 'Save Mapping':
                child.config(command=self._save_mapping)
        
        w['mappings_list'].bind("<<ListboxSelect>>", self._on_mapping_selected)
        # Find and bind remove mapping button
        for child in w['mappings_list'].master.winfo_children():
            if isinstance(child, ttk.Frame):
                for subchild in child.winfo_children():
                    if isinstance(subchild, ttk.Button) and subchild.cget('text') == 'Remove Mapping':
                        subchild.config(command=self._remove_mapping)

    def _bind_envelopes_handlers(self):
        """Bind event handlers for envelopes tab."""
        w = self.envelopes_w
        w['events_tree'].bind("<<TreeviewSelect>>", self._on_event_selected)
        # Find and bind save button
        for child in w['selected_event_label'].master.winfo_children():
            if isinstance(child, ttk.Button) and child.cget('text') == 'Save Envelope':
                child.config(command=self._save_envelope)
        
        w['envelopes_list'].bind("<<ListboxSelect>>", self._on_envelope_selected)
        # Find and bind remove button
        for child in w['envelopes_list'].master.winfo_children():
            if isinstance(child, ttk.Frame):
                for subchild in child.winfo_children():
                    if isinstance(subchild, ttk.Button) and subchild.cget('text') == 'Remove Envelope':
                        subchild.config(command=self._remove_envelope)

    def _bind_export_handlers(self):
        """Bind event handlers for export tab."""
        w = self.export_w
        w['select_all_btn'].config(command=self._select_all_effects)
        w['deselect_all_btn'].config(command=self._deselect_all_effects)
        w['export_btn'].config(command=self._export_to_moshpro)

    def _load_moshpro_effects(self) -> Dict[str, MoshProEffect]:
        """Load all available MoshPro effects."""
        effects = {}
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and isinstance(attr[0], MoshProEffect):
                effect = attr[0]
                effects[effect.effect_name] = effect
        return effects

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
        w = self.mappings_w
        w['mappings_list'].delete(0, tk.END)
        for mapping in config_data.get("mappings", []):
            if isinstance(mapping, AudioDataMapping):
                w['mappings_list'].insert(tk.END, f"{mapping.analysis_field}")
        
        # Display envelopes
        w = self.envelopes_w
        w['envelopes_list'].delete(0, tk.END)
        for envelope in config_data.get("__envelopes__", []):
            if isinstance(envelope, EventEnvelope):
                w['envelopes_list'].insert(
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
            config_dir = self.config_path / config_name
            shutil.rmtree(config_dir)
            self._load_config_list()
            messagebox.showinfo("Success", "Config deleted")

    def _on_feature_selected(self, event=None):
        """Handle feature selection."""
        w = self.mappings_w
        selection = w['features_tree'].selection()
        if selection:
            values = w['features_tree'].item(selection[0], 'values')
            if values:
                w['selected_feature_label'].config(text=values[0])

    def _add_mapping_effect(self):
        """Add an effect to the current mapping."""
        effect_name = simpledialog.askstring("Add Effect", "Enter effect name:", parent=self.root)
        if effect_name and effect_name in self.moshpro_effects:
            self.mappings_w['mapping_effects_tree'].insert("", tk.END, text=effect_name)

    def _remove_mapping_effect(self):
        """Remove selected effect from mapping."""
        w = self.mappings_w
        selection = w['mapping_effects_tree'].selection()
        if selection:
            w['mapping_effects_tree'].delete(selection[0])

    def _save_mapping(self):
        """Save the current mapping configuration to file."""
        w = self.mappings_w
        feature_name = w['selected_feature_label'].cget("text")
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
        for item in w['mapping_effects_tree'].get_children():
            effect_name = w['mapping_effects_tree'].item(item, 'text')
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
                    min_value=w['mapping_min_val'].get(),
                    max_value=w['mapping_max_val'].get(),
                    effect=effects,
                    threshold=w['mapping_threshold'].get() if w['mapping_threshold'].get() else None,
                    randomness=w['mapping_randomness'].get(),
                )
            ]
        )
        
        # Determine tier and save
        tier = ConfigCodeGenerator.get_tier_from_feature(feature_name)
        try:
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            file_content = ConfigFileOperations.add_imports_to_file(file_content, effect_names)
            before, items, after = ConfigFileOperations.parse_list_content(file_content, "MAPPINGS")
            mapping_code = ConfigCodeGenerator.mapping_to_code(mapping, config_name)
            
            new_content = f"{before}MAPPINGS = [\n"
            for item in items + [mapping_code]:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            messagebox.showinfo("Success", f"Mapping saved for {feature_name}")
            
            w['mapping_effects_tree'].delete(*w['mapping_effects_tree'].get_children())
            w['mapping_min_val'].set(0.0)
            w['mapping_max_val'].set(1.0)
            w['mapping_threshold'].set("")
            w['mapping_randomness'].set(0.0)
            w['selected_feature_label'].config(text="(None)")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving mapping: {e}")
            messagebox.showerror("Error", f"Failed to save mapping: {e}")

    def _remove_mapping(self):
        """Remove selected mapping."""
        w = self.mappings_w
        selection = w['mappings_list'].curselection()
        if not selection:
            messagebox.showwarning("Error", "No mapping selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        try:
            feature_name = w['mappings_list'].get(selection[0]).strip()
            tier = ConfigCodeGenerator.get_tier_from_feature(feature_name)
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            before, items, after = ConfigFileOperations.parse_list_content(file_content, "MAPPINGS")
            
            filtered_items = [item for item in items if f"analysis_field='{feature_name}'" not in item]
            new_content = f"{before}MAPPINGS = [\n"
            for item in filtered_items:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            messagebox.showinfo("Success", f"Mapping removed for {feature_name}")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error removing mapping: {e}")
            messagebox.showerror("Error", f"Failed to remove mapping: {e}")

    def _on_event_selected(self, event=None):
        """Handle event selection."""
        w = self.envelopes_w
        selection = w['events_tree'].selection()
        if selection:
            values = w['events_tree'].item(selection[0], 'values')
            if values:
                w['selected_event_label'].config(text=values[0])

    def _save_envelope(self):
        """Save the current envelope configuration to file."""
        w = self.envelopes_w
        event_type = w['selected_event_label'].cget("text")
        if event_type == "(None)":
            messagebox.showwarning("Error", "No event selected")
            return
        
        effect_name = w['envelope_effect_var'].get()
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
                min_value=w['envelope_min_val'].get(),
                max_value=w['envelope_max_val'].get(),
                duration_ms=w['envelope_duration'].get(),
            )
            
            tier = "bpm_beat"
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            file_content = ConfigFileOperations.add_imports_to_file(file_content, [effect_name])
            before, items, after = ConfigFileOperations.parse_list_content(file_content, "EVENT_ENVELOPES")
            envelope_code = ConfigCodeGenerator.envelope_to_code(envelope)
            
            new_content = f"{before}EVENT_ENVELOPES = [\n"
            for item in items + [envelope_code]:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            messagebox.showinfo("Success", f"Envelope saved for {event_type} event")
            
            w['envelope_effect_var'].set("")
            w['envelope_min_val'].set(0)
            w['envelope_max_val'].set(127)
            w['envelope_duration'].set(100.0)
            w['selected_event_label'].config(text="(None)")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving envelope: {e}")
            messagebox.showerror("Error", f"Failed to save envelope: {e}")

    def _remove_envelope(self):
        """Remove selected envelope."""
        w = self.envelopes_w
        selection = w['envelopes_list'].curselection()
        if not selection:
            messagebox.showwarning("Error", "No envelope selected")
            return
        
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No config selected")
            return
        
        try:
            selected_text = w['envelopes_list'].get(selection[0])
            parts = selected_text.split(" → ")
            if len(parts) < 2:
                messagebox.showwarning("Error", "Could not parse envelope")
                return
            
            event_type = parts[0].strip()
            effect_part = parts[1].split("(")[0].strip()
            
            tier = "bpm_beat"
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            before, items, after = ConfigFileOperations.parse_list_content(file_content, "EVENT_ENVELOPES")
            
            filtered_items = [item for item in items if f"event_type='{event_type}'" not in item or effect_part not in item]
            new_content = f"{before}EVENT_ENVELOPES = [\n"
            for item in filtered_items:
                new_content += f"    {item},\n"
            new_content += f"]{after}"
            
            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            messagebox.showinfo("Success", "Envelope removed")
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

    def _select_all_effects(self):
        """Select all effects."""
        w = self.export_w
        for var in w['export_effects_vars'].values():
            var.set(True)
    
    def _deselect_all_effects(self):
        """Deselect all effects."""
        w = self.export_w
        for var in w['export_effects_vars'].values():
            var.set(False)
    
    def _export_to_moshpro(self):
        """Export configuration to MoshPro preset file."""
        w = self.export_w
        config_name = self.current_config_name.get()
        if not config_name:
            messagebox.showwarning("Error", "No configuration selected")
            return
        
        selected_effects = [name for name, var in w['export_effects_vars'].items() if var.get()]
        if not selected_effects:
            messagebox.showwarning("Error", "Please select at least one effect to export")
            return
        
        output_filename = w['export_filename_var'].get().strip() or config_name
        
        try:
            export_path = MoshProPresetExporter.export_config(
                config_name=config_name,
                effects_list=selected_effects,
                output_filename=output_filename
            )
            
            w['export_status_label'].config(text=f"✓ Exported to: {export_path.name}", foreground="green")
            messagebox.showinfo(
                "Export Successful",
                f"Preset exported successfully!\n\nFile: {export_path}\n\n"
                f"Saved {len(selected_effects)} effects to your MoshPro presets.\n"
                f"You can now import this preset in MoshPro."
            )
        except FileNotFoundError as e:
            w['export_status_label'].config(text="Export failed - directory not found", foreground="red")
            messagebox.showerror("Export Error", f"MoshPro presets directory not found:\n{e}")
        except ValueError as e:
            w['export_status_label'].config(text="Export failed - invalid effects", foreground="red")
            messagebox.showerror("Export Error", f"Invalid effects selected:\n{e}")
        except Exception as e:
            w['export_status_label'].config(text=f"Export failed: {str(e)}", foreground="red")
            logger.exception("Error exporting to MoshPro")
            messagebox.showerror("Export Error", f"Failed to export preset:\n{e}")


def launch_effects_config_gui():
    """Launch the effects configuration GUI."""
    root = tk.Tk()
    app = EffectsConfigGUI(root)
    root.mainloop()


if __name__ == "__main__":
    launch_effects_config_gui()
