import json
import tempfile
import unittest
from pathlib import Path

from model_json_guard import run, validate
from store import OutcomeStore


SCHEMA = {
    'type': 'object',
    'required': ['id', 'label'],
    'properties': {
        'id': {'type': 'integer'},
        'label': {'type': 'string', 'minLength': 1},
        'tags': {'type': 'array', 'items': {'type': 'string'}},
    },
    'additionalProperties': False,
}


class ValidateTest(unittest.TestCase):
    def test_valid_record(self):
        errors = validate({'id': 1, 'label': 'ok', 'tags': ['a']}, SCHEMA)
        self.assertEqual(errors, [])

    def test_missing_required(self):
        errors = validate({'id': 1}, SCHEMA)
        self.assertTrue(any('missing required' in error for error in errors))

    def test_unexpected_property(self):
        errors = validate({'id': 1, 'label': 'x', 'extra': True}, SCHEMA)
        self.assertTrue(any('unexpected property' in error for error in errors))

    def test_nested_item_type(self):
        errors = validate({'id': 1, 'label': 'x', 'tags': ['ok', 2]}, SCHEMA)
        self.assertTrue(any('tags[1]' in error for error in errors))


class RunTest(unittest.TestCase):
    def test_quarantines_invalid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema_path = root / 'schema.json'
            schema_path.write_text(json.dumps(SCHEMA), encoding='utf-8')
            responses = root / 'responses.jsonl'
            lines = [
                json.dumps({'id': 1, 'label': 'first'}),
                json.dumps({'id': 2, 'label': ''}),
                '{not json',
                json.dumps({'id': 3, 'label': 'third', 'tags': ['x']}),
            ]
            responses.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            summary = run(
                responses,
                schema_path,
                root / 'guard.db',
                root / 'quarantine.jsonl',
            )
            self.assertEqual(summary['total'], 4)
            self.assertEqual(summary['invalid'], 2)
            self.assertEqual(summary['counts'], {'valid': 2, 'invalid': 2})
            rejected = (root / 'quarantine.jsonl').read_text(encoding='utf-8')
            self.assertEqual(len(rejected.splitlines()), 2)
            first = json.loads(rejected.splitlines()[0])
            self.assertEqual(first['line'], 2)


class StoreTest(unittest.TestCase):
    def test_upsert_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OutcomeStore(Path(tmp) / 'outcomes.db')
            store.record(1, 'valid', [], {'id': 1})
            store.record(1, 'invalid', ['bad'], {'id': 1})
            store.commit()
            self.assertEqual(store.counts(), {'valid': 0, 'invalid': 1})
            store.close()


if __name__ == '__main__':
    unittest.main()
