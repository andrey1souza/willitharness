TESTS = (
    'tests/gates/test_prose_cost.py',
)

SOURCE = 'src/willitharness/prose_cost.py'

MUTANTS = (
    ('prose-cost-a-sentence-of-the-minimum-length-is-dropped', SOURCE, '.strip(" .!?:;")) >= MIN_SENTENCE_CHARACTERS', '.strip(" .!?:;")) > MIN_SENTENCE_CHARACTERS'),
    ('prose-cost-a-sentence-below-the-minimum-length-is-kept', SOURCE, 'MIN_SENTENCE_CHARACTERS = 20', 'MIN_SENTENCE_CHARACTERS = 5'),
    ('prose-cost-code-span-counts-toward-the-length', SOURCE, 'len(CODE_SPAN.sub("", normal).strip(', 'len(normal.strip('),
    ('prose-cost-duplicates-differ-by-case', SOURCE, 'normal = " ".join(sentence.lower().split())', 'normal = " ".join(sentence.split())'),
    ('prose-cost-duplicates-differ-by-spacing', SOURCE, 'normal = " ".join(sentence.lower().split())', 'normal = sentence.lower()'),
    ('prose-cost-a-sentence-in-one-file-is-a-duplicate', SOURCE, 'if len(paths) > 1}', 'if len(paths) >= 1}'),
    ('prose-cost-a-sentence-in-three-files-is-not-a-duplicate', SOURCE, 'if len(paths) > 1}', 'if len(paths) == 2}'),
    ('prose-cost-abbreviation-ends-a-sentence', SOURCE, '(?<!e\\.g\\.)(?<!i\\.e\\.)', ''),
    ('prose-cost-fenced-code-counts-as-prose', SOURCE, 'elif fenced or HEADING.match(line) or not stripped:', 'elif HEADING.match(line) or not stripped:'),
    ('prose-cost-masked-files-are-counted', SOURCE, '        for source in sources\n        if source.loads != MASKED_LOADS\n', '        for source in sources\n'),
    ('prose-cost-rule-files-read-as-instructions', SOURCE, 'KIND_RULE if source.path.is_relative_to(RULES_FOLDER) else KIND_INSTRUCTION', 'KIND_INSTRUCTION'),
    ('prose-cost-share-rounds-to-nearest', SOURCE, 'tenths = part * SHARE_SCALE // whole', 'tenths = round(part * SHARE_SCALE / whole)'),
    ('prose-cost-on-demand-files-count-as-always-loaded', SOURCE, 'ALWAYS_LABEL if piece.always else ON_DEMAND_LABEL', 'ALWAYS_LABEL'),
)
