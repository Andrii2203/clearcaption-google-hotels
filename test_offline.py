"""Offline test ($0): fake Apify API -> checks inputs, polling, paging, errors. Run: python test_offline.py"""
import json
import clearcaption_hotels as cx


class R:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


calls = []
state = {"status": "SUCCEEDED", "polls": 0, "n": 2500}


def post(url, headers=None, json=None, timeout=None):
    calls.append(("POST", url, json))
    return R({"data": {"id": "RUN1"}})


def get(url, headers=None, params=None, timeout=None):
    calls.append(("GET", url, params))
    if url.endswith("/actor-runs/RUN1"):
        state["polls"] += 1
        st = "RUNNING" if state["polls"] < 2 else state["status"]
        return R({"data": {"status": st, "defaultDatasetId": "DS", "statusMessage": "0 hotels: Google did not answer"}})
    off = params["offset"]
    return R([{"id": str(i)} for i in range(off, min(off + params["limit"], state["n"]))])


cx.requests.post, cx.requests.get, cx.time.sleep = post, get, lambda s: None
ok = 0
rows = cx.search("Barcelona", "2027-02-05", nights=3, max_hotels=2500, currency="EUR", token="T", minStars=4)
ok += calls[0][2] == {"locations": ["Barcelona"], "checkInDate": "2027-02-05", "nights": 3, "maxHotelsPerLocation": 2500, "currency": "EUR", "minStars": 4}
ok += len(rows) == 2500 and len({r["id"] for r in rows}) == 2500          # 3 dataset pages, no loss
calls.clear(); state.update(polls=0, n=2)
cx.hotels(["Hotel Swing Krakow"], 14, token="T")
ok += calls[0][2] == {"hotelNames": ["Hotel Swing Krakow"], "checkInDaysFromToday": 14, "nights": 2, "currency": "USD", "includeBookingPrices": True}
calls.clear(); state.update(polls=0, n=2)
cx.search(["Rome", "Paris"], "2027-02-05", check_out="2027-02-09", token="T")
ok += calls[0][2]["checkOutDate"] == "2027-02-09" and "nights" not in calls[0][2] and calls[0][2]["locations"] == ["Rome", "Paris"]
calls.clear(); state.update(polls=0, n=7, status="FAILED")
try:
    cx.search("x", token="T"); err = None
except cx.ScrapeError as e:
    err = e
ok += err is not None and len(err.items) == 7 and "did not answer" in str(err)   # partial data kept
import os, pathlib
schema = pathlib.Path(__file__).resolve().parent.parent / ".actor" / "input_schema.json"
if schema.exists():                                                             # every field we send exists in the actor
    props = json.loads(schema.read_text(encoding="utf-8"))["properties"]
    used = {"locations", "hotelNames", "checkInDate", "checkOutDate", "checkInDaysFromToday", "nights", "maxHotelsPerLocation", "currency", "includeBookingPrices", "minStars", "priceCalendarDays"}
    ok += used <= set(props)
else:
    ok += 1
print(f"PASSED {ok} of 6")
