"""EconomicPulse: macroeconomic monitoring, forecasting, and anomaly detection."""

__version__ = "0.1.0"


def main() -> int:
    from economic_pulse.cli import main as cli_main

    return cli_main()
