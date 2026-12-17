"""clearcaption-hotels: Google Hotels prices from Python, for your dates, with every booking site.

Runs on Apify (Google Hotels Scraper by ClearCaption): no browser, no proxies, no captcha.

    pip install clearcaption-hotels
    export APIFY_TOKEN=...                # free account: https://console.apify.com/sign-up
    from clearcaption_hotels import search, hotels
    search("Barcelona", "2027-02-05", nights=3, currency="EUR", max_hotels=50)
    hotels(["Hotel Swing Krakow"], "2027-02-05", nights=2)         # with the price on every booking site
    run({"locations": ["Rome"], "checkInDaysFromToday": 30, "nights": 2})      # any input of the actor

Billed by Apify per result; a hotel without a price is free.
"""
import json
import os
import sys
import time

import requests

ACTOR = os.environ.get("CLEARCAPTION_HOTELS_ACTOR", "clearcaption~google-hotels-scraper")
API = "https://api.apify.com/v2"


class ScrapeError(Exception):
    """The run failed (bad input, Google did not answer); the message says why. Partial rows are kept in .items."""

    def __init__(self, msg, items=None):
        super().__init__(msg)
        self.items = items or []


def run(actor_input, token=None, poll=5, timeout=3600):
    """Low level: any input of the actor (README) -> list of row dicts."""
    token = token or os.environ["APIFY_TOKEN"]
    h = {"Authorization": f"Bearer {token}"}
    r = requests.post(f"{API}/acts/{ACTOR}/runs", headers=h, json=actor_input, timeout=60)
    r.raise_for_status()
    rid, t0 = r.json()["data"]["id"], time.time()
    while True:
        st = requests.get(f"{API}/actor-runs/{rid}", headers=h, timeout=60).json()["data"]
        if st["status"] not in ("READY", "RUNNING"):
            break
        if time.time() - t0 > timeout:
            raise ScrapeError(f"run {rid} still running after {timeout}s")
        time.sleep(poll)
    items, off = [], 0
    while True:
        page = requests.get(f"{API}/datasets/{st['defaultDatasetId']}/items", headers=h,
                            params={"offset": off, "limit": 1000, "clean": "true"}, timeout=120).json()
        items += page
        if len(page) < 1000:
            break
        off += 1000
    if st["status"] != "SUCCEEDED":
        raise ScrapeError(f"{st['status']}: {st.get('statusMessage') or ''}".strip(), items)
    return items


def _dates(check_in, nights, check_out):
    """check_in: "2027-02-05", a date, or a number of days from today."""
    d = {"checkInDaysFromToday": check_in} if isinstance(check_in, int) else {"checkInDate": str(check_in)}
    d.update({"checkOutDate": str(check_out)} if check_out else {"nights": nights})
    return d


def search(locations, check_in=30, nights=2, check_out=None, max_hotels=20, currency="USD", token=None, **filters):
    """Hotels with prices in a city, area or near a landmark. filters: any actor field: minStars=4, includeBookingPrices=True, ..."""
    locs = [locations] if isinstance(locations, str) else list(locations)
    return run({"locations": locs, **_dates(check_in, nights, check_out), "maxHotelsPerLocation": max_hotels, "currency": currency,
                **{k: v for k, v in filters.items() if v is not None}}, token)


def hotels(names, check_in=30, nights=2, check_out=None, currency="USD", booking_prices=True, token=None, **filters):
    """Specific hotels by name (add the city) with the price on every booking site. By link or ID: run({"hotels": [...]})."""
    ns = [names] if isinstance(names, str) else list(names)
    return run({"hotelNames": ns, **_dates(check_in, nights, check_out), "currency": currency, "includeBookingPrices": booking_prices,
                **{k: v for k, v in filters.items() if v is not None}}, token)


def main(argv=None):
    """CLI (JSON lines): clearcaption-hotels search Barcelona --check-in 2027-02-05 --nights 3 | hotel "Hotel Swing Krakow" | run '{...}'"""
    import argparse
    p = argparse.ArgumentParser(prog="clearcaption-hotels", description=__doc__.split("\n")[0])
    p.add_argument("mode", choices=["search", "hotel", "run"])
    p.add_argument("target", nargs="+")
    p.add_argument("--check-in", default=30, help="date (2027-02-05) or number of days from today")
    p.add_argument("--nights", type=int, default=2)
    p.add_argument("--currency", default="USD")
    p.add_argument("-n", "--max-hotels", type=int, default=20)
    p.add_argument("--booking-prices", action="store_true", help="search: also the price on every booking site")
    a = p.parse_args(argv)
    ci = int(a.check_in) if str(a.check_in).isdigit() else a.check_in
    try:
        if a.mode == "run":
            rows = run(json.loads(a.target[0]))
        elif a.mode == "search":
            rows = search(a.target, ci, a.nights, max_hotels=a.max_hotels, currency=a.currency, includeBookingPrices=a.booking_prices)
        else:
            rows = hotels(a.target, ci, a.nights, currency=a.currency)
    except ScrapeError as e:
        rows = e.items
        print(f"error: {e}", file=sys.stderr)
    for t in rows:
        print(json.dumps(t, ensure_ascii=False))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
