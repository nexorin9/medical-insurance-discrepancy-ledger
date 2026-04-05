# Medical Insurance Discrepancy Attribution Ledger Tool

Compares HIS billing details with insurance platform feedback data, uses a deterministic rule engine for discrepancy amount attribution, and directly outputs a "Discrepancy Ledger Table" (amount, category, reason, department), supporting CLI queries and Excel export.

## Project Background

Hospital medical insurance offices often face inconsistencies between HIS billing data and insurance platform feedback data during monthly reconciliation. Discrepancies may arise from:
- Item mapping differences
- Quantity differences
- Unit price differences
- Out-of-coverage items
- Duplicate billing
- Policy adjustment differences

Traditional methods require manual line-by-line comparison, which is time-consuming. This tool automatically attributes discrepancies using a deterministic rule engine and outputs a standard ledger table for department rectification and appeals.

## Core Features

- **Data Loading**: Supports loading HIS billing data and insurance feedback data from CSV/Excel/JSON files
- **Discrepancy Attribution**: Six types of discrepancies automatically classified with clear attribution reasons
- **Ledger Generation**: Outputs standard formatted ledger tables with Excel formatting
- **CLI Query**: Supports querying by department, discrepancy type, and amount range
- **Summary Statistics**: Discrepancy summaries by department and by type

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Usage Examples

```bash
# Analyze discrepancies and generate ledger
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --output output/ledger.csv

# View summary statistics
python main.py summary --input output/ledger.csv

# Query specific department discrepancies
python main.py query --input output/ledger.csv --department 内科
```

## Project Structure

```
medical-insurance-discrepancy-ledger/
├── data/                   # Sample data
├── templates/              # Template files
├── output/                  # Output directory
├── src/
│   └── medical_insurance_discrepancy/
│       ├── models.py        # Data models
│       ├── his_loader.py    # HIS data loader
│       ├── insurance_loader.py  # Insurance data loader
│       ├── attribution_engine.py # Discrepancy attribution engine
│       ├── ledger_generator.py  # Ledger generator
│       ├── excel_formatter.py   # Excel formatter
│       └── cli.py           # CLI interface
├── main.py                 # CLI entry point
├── run.py                  # Convenient run script
├── requirements.txt        # Dependencies
└── config.yaml             # Configuration file
```

## Discrepancy Types

| Type | Description |
|------|-------------|
| Item Mapping Difference | HIS item code/name inconsistent with insurance return |
| Quantity Difference | Same item quantity inconsistent |
| Unit Price Difference | Same item unit price inconsistent |
| Out-of-Coverage | Item not in insurance catalog |
| Duplicate Billing | Same charge appears repeatedly at nearby time points |
| Policy Adjustment Difference | DRG weight changes, etc. |

## Configuration

In `config.yaml` you can configure:
- Field mapping relationships
- Discrepancy classification thresholds
- Department list

## Command Reference

### analyze — Discrepancy Attribution Analysis

```bash
python main.py analyze --his <HIS data file> --insurance <Insurance data file> [options]
```

**Required Parameters:**
- `--his`: HIS billing data file path (supports CSV/Excel/JSON)
- `--insurance`: Insurance feedback data file path (supports CSV/Excel/JSON)

**Optional Parameters:**
- `--output`: Output ledger file path (default `output/ledger.csv`)
- `--format`: Output format `csv` or `excel` (default `csv`)
- `--department`: Filter by department (optional)
- `--type`: Filter by discrepancy type (optional)
- `--error-report`: Generate error report file path (optional)

**Examples:**
```bash
# Basic usage
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json

# Output Excel format, filter by Internal Medicine
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --format excel --department 内科

# Generate error report
python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json --error-report output/errors.csv
```

### summary — Summary Statistics

```bash
python main.py summary --input <Ledger file> [options]
```

**Required Parameters:**
- `--input`: Path to the generated ledger file

**Optional Parameters:**
- `--by-department`: Statistics by department
- `--by-type`: Statistics by discrepancy type

**Examples:**
```bash
# View all summaries
python main.py summary --input output/ledger.csv

# Department statistics only
python main.py summary --input output/ledger.csv --by-department

# Type statistics only
python main.py summary --input output/ledger.csv --by-type
```

### query — Ledger Query

```bash
python main.py query --input <Ledger file> [options]
```

**Optional Parameters:**
- `--input`: Ledger file path (default uses `output/ledger.csv`)
- `--patient-id`: Exact query by patient ID
- `--department`: Fuzzy query by department
- `--type`: Query by discrepancy type
- `--min-amount`: Minimum discrepancy amount (filter records with amount >= this value)
- `--max-amount`: Maximum discrepancy amount (filter records with amount <= this value)

**Examples:**
```bash
# Query all discrepancies for Internal Medicine
python main.py query --input output/ledger.csv --department 内科

# Query records with discrepancy amount greater than 1000
python main.py query --input output/ledger.csv --min-amount 1000

# Query specific patient
python main.py query --input output/ledger.csv --patient-id P001
```

### Global Options

```bash
python main.py --help      # View help
python main.py --version   # View version
```

## Environment Variables

Configure via `.env` file (see `.env.example`):
- `DATA_DIR`: Data directory (default `data/`)
- `LOG_LEVEL`: Log level (default `INFO`, options DEBUG/INFO/WARNING/ERROR)
- `OUTPUT_DIR`: Output directory (default `output/`)
- `CONFIG_PATH`: Configuration file path (default `config.yaml`)

Create `.env` file:
```bash
cp .env.example .env
```

## Output Format

The ledger contains the following fields:
- Discrepancy ID
- Patient ID
- Hospitalization ID
- Department
- Discrepancy Type
- Discrepancy Amount (HIS Amount - Insurance Amount; positive means HIS overcharged, negative means HIS undercharged)
- HIS Amount
- Insurance Amount
- Reason Description

**Summary Statistics:**
- By department: Total discrepancy amount, number of discrepancy entries, average discrepancy amount per department
- By type: Total discrepancy amount, number of discrepancy entries, percentage by type

**Excel Output Styling:**
- Headers bold with light blue background
- Positive discrepancy amounts shown in blue (overcharge), negative in red (undercharge)
- Grouped by department
- Auto-adjusted column widths

## FAQ

**Q1: Runtime says "Data file not found"?**
> Please confirm the file path is correct, or use an absolute path. You can also specify the data directory via the `DATA_DIR` environment variable.

**Q2: How to handle data loading failures?**
> Use the `--error-report` parameter; the tool will export failed records separately for manual review and data correction.

**Q3: What HIS system data formats are supported?**
> Supports standard CSV and Excel formats. The tool automatically infers common field names (charge item code, charge item name, quantity, unit price, amount, etc.). If field names differ significantly, please refer to the field mapping configuration in `config.yaml`.

**Q4: How are insurance feedback data and HIS data matched?**
> Matched by "Patient ID + Hospitalization ID + Charge Item Code" composite key. Unmatched records are marked as "Unmatched" in the ledger for manual tracing.

**Q5: How to use the ledger for department rectification?**
> The ledger supports filtered output by department. Use the `--department` parameter to directly export discrepancy lists for specific departments, facilitating department reconciliation and rectification feedback.

**Q6: What does the positive/negative discrepancy amount represent?**
> Discrepancy Amount = HIS Amount - Insurance Amount. Positive means HIS overcharged the patient (requires recovery or appeal), negative means HIS undercharged (requires supplementary charge or insurance supplementary payment).

**Q7: Does the tool support batch processing of multi-month data?**
> The current version is suitable for single reconciliation analysis. For batch processing, you can call the `analyze` command multiple times or use shell scripts.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
