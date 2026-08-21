# Define available MoshPro effects


### color / tonality :
# Hue Cycle

### general / ambient  (progressive)  :
# melt				(general intensity ?)
# wobble   ****			(general intensity ?)
# shake				(high ? low/mid for high bpm ?)
# soft glitch
# hard glitch
# light streak
# solarize
# bleach
# glow
# grain

### general / ambient  (progressive in-out on long period) :
# posterize
# solarize
# bleach
# half tone
# lino cut
# light streak

### 3d object :
# Transform 3D
# Luma Mesh
# Bulge // breate-like effect
# shake

### text / 2d object :
# Transform 3D
# Luma Mesh
# slices		***			(nice randome one)
# jitter		***
# shake
# soft glitch
# hard glitch
# rgb shift


from src.types import MoshProEffect

HUE_CYCLE = [
    MoshProEffect(effect_name="hue cycle", channel=0, midi_code=1),
]


MELT = [
    MoshProEffect(effect_name="melt", channel=0, midi_code=4),
]

WOBBLE = [
    MoshProEffect(effect_name="wobble", channel=0, midi_code=5),
]

SHAKE = [
    MoshProEffect(effect_name="shake", channel=0, midi_code=6),
]

HARD_GLITCH = [
    MoshProEffect(effect_name="hard glitch", channel=0, midi_code=8),
]


SOLARIZE = [
    MoshProEffect(effect_name="solarize", channel=0, midi_code=11),
]

BLEACH = [
    MoshProEffect(effect_name="bleach", channel=0, midi_code=12),
]

GLOW = [
    MoshProEffect(effect_name="glow", channel=0, midi_code=13),
]

GRAIN = [
    MoshProEffect(effect_name="grain", channel=0, midi_code=15),
]

POSTERIZE = [
    MoshProEffect(effect_name="posterize", channel=0, midi_code=16),
]

HALF_TONE = [
    MoshProEffect(effect_name="half tone", channel=0, midi_code=17),
]

LINO_CUT = [
    MoshProEffect(effect_name="lino cut", channel=0, midi_code=18),
]

TRANSFORM_3D_ROTATION_X = [
    MoshProEffect(effect_name="transform 3d rotation x", channel=0, midi_code=19),
]


TRANSFORM_3D_ROTATION_Y = [
    MoshProEffect(effect_name="transform 3d rotation y", channel=0, midi_code=19),
]


TRANSFORM_3D_ROTATION_Z = [
    MoshProEffect(effect_name="transform 3d rotation z", channel=0, midi_code=19),
]

LUMA_MESH = [
    MoshProEffect(effect_name="luma mesh", channel=0, midi_code=20),
]

BULGE = [
    MoshProEffect(effect_name="bulge", channel=0, midi_code=21),
]

SLICES = [
    MoshProEffect(effect_name="slices", channel=0, midi_code=22),
]

JITTER = [
    MoshProEffect(effect_name="jitter", channel=0, midi_code=23),
]

RGB_SHIFT = [
    MoshProEffect(effect_name="rgb shift", channel=0, midi_code=25),
]

# Effect groupings for visual effects configs
# These group multiple effects by their control purpose

AMPLITUDE_EFFECTS = [
    MoshProEffect(effect_name="overall amplitude", channel=0, midi_code=26),
]

RMS_LEVEL_EFFECTS = [
    MoshProEffect(effect_name="rms level", channel=0, midi_code=27),
]

BEAT_DETECTION_EFFECTS = [
    MoshProEffect(effect_name="beat detection", channel=0, midi_code=28),
]

BEAT_CONFIDENCE_EFFECTS = [
    MoshProEffect(effect_name="beat confidence", channel=0, midi_code=29),
]

SPECTRAL_BASS_EFFECTS = [
    MoshProEffect(effect_name="spectral bass", channel=0, midi_code=30),
]

SPECTRAL_MID_EFFECTS = [
    MoshProEffect(effect_name="spectral mid", channel=0, midi_code=31),
]

SPECTRAL_HIGH_EFFECTS = [
    MoshProEffect(effect_name="spectral high", channel=0, midi_code=32),
]

ONSET_EFFECTS = [
    MoshProEffect(effect_name="onset detection", channel=0, midi_code=33),
]

ONSET_STRENGTH_EFFECTS = [
    MoshProEffect(effect_name="onset strength", channel=0, midi_code=34),
]

PERCUSSIVE_PEAK_EFFECTS = [
    MoshProEffect(effect_name="percussive peak", channel=0, midi_code=35),
]

BPM_VALUE_EFFECTS = [
    MoshProEffect(effect_name="bpm value", channel=0, midi_code=36),
]

BPM_CONFIDENCE_EFFECTS = [
    MoshProEffect(effect_name="bpm confidence", channel=0, midi_code=37),
]

TEMPO_SYNC_EFFECTS = [
    MoshProEffect(effect_name="tempo sync", channel=0, midi_code=38),
]

TEMPO_CONFIDENCE_EFFECTS = [
    MoshProEffect(effect_name="tempo confidence", channel=0, midi_code=39),
]

TEMPO_SYNC_CC_EFFECTS = [
    MoshProEffect(effect_name="tempo sync cc", channel=0, midi_code=40),
]


def get_all_effects() -> list[MoshProEffect]:
    """
    Get all MoshPro effects defined.

    Returns:
        List of all MoshProEffect objects
    """
    return (
        HUE_CYCLE
        + MELT
        + WOBBLE
        + SHAKE
        + HARD_GLITCH
        + SOLARIZE
        + BLEACH
        + GLOW
        + GRAIN
        + POSTERIZE
        + HALF_TONE
        + LINO_CUT
        + TRANSFORM_3D_ROTATION_X
        + TRANSFORM_3D_ROTATION_Y
        + TRANSFORM_3D_ROTATION_Z
        + LUMA_MESH
        + BULGE
        + SLICES
        + JITTER
        + RGB_SHIFT
        + AMPLITUDE_EFFECTS
        + RMS_LEVEL_EFFECTS
        + BEAT_DETECTION_EFFECTS
        + BEAT_CONFIDENCE_EFFECTS
        + SPECTRAL_BASS_EFFECTS
        + SPECTRAL_MID_EFFECTS
        + SPECTRAL_HIGH_EFFECTS
        + ONSET_EFFECTS
        + ONSET_STRENGTH_EFFECTS
        + PERCUSSIVE_PEAK_EFFECTS
        + BPM_VALUE_EFFECTS
        + BPM_CONFIDENCE_EFFECTS
        + TEMPO_SYNC_EFFECTS
        + TEMPO_CONFIDENCE_EFFECTS
        + TEMPO_SYNC_CC_EFFECTS
    )


def get_all_channel_code_pairs() -> list[tuple[int, int]]:
    """
    Get all unique (channel, midi_code) pairs from all effects.

    Returns:
        List of tuples (channel, midi_code) for all effects
    """
    effects = get_all_effects()
    pairs = []
    seen = set()
    for effect in effects:
        if effect.midi_code is not None:
            pair = (effect.channel, effect.midi_code)
            if pair not in seen:
                pairs.append(pair)
                seen.add(pair)
    return pairs
