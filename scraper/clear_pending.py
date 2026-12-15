"""Manually extract a batch of pending discoveries across sources."""
import sys
import time
from collections import defaultdict

from .rss_discovery import SupabaseRest, TABLE
from .scrape_pending import MANUAL_SOURCE_ADAPTERS, main as scrape_source


MAX_RECORDS = 2000
PAGE_SIZE = 500
TIME_BUDGET_SECONDS = 330 * 60


def main() -> int:
    deadline = time.monotonic() + TIME_BUDGET_SECONDS
    supabase = None
    try:
        supabase = SupabaseRest()
        records = []
        while len(records) < MAX_RECORDS:
            page = supabase.request(
                "GET",
                TABLE,
                params={
                    "select": "id,source,discovered_url,normalized_url,attempts,discovery_method",
                    "processing_status": "eq.pending",
                    "order": "discovered_at.asc,id.asc",
                    "limit": str(min(PAGE_SIZE, MAX_RECORDS - len(records))),
                    "offset": str(len(records)),
                },
            )
            if not page:
                break
            records.extend(page)
    except Exception as error:
        print(f"Could not select pending discoveries: {error}", file=sys.stderr)
        return 1
    finally:
        if supabase is not None:
            supabase.session.close()

    if not records:
        print("No pending discoveries to process.")
        return 0

    by_source = defaultdict(list)
    for record in records:
        by_source[record["source"]].append(record)

    failed = False
    for source, source_records in by_source.items():
        if time.monotonic() >= deadline:
            print("Time budget reached; remaining records are still pending.")
            break
        if source not in MANUAL_SOURCE_ADAPTERS:
            print(
                f"No adapter for source {source!r}; "
                f"{len(source_records)} pending records were not processed.",
                file=sys.stderr,
            )
            failed = True
            continue
        print(f"Processing {len(source_records)} pending {source} records.")
        if scrape_source(source, source_records, deadline):
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
