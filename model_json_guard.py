'''Validate JSONL model responses against a compact JSON schema subset.'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from store import OutcomeStore


class SchemaError(ValueError):
    '''Raised when a schema file cannot be used.'''


def load_schema(path: str | Path) -> dict[str, Any]:
    schema_path = Path(path)
    try:
        raw = schema_path.read_text(encoding='utf-8')
    except OSError as exc:
        raise SchemaError(f'cannot read schema {schema_path}: {exc}') from exc
    try:
        schema = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SchemaError(f'invalid schema JSON: {exc.msg}') from exc
    if not isinstance(schema, dict):
        raise SchemaError('schema root must be a JSON object')
    return schema


def _type_matches(value: Any, expected: str) -> bool:
    if expected == 'object':
        return isinstance(value, dict)
    if expected == 'array':
        return isinstance(value, list)
    if expected == 'string':
        return isinstance(value, str)
    if expected == 'integer':
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == 'boolean':
        return isinstance(value, bool)
    if expected == 'null':
        return value is None
    return False


def validate(value: Any, schema: dict[str, Any], path: str = '$') -> list[str]:
    '''Return validation errors for a decoded JSON value.'''
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f'{path}: schema node must be an object']
    expected = schema.get('type')
    if isinstance(expected, str) and not _type_matches(value, expected):
        return [f'{path}: expected {expected}, got {type(value).__name__}']
    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{path}: value is not one of the allowed enum values')
    if isinstance(value, dict):
        properties = schema.get('properties', {})
        if not isinstance(properties, dict):
            properties = {}
        for key in schema.get('required', []):
            if key not in value:
                errors.append(f'{path}.{key}: missing required property')
        for key, child in properties.items():
            if key in value:
                errors.extend(validate(value[key], child, f'{path}.{key}'))
        if schema.get('additionalProperties') is False:
            for key in sorted(set(value) - set(properties)):
                errors.append(f'{path}.{key}: unexpected property')
    if isinstance(value, list) and isinstance(schema.get('items'), dict):
        for index, item in enumerate(value):
            errors.extend(validate(item, schema['items'], f'{path}[{index}]'))
    if isinstance(value, str):
        min_length = schema.get('minLength')
        if isinstance(min_length, int) and len(value) < min_length:
            errors.append(f'{path}: shorter than minLength {min_length}')
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        minimum = schema.get('minimum')
        maximum = schema.get('maximum')
        if isinstance(minimum, (int, float)) and value < minimum:
            errors.append(f'{path}: below minimum {minimum}')
        if isinstance(maximum, (int, float)) and value > maximum:
            errors.append(f'{path}: above maximum {maximum}')
    return errors


def run(
    responses_path: str | Path,
    schema_path: str | Path,
    db_path: str | Path,
    quarantine_path: str | Path,
) -> dict[str, Any]:
    '''Validate a JSONL file and persist every outcome.'''
    schema = load_schema(schema_path)
    store = OutcomeStore(db_path)
    quarantine = Path(quarantine_path)
    quarantine.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    invalid = 0
    try:
        with Path(responses_path).open('r', encoding='utf-8') as source, quarantine.open(
            'w', encoding='utf-8'
        ) as rejected:
            for line_no, raw in enumerate(source, start=1):
                if not raw.strip():
                    continue
                total += 1
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError as exc:
                    payload = {'raw': raw.rstrip('\n')}
                    errors = [f'$: invalid JSON: {exc.msg}']
                else:
                    errors = validate(payload, schema)
                status = 'invalid' if errors else 'valid'
                store.record(line_no, status, errors, payload)
                if errors:
                    invalid += 1
                    record = {'line': line_no, 'errors': errors, 'payload': payload}
                    rejected.write(json.dumps(record, ensure_ascii=False) + '\n')
        store.commit()
        counts = store.counts()
    finally:
        store.close()
    return {'total': total, 'invalid': invalid, 'counts': counts}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='model-json-guard',
        description='Validate JSONL model responses and quarantine invalid rows.',
    )
    parser.add_argument('responses', help='JSONL file to inspect')
    parser.add_argument('--schema', required=True, help='schema JSON file')
    parser.add_argument('--db', default='guard.db', help='sqlite outcome database')
    parser.add_argument(
        '--quarantine', default='quarantine.jsonl', help='invalid-row JSONL output'
    )
    parser.add_argument('--quiet', action='store_true', help='suppress summary output')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = run(args.responses, args.schema, args.db, args.quarantine)
    except (OSError, SchemaError) as exc:
        print(f'guard: {exc}', file=sys.stderr)
        return 2
    if not args.quiet:
        print(json.dumps(summary, sort_keys=True))
    return 1 if summary['invalid'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
