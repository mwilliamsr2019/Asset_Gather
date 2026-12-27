# Asset_Gather
Systems Asset Gathering Tool

Collects the manufacturer, type, serial number, and asset tag from the first
`Chassis Information` section reported by `dmidecode`. The values are recorded
as reported by the firmware, including placeholders such as `Not Specified`.

## Requirements

Python 3 and `dmidecode` are required. On Ubuntu, install them with
`sudo apt install python3 dmidecode`; on Enterprise Linux distributions, use
`sudo dnf install python3 dmidecode` (or `yum` on older releases). Reading
hardware information normally requires root privileges.

## Usage

```sh
sudo python3 asset_gather.py --output-dir /path/to/inventory
```

The output directory is created if needed and defaults to the current
directory. Existing `chassis.json` and `chassis.xml` files are overwritten.
Both files contain the same fields, named `manufacturer`, `type`,
`serial_number`, and `asset_tag`; the XML root is `chassis`. The files may
contain sensitive asset identifiers, so restrict access to the output directory.
The command exits with an error if `dmidecode` fails or a required field is
missing.

Run the tests with `python3 -m unittest -v test_asset_gather`.
