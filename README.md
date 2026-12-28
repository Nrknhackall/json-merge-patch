# JSON Merge Patch

Apply an [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396) JSON Merge Patch document to a target JSON file. Object members merge recursively, `null` patch members delete keys, and arrays or other non-object patch values replace the target value. Inputs are never overwritten.

## Requirements

- Python 3.11 or later
- No dependencies or network access

## Usage

```powershell
py json_merge_patch.py target.json patch.json result.json
py json_merge_patch.py target.json patch.json -
```

The output path must differ from both input paths. Invalid JSON returns exit code `2` and does not create an output file. Non-standard constants such as `NaN`, `Infinity`, and `-Infinity`, and duplicate object member names at any depth, are rejected in either input. Escaped unpaired UTF-16 surrogates stay escaped in the output so the file remains valid UTF-8.

## Tests

```powershell
py -3.12 -m unittest discover -s tests -v
py -3.11 -m unittest discover -s tests -v
```
