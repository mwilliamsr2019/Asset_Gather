import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch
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
SYSTEM = """\
Handle 0x0001, DMI type 1, 27 bytes
System Information
	Manufacturer: Dell Inc.
	Product Name: OptiPlex 7090

Handle 0x0002, DMI type 1, 27 bytes
System Information
	Manufacturer: Other
	Product Name: Other
"""


class ChassisTests(unittest.TestCase):
    def test_reads_only_first_chassis(self):
        self.assertEqual(asset_gather.parse_chassis(SAMPLE), EXPECTED)

    def test_missing_fields_do_not_leak_from_next_section(self):
        output = SAMPLE.replace("\tAsset Tag: <asset>\n", "")
        self.assertEqual(asset_gather.parse_chassis(output)["asset_tag"], "")

    def test_missing_section_fails(self):
        with self.assertRaisesRegex(ValueError, "Chassis Information"):
            asset_gather.parse_chassis("System Information\n\tManufacturer: Example\n")

    def test_reads_first_system_only(self):
        self.assertEqual(asset_gather.parse_section(SYSTEM, "System Information", asset_gather.SYSTEM_FIELDS),
                         {"manufacturer": "Dell Inc.", "product_name": "OptiPlex 7090"})

    @patch("asset_gather.subprocess.run")
    def test_writes_matching_json_and_xml(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, stdout=SAMPLE),
            subprocess.CompletedProcess([], 0, stdout=SYSTEM),
        ]
        expected = dict(EXPECTED, manufacturer="Dell Inc.", product_name="OptiPlex 7090")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "inventory"
            self.assertEqual(asset_gather.main(["--output-dir", str(output)]), 0)
            self.assertEqual(json.loads((output / "chassis.json").read_text()), expected)
            root = ET.parse(output / "chassis.xml").getroot()
            self.assertEqual(root.tag, "chassis")
            self.assertEqual({element.tag: element.text for element in root}, expected)
        self.assertEqual(run.call_args_list, [
            call(["dmidecode", "--type", kind], check=True, capture_output=True, text=True)
            for kind in ("chassis", "system")
        ])

    @patch("asset_gather.subprocess.run")
    def test_placeholder_system_manufacturer_falls_back_to_chassis(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, stdout=SAMPLE),
            subprocess.CompletedProcess([], 0, stdout=SYSTEM.replace("Dell Inc.", "Default string")),
        ]
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(asset_gather.main(["--output-dir", directory]), 0)
            data = json.loads((Path(directory) / "chassis.json").read_text())
            self.assertEqual(data["manufacturer"], "Example & Co")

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
