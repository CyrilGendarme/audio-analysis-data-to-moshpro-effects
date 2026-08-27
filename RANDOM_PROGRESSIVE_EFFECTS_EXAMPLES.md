# Random Progressive Effects - Integration Examples

## Example 1: Basic Integration with State Machine

This example shows how to integrate random progressive effects into your main application.

```python
# In main.py or your app initialization

from src.random_progressive_effects import RandomProgressiveEffectManager
from src.state_machine import AudioAnalysisStateMachine
from src.midi_generator import MIDIGenerator
from visual_effects_configs.progressive import (
    PROGRESSIVE_EFFECTS,
    RANDOM_EFFECTS_TRIGGER_FREQUENCY,
    BEATS_PER_BAR,
)

# ... existing setup code ...

# Create random effects manager
random_effects_manager = RandomProgressiveEffectManager(
    progressive_effects=PROGRESSIVE_EFFECTS,
    trigger_frequency=RANDOM_EFFECTS_TRIGGER_FREQUENCY,
    beats_per_bar=BEATS_PER_BAR,
)

# Create state machine with random effects support
state_machine = AudioAnalysisStateMachine(
    midi_generator=midi_generator,
    triggers_config=triggers_config,
    on_event_callback=on_midi_events,
    random_effect_manager=random_effects_manager,  # Pass it here
)

# That's it! Random effects are now active alongside regular triggers
```

## Example 2: Dynamic Frequency Control

Adjust random effect triggering based on user input or application state.

```python
# In your GUI or control interface

class AudioToMIDIApp:
    def __init__(self):
        self.state_machine = ...  # initialized with random_effect_manager
    
    def on_slider_changed(self, value):
        """User moves 'Random Effects Frequency' slider (0-100%)."""
        frequency = value / 100.0
        self.state_machine.set_random_effects_frequency(frequency)
        print(f"Random effects: {frequency:.0%} per bar")
    
    def on_button_disable_random(self):
        """Disable random effects completely."""
        self.state_machine.set_random_effects_frequency(0.0)
    
    def on_button_chaos_mode(self):
        """Enable aggressive random effects."""
        self.state_machine.set_random_effects_frequency(1.0)
        print("Chaos mode enabled! Random effect at every bar")
```

## Example 3: Monitoring Active Effects

Display which random effects are currently active.

```python
def update_effects_display():
    """Update UI with currently active random effects."""
    state = state_machine.get_random_effects_state()
    
    if state is None:
        print("Random effects not initialized")
        return
    
    print(f"BPM: {state['bpm']}")
    print(f"Beat: {state['current_beat']:.1f} / Bar: {state['current_bar']}")
    print(f"Active effects: {state['active_effects_count']}")
    
    for effect in state['active_effects']:
        remaining = effect['duration_beats'] - \
                   (state['current_beat'] - effect['start_beat'])
        print(f"  - {effect['effect'].upper()}: "
              f"{remaining:.0f} beats remaining")
```

## Example 4: Custom Effect Callback

Track when random effects are triggered for logging or UI updates.

```python
def on_random_effect_triggered(effect_event):
    """Called when a random progressive effect is triggered."""
    print(f"🎨 Effect triggered: {effect_event.effect.effect_type.value}")
    print(f"   Duration: {effect_event.duration_beats} beats")
    print(f"   Start: Beat {effect_event.start_beat}")
    
    # Update UI
    effect_name = effect_event.effect.effect_type.value
    ui.show_effect_notification(f"Effect: {effect_name}", 
                               duration_ms=1000)

# Extend RandomProgressiveEffectManager to support callbacks
class AudioAnalysisStateMachine:
    # In your app setup:
    random_effects_manager = RandomProgressiveEffectManager(...)
    
    # Add callback wrapper
    def process_frame_with_callbacks(self, frame):
        events = []
        # ... existing code ...
        
        # Random effects with callback
        if self.random_effect_manager:
            random_events = self.random_effect_manager.update_from_frame(
                frame,
                on_effect_callback=on_random_effect_triggered
            )
            events.extend(random_events)
        
        return events
```

## Example 5: Configuration Presets

Create different presets for various use cases.

```python
# In visual_effects_configs/progressive_presets.py

class RandomEffectsPreset:
    name: str
    frequency: float
    duration_distribution: tuple  # (8-beat %, 16-beat %, 32-beat %)
    effects: dict

PRESETS = {
    "subtle": {
        "frequency": 0.1,  # Once per 10 bars
        "description": "Occasional subtle effects",
    },
    "medium": {
        "frequency": 0.25,  # Once per 4 bars
        "description": "Moderate effect frequency",
    },
    "intense": {
        "frequency": 0.5,  # Twice per bar on average
        "description": "Frequent, dense effects",
    },
    "chaos": {
        "frequency": 1.0,  # Every bar
        "description": "Maximum randomness!",
    },
}

def apply_preset(state_machine, preset_name):
    """Apply a preset to the state machine."""
    preset = PRESETS.get(preset_name)
    if preset:
        state_machine.set_random_effects_frequency(preset['frequency'])
        print(f"Preset '{preset_name}': {preset['description']}")
```

## Example 6: Conditional Random Effects

Only enable random effects under certain conditions.

```python
class ConditionalRandomEffectsManager:
    """Wrapper that enables/disables random effects based on conditions."""
    
    def __init__(self, base_manager, state_machine):
        self.base_manager = base_manager
        self.state_machine = state_machine
        self.enabled = True
    
    def update_from_frame(self, frame):
        if not self.enabled:
            return []
        
        # Only trigger if beat is strong (confidence high)
        if frame.slow and frame.slow.beat_confidence < 0.7:
            return []
        
        # Only trigger if amplitude is above threshold
        if frame.slow and frame.slow.overall_amplitude < 0.3:
            return []
        
        # Otherwise, process normally
        return self.base_manager.update_from_frame(frame)
    
    def enable(self):
        self.enabled = True
        print("Random effects: ENABLED")
    
    def disable(self):
        self.enabled = False
        print("Random effects: DISABLED")

# Usage
conditional_manager = ConditionalRandomEffectsManager(
    base_manager=random_effects_manager,
    state_machine=state_machine,
)

# Only enable when beat detection is confident
if frame.slow.beat_confidence > 0.8:
    conditional_manager.enable()
else:
    conditional_manager.disable()
```

## Example 7: Visual Effect Response

Coordinate random effects with other visual parameters.

```python
def on_random_effect_and_features(frame, random_state):
    """Generate combined response to random effects and audio features."""
    
    effects = []
    
    # Base effect from audio features (existing system)
    if frame.fast and frame.fast.raw_energy > 0.8:
        effects.append(("high_energy", 127))
    
    # Add random effect if active
    if random_state and random_state['active_effects_count'] > 0:
        active = random_state['active_effects'][0]
        effect_name = active['effect']
        
        # Boost intensity if multiple effects active
        intensity_boost = 1.0 + (random_state['active_effects_count'] - 1) * 0.2
        
        effects.append((effect_name, intensity_boost))
    
    # Send combined control message
    for effect_name, intensity in effects:
        send_effect_control(effect_name, intensity)
```

## Example 8: Testing & Debugging

Test the random effects system without live audio.

```python
import time
from src.random_progressive_effects import RandomProgressiveEffectManager

# Create manager with 100% trigger frequency for testing
test_manager = RandomProgressiveEffectManager(
    progressive_effects=PROGRESSIVE_EFFECTS,
    trigger_frequency=1.0,  # Trigger every bar
    beats_per_bar=4,
)

# Simulate frames at different beat positions
def test_random_effects():
    """Simulate audio frames and test effect triggering."""
    
    from src.types import AudioAnalysisFrame, BPMConsensus
    
    # Simulate at 120 BPM
    bpm = 120
    
    for beat in range(20):  # Simulate 5 bars (20 beats)
        # Create mock frame
        frame = AudioAnalysisFrame(
            bpm_consensus=BPMConsensus(bpm=bpm, confidence=0.9)
        )
        
        # Advance beat and get events
        test_manager.advance_beat(1.0)
        events = test_manager.update_from_frame(frame)
        
        state = test_manager.get_state()
        print(f"Beat {beat}: {len(events)} events, "
              f"Active effects: {state['active_effects_count']}")
        
        for event in events:
            print(f"  CC{event.control}: {event.control_value}")

test_random_effects()
```

## Example 9: Exporting Effect Timeline

Generate a visualization of scheduled effects.

```python
def export_effect_timeline(state_machine, num_bars=16):
    """Export scheduled effects as a simple text timeline."""
    
    state = state_machine.get_random_effects_state()
    if not state:
        print("Random effects not initialized")
        return
    
    beats_total = num_bars * 4
    timeline = [' '] * beats_total
    
    for effect in state['active_effects']:
        start = effect['start_beat']
        duration = effect['duration_beats']
        
        for beat in range(int(start), min(int(start) + duration, beats_total)):
            timeline[beat] = effect['effect'][0].upper()
    
    # Print timeline
    print("Effect Timeline (1 char = 1 beat):")
    print('|'.join(timeline[i:i+4] for i in range(0, len(timeline), 4)))
    
    # Legend
    print("\nLegend: B=Bleach, S=Solarize, H=Half-tone")
```

## Example 10: Integration with GUI Slider

```python
import tkinter as tk

class RandomEffectsControlPanel:
    def __init__(self, root, state_machine):
        self.state_machine = state_machine
        
        # Frequency slider
        label = tk.Label(root, text="Random Effects Frequency")
        label.pack()
        
        self.frequency_slider = tk.Scale(
            root,
            from_=0,
            to=100,
            orient=tk.HORIZONTAL,
            command=self.on_frequency_changed,
        )
        self.frequency_slider.set(25)
        self.frequency_slider.pack()
        
        # Status label
        self.status_label = tk.Label(root, text="")
        self.status_label.pack()
        
        # Update status periodically
        self.update_status()
    
    def on_frequency_changed(self, value):
        """Handle frequency slider change."""
        frequency = int(value) / 100.0
        self.state_machine.set_random_effects_frequency(frequency)
    
    def update_status(self):
        """Update display with current state."""
        state = self.state_machine.get_random_effects_state()
        
        if state:
            text = (f"BPM: {state['bpm']:.0f} | "
                   f"Active: {state['active_effects_count']} | "
                   f"Beat: {state['current_beat']:.1f}")
            self.status_label.config(text=text)
        
        # Schedule next update
        self.status_label.after(100, self.update_status)
```

## Tips & Best Practices

1. **Start Subtle**: Use 0.1-0.25 frequency initially, increase if desired
2. **Match Music**: Adjust frequency to match the style (EDM=high, ambient=low)
3. **Monitor Performance**: Check CPU when using multiple simultaneous effects
4. **Test Without Audio**: Use examples 8 to validate behavior
5. **Coordinate with Features**: Don't let random effects clash with beat/energy responses
6. **Provide Control**: Always expose frequency as a runtime parameter for users
