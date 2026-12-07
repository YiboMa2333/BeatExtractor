"""Deterministic starter choreography, paced for distinct player actions."""
from collections import defaultdict
import json
from pathlib import Path


def _highest_pitch_segments(features: dict) -> list:
    """Select the highest active note on each interval, retaining unpitched gaps."""
    changes = defaultdict(lambda: {'start': [], 'end': []})
    changes[0.]; changes[features['durationSeconds']]
    for note in features['pitches']:
        changes[note['startSeconds']]['start'].append(note)
        changes[note['endSeconds']]['end'].append(note)
    times, active, segments = sorted(changes), {}, []
    for start, end in zip(times, times[1:]):
        for note in changes[start]['end']:
            active.pop(note['noteIndex'], None)
        for note in changes[start]['start']:
            active[note['noteIndex']] = note
        note = max(active.values(), key=lambda n: (n['midiNote'], n['modelAmplitude'])) if active else None
        index = note['noteIndex'] if note else None
        if segments and segments[-1]['noteIndex'] == index:
            segments[-1]['endSeconds'] = end
        else:
            segments.append(dict(startSeconds=start, endSeconds=end, noteIndex=index))
    return segments


def generate_obstacles(result: dict) -> dict:
    """Build a strategy from extracted features without modifying musical timestamps."""
    lead, spacing, hold, reaction = 2.5, .8, .35, .3
    notes = {n['noteIndex']: n for n in result['pitches']}
    line = _highest_pitch_segments(result)
    pitched = [notes[s['noteIndex']]['midiNote'] for s in line if s['noteIndex'] is not None]
    split = sorted(pitched)[len(pitched)//2] if pitched else 60
    obstacles, previous_pitch = [], None
    maximum = max((b['onsetStrength'] for b in result['beats']), default=1) or 1
    types = {'jump':'lowHurdle', 'duck':'overheadBar',
             'leanLeft':'rightWall', 'leanRight':'leftWall'}
    for beat in result['beats']:
        source_time = beat['timeSeconds']
        t = source_time + reaction
        if t < lead or t+hold > result['durationSeconds']:
            continue
        if obstacles and t-obstacles[-1]['timeSeconds'] < spacing-1e-9:
            continue
        segment = next((s for s in line if s['startSeconds'] <= source_time < s['endSeconds']), None)
        note = notes.get(segment['noteIndex']) if segment else None
        pitch = note['midiNote'] if note else None
        delta = pitch-previous_pitch if pitch is not None and previous_pitch is not None else None
        if delta is not None and delta >= 2:
            action, reason = 'jump', 'Pitch rose by at least two semitones since the previous obstacle.'
        elif delta is not None and delta <= -2:
            action, reason = 'duck', 'Pitch fell by at least two semitones since the previous obstacle.'
        elif pitch is not None:
            action = 'leanLeft' if pitch <= split else 'leanRight'
            reason = 'Pitch is at or below the median upper-register pitch.' if pitch <= split else 'Pitch is above the median upper-register pitch.'
        else:
            action = 'jump' if len(obstacles)%2 == 0 else 'duck'
            reason = 'No pitch at this beat; alternate jump and duck.'
        obstacles.append(dict(obstacleIndex=len(obstacles)+1, timeSeconds=t,
                              sourceBeatTimeSeconds=source_time, reactionOffsetSeconds=reaction,
                              spawnTimeSeconds=t-lead, endSeconds=t+hold,
                              requiredAction=action, obstacleType=types[action],
                              beatIndex=beat['beatIndex'], relativeBeatStrength=beat['onsetStrength']/maximum,
                              pitchHz=note['frequencyHz'] if note else None,
                              midiNote=pitch, pitchChangeSemitones=delta, reason=reason))
        previous_pitch = pitch
    return dict(schemaVersion=1, source=result.get('source'),
                sourceFeaturesFile=Path(result['source']).stem+'_beat_pitch.json', durationSeconds=result['durationSeconds'],
                algorithm='beat_pitch_choreography.v2', previewLeadSeconds=lead,
                reactionOffsetSeconds=reaction,
                minimumSpacingSeconds=spacing, actionDurationSeconds=hold,
                timing='timeSeconds is arrival/action time = sourceBeatTimeSeconds + 0.300 seconds; minimum spacing is between action starts; spawnTimeSeconds gives preview entry',
                mapping='Rising pitch: jump. Falling pitch: duck. Stable/no previous pitch: lower register lean left, upper lean right. No pitch: alternate jump/duck.',
                limitations='Starter choreography; no gesture detection or collision physics. Highest note is not isolated melody. Spacing is a tuning parameter, not a player safety guarantee.',
                obstacleCount=len(obstacles), obstacles=obstacles)


def write_strategy(strategy: dict, output_directory: Path) -> Path:
    """Save a separate strategy JSON alongside the unchanged feature JSON."""
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    path = output_directory/(Path(strategy['source']).stem+'_obstacle_strategy.json')
    path.write_text(json.dumps(strategy, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    return path
