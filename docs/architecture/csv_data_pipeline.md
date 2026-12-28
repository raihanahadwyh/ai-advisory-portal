# CSV data pipeline

No CSV reaches the recommender without passing these checks. The checks are general; the rules for the catalogue are kept apart.

```mermaid
flowchart LR
    A[Original CSV<br/>never changed] --> B[File checks] --> C[Structure] --> D[Cleaning] --> E[Schema and<br/>quality checks] --> F{Report}
    F -->|error| X[Rejected.<br/>Catalogue in use stays]
    F -->|warning| P[A person approves]
    F -->|clean| I
    P --> I[(One transaction:<br/>products + import record)]
    I --> R[Recommender]
```

| Part | File |
|---|---|
| Opens an untrusted file | `backend/app/csv_import/reader.py` |
| Cleans values, applies a schema, finds duplicates | `backend/app/csv_import/pipeline.py` |
| The report | `backend/app/csv_import/report.py` |
| Catalogue schema and purposes | `backend/app/ai/recommender/catalogue.py` |
| Import, replacement and start-up | `backend/app/services/catalogue.py` |

## State of the supplied catalogue

The official `catalogue.csv` was already clean: 18 rows, 11 columns, UTF-8 with BOM, no missing values, no duplicates, no malformed rows. Nothing had to be corrected. 108 values are converted, for example:

| Original | In the portal |
|---|---|
| `80k–120k` | `price_min` 80000, `price_max` 120000, `price_per_site` no |
| `20k–60k per site` | 20000, 60000, yes |
| `Yes` | true |
| `BM/EN/ZH` | list of BM, EN, ZH |

**To confirm with the catalogue's owner:** a payload of 0 is read as "carries no loads", and a runtime of 24 as "always on". The file does not explain either.

## Catalogue schema, version 1

| Field | Accepted headers | Required | Format | Meaning |
|---|---|---|---|---|
| `id` | ID, Product ID | Yes | 1 to 10 letters, digits, hyphens. Made upper case | Permanent product code |
| `name` | Name, Product name | Yes | Up to 100 characters | Name shown to users |
| `category` | Category, Product category | Yes | 11 known values, any capitals. A new one is a warning | Type of product |
| `use_case` | Use case | Yes | Up to 500 characters | What it is made for. Source of the purposes and features |
| `setting` | Setting | Yes | Indoor, Outdoor, Indoor/Outdoor, Cloud/On-premise | Where it works |
| `payload_kg` | Payload (kg) | No | 0 to 100,000, may end in kg | Heaviest load. 0: carries nothing |
| `runtime_hours` | Runtime (h) | No | 0 to 1,000, may end in h | Hours of work. 24: always on |
| `lift` | Lift | No | Yes or No (also Y, N, Ya, Tidak) | Whether it can use lifts |
| `languages` | Languages | No | BM, EN, ZH, TA, or their names | Languages it speaks |
| `price` | Price (RM) | No | `80k–120k`, `RM80,000 to RM120,000`, one price, optional "per site" | Lowest and highest price in RM, and whether per site |
| `lead_time_weeks` | Lead time (wks), Lead time (weeks) | No | Whole number, 0 to 520, may end in weeks | Weeks until delivery |

Capitals, underscores and punctuation in a header do not matter. Any other header must be added to the schema on purpose; similar names are never merged by guessing. The catalogue has no supplier or technical columns, so the portal says "Not provided".

## Rules

| Found | Result |
|---|---|
| Extra spaces, invisible characters, empty rows, empty columns at the end | **Corrected** and reported |
| Empty, `NULL`, `N/A`, `None`, `-`, `TBC` in an optional field | **Warning.** Stays unknown, never 0 or "no" |
| Unknown column, missing optional column, new category, same details twice, text like a formula or HTML | **Warning** |
| Product without a reviewed purpose, or whose use case changed since the review | **Warning.** Held back and listed |
| Not a real CSV, not UTF-8, over 2 MB or 5,000 rows, broken quotes, wrong number of values | **Error** |
| Missing required column or value, duplicate ID, unreadable number, another currency, unknown setting or language | **Error** |
| Text that gives orders to an AI | **Error** |

One error rejects the whole file. A partly loaded catalogue would look complete when it is not.

An unknown value counts as "not known" in the checks and earns no points in the ranking.

## Use another catalogue

1. Save the new file in `data/`, for example `data/new.csv`, and check it. This changes nothing:

   ```bash
   docker compose exec backend python -m app.cli catalogue --file new.csv
   ```
2. Correct the errors in the CSV. Row numbers are those of the original file. Add `--cleaned` to see the cleaned copy.
3. For each new or changed product, add its purposes to `data/product_tags.json`, with the same `use_case` text. A person decides these, because they decide what is recommended.
4. Save the file as `data/catalogue.csv` and put it in use:

   ```bash
   docker compose exec backend python -m app.cli catalogue --import
   ```
   If there are warnings, read them, then add `--accept-warnings`. No restart is needed.

**At start-up** the first catalogue is loaded by itself, only if it has no errors and no warnings. Later, a changed file waits, the log says so, and the catalogue in use stays.

**To go back,** restore the earlier CSV and import it again. The table `catalogue_imports` keeps the original file, the cleaned copy, the report and the SHA-256 of every import.

## Problems

| Message | What to do |
|---|---|
| The text is not UTF-8 | In Excel: Save as > CSV UTF-8 |
| This is an Excel workbook | Save it as CSV; do not only rename it |
| No known column was found in the first row | Remove titles above the header row |
| The row has 10 values, but there are 11 columns | Put quotation marks around a value that contains a comma |
| No reviewed purpose | Add the product to `data/product_tags.json` |
| The product catalogue is not available yet (in the portal) | The first file had an error or a warning. Run the check |

## A different kind of CSV

Write a `Schema` with its columns, then call `clean(filename, data, schema)`. It returns the records and the report. The catalogue is the only CSV today.

## Limits

- The 18 purposes are fixed in code. Products for a new purpose need a new purpose there, and new example requests.
- Malay descriptions are in `frontend/app/locales/catalogue.ts`. A changed description appears in English until it is translated.
- Importing is a command, not a page. The person who runs it is not recorded.
