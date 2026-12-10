"""Plain-language helpers for the recovery page."""


def snapshot_backend_summary(return_code: int, output: str) -> str:
    """Describe the configured backend without implying its restore points work."""
    if return_code != 0:
        return "Restore point status is unavailable."

    backend = output.strip().lower()
    if backend == "snapper":
        return "Configured with Snapper. Run a restore point check before relying on it."
    if backend == "timeshift":
        return "Configured with Timeshift. Run a restore point check before relying on it."
    if backend == "none":
        return "Restore points are switched off for this system."
    if backend in ("", "unconfigured"):
        return "Restore point setup is not configured yet."
    return "The restore point backend could not be identified."
