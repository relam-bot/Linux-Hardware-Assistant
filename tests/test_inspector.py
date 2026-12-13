import unittest
from unittest.mock import patch

from hardware_assistant import inspector


class InspectorTests(unittest.TestCase):
    def test_allow_list_contains_only_known_functions(self):
        self.assertEqual(
            set(inspector.TOOL_FUNCTIONS),
            {
                "get_cpu_info", "get_memory_info", "get_storage_info",
                "get_gpu_info", "get_motherboard_info", "get_system_summary",
            },
        )

    @patch("hardware_assistant.inspector._run_allowed")
    def test_storage_marks_nvme_device(self, run):
        run.return_value = (
            0,
            '{"blockdevices":[{"name":"nvme0n1","size":1000,"type":"disk","tran":null}]}',
            "",
        )
        result = inspector.get_storage_info()
        self.assertTrue(result["devices"][0]["is_nvme"])

    @patch("hardware_assistant.inspector._run_allowed")
    def test_missing_lspci_is_reported(self, run):
        run.return_value = (127, "", "Required command 'lspci' is not installed")
        result = inspector.get_gpu_info()
        self.assertEqual(result["gpus"], [])
        self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
