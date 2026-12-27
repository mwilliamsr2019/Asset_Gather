#!/usr/bin/env python3
"""Collect chassis inventory from dmidecode."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


FIELDS = {
    "Manufacturer": "manufacturer",
    "Type": "type",
    "Serial Number": "serial_number",
    "Asset Tag": "asset_tag",
}


def parse_chassis(output):
    """Return the required fields from the first Chassis Information section."""
    in_chassis = False
    result = {}
    for line in output.splitlines():
        if not in_chassis:
            if line.strip() == "Chassis Information":
                in_chassis = True
            continue
        if line and not line[0].isspace():
            break
        name, separator, value = line.strip().partition(":")
        if separator and name in FIELDS:
            result[FIELDS[name]] = value.strip()

    missing = [name for name, key in FIELDS.items() if not result.get(key)]
    if missing:
        raise ValueError("Chassis Information is missing: " + ", ".join(missing))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("."),
        help="directory for chassis.json and chassis.xml (default: current directory)",
    )
    args = parser.parse_args(argv)

    try:
        completed = subprocess.run(
            ["dmidecode", "--type", "chassis"],
            check=True, capture_output=True, text=True,
        )
        chassis = parse_chassis(completed.stdout)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "chassis.json").write_text(
            json.dumps(chassis, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        root = ET.Element("chassis")
        for key, value in chassis.items():
            ET.SubElement(root, key).text = value
        ET.ElementTree(root).write(
            args.output_dir / "chassis.xml", encoding="utf-8", xml_declaration=True,
        )
    except subprocess.CalledProcessError as exc:
        print(f"dmidecode failed: {exc.stderr.strip() or exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"asset gathering failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
