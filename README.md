# model-json-guard

Validate JSONL model responses against a compact JSON schema and quarantine rows that fail.
Valid and invalid outcomes land in SQLite so eval runs are auditable.

```sh
python model_json_guard.py responses.jsonl --schema out.schema.json --db guard.db --quarantine quarantine.jsonl
```

Schema subset: type, required, properties, items, enum, minLength, additionalProperties.
Exit 0 when every row passes; exit 1 when anything is quarantined.

Tests:

```sh
python -m unittest discover -s tests
```
