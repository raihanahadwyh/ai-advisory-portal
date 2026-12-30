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
| Every message, in both languages | `backend/app/csv_import/messages.py` |
| Catalogue schema | `backend/app/ai/recommender/catalogue.py` |
| Purposes, and AI suggestions for them | `backend/app/ai/recommender/purposes.py`, `suggest.py` |
| Admin page | `frontend/app/pages/catalogue.vue` |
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

## Catalogue schema, version 2

| Field | Accepted headers | Required | Format | Meaning |
|---|---|---|---|---|
| `id` | ID, Product ID | Yes | 1 to 10 letters, digits, hyphens. Made upper case | Permanent product code |
| `name` | Name, Product name | Yes | Up to 100 characters | Name shown to users |
| `category` | Category, Product category | Yes | 11 known values, any capitals. A new one is a warning | Type of product |
| `use_case` | Use case, Product description, Description, Purpose | Yes | Up to 500 characters | What it is made for. Source of the purposes and features |
| `setting` | Setting, Environment | No | Indoor, Outdoor, Indoor/Outdoor, Cloud/On-premise. Other words are a warning | Where it works |
| `payload_kg` | Payload (kg), Payload | No | 0 to 100,000, may end in kg | Heaviest load. 0: carries nothing |
| `runtime_hours` | Runtime (h), Runtime (hours), Runtime | No | 0 to 1,000, may end in h | Hours of work. 24: always on |
| `lift` | Lift | No | Yes or No (also Y, N, Ya, Tidak) | Whether it can use lifts |
| `languages` | Languages | No | BM, EN, ZH, TA, or their names. Another language is a warning | Languages it speaks |
| `price` | Price (RM), Price (MYR), Price RM, Harga (RM) | No | `80k–120k`, `RM80,000 to RM120,000`, one price, optional "per site" | Lowest and highest price in RM, and whether per site |
| `lead_time_weeks` | Lead time (wks), Lead time (weeks) | No | Whole number, 0 to 520, may end in weeks | Weeks until delivery |

Capitals, underscores and punctuation in a header do not matter. Any other header must be added to the schema on purpose; similar names are never merged by guessing. The catalogue has no supplier or technical columns, so the portal says "Not provided".

## Rules

| Found | Result |
|---|---|
| Extra spaces, invisible characters, empty rows, empty columns at the end | **Corrected** and reported |
| Empty, `NULL`, `N/A`, `None`, `-`, `TBC` in an optional field | **Warning.** Stays unknown, never 0 or "no" |
| Unknown column, missing optional column, new category, setting or language, same details twice, text like a formula or HTML | **Warning** |
| Product whose description nobody has reviewed | **Warning.** Not recommended until a person approves its purpose |
| Products in use now that the new file does not have | **Warning** |
| Not a real CSV, not UTF-8, over 2 MB or 5,000 rows, broken quotes, wrong number of values | **Error** |
| Missing required column or value, duplicate ID, unreadable number, another currency | **Error** |
| Text that gives orders to an AI | **Error** |

One error rejects the whole file. A partly loaded catalogue would look complete when it is not.

An unknown value counts as "not known" in the checks and earns no points in the ranking.

## Use another catalogue

**In the portal:** sign in as Admin and open **Katalog produk** (Product catalogue).

1. Choose the CSV. It is checked at once. A file with an error is refused, and each error shows its row.
2. For products that nobody has reviewed, AI suggests a purpose from the description, and a Malay description. **Check each suggestion.** You can choose another purpose or leave the product out.
3. Read the warnings, accept them, and press **Gunakan katalog ini** (Use this catalogue).

Purposes, quick replies and example requests then come from the new catalogue. The names and descriptions of new products are sent to Gemini. If Gemini is busy, choose the purposes yourself. It suggests for up to 60 products in one upload; the others can be chosen by hand.

**By command,** for a file in `data/`. Only products with a reviewed description are used:

```bash
docker compose exec backend python -m app.cli catalogue --file new.csv            # check only
docker compose exec backend python -m app.cli catalogue --file new.csv --import   # put it in use
```

Add `--accept-warnings` after reading them, and `--cleaned` to see the cleaned copy.

**At start-up** the first catalogue is loaded by itself, only if it has no errors and no warnings. After that only a person replaces it.

**To go back,** upload the earlier CSV. Descriptions of the supplied catalogue, and of the catalogue in use, are recognised and need no new review.

**What is kept:** the table `catalogue_imports` has the original file, the cleaned copy, the report, the purposes, the SHA-256 and who approved it.

## Problems

| Message | What to do |
|---|---|
| The text is not UTF-8 | In Excel: Save as > CSV UTF-8 |
| This is an Excel workbook | Save it as CSV; do not only rename it |
| No known column was found in the first row | Remove titles above the header row |
| The row has 10 values, but there are 11 columns | Put quotation marks around a value that contains a comma |
| Nobody has reviewed what this product is for | Upload the file in the portal and choose a purpose |
| The product catalogue is not available yet (in the portal) | The first file had an error or a warning. Run the check |

## A different kind of CSV

Write a `Schema` with its columns, then call `clean(filename, data, schema)`. It returns the records and the report. The catalogue is the only CSV today.

## Limits

- A suggestion can be wrong. That is why a person approves it.
- Quick replies are grouped only for the supplied purposes. New purposes are shown one by one, at most five.
- A condition without a column, such as "SMS alerts", is looked up with a word list made for the supplied descriptions. Words outside it give "Not known", never a wrong "yes".
- The evaluation in `backend/evals` uses the supplied catalogue. Another catalogue needs its own questions.
