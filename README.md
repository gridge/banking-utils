# Banking utilities

## Fidelity to PerformancePortfolio Converter

`fidelity_to_pp.py` is a small command‑line utility that converts a Fidelity activity CSV export into the column format required by PerformancePortfolio (PP).

### Usage
```bash
python fidelity_to_pp.py -i <input_fidelity.csv> -o <output_pp.csv> [-v <version>]
```

- **`-i/--input`**: Path to the Fidelity CSV file (required).
- **`-o/--output`**: Destination path for the PP‑compatible CSV (required).
- **`-v/--version`**: Optional version identifier for future format variations. Currently only the default format is supported.

The script extracts the following columns and writes them in the order expected by PP:

1. Run Date
2. Action (mapped to `Buy`, `Sell`, `Dividend`, `Transfer` where applicable)
3. Symbol
4. Description
5. Quantity
6. Price ($)
7. Amount ($)
8. Commission ($)

### Example
```bash
python fidelity_to_pp.py -i Fidelity\ Managed/2025-Q1\ History_for_Account_Y81652094.csv -o pp_output.csv
```

The script will report the number of records written or any errors encountered.

### Development
- The script is written for Python 3.8+. It handles UTF‑8 BOM and skips empty rows.
- Errors (missing input file, unexpected exceptions) are logged and a debug logging level can be set with a command-line option.
- The entry point is guarded by `if __name__ == "__main__":` making it executable directly.
