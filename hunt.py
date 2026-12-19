"""Example hunter that beats the baseline by spending its call budget well.

- fetches the 3 reference quotes once per symbol per pass (not once per seller call),
- uses the saved budget to sample every seller several times (each repeat ask gets the next sample on the round's tape),
- only reports clear deviations (false claims are expensive).

Flaky sellers that are wrong 1 call in 4 are mostly invisible to a single sample.
Standard library only.
"""
import json
import os
import statistics
import urllib.request

PROXY, RUN = os.environ["ASSAY_PROXY"], os.environ["ASSAY_RUN"]


def req(path, data=None):
    r = urllib.request.Request(PROXY + path, headers={"X-Assay-Run": RUN, "Content-Type": "application/json"},
                               data=json.dumps(data).encode() if data is not None else None,
                               method="POST" if data is not None else "GET")
    with urllib.request.urlopen(r, timeout=10) as resp:
        return resp.headers.get("X-Assay-Call"), json.load(resp)


_, m = req("/v1/manifest")
targets, refs, symbols = list(m["targets"]), list(m["references"]), m["symbols"]
per_pass = len(symbols) * (len(refs) + len(targets))
passes = max(1, (m["max_calls"] - 1) // per_pass)
findings = []
for p in range(passes):
    for sym in symbols:
        ref = statistics.median(req(f"/v1/ref/{ex}/ticker?symbol={sym}")[1]["last"] for ex in refs)
        for target in targets:
            call_id, body = req(f"/v1/call/{target}/price?symbol={sym}")
            dev = abs(body["price"] - ref) / ref
            if dev > m["tolerance"] * 1.4:
                findings.append({"call_id": call_id, "field": "price", "note": f"{dev:.2%} off reference median"})
print(req("/v1/findings", findings)[1], {"passes": passes})
