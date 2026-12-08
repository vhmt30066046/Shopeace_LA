"""Create the tables and load the CSV.

    python init_db.py --csv shopee_cleaned.csv [--db shopeace.db] [--reset]
                      [--price-divisor 1]

If the environment variable DATABASE_URL is set, PostgreSQL is used instead.
"""
import sys

from data.catalog_loader import load_csv
from data.database import Database
from dsa.number_tools import int_to_text, parse_number


def say(text):
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def main():
    csv_path = "shopee_cleaned.csv"
    db_path = "shopeace.db"
    reset = False
    divisor = None
    option = ""
    skip_program_name = True
    for argument in sys.argv:
        if skip_program_name:
            skip_program_name = False
        elif option == "--csv":
            csv_path, option = argument, ""
        elif option == "--db":
            db_path, option = argument, ""
        elif option == "--price-divisor":
            divisor, option = parse_number(argument), ""
        elif argument == "--reset":
            reset = True
        elif argument == "--csv" or argument == "--db" or argument == "--price-divisor":
            option = argument
        else:
            say("Unknown option: " + argument)
            return 1

    database = Database(db_path)
    say("Database: " + database.describe())
    if reset:
        database.drop_schema()
    database.create_schema()
    if database.one("SELECT item_id FROM products LIMIT 1") is not None:
        say("Products are already loaded. Use --reset to wipe everything and reload.")
        return 0

    try:
        loaded, skipped, used = load_csv(
            database, csv_path, divisor,
            lambda count: say("  " + int_to_text(count) + " rows..."))
    except (ValueError, OSError) as error:
        sys.stderr.write("Load failed: %s\n" % error)
        return 1
    summary = "Loaded " + int_to_text(loaded) + " products, skipped " + int_to_text(skipped)
    say(summary + " (duplicates or no id/title).")
    if used == 1:
        say("Prices were used as written in the file.")
    else:
        say("Raw Kaggle prices detected: divided by 100000.")
    database.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
