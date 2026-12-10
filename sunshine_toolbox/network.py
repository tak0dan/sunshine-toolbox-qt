"""Read-only parsing for NetworkManager's device status output."""


def parse_nmcli_devices(return_code: int, output: str) -> list[tuple[str, str, str]]:
    """Return device, type and state only; ignore errors and unexpected fields."""
    if return_code != 0:
        return []

    devices = []
    for line in output.splitlines():
        fields = line.split(":")
        if len(fields) != 3:
            continue
        device, kind, state = (field.strip() for field in fields)
        if device and kind and state:
            devices.append((device, kind, state))
    return devices
