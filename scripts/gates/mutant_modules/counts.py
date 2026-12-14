TESTS = (
    'tests/unit/test_counts_unit.py',
    'tests/unit/test_intervals_unit.py',
    'tests/unit/test_bypass_unit.py',
)

SOURCE = 'src/willitharness/counts.py'

MUTANTS = (
    ('counts-successes-above-runs-accepted', SOURCE, 'assert 0 <= self.successes <= self.runs, (', 'assert 0 <= self.successes, ('),
    ('counts-negative-successes-accepted', SOURCE, 'assert 0 <= self.successes <= self.runs, (', 'assert self.successes <= self.runs, ('),
    ('counts-rate-of-no-runs-divides-by-zero', SOURCE, 'assert self.runs >= 1, f"a rate', 'assert self.runs >= 0, f"a rate'),
    ('counts-rate-counts-failures', SOURCE, 'result = self.successes / self.runs', 'result = (self.runs - self.successes) / self.runs'),
)
