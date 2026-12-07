"""Contract checks and an end-to-end test using generated audio."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract import extract_features, write_features, configured_path, PROJECT_DIRECTORY


class ExtractTests(unittest.TestCase):
    def test_synthetic_tone_to_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'test.tone.wav'
            sr = 22050
            # Sustained A4: check transcription independently of tempo estimation.
            y = .25*np.sin(2*np.pi*440*np.arange(sr*2)/sr)
            sf.write(source, y, sr)
            features = extract_features(source)
            output = write_features(features, root/'output')
            self.assertEqual(output.name, 'test.tone_beat_pitch.json')
            self.assertEqual(json.loads(output.read_text()), features)
            self.assertEqual(features['source'], source.name)
            self.assertEqual(features['beatCount'], len(features['beats']))
            self.assertEqual(features['noteCount'], len(features['pitches']))
            self.assertTrue(any(n['midiNote'] == 69 for n in features['pitches']))
            self.assertTrue(all(0 <= n['startSeconds'] < n['endSeconds'] <= 2 for n in features['pitches']))
            self.assertFalse({'gameplay', 'visualization', 'obstacles'} & features.keys())
            self.assertEqual([p.suffix for p in output.parent.iterdir()], ['.json'])

    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                extract_features(Path(directory)/'missing.wav')

    def test_config_paths_are_relative_to_script(self):
        self.assertEqual(configured_path(Path('audio/input.wav')), PROJECT_DIRECTORY/'audio/input.wav')


if __name__ == '__main__':
    unittest.main()
