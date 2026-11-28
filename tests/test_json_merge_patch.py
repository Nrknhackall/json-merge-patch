import unittest

from json_merge_patch import apply_merge_patch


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


if __name__ == "__main__":
    unittest.main()
