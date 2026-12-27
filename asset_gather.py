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
SYSTEM_FIELDS = {"Manufacturer": "manufacturer", "Product Name": "product_name"}
PLACEHOLDERS = {
    "not specified", "not applicable", "not available", "none", "unknown",
    "default string", "to be filled by o.e.m.", "to be filled by oem",
    "system serial number", "no asset tag", "n/a", "na", "null",
}


def parse_section(output, section, fields):
    """Return values from the first matching dmidecode section."""
    in_section = False
    result = {key: "" for key in fields.values()}
    for line in output.splitlines():
        if not in_section:
            if line.strip() == section:
                in_section = True
            continue
        if line and not line[0].isspace():
            break
        name, separator, value = line.strip().partition(":")
        if separator and name in fields:
            result[fields[name]] = value.strip()
    if not in_section:
        raise ValueError(f"{section} section not found")
    return result


def parse_chassis(output):
    return parse_section(output, "Chassis Information", FIELDS)


def usable(value):
    return bool(value.strip()) and value.strip().casefold() not in PLACEHOLDERS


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
        completed = subprocess.run(
            ["dmidecode", "--type", "system"],
            check=True, capture_output=True, text=True,
        )
        system = parse_section(completed.stdout, "System Information", SYSTEM_FIELDS)
        if usable(system["manufacturer"]):
            chassis["manufacturer"] = system["manufacturer"]
        chassis["product_name"] = system["product_name"]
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
