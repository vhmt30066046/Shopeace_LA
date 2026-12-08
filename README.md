# LA SHOPEACE

## 1. Web Structure Summary

```
la_shopeace/
├── server.py                  http.server entry point
├── init_db.py                 creates tables and loads the CSV
├── errors.py                  shared error type
├── interface/                 INTERFACE LAYER
│   ├── customer/              Customer/App page (index.html, app.js)
│   ├── admin/                 Administrator page (admin.html, admin.js)
│   ├── shared/                style.css, common.js
│   └── api_gateway/           routing, token check, rate limiter, URL parsing
├── logic/                     APPLICATION LOGIC LAYER
│   ├── core_engine.py         Core Shopping Engine
│   ├── auth_service.py        Authorization and Session Service
│   ├── filter_sort_engine.py  Filter and Sort Engine
│   ├── cart_wishlist.py       Cart and Wishlist Manager
│   ├── order_processing.py    Order Processing Module
│   └── recommendation.py      Recommendation and Trending
├── data/                      DATA ACCESS AND STORAGE LAYER
│   ├── database.py            SQLite / PostgreSQL
│   ├── cache_service.py       cache-aside cache
│   ├── catalog_loader.py      CSV cleaning and loading
│   └── product.py             product record
├── dsa/                       hand-written data structures and algorithms
├── tests/                     test_dsa.py
└── tools/                     check_rules.py (scans for banned built-ins)
```

Request flow: page → API Gateway → Core Engine → module → Cache → Database.

## 2. Main Features

**Customer** (`/`): register then log in; search; filter by price range, rating, category, shop type and shop name; sort by rating or price; "You may like this" and "Best sellers"; cart and wishlist with totals and Undo; checkout with stock check and simulated payment; order tracking and cancel.

**Admin** (`/admin`, `admin` / `12345678`): add, edit, delist products; change price and stock; process the order queue; ship, deliver, cancel; verify transactions and ordered items.

**DSA modules** (each file starts with an explanation):

| Structure / algorithm | Used for | Cost |
|---|---|---|
| Array | all collections | push O(1) average |
| Hash Map | sessions, carts, cache, indexes | O(1) average |
| Stack | Undo | O(1) |
| Queue | order fulfilment | O(1) |
| Merge Sort | price and rating indexes | O(n log n) |
| Binary Search | price range | O(log n) |
| Max Heap | best sellers, ranking | O(log n) per push/pop |
| Graph | "You may like this" | bounded neighbour walk |

**Rules and assumptions**
- The no-built-in rule covers the Python backend, where all business logic lives. The JavaScript only displays results and uses normal browser APIs (including a few text methods).
- Allowed primitives: `ord`, `chr`, `isinstance`, `open`; `csv`, `sqlite3`/`psycopg2`, `http.server`, `os`, `sys`, `time`, `threading`; `hashlib` and `secrets` for password and token security.
- The dataset has no stock column: each product starts with a demo stock of 5–100.
- The dataset has no sales column: popularity = `rating_count*3 + comment_count + liked_count + 50*units sold here`.
- Shop type (first match wins): official shop → `official`; overseas place name → `overseas`; Taiwan place name → `local`; otherwise `other`.
- Prices are in the dataset currency (TWD). Items are charged at `price_min`; shipping is the highest fee per shop.
- Undo history is kept in memory and resets on restart or checkout.
- Run one server process. Before any public deployment, change the admin password and put the app behind HTTPS.

## 3. Localhost Setup Guide

Needs Python 3.9+. Run every command inside `la_shopeace/`. On Windows use `python`; on macOS/Linux use `python3`.

**1. Get the data.** Download from Kaggle: <https://www.kaggle.com/datasets/rebrowser/shopee-dataset> (free for research and non-commercial use with attribution to Rebrowser). Put your `shopee_cleaned.csv` in `la_shopeace/`. If you only have the raw Kaggle CSV files, unzip them into a folder and pass that folder to `--csv`.

**2. Create the SQLite database and load the CSV**

```bash
python3 init_db.py --csv shopee_cleaned.csv --db shopeace.db --reset
```

`--reset` deletes all existing tables (users and orders too). Raw prices (×100000) are detected automatically; force it with `--price-divisor 1` or `--price-divisor 100000`.

**3. Start the server**

```bash
python3 server.py
```

Open <http://127.0.0.1:8000> (shop: click **Register** first) and <http://127.0.0.1:8000/admin>.

**4. Tests and rule check (optional)**

```bash
python3 -m unittest discover -s tests
python3 tools/check_rules.py
```

**PostgreSQL on Neon (online)**

1. Create a project at <https://neon.tech> and copy its connection string.
2. Install the driver: `pip install -r requirements.txt`
3. Set the variable, load once, then run:

```bash
# macOS / Linux
export DATABASE_URL="postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
# Windows PowerShell
$env:DATABASE_URL="postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"

python3 init_db.py --csv shopee_cleaned.csv --reset
python3 server.py
```

On a hosting service also set `HOST=0.0.0.0` and `PORT`. Loading full descriptions uses a noticeable part of a free Neon plan's storage; check your quota. Never commit the connection string.


http://127.0.0.1:8000/admin for admin login.