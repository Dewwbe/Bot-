"""Print the exchange rate as JSON: python src/fx_rate.py EUR USD 2026-12-01"""
import json
import sys
import time
import urllib.request

URL = "https://api.frankfurter.app/{date}?from={base}&to={quote}"


def get_rate(base, quote, date="latest", retries=2):
    if base == quote:
        return {"rate": 1.0, "rate_date": date}
    for attempt in range(retries + 1):
        try:
            url = URL.format(date=date, base=base, quote=quote)
            request = urllib.request.Request(url, headers={"User-Agent": "invoice-bot"})
            with urllib.request.urlopen(request, timeout=10) as response:
                body = json.load(response)
            return {"rate": body["rates"][quote], "rate_date": body["date"]}
        except OSError:
            if attempt == retries:
                raise
            time.sleep(2)


if __name__ == "__main__":
    print(json.dumps(get_rate(*sys.argv[1:4])))
