TESTS = (
    'tests/unit/test_resume_unit.py',
)

SOURCE = 'src/willitharness/resume.py'

MUTANTS = (
    ('resume-record-file-renamed', SOURCE, 'RESUME_FILE = "resume.json"', 'RESUME_FILE = "resume.dat"'),
    ('resume-changed-overlay-names-run-together', SOURCE, "{', '.join(names)}", "{''.join(names)}"),
    ('resume-changed-world-flag-defaults-to-true', SOURCE, 'ended_in_changed_world: bool = False', 'ended_in_changed_world: bool = True'),
    ('resume-missing-record-reads-as-a-record', SOURCE, 'if path.is_file() else None', 'if path.is_file() else ResumeRecord(0.0, "none", NOT_ENDED)'),
    ('resume-write-drops-the-overlay-files', SOURCE, 'json.dumps(asdict(record))', 'json.dumps({**asdict(record), "overlay_files": None})'),
    ('resume-write-drops-the-ended-marker', SOURCE, 'json.dumps(asdict(record))', 'json.dumps({**asdict(record), "ended_by": NOT_ENDED})'),
)
