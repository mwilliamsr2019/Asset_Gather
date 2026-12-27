import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import asset_gather


SAMPLE = """\
# dmidecode 3.5
Handle 0x0003, DMI type 3, 22 bytes
Chassis Information
	Manufacturer: Example & Co
	Type: Rack Mount Chassis
	Serial Number: serial:123
	Asset Tag: <asset>
	Boot-up State: Safe

Handle 0x0004, DMI type 3, 22 bytes
Chassis Information
	Manufacturer: Other
	Type: Other
	Serial Number: other
	Asset Tag: other
"""

EXPECTED = {
    "manufacturer": "Example & Co",
    "type": "Rack Mount Chassis",
    "serial_number": "serial:123",
    "asset_tag": "<asset>",
}


class ChassisTests(unittest.TestCase):
    def test_reads_only_first_chassis(self):
        self.assertEqual(asset_gather.parse_chassis(SAMPLE), EXPECTED)

    def test_missing_fields_do_not_leak_from_next_section(self):
        output = SAMPLE.replace("\tAsset Tag: <asset>\n", "")
        with self.assertRaisesRegex(ValueError, "Asset Tag"):
            asset_gather.parse_chassis(output)

    def test_missing_section_fails(self):
        with self.assertRaisesRegex(ValueError, "Manufacturer"):
            asset_gather.parse_chassis("System Information\n\tManufacturer: Example\n")

    @patch("asset_gather.subprocess.run")
    def test_writes_matching_json_and_xml(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, stdout=SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "inventory"
            self.assertEqual(asset_gather.main(["--output-dir", str(output)]), 0)
            self.assertEqual(json.loads((output / "chassis.json").read_text()), EXPECTED)
            root = ET.parse(output / "chassis.xml").getroot()
            self.assertEqual(root.tag, "chassis")
            self.assertEqual({element.tag: element.text for element in root}, EXPECTED)
        run.assert_called_once_with(
            ["dmidecode", "--type", "chassis"], check=True,
            capture_output=True, text=True,
        )

    @patch("asset_gather.subprocess.run")
    def test_command_failure_does_not_create_output(self, run):
        run.side_effect = subprocess.CalledProcessError(1, "dmidecode", stderr="Permission denied")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "inventory"
            with patch("sys.stderr"):
                self.assertEqual(asset_gather.main(["--output-dir", str(output)]), 1)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
