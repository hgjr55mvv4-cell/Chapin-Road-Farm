"""DataSED candidate gate. Evidence checker, NOT an audio event detector.

Requires explicit provenance, actual audio bytes, and independent listening receipts.
No label absence is treated as evidence of silence or absence of a class.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import tempfile
from collections import defaultdict
from pathlib import Path
import wave

REQUIRED_COLUMNS = ('sound_name', 'class_name', 'start_time', 'end_time')
TOLERANCE_S = 0.5
MAX_AUDIO_BYTES = 64 * 1024 * 1024


def _finite_number(value):
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
        return out if math.isfinite(out) else None
    except (TypeError, ValueError, OverflowError):
        return None


def read_annotations(csv_path):
    """Read exact observed DataSED time-label schema; record all ambiguous rows."""
    with Path(csv_path).open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not set(REQUIRED_COLUMNS).issubset(reader.fieldnames):
            raise ValueError('Missing required time-label columns')
        if any(reader.fieldnames.count(key) > 1 for key in REQUIRED_COLUMNS):
            raise ValueError('Duplicate required time-label columns')
        spans = defaultdict(list)
        problems = []
        for n, row in enumerate(reader, start=2):
            name = (row['sound_name'] or '').strip()
            cls = (row['class_name'] or '').strip()
            a, b = _finite_number(row['start_time']), _finite_number(row['end_time'])
            if not name or not cls or a is None or b is None or a < 0 or b <= a:
                problem = {'line': n, 'reason': 'INVALID_ANNOTATION_ROW'}
                if name:
                    problem['sound_name'] = name
                problems.append(problem)
                continue
            spans[name].append({'class_name': cls, 'start_s': a, 'end_s': b})
    for items in spans.values():
        items.sort(key=lambda x: (x['start_s'], x['end_s'], x['class_name']))
    return dict(spans), problems


def inspect_wav(path, expected_sha256):
    p = Path(path)
    if not p.is_file():
        return None, 'MISSING_AUDIO'
    # Check and decode one bounded snapshot, even if the path changes.
    try:
        with p.open('rb') as stream:
            data = stream.read(MAX_AUDIO_BYTES + 1)
    except OSError:
        return None, 'UNREADABLE_AUDIO'
    if len(data) > MAX_AUDIO_BYTES:
        return None, 'AUDIO_TOO_LARGE_FOR_BOUNDED_ADMISSION'
    digest = hashlib.sha256(data).hexdigest()
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64 or digest.lower() != expected_sha256.lower():
        return None, 'AUDIO_HASH_MISMATCH'
    try:
        with wave.open(io.BytesIO(data), 'rb') as w:
            n = w.getnframes(); sr = w.getframerate()
            if not sr or n <= 0 or w.getcomptype() != 'NONE':
                return None, 'UNSUPPORTED_AUDIO'
            expected_bytes = n * w.getnchannels() * w.getsampwidth()
            raw = w.readframes(n)
            if len(raw) != expected_bytes:
                return None, 'TRUNCATED_AUDIO'
            duration = n / sr
    except (wave.Error, EOFError, OSError, ValueError):
        return None, 'UNREADABLE_AUDIO'
    return {'sha256': digest, 'duration_s': duration, 'sample_rate_hz': sr}, None


def _valid_provenance(rec):
    prov = rec.get('provenance')
    if not isinstance(prov, dict):
        return False
    return (prov.get('lineage_status') == 'VERIFIED'
            and isinstance(prov.get('original_recording_id'), str)
            and bool(prov['original_recording_id'].strip())
            and isinstance(prov.get('evidence_ref'), str)
            and bool(prov['evidence_ref'].strip())
            and prov.get('rights_status') == 'VERIFIED'
            and isinstance(prov.get('rights_ref'), str)
            and bool(prov['rights_ref'].strip())
            and isinstance(prov.get('editing_history'), str)
            and bool(prov['editing_history'].strip()))


def _nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def _has_receipt(check, digest):
    return (check.get('audio_sha256') == digest and
            _nonblank(check.get('reviewer_id')) and _nonblank(check.get('receipt_ref')))


def _confirmed_positive(check, span, digest, duration):
    if not isinstance(check, dict) or check.get('decision') != 'EVENT_PRESENT':
        return False
    if not _has_receipt(check, digest):
        return False
    a, b = _finite_number(check.get('start_s')), _finite_number(check.get('end_s'))
    if a is None or b is None or a < 0 or b <= a or b > duration:
        return False
    return (check.get('class_name') == span['class_name'] and
            abs(a - span['start_s']) <= TOLERANCE_S and
            abs(b - span['end_s']) <= TOLERANCE_S)


def _confirmed_negative(check, spans, digest, duration):
    if not isinstance(check, dict) or check.get('decision') != 'CLASS_ABSENT_VERIFIED':
        return False
    if not _has_receipt(check, digest):
        return False
    cls = check.get('class_name')
    a, b = _finite_number(check.get('start_s')), _finite_number(check.get('end_s'))
    if not _nonblank(cls) or cls != cls.strip() or a is None or b is None or a < 0 or b <= a or b > duration:
        return False
    # Any overlapping positive source label blocks an unambiguous negative.
    if any(s['class_name'] == cls and a < s['end_s'] and b > s['start_s'] for s in spans):
        return False
    return True


def _hold_for_leakage(result, reason):
    result['status'] = 'HOLD'
    result['reasons'] = sorted(set(result['reasons'] + [reason]))
    result['positive_spans_verified'] = []
    result['negative_spans_verified'] = []


def audit(manifest, labels_csv, audio_dir):
    if not isinstance(manifest, dict):
        raise ValueError('Expected a manifest object')
    if manifest.get('dataset') != 'DataSED' or not _nonblank(manifest.get('dataset_revision')):
        raise ValueError('Expected named DataSED revision')
    spans_by_clip, annotation_errors = read_annotations(labels_csv)
    clips_with_invalid_labels = {row['sound_name'] for row in annotation_errors if 'sound_name' in row}
    records = manifest.get('candidates')
    if not isinstance(records, list) or not records:
        raise ValueError('No explicit candidate records')
    outcomes = []
    lineage_by_split = defaultdict(set)
    outcomes_by_audio_hash = defaultdict(list)
    for rec in records:
        if not isinstance(rec, dict):
            outcomes.append({'sound_name': '', 'split': None, 'status': 'HOLD',
                             'reasons': ['BAD_CANDIDATE_RECORD'],
                             'positive_spans_verified': [], 'negative_spans_verified': [],
                             'n_positive_labels_in_source': 0, 'audio_observed': False})
            continue
        name = rec.get('sound_name', '')
        split = rec.get('split')
        reasons = []
        if not isinstance(name, str) or not name or '/' in name or '\\' in name or not name.lower().endswith('.wav'):
            reasons.append('BAD_FILE_NAME')
            name = '' if not isinstance(name, str) else name
        if split not in ('train', 'eval'):
            reasons.append('BAD_SPLIT')
        if not _valid_provenance(rec):
            reasons.append('UNVERIFIED_LINEAGE_OR_RIGHTS')
        observed, error = (inspect_wav(Path(audio_dir) / name, rec.get('audio_sha256'))
                           if 'BAD_FILE_NAME' not in reasons else (None, 'BAD_FILE_NAME'))
        if error:
            reasons.append(error)
        spans = spans_by_clip.get(name, [])
        if name in clips_with_invalid_labels:
            reasons.append('INVALID_ANNOTATION_ROW')
        if not spans:
            reasons.append('NO_POSITIVE_TIME_LABELS')
        if observed and any(s['end_s'] > observed['duration_s'] for s in spans):
            reasons.append('ANNOTATION_OUTSIDE_AUDIO')
        raw_checks = rec.get('independent_listening_checks')
        if raw_checks is None:
            checks = []
        elif isinstance(raw_checks, list):
            checks = raw_checks
        else:
            checks = []
            reasons.append('BAD_LISTENING_CHECKS')
        pos, neg = [], []
        if observed:
            for s in spans:
                if s['end_s'] <= observed['duration_s'] and any(
                        _confirmed_positive(ch, s, observed['sha256'], observed['duration_s'])
                        for ch in checks):
                    pos.append(s)
            for ch in checks:
                if _confirmed_negative(ch, spans, observed['sha256'], observed['duration_s']):
                    neg.append({'class_name': ch['class_name'], 'start_s': ch['start_s'],
                                'end_s': ch['end_s']})
        if spans and len(pos) != len(spans):
            reasons.append('POSITIVE_LABELS_NOT_INDEPENDENTLY_VERIFIED')
        if not neg:
            reasons.append('NO_VERIFIED_NEGATIVES')
        if _valid_provenance(rec) and split in ('train', 'eval'):
            lineage_by_split[rec['provenance']['original_recording_id']].add(split)
        outcomes.append({'sound_name': name, 'split': split,
                         'status': 'ADMIT' if not reasons else 'HOLD',
                         'reasons': sorted(set(reasons)),
                         'positive_spans_verified': pos if not reasons else [],
                         'negative_spans_verified': neg if not reasons else [],
                         'n_positive_labels_in_source': len(spans),
                         'audio_observed': observed is not None})
        if observed and split in ('train', 'eval'):
            outcomes_by_audio_hash[observed['sha256']].append(outcomes[-1])
    duplicate_lineage = sorted(k for k, v in lineage_by_split.items() if len(v) > 1)
    if duplicate_lineage:
        for rec, result in zip(records, outcomes):
            prov = rec.get('provenance') if isinstance(rec, dict) else None
            if isinstance(prov, dict) and prov.get('original_recording_id') in duplicate_lineage:
                _hold_for_leakage(result, 'TRAIN_EVAL_LINEAGE_LEAKAGE')
    for matching_audio in outcomes_by_audio_hash.values():
        if len({row['split'] for row in matching_audio}) > 1:
            for row in matching_audio:
                _hold_for_leakage(row, 'TRAIN_EVAL_AUDIO_HASH_LEAKAGE')
    summary = {
        'gate': 'AUDITORY_DATASED_ADMISSION_01_v0.1',
        'status': 'ADMIT' if outcomes and all(x['status'] == 'ADMIT' for x in outcomes)
                  and not annotation_errors else 'HOLD',
        'dataset': manifest['dataset'],
        'dataset_revision': manifest['dataset_revision'],
        'total_candidates': len(outcomes),
        'admitted_candidates': sum(x['status'] == 'ADMIT' for x in outcomes),
        'unverified_annotation_rows': annotation_errors,
        'duplicate_train_eval_lineages': duplicate_lineage,
        'per_candidate': outcomes,
        'research_limits': [
            'Independently listening-verified event labels require external human evidence and are NOT produced by this checker.',
            'No annotation row never implies an event was absent.',
            'Human-written provenance fields are claims to audit, not automatically authenticated by this script.',
            'Metadata admission cannot establish that a model understands a physical emitter or machine failure.',
        ],
    }
    return summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--annotations', required=True)
    p.add_argument('--audio-dir', required=True)
    p.add_argument('--out', default='admission_report.json')
    args = p.parse_args()
    output = Path(args.out)
    if output.suffix.lower() == '.wav' or output.is_symlink():
        p.error('Report cannot be a WAV file or symbolic link')
    for source in (Path(args.manifest), Path(args.annotations)):
        if output.resolve() == source.resolve() or (
                output.exists() and source.exists() and output.samefile(source)):
            p.error('Report must be separate from input files')
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
        result = audit(manifest, args.annotations, args.audio_dir)
    except (ValueError, OSError, csv.Error) as exc:
        # No candidate evaluation can be claimed for an invalid request.
        # Keep input paths and raw manifest values out of the report.
        result = {
            'gate': 'AUDITORY_DATASED_ADMISSION_01_v0.1', 'status': 'HOLD',
            'input_errors': ['INPUT_UNAVAILABLE' if isinstance(exc, OSError)
                             else 'INVALID_MANIFEST_OR_ANNOTATIONS'],
            'total_candidates': 0, 'admitted_candidates': 0,
            'duplicate_train_eval_lineages': [], 'per_candidate': [],
            'unverified_annotation_rows': [],
        }
    # Replace the directory entry only after the complete report is written.
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write((json.dumps(result, indent=2, sort_keys=True) + '\n').encode('utf-8'))
            stream.close()
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
    print(json.dumps({'status': result['status'], 'admitted_candidates': result['admitted_candidates'],
                      'total_candidates': result['total_candidates'],
                      'duplicate_train_eval_lineages': result['duplicate_train_eval_lineages']}, sort_keys=True))
    raise SystemExit(0 if result['status'] == 'ADMIT' else 2)

if __name__ == '__main__':
    main()
