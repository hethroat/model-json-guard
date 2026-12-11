# model-json-guard

Validate JSONL model responses against a compact JSON schema and quarantine rows that fail.

```sh
python model_json_guard.py responses.jsonl --schema out.schema.json
```

Tests: `python -m unittest discover -s tests`
