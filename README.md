# Beat and pitch extractor

A small offline Python tool that converts a local audio file into a beat/pitch
JSON and a separate obstacle strategy JSON for music-driven games.
Beat tracking uses librosa; pitch transcription uses Spotify Basic Pitch's
packaged ONNX model. No account, API key or remote audio upload is needed.

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run
from this folder on Windows, macOS or Linux:

```sh
uv sync --locked
```

uv automatically obtains Python 3.11 and creates `.venv`; no activation or pip
commands are needed. `pyproject.toml` defines the dependencies and `uv.lock`
records their exact versions. Commit both files along with `.python-version`.
Dependencies are downloaded during setup. Analysis then runs locally.

The uv configuration excludes Basic Pitch's unused TensorFlow, CoreML and TFLite
runtimes because this tool explicitly uses ONNX. It also pins Numba to avoid a
beat-tracking crash observed on macOS ARM and includes legacy setuptools for
resampy's `pkg_resources` import. Basic Pitch's missing-runtime warnings and
resampy's deprecation warning are expected and do not prevent ONNX inference.

## Extract features

1. Put an audio file in `audio/`, or use an existing absolute path.
2. Edit the configuration at the top of `extract.py`:

   ```python
   INPUT_AUDIO = Path(r"D:\Music\song.mp3")
   OUTPUT_DIRECTORY = Path("output")
   ```

3. Run:

   ```sh
   uv run --locked python extract.py
   ```

The generated files are `output/song_beat_pitch.json` and
`output/song_obstacle_strategy.json`. Both beat and pitch events remain in the
first file; gameplay instructions are kept in the second. No HTML, video, image
or MIDI files are generated. Relative input/output paths resolve against the folder
containing `extract.py`, even when launched from a different working directory.
Rerunning with the same source name replaces its JSON. WAV, MP3, FLAC and OGG
support depends on the audio decoders available to librosa.

## Output fields

All times are seconds from the start of the input. Analysis uses mono audio at
22,050 Hz, including when the input has another sample rate or multiple channels.
The source field contains only the filename, not the machine's absolute path.

| Top-level field | Meaning |
| --- | --- |
| `schemaVersion` | Output format version, currently 1 |
| `source` | Original audio filename |
| `durationSeconds` | Duration of the analysed audio |
| `estimatedBpm` | Global estimated tempo |
| `beatCount`, `noteCount` | Number of beat and note events |
| `analysis` | Algorithms, thresholds, timing conventions and limitations |
| `beats` | Beat events, in time order |
| `pitches` | Note events, sorted by start time and MIDI pitch |

| Beat field | Meaning |
| --- | --- |
| `beatIndex` | Event number, starting at 1 |
| `timeSeconds` | Estimated musical pulse timestamp |
| `onsetStrength` | Spectral-change strength at the beat, not confidence |

| Pitch field | Meaning |
| --- | --- |
| `noteIndex` | Event number, starting at 1 |
| `startSeconds`, `endSeconds` | Note timing |
| `durationSeconds` | End minus start |
| `midiNote`, `noteName` | Pitch number and musical label, e.g. 69 and A4 |
| `frequencyHz` | Equal-tempered frequency calculated from MIDI pitch |
| `modelAmplitude` | Model activation amplitude, not calibrated confidence |

Notes are independent of beats and can overlap. Beat events are an estimated
musical pulse, not every drum hit. Pitch output includes all detected registers;
it does not separate instruments, identify a lead melody, or export pitch bends.
The minimum note length is 100 ms, onset threshold 0.5 and frame threshold 0.3.
These are transcription estimates and can contain missed or incorrect events.

## Use from another Python module

```python
from pathlib import Path
from extract import extract_features, write_features

features = extract_features(Path("my_song.wav"))
json_path = write_features(features, Path("results"))
print(json_path)
```

To generate gameplay instructions from the extracted features:

```python
from obstacles import generate_obstacles, write_strategy

strategy = generate_obstacles(features)
strategy_path = write_strategy(strategy, Path("results"))
```

## Obstacle strategy

Each selected source beat produces an action **300 ms later**. There is at least
**800 ms between action starts**. Dense beat candidates are skipped, and moves
whose approach would start before the audio or whose end would exceed the audio
are excluded. The original musical timestamps are not shifted.

The generator samples the highest active note at the **source beat**, comparing
it with the pitch at the preceding generated obstacle:

| Musical condition | Required action | Obstacle type |
| --- | --- | --- |
| Pitch rises by at least 2 semitones | `jump` | `lowHurdle` |
| Pitch falls by at least 2 semitones | `duck` | `overheadBar` |
| Otherwise, pitch at/below the upper-track median | `leanLeft` | `rightWall` |
| Otherwise, pitch above the upper-track median | `leanRight` | `leftWall` |
| No pitch detected at the beat | Alternate jump/duck by obstacle index | Hurdle/bar |

The strategy includes `sourceFeaturesFile`, timing parameters, `obstacleCount`
and `obstacles`. Each obstacle has:

- `sourceBeatTimeSeconds` and `beatIndex`: the musical cue.
- `timeSeconds`: required action/arrival time (cue + 0.300 seconds).
- `spawnTimeSeconds`: arrival minus 2.5 seconds of approach time.
- `endSeconds`: arrival plus 0.35 seconds of action duration.
- `requiredAction`, `obstacleType`, pitch fields, relative beat strength and a
  human-readable `reason`.

Use the audio playback clock to schedule movement so obstacles arrive at
`timeSeconds`. The minimum interval is between move starts, leaving at least
450 ms after the current 350 ms action duration. A fixed delay does not guarantee
avoidance of every other beat or note. This deterministic starter strategy needs
playtesting; it does not include body tracking or collision physics. The highest
active pitch is not an isolated melody. Generation adds no external dependencies.

Importing the module does not start analysis or create files. The library API
resolves relative source paths against the caller's current working directory;
the editable configuration used by `main()` resolves them against the script.

## Source layout

```text
extract.py             # Editable paths, extraction functions and entry point
obstacles.py           # Deterministic obstacle strategy generation and JSON writer
pyproject.toml         # uv project and ONNX inference dependencies
uv.lock                # Exact resolved dependency versions
.python-version        # Python 3.11 selection for uv
tests/test_extract.py  # Output contract and synthetic-audio integration tests
tests/test_obstacles.py # Timing, pitch mapping and separate-output tests
audio/.gitkeep         # Optional local audio input directory
.gitignore            # Excludes environments, recordings and generated output
```

The core folder is independent of the larger beat-tracking prototype. It has no
HTML, plotting, video, microphone or gesture dependencies.
Upload this folder's contents as the repository root. Local audio and generated
outputs are ignored by Git.

## Validation

```sh
uv run --locked python -m unittest discover -s tests
```

Tests create temporary synthetic audio and JSON; no music files are required.

## Upstream projects

- [librosa](https://github.com/librosa/librosa) provides audio loading and beat tracking.
- [Spotify Basic Pitch](https://github.com/spotify/basic-pitch) provides the pretrained note transcription model.
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) runs the packaged model.

## Dependency licenses and commercial use

The direct dependencies used by this extractor are open source and permit
commercial use, subject to their license conditions. Their licenses generally
allow use in a paid, closed-source product without library royalties; they do
not mean unrestricted use or ownership of the dependencies.

| Dependency | Project-level license |
| --- | --- |
| [Spotify Basic Pitch 0.4.0](https://github.com/spotify/basic-pitch/blob/main/LICENSE) | Apache-2.0; the distribution also includes a NOTICE file and the packaged model used here |
| [librosa](https://github.com/librosa/librosa/blob/main/LICENSE.md) | ISC |
| [NumPy](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | BSD-3-Clause; wheels also contain separately licensed components |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | MIT; bundled components have additional notices |
| [pretty-midi](https://github.com/craffel/pretty-midi/blob/main/LICENSE.txt) | MIT |
| [resampy](https://github.com/bmcfee/resampy) | ISC |
| [mir-eval](https://github.com/mir-evaluation/mir_eval) | MIT |
| [typing-extensions](https://github.com/python/typing_extensions/blob/main/LICENSE) | PSF-2.0, with the accompanying license text |

When distributing dependencies or a packaged application:

- Retain the applicable copyright notices, license texts and disclaimers.
- Preserve applicable NOTICE attributions, including Basic Pitch's NOTICE.
- Follow each license's modification requirements. Apache-2.0 requires prominent
  notices in modified files stating that they were changed when redistributing
  those files, and includes patent-related conditions.
- Do not imply endorsement by Spotify, Microsoft or other contributors. Code
  licenses do not generally grant trademark or logo rights.
- Review transitive dependencies and the exact binaries you ship. For example,
  librosa's audio-loading stack can use SoundFile and **LGPL-licensed libsndfile**.
  Commercial use is permitted, but bundling it introduces LGPL redistribution
  requirements. See the [libsndfile commercial-use FAQ](https://libsndfile.github.io/libsndfile/FAQ.html#q21).
  Optional external decoders can introduce further conditions.

The table summarizes the direct projects, not a complete license audit of every
platform-specific wheel, codec or dependency. Preserve the notices shipped with
the exact versions you distribute. Installing dependencies separately does not
remove their license conditions.

Music rights are separate: these software licenses do not grant permission to
redistribute copyrighted songs, recordings, or transcribed musical compositions.

The dependency licenses do not select a license for this repository's own code.
No project LICENSE file has been added; the repository owner must choose one to
grant reuse rights for the original extractor code. This summary is practical
guidance, not legal advice.
