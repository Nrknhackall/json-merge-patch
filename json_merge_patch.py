"""Apply an RFC 7396 JSON Merge Patch to a JSON document."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any


def _reject_non_json_constant(value: str) -> None:
    """Reject Python's non-standard NaN and Infinity JSON extensions."""
    raise ValueError(f"invalid JSON constant: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate member names instead of silently discarding values."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object member name")
        result[key] = value
    return result


def apply_merge_patch(target: Any, patch: Any) -> Any:
    """Return a new value after applying the JSON Merge Patch document."""
    if not isinstance(patch, dict):
        return copy.deepcopy(patch)
    result = copy.deepcopy(target) if isinstance(target, dict) else {}
    _merge_object(result, patch)
    return result


def _merge_object(target: dict[str, Any], patch: dict[str, Any]) -> None:
    for key, value in patch.items():
        if value is None:
            target.pop(key, None)
        elif isinstance(value, dict):
            nested = target.get(key)
            if not isinstance(nested, dict):
                nested = {}
                target[key] = nested
            _merge_object(nested, value)
        else:
            target[key] = copy.deepcopy(value)


def _same_file(path: Path, input_path: Path) -> bool:
    """Check path identity, including hard links to an existing input."""
    if path.resolve() == input_path.resolve():
        return True
    try:
        return path.samefile(input_path)
    except FileNotFoundError:
        return False


def _render_json(value: Any) -> str:
    """Render readable UTF-8 JSON, escaping code points UTF-8 cannot encode."""
    rendered = json.dumps(value, ensure_ascii=False, indent=2)
    escaped = "".join(
        f"\\u{ord(character):04x}"
        if 0xD800 <= ord(character) <= 0xDFFF else character
        for character in rendered
    )
    return escaped + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply an RFC 7396 JSON Merge Patch locally.")
    parser.add_argument("target", type=Path, help="UTF-8 JSON document to patch")
    parser.add_argument("patch", type=Path, help="UTF-8 JSON Merge Patch document")
    parser.add_argument("output", help="output file path or - for standard output")
    args = parser.parse_args(argv)
    try:
        if args.output != "-":
            output_path = Path(args.output)
            if _same_file(output_path, args.target) or _same_file(output_path, args.patch):
                raise ValueError("output must not overwrite either input file")
        target = json.loads(
            args.target.read_text(encoding="utf-8-sig"),
            parse_constant=_reject_non_json_constant,
            object_pairs_hook=_unique_object,
        )
        patch_value = json.loads(
            args.patch.read_text(encoding="utf-8-sig"),
            parse_constant=_reject_non_json_constant,
            object_pairs_hook=_unique_object,
        )
        result = apply_merge_patch(target, patch_value)
        rendered = _render_json(result)
        if args.output == "-":
            sys.stdout.write(rendered)
        else:
            Path(args.output).write_text(rendered, encoding="utf-8", newline="\n")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"json-merge-patch: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
