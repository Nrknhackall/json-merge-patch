import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import json_merge_patch
from json_merge_patch import apply_merge_patch, main


class MergePatchTests(unittest.TestCase):
    def test_add_replace_and_delete_members(self):
        target = {"a": 1, "b": 2}
        result = apply_merge_patch(target, {"a": 3, "b": None, "c": 4})
        self.assertEqual(result, {"a": 3, "c": 4})
        self.assertEqual(target, {"a": 1, "b": 2})

    def test_nested_object_merge(self):
        self.assertEqual(apply_merge_patch({"a": {"x": 1, "y": 2}}, {"a": {"x": None, "z": 3}}), {"a": {"y": 2, "z": 3}})

    def test_object_patch_on_nonobject_target(self):
        self.assertEqual(apply_merge_patch([1, 2], {"a": True}), {"a": True})

    def test_array_patch_replaces_entire_array(self):
        self.assertEqual(apply_merge_patch({"a": [1, 2]}, {"a": [3]}), {"a": [3]})

    def test_nonobject_patch_replaces_target(self):
        self.assertEqual(apply_merge_patch({"a": 1}, [2, 3]), [2, 3])
        self.assertEqual(apply_merge_patch({"a": 1}, "text"), "text")
        self.assertIsNone(apply_merge_patch({"a": 1}, None))

    def test_empty_object_patch_copies_target(self):
        target = {"items": [1]}
        result = apply_merge_patch(target, {})
        self.assertEqual(result, target)
        self.assertIsNot(result, target)

    def test_null_deletes_missing_key_without_error(self):
        self.assertEqual(apply_merge_patch({}, {"missing": None}), {})

    def test_patch_member_order_does_not_mutate_patch(self):
        patch = {"a": {"b": 1}}
        apply_merge_patch({}, patch)
        self.assertEqual(patch, {"a": {"b": 1}})

    def test_nested_patch_copies_target_once(self):
        depth = 60
        target = {"value": "before"}
        patch_value = {"value": "after"}
        for _ in range(depth):
            target = {"child": target}
            patch_value = {"child": patch_value}

        original_deepcopy = json_merge_patch.copy.deepcopy
        with patch("json_merge_patch.copy.deepcopy", wraps=original_deepcopy) as deepcopy:
            result = apply_merge_patch(target, patch_value)

        self.assertEqual(deepcopy.call_count, 2)
        for _ in range(depth):
            target = target["child"]
            result = result["child"]
        self.assertEqual(target["value"], "before")
        self.assertEqual(result["value"], "after")

    def test_cli_rejects_nonstandard_json_constants_in_either_input(self):
        cases = [
            ("NaN", "{}"),
            ("Infinity", "{}"),
            ("-Infinity", "{}"),
            ("{}", '{"value": NaN}'),
            ("{}", '{"value": Infinity}'),
            ("{}", '{"value": -Infinity}'),
        ]
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target_path = root / "target.json"
            patch_path = root / "patch.json"
            output_path = root / "output.json"
            for target, patch in cases:
                with self.subTest(target=target, patch=patch):
                    target_path.write_text(target, encoding="utf-8")
                    patch_path.write_text(patch, encoding="utf-8")
                    with redirect_stderr(io.StringIO()):
                        exit_code = main([str(target_path), str(patch_path), str(output_path)])
                    self.assertEqual(exit_code, 2)
                    self.assertFalse(output_path.exists())

    def test_cli_rejects_duplicate_members_in_either_input_at_any_depth(self):
        cases = [
            ('{"duplicate": 1, "duplicate": 2}', "{}"),
            ('{"nested": {"duplicate": 1, "duplicate": 2}}', "{}"),
            ("{}", '{"duplicate": 1, "duplicate": 2}'),
            ("{}", '{"nested": {"duplicate": 1, "duplicate": 2}}'),
        ]
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target_path = root / "target.json"
            patch_path = root / "patch.json"
            output_path = root / "output.json"
            for target, patch_value in cases:
                with self.subTest(target=target, patch=patch_value):
                    target_path.write_text(target, encoding="utf-8")
                    patch_path.write_text(patch_value, encoding="utf-8")
                    with redirect_stderr(io.StringIO()):
                        exit_code = main([str(target_path), str(patch_path), str(output_path)])
                    self.assertEqual(exit_code, 2)
                    self.assertFalse(output_path.exists())

    def test_cli_escapes_unpaired_surrogates_in_utf8_output(self):
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target_path = root / "target.json"
            patch_path = root / "patch.json"
            output_path = root / "output.json"
            target_path.write_text("{}", encoding="utf-8")
            patch_path.write_text(r'["\ud800", "\udc00", "雪", "\ud83d\ude00"]',
                                  encoding="utf-8")
            expected = ["\ud800", "\udc00", "雪", "😀"]

            self.assertEqual(main([str(target_path), str(patch_path), str(output_path)]), 0)
            output_bytes = output_path.read_bytes()
            output_text = output_bytes.decode("utf-8")
            self.assertIn(r'"\ud800"', output_text)
            self.assertIn(r'"\udc00"', output_text)
            self.assertIn("雪", output_text)
            self.assertEqual(json.loads(output_text), expected)

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(main([str(target_path), str(patch_path), "-"]), 0)
            self.assertEqual(json.loads(stdout.getvalue()), expected)
            self.assertIn(r'"\ud800"', stdout.getvalue())

    def test_cli_rejects_output_hard_link_to_either_input(self):
        for input_name in ("target", "patch"):
            with self.subTest(input_name=input_name), TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory)
                target_path = root / "target.json"
                patch_path = root / "patch.json"
                output_path = root / "output.json"
                target_path.write_text('{"value": 1}\n', encoding="utf-8")
                patch_path.write_text('{"value": 2}\n', encoding="utf-8")
                input_path = target_path if input_name == "target" else patch_path
                original_target = target_path.read_bytes()
                original_patch = patch_path.read_bytes()
                try:
                    os.link(input_path, output_path)
                except OSError as exc:
                    self.skipTest(f"hard links are unavailable: {exc}")

                with redirect_stderr(io.StringIO()):
                    exit_code = main([str(target_path), str(patch_path), str(output_path)])

                self.assertEqual(exit_code, 2)
                self.assertEqual(target_path.read_bytes(), original_target)
                self.assertEqual(patch_path.read_bytes(), original_patch)

    def test_cli_rejects_output_path_equal_to_either_input(self):
        for input_name in ("target", "patch"):
            with self.subTest(input_name=input_name), TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory)
                target_path = root / "target.json"
                patch_path = root / "patch.json"
                target_path.write_text('{"value": 1}\n', encoding="utf-8")
                patch_path.write_text('{"value": 2}\n', encoding="utf-8")
                original_target = target_path.read_bytes()
                original_patch = patch_path.read_bytes()
                output_path = target_path if input_name == "target" else patch_path

                with redirect_stderr(io.StringIO()):
                    exit_code = main([str(target_path), str(patch_path), str(output_path)])

                self.assertEqual(exit_code, 2)
                self.assertEqual(target_path.read_bytes(), original_target)
                self.assertEqual(patch_path.read_bytes(), original_patch)

    def test_cli_writes_distinct_file_and_stdout(self):
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target_path = root / "target.json"
            patch_path = root / "patch.json"
            output_path = root / "output.json"
            target_path.write_text('{"value": 1}\n', encoding="utf-8")
            patch_path.write_text('{"value": 2}\n', encoding="utf-8")

            self.assertEqual(main([str(target_path), str(patch_path), str(output_path)]), 0)
            self.assertEqual(output_path.read_text(encoding="utf-8"), '{\n  "value": 2\n}\n')

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(main([str(target_path), str(patch_path), "-"]), 0)
            self.assertEqual(stdout.getvalue(), '{\n  "value": 2\n}\n')


if __name__ == "__main__":
    unittest.main()
