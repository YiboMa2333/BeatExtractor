"""Extract beat/pitch features and a separate obstacle strategy from local audio.

Edit INPUT_AUDIO below, then run: uv run --locked python extract.py
See README.md for installation, output fields and library usage.
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np

from obstacles import generate_obstacles, write_strategy

# EDIT THIS PATH. Relative paths are resolved against this script's folder.
INPUT_AUDIO = Path("audio/song.ogg")
OUTPUT_DIRECTORY = Path("output")
PROJECT_DIRECTORY = Path(__file__).resolve().parent


def extract_features(source: Path) -> dict:
    """Analyse a local file and return JSON-compatible beat and note events."""
    source = Path(source).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Audio file not found: {source}")
    import basic_pitch
    from basic_pitch.inference import Model, predict

    print('Loading audio and estimating beats...', flush=True)
    y, sr = librosa.load(source, sr=22050, mono=True)
    if not y.size or not np.isfinite(y).all():
        raise ValueError('Audio must contain finite samples.')
    duration = len(y) / sr
    hop = 512
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop)
    beats = [dict(beatIndex=i + 1, timeSeconds=float(f * hop / sr),
                  onsetStrength=float(onset[f])) for i, f in enumerate(frames)]
    # Use the packaged ONNX model explicitly, independent of TF availability.
    models = list(Path(basic_pitch.__file__).parent.rglob('*.onnx'))
    if len(models) != 1:
        raise RuntimeError(f'Expected one packaged ONNX model, found {models}')
    print('Transcribing notes with Basic Pitch (ONNX)...', flush=True)
    _, _, events = predict(str(source), model_or_model_path=Model(str(models[0])),
                              minimum_note_length=100, onset_threshold=.5,
                              frame_threshold=.3)
    pitches = []
    for start, end, pitch, amplitude, bends in sorted(events, key=lambda e: (e[0], e[2])):
        start, end = max(0., float(start)), min(duration, float(end))
        if end <= start:
            continue
        pitches.append(dict(noteIndex=len(pitches) + 1, startSeconds=start,
                            endSeconds=end, durationSeconds=end-start,
                            midiNote=int(pitch), noteName=librosa.midi_to_note(int(pitch)),
                            frequencyHz=float(librosa.midi_to_hz(pitch)),
                            modelAmplitude=float(amplitude)))
    result = dict(schemaVersion=1, source=source.name,
                  durationSeconds=duration, estimatedBpm=float(np.asarray(tempo).item()),
                  beatCount=len(beats), noteCount=len(pitches),
                  analysis=dict(beatAlgorithm='librosa.beat.beat_track',
                                pitchAlgorithm='Spotify Basic Pitch 0.4.0 / ONNX',
                                sampleRate=sr, beatHopLength=hop,
                                minimumNoteLengthMs=100, onsetThreshold=.5, frameThreshold=.3,
                                timing='Seconds from start of source audio; notes independent of beats',
                                pitchScope='All detected pitches, including bass; filter MIDI notes for upper register',
                                caveat='Estimated polyphonic transcription of a mix; not isolated melody or ground truth',
                                amplitudeMeaning='Basic Pitch note activation amplitude, not calibrated confidence',
                                frequencyMeaning='Equal-tempered frequency derived from MIDI note; excludes pitch bends',
                                pitchBendsIncluded=False),
                  beats=beats, pitches=pitches)
    return result


def write_features(features: dict, output_directory: Path) -> Path:
    """Write one combined JSON; a rerun replaces the same source's output."""
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    output = output_directory / (Path(features['source']).stem + '_beat_pitch.json')
    output.write_text(json.dumps(features, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return output


def configured_path(path: Path) -> Path:
    """Make configured relative paths independent of the working directory."""
    path = Path(path).expanduser()
    return path if path.is_absolute() else PROJECT_DIRECTORY / path


def main() -> None:
    features = extract_features(configured_path(INPUT_AUDIO))
    output = write_features(features, configured_path(OUTPUT_DIRECTORY))
    strategy = generate_obstacles(features)
    strategy_output = write_strategy(strategy, configured_path(OUTPUT_DIRECTORY))
    print(f"Saved {features['beatCount']} beats and {features['noteCount']} notes to {output}")
    print(f"Saved {strategy['obstacleCount']} obstacle moves to {strategy_output}")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        print(f'Extraction failed: {error}', file=sys.stderr)
        sys.exit(1)
