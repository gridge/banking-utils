#!/usr/bin/env python3
"""fidelity_to_pp.py

Convert a Fidelity activity CSV export to the format required by PerformancePortfolio (PP).

Usage:
    python fidelity_to_pp.py -i INPUT.csv -o OUTPUT.csv [-v VERSION]

Arguments:
    -i, --input     Path to the Fidelity CSV file (required).
    -o, --output    Path for the generated PP‑compatible CSV (required).
    -v, --version   Optional version identifier for future format variations.
                      Currently only the default format is supported.

The script reads the Fidelity CSV, normalises the action field and selects the
columns required by PP:
    Run Date, Action, Symbol, Quantity, Price ($), Amount ($), Commission ($)

Any missing values are left empty in the output. Errors are written to stderr
and cause the script to exit with a non‑zero status code.
"""

import argparse
import csv
import sys
import logging
import re
from pathlib import Path

# Mapping from Fidelity action descriptions to PP actions
ACTION_MAP = {
    "YOU BOUGHT": "Buy",
    "YOU SOLD": "Sell",
    "DIVIDEND RECEIVED": "Dividend",
    "Electronic Funds Transfer Received": "Transfer",
    "ADVISORY FEE": "Fees",
    "LONG-TERM CAP GAIN": "Dividend",
    "SHORT-TERM CAP GAIN": "Dividend",
    "REINVESTMENT CASH": "Interest",
    "INTEREST EARNED CASH": "Interest"
}

# Logging configuration will be set based on command‑line flags in main()

def normalise_action(raw_action: str) -> str:
    """Map Fidelity action strings to the short PP actions.

    The raw_action may contain additional description after the key phrase, e.g.
    "YOU BOUGHT ...".  The function matches the longest prefix defined in
    ACTION_MAP and returns the corresponding PP action.  If no mapping is found,
    the original string is returned unchanged.
    """
    if not raw_action:
        return ""
    for key, value in ACTION_MAP.items():
        if raw_action.upper().startswith(key.upper()):
            return value
    return raw_action  # fallback – preserve original text

def parse_fidelity_csv(input_path: Path):
    logging.debug(f"Opening input CSV: {input_path}")
    """Yield rows from the Fidelity CSV as dictionaries.

    The CSV is opened with ``utf-8-sig`` to strip any BOM. It reads all lines,
    locates the header containing ``"Run Date"`` and then uses ``csv.DictReader``
    on the remaining lines.
    """
    required_fields = ["Run Date", "Action", "Symbol", "Description", "Quantity", "Price ($)", "Amount ($)", "Commission ($)"]
    with input_path.open("r", encoding="utf-8-sig") as f:
        lines = f.readlines()
    # Find the header line index
    header = None
    header_index = None
    for i, line in enumerate(lines):
        parsed = next(csv.reader([line]))
        if not parsed:
            continue
        if "Run Date" in parsed:
            header = parsed
            header_index = i
            logging.debug(f"Found header at line {i}: {header}")
            break
    if header is None:
        logging.error("Error: Could not find header row in CSV.")
        return
    # Create a DictReader for the data rows after the header
    data_rows = lines[header_index + 1 :]
    dict_reader = csv.DictReader(data_rows, fieldnames=header)
    row_count = 0
    for row in dict_reader:
        # Skip completely empty rows
        if not any(row.values()):
            continue
        # Validate Run Date format (expected MM/DD/YYYY)
        run_date = (row.get("Run Date") or "").strip()
        if not re.match(r"\d{2}/\d{2}/\d{4}$", run_date):
            logging.warning(f"Invalid or missing Run Date in row {dict_reader.line_num}. Skipping row.")
            continue
        row_count += 1
        missing = [field for field in required_fields if field not in row or row[field] is None]
        if missing:
            logging.warning(f"Missing columns {missing} in row {dict_reader.line_num}. Filled with empty strings.")
            for field in missing:
                row[field] = ""
        logging.debug(f"Parsed row {dict_reader.line_num}: {row}")
        yield row
    logging.debug(f"Total data rows parsed: {row_count}")

def transform_row(row: dict) -> list:
    logging.debug(f"Transforming row: {row}")
    """Transform a single Fidelity row into the PP column order.

    Returns a list matching the output header order:
    Run Date, Action, Symbol, Description, Quantity, Price ($), Amount ($), Commission ($)
    """
    # Use safe retrieval to avoid None errors
    def safe_get(key: str) -> str:
        return (row.get(key) or "").strip()

    run_date = safe_get("Run Date")
    raw_action = safe_get("Action")
    action = normalise_action(raw_action)
    amount_raw = safe_get("Amount ($)")
    # Adjust Transfer action based on sign of amount
    if action == "Transfer":
        try:
            amt = float(amount_raw) if amount_raw else 0.0
            if amt > 0:
                #action = "Transfer (Inbound)"
                action = "Deposit"
            elif amt < 0:
                #action = "Transfer (Outbound)"
                action = "Withdrawal"
        except ValueError:
            pass
    symbol = safe_get("Symbol")
    note = safe_get("Description")
    if action == "Fees":
        note = raw_action
    if raw_action.upper().startswith("LONG-TERM CAP GAIN") or raw_action.upper().startswith("SHORT-TERM CAP GAIN"):
        note = raw_action + ' ' + note
    quantity_raw = safe_get("Quantity")
    price = safe_get("Price ($)")
    # Use absolute values for Shares and Value
    try:
        quantity = f"{abs(float(quantity_raw))}" if quantity_raw else ""
    except ValueError:
        quantity = quantity_raw
    try:
        amount = f"{abs(float(amount_raw))}" if amount_raw else ""
    except ValueError:
        amount = amount_raw
    # Commission and Fees may be empty; combine safely
    commission_val = safe_get("Commission ($)")
    fees_val = safe_get("Fees ($)")
    if commission_val or fees_val:
        try:
            commission = float(commission_val or 0) + float(fees_val or 0)
            commission = f"{commission:.2f}"
        except ValueError:
            commission = ""
    else:
        commission = ""
    return [run_date, action, symbol, note, quantity, price, amount, commission]

def write_pp_csv(rows: list, output_path: Path):
    """Write the transformed rows to the output CSV with PP header order."""
    header = ["Date", "Type", "Ticker Symbol", "Note", "Shares", "Quote", "Value", "Fees"]
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

def main():
    parser = argparse.ArgumentParser(description="Convert Fidelity CSV to PerformancePortfolio format")
    parser.add_argument("-i", "--input", required=True, help="Path to Fidelity CSV file")
    parser.add_argument("-o", "--output", required=True, help="Path for PP‑compatible CSV output")
    parser.add_argument("-v", "--version", default="default", help="Version identifier (currently only default is supported)")
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging output")
    args = parser.parse_args()

    # Configure logging based on the debug flag (default: WARNING to hide debug info)
    log_level = logging.DEBUG if args.debug else logging.WARNING
    logging.basicConfig(level=log_level, format='[%(levelname)s] %(message)s')

    # Simple version handling – currently only the default format is supported.
    # The ``--version`` flag is retained for future extensions.
    if args.version != "default":
        logging.warning(f"Version '{args.version}' is not recognized; proceeding with default parsing logic.")

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.is_file():
        logging.error(f"Input file '{input_path}' does not exist.")
        sys.exit(1)

    try:
        transformed = [transform_row(r) for r in parse_fidelity_csv(input_path)]
        logging.debug(f"Writing {len(transformed)} transformed rows to output CSV.")
        write_pp_csv(transformed, output_path)
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")
        sys.exit(1)

    print(f"Successfully wrote {len(transformed)} records to '{output_path}'.")

if __name__ == "__main__":
    main()
