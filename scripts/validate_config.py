#!/usr/bin/env python3
"""Validate a workspace config.yaml against schemas/config.schema.json.

Usage: python3 validate_config.py <config.yaml> [schema.json]
Exit 0 = valid. Prints every problem with its path. Needs: pip install pyyaml jsonschema
"""
import json
import os
import sys

try:
    import yaml
    from jsonschema import Draft202012Validator
except ImportError:
    sys.exit("Missing dependency. Run: pip install --break-system-packages pyyaml jsonschema")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    config_path = sys.argv[1]
    default_schema = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "schemas", "config.schema.json")
    schema_path = sys.argv[2] if len(sys.argv) > 2 else default_schema
    with open(config_path, encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    with open(schema_path, encoding="utf-8") as fh:
        schema = json.load(fh)
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(config), key=lambda e: list(e.path))
    if not errors:
        print("config OK")
        return
    for err in errors:
        where = ".".join(str(p) for p in err.path) or "(root)"
        print("%s: %s" % (where, err.message))
    sys.exit(1)


if __name__ == "__main__":
    main()
