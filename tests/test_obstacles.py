"""Check reaction timing, action selection and separate JSON output."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from obstacles import generate_obstacles, write_strategy
import extract


def features(times, duration=8, pitches=None):
    return dict(source='song.v2.wav', durationSeconds=duration, beatCount=len(times),
                noteCount=len(pitches or []), pitches=pitches or [],
                beats=[dict(beatIndex=i+1,timeSeconds=t,onsetStrength=1.) for i,t in enumerate(times)])


class ObstacleTests(unittest.TestCase):
    def test_delay_spacing_bounds_and_unchanged_features(self):
        data=features([.5,2.5,3.29,3.3,7.6])
        original=copy.deepcopy(data)
        strategy=generate_obstacles(data)
        self.assertEqual(data,original)
        moves=strategy['obstacles']
        self.assertEqual([m['beatIndex'] for m in moves],[2,4])
        self.assertAlmostEqual(moves[1]['timeSeconds']-moves[0]['timeSeconds'],.8)
        for move in moves:
            self.assertAlmostEqual(move['timeSeconds']-move['sourceBeatTimeSeconds'],.3)
            self.assertGreaterEqual(move['spawnTimeSeconds'],0)
            self.assertLessEqual(move['endSeconds'],data['durationSeconds'])
        self.assertEqual(moves,generate_obstacles(data)['obstacles'])

    def test_pitch_sampled_at_cue_not_delayed_action(self):
        pitches=[dict(noteIndex=i+1,startSeconds=t,endSeconds=t+.1,
                      midiNote=p,frequencyHz=440*2**((p-69)/12),modelAmplitude=.8)
                 for i,(t,p) in enumerate([(3.,60),(4.,64),(5.,60)])]
        moves=generate_obstacles(features([3.,4.,5.],pitches=pitches))['obstacles']
        self.assertEqual([m['requiredAction'] for m in moves],['leanLeft','jump','duck'])
        self.assertEqual([m['midiNote'] for m in moves],[60,64,60])

    def test_empty_strategy(self):
        self.assertEqual(generate_obstacles(features([]))['obstacles'],[])

    def test_main_writes_two_separate_json_files(self):
        data=features([3.,4.])
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(extract,'extract_features',return_value=data), patch.object(extract,'OUTPUT_DIRECTORY',Path(directory)):
                extract.main()
            root=Path(directory)
            self.assertEqual(sorted(p.name for p in root.iterdir()),['song.v2_beat_pitch.json','song.v2_obstacle_strategy.json'])
            self.assertEqual(json.loads((root/'song.v2_beat_pitch.json').read_text()),data)
            strategy=json.loads((root/'song.v2_obstacle_strategy.json').read_text())
            self.assertEqual(strategy['sourceFeaturesFile'],'song.v2_beat_pitch.json')
            self.assertEqual(strategy['obstacleCount'],2)


if __name__ == '__main__':
    unittest.main()
