"""
Audio Analysis to MIDI - Configuration Template Library

This file contains reusable trigger templates for common effects patterns.
Copy and customize these templates when creating new effect configurations.
"""

from src.types import EventTrigger


# ============================================================================
# ENERGY MAPPING TEMPLATES
# ============================================================================

class EnergyTemplates:
    """Templates for mapping various energy features."""

    @staticmethod
    def simple_cc_map(analysis_field: str, cc_number: int, channel: int = 0):
        """Map a 0-1 energy value to a CC number."""
        return EventTrigger(
            event_name=f"{analysis_field.split('.')[-1]}_cc",
            analysis_field=analysis_field,
            midi_code=cc_number,
            min_value=0.0,
            max_value=1.0,
            randomness=0.02,
            channel=channel,
        )

    @staticmethod
    def threshold_note(analysis_field: str, midi_note: int, threshold: float = 0.5, channel: int = 0):
        """Trigger a MIDI note when energy exceeds threshold."""
        return EventTrigger(
            event_name=f"{analysis_field.split('.')[-1]}_note",
            analysis_field=analysis_field,
            midi_code=midi_note,
            min_value=0.0,
            max_value=1.0,
            threshold=threshold,
            randomness=0.1,
            channel=channel,
        )


# ============================================================================
# BPM/TEMPO TEMPLATES
# ============================================================================

class BPMTemplates:
    """Templates for tempo-dependent effects."""

    @staticmethod
    def bpm_to_cc(cc_number: int = 12, channel: int = 0):
        """Map BPM (60-200) to CC for tempo sync."""
        return EventTrigger(
            event_name="bpm_sync_cc",
            analysis_field="bpm_consensus.bpm",
            midi_code=cc_number,
            min_value=60.0,
            max_value=200.0,
            randomness=0.0,  # Stable for tempo
            channel=channel,
        )

    @staticmethod
    def bpm_confidence_cc(cc_number: int = 13, channel: int = 0):
        """Map BPM confidence (lock) to CC."""
        return EventTrigger(
            event_name="bpm_confidence",
            analysis_field="bpm_consensus.confidence",
            midi_code=cc_number,
            min_value=0.0,
            max_value=1.0,
            randomness=0.0,
            channel=channel,
        )

    @staticmethod
    def fast_tempo(midi_note: int = 72, channel: int = 0):
        """Trigger note when BPM > 120."""
        return EventTrigger(
            event_name="fast_tempo",
            analysis_field="bpm_consensus.bpm",
            midi_code=midi_note,
            min_value=80.0,
            max_value=160.0,
            threshold=120.0,
            randomness=0.2,
            channel=channel,
        )


# ============================================================================
# EQ/FREQUENCY BAND TEMPLATES
# ============================================================================

class EQTemplates:
    """Templates for EQ-style frequency band control."""

    @staticmethod
    def three_band_eq(low_cc: int = 16, mid_cc: int = 17, high_cc: int = 18, channel: int = 0):
        """Map bass/mid/high to three CCs."""
        return [
            EventTrigger(
                event_name="eq_bass",
                analysis_field="medium.bass_energy",
                midi_code=low_cc,
                min_value=0.0,
                max_value=1.0,
                randomness=0.0,
                channel=channel,
            ),
            EventTrigger(
                event_name="eq_mid",
                analysis_field="medium.mid_energy",
                midi_code=mid_cc,
                min_value=0.0,
                max_value=1.0,
                randomness=0.0,
                channel=channel,
            ),
            EventTrigger(
                event_name="eq_high",
                analysis_field="medium.high_energy",
                midi_code=high_cc,
                min_value=0.0,
                max_value=1.0,
                randomness=0.0,
                channel=channel,
            ),
        ]


# ============================================================================
# BEAT/RHYTHM TEMPLATES
# ============================================================================

class RhythmTemplates:
    """Templates for beat and rhythm-based triggering."""

    @staticmethod
    def beat_trigger(midi_note: int, randomness: float = 0.3, channel: int = 0):
        """Simple beat trigger when beat is detected."""
        return EventTrigger(
            event_name="beat_trigger",
            analysis_field="slow.beat_detected",
            midi_code=midi_note,
            min_value=0.0,
            max_value=1.0,
            threshold=0.5,
            randomness=randomness,
            channel=channel,
        )

    @staticmethod
    def beat_confidence_cc(cc_number: int = 20, channel: int = 0):
        """Map beat confidence to CC (higher = more confident)."""
        return EventTrigger(
            event_name="beat_strength",
            analysis_field="slow.beat_confidence",
            midi_code=cc_number,
            min_value=0.0,
            max_value=1.0,
            randomness=0.01,
            channel=channel,
        )


# ============================================================================
# PERCUSSION/ONSET TEMPLATES
# ============================================================================

class OnsetTemplates:
    """Templates for onset and percussion events."""

    @staticmethod
    def onset_trigger(midi_note: int, threshold: float = 0.4, channel: int = 0):
        """Trigger note when onset is detected."""
        return EventTrigger(
            event_name="onset_detected",
            analysis_field="fast.onset_detected",
            midi_code=midi_note,
            min_value=0.0,
            max_value=1.0,
            threshold=threshold,
            randomness=0.1,
            channel=channel,
        )

    @staticmethod
    def onset_strength_cc(cc_number: int = 21, channel: int = 0):
        """Map onset strength (0-1) to CC."""
        return EventTrigger(
            event_name="onset_intensity",
            analysis_field="fast.onset_strength",
            midi_code=cc_number,
            min_value=0.0,
            max_value=1.0,
            randomness=0.05,
            channel=channel,
        )

    @staticmethod
    def percussion_peak(midi_note: int, channel: int = 0):
        """Trigger on percussive peaks."""
        return EventTrigger(
            event_name="percussion_peak",
            analysis_field="fast.percussive_peak_strength",
            midi_code=midi_note,
            min_value=0.2,
            max_value=1.0,
            threshold=0.5,
            randomness=0.15,
            channel=channel,
        )


# ============================================================================
# MASTER CONTROL TEMPLATES
# ============================================================================

class MasterTemplates:
    """Templates for master/global control."""

    @staticmethod
    def master_volume(channel: int = 0):
        """Map overall amplitude to volume CC."""
        return EventTrigger(
            event_name="master_volume",
            analysis_field="slow.overall_amplitude",
            midi_code=7,  # CC#7 is standard Volume
            min_value=0.0,
            max_value=1.0,
            randomness=0.0,
            channel=channel,
        )

    @staticmethod
    def master_expression(channel: int = 0):
        """Map average energy to expression CC."""
        return EventTrigger(
            event_name="master_expression",
            analysis_field="slow.average_energy",
            midi_code=11,  # CC#11 is standard Expression
            min_value=0.0,
            max_value=1.0,
            randomness=0.01,
            channel=channel,
        )

    @staticmethod
    def master_brightness(channel: int = 0):
        """Map spectral distribution to brightness/cutoff."""
        return EventTrigger(
            event_name="brightness",
            analysis_field="slow.spectral_density_high",
            midi_code=74,  # CC#74 is standard Brightness/Filter Cutoff
            min_value=0.0,
            max_value=1.0,
            randomness=0.02,
            channel=channel,
        )


# ============================================================================
# SPECTRAL TEMPLATES
# ============================================================================

class SpectralTemplates:
    """Templates for spectral analysis."""

    @staticmethod
    def spectral_cc_map(cc_low: int = 22, cc_mid: int = 23, cc_high: int = 24, channel: int = 0):
        """Map spectral density (low/mid/high) to CCs."""
        return [
            EventTrigger(
                event_name="spectral_low",
                analysis_field="slow.spectral_density_low",
                midi_code=cc_low,
                min_value=0.0,
                max_value=1.0,
                randomness=0.01,
                channel=channel,
            ),
            EventTrigger(
                event_name="spectral_mid",
                analysis_field="slow.spectral_density_mid",
                midi_code=cc_mid,
                min_value=0.0,
                max_value=1.0,
                randomness=0.01,
                channel=channel,
            ),
            EventTrigger(
                event_name="spectral_high",
                analysis_field="slow.spectral_density_high",
                midi_code=cc_high,
                min_value=0.0,
                max_value=1.0,
                randomness=0.01,
                channel=channel,
            ),
        ]


# ============================================================================
# EXAMPLE: How to use these templates
# ============================================================================

if __name__ == "__main__":
    # Example: Create fast.py using templates
    TRIGGERS = [
        OnsetTemplates.onset_strength_cc(cc_number=1),
        OnsetTemplates.percussion_peak(midi_note=36),
        EnergyTemplates.simple_cc_map("fast.raw_energy", cc_number=2),
    ]

    print("Example TRIGGERS list:")
    for trigger in TRIGGERS:
        print(f"  {trigger.event_name}: {trigger.analysis_field} -> CC#{trigger.midi_code}")
