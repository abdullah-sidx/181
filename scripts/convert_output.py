"""Create a portal-specific copy without changing the evidence."""

import argparse
from pathlib import Path
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--scenario", choices=["all", "BLIND01", "BLIND02"], default="all")
    parser.add_argument("--long", action="store_true", help="Emit a target and a probability column")
    parser.add_argument("--rename", action="append", default=[], metavar="OLD=NEW")
    parser.add_argument("--order", help="All renamed columns in comma separated order")
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "outputs" / f"blind_predictions_{args.scenario}.csv"
    data = pd.read_csv(path)
    if args.long:
        data = data.melt(id_vars=list(data.columns[:3]), var_name="target", value_name="probability")
    data = data.rename(columns=dict(x.split("=", 1) for x in args.rename), errors="raise")
    if not data.columns.is_unique:
        parser.error("Duplicate column names")
    if args.order:
        order = args.order.split(",")
        if sorted(order) != sorted(data.columns):
            parser.error("Order must specify every field once")
        data = data[order]
    data.to_csv(args.destination, index=False, mode="x", float_format="%.8f")


if __name__ == "__main__":
    main()
