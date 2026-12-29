import unittest

from model_json_guard import validate


class SchemaEdgeTest(unittest.TestCase):
    def test_enum_rejects_unknown_value(self):
        schema = {'type': 'string', 'enum': ['ok', 'retry']}
        self.assertEqual(validate('ok', schema), [])
        self.assertTrue(validate('stop', schema))

    def test_min_length(self):
        schema = {'type': 'string', 'minLength': 3}
        self.assertTrue(validate('ab', schema))
        self.assertEqual(validate('abc', schema), [])

    def test_number_bounds(self):
        schema = {'type': 'number', 'minimum': 0, 'maximum': 1}
        self.assertTrue(validate(-1, schema))
        self.assertTrue(validate(2, schema))
        self.assertEqual(validate(0.5, schema), [])


if __name__ == '__main__':
    unittest.main()
