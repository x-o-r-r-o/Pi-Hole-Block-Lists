#!/usr/bin/env python3
"""Find the server names used by the apps in apps/*.json.

Each apps/<name>.json maps an app to its official root domains (researched from the
apps' store listings). For every domain this asks the public Certificate Transparency
logs (crt.sh, Cert Spotter as backup) for all server names issued under it and writes
data/<name>.txt, which build.py uses as a source for <name>.txt.

crt.sh is slow and often refuses a request, so a run has a time limit. All apps share one
queue: domains never checked, or checked longest ago, go first, and a failed lookup goes to
the back of the queue. data/last-checked.json remembers when each domain was last checked;
a domain is due again after a week. Names found before are always kept.

Only names under the listed root domains are kept, so shared services (CDNs,
Google, Facebook...) are never added. Usage: python3 scripts/discover_apps.py
"""
import collections
import datetime
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9_-]{1,63}(?:\.(?!-)[a-z0-9_-]{1,63})+$")
MINUTES = float(os.environ.get("DISCOVERY_MINUTES", "30"))  # start no new lookups after this
RECHECK_DAYS = 7
WORKERS = 3
TRIES = 6  # crt.sh attempts per domain and run; most refusals pass on a later try
RETRY_WAIT = 30  # seconds before a failed domain may be tried again


def ipv4_first(*args, **kwargs):
    """Like socket.getaddrinfo. crt.sh's IPv6 address can hang for a minute before IPv4 is tried."""
    return sorted(_getaddrinfo(*args, **kwargs), key=lambda a: a[0] != socket.AF_INET)


_getaddrinfo = socket.getaddrinfo


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Pi-Hole-Block-Lists discovery"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def keep(domain, raw_names):
    names = set()
    for name in raw_names:
        name = name.strip().lower().lstrip("*.").rstrip(".")
        if (name == domain or name.endswith("." + domain)) and NAME_RE.match(name):
            names.add(name)
    return names


def crt_names(domain):
    certs = get_json("https://crt.sh/?q=%s&output=json" % urllib.parse.quote("%." + domain))
    return keep(domain, (n for cert in certs for n in cert.get("name_value", "").split("\n")))


class CertSpotter:
    """Backup source (newer certificates only). Free use is limited to a few lookups an hour."""

    def __init__(self):
        self.limited = False

    def names(self, domain):
        names, after = set(), None
        for _ in range(10):
            if self.limited:
                raise RuntimeError("crt.sh failed, Cert Spotter limit reached")
            url = ("https://api.certspotter.com/v1/issuances?domain=%s&include_subdomains=true&expand=dns_names"
                   % urllib.parse.quote(domain)) + ("&after=%s" % after if after else "")
            try:
                page = get_json(url)
            except urllib.error.HTTPError as e:
                self.limited = self.limited or e.code == 429
                raise
            if not page:
                break
            names |= keep(domain, (n for cert in page for n in cert.get("dns_names", [])))
            after = page[-1]["id"]
        return names


def due_domains(domains, checked, today):
    """Domains to look up now: never checked first, then the ones checked longest ago."""
    limit = (today - datetime.timedelta(days=RECHECK_DAYS)).isoformat()
    return sorted((d for d in domains if checked.get(d, "") <= limit), key=lambda d: (checked.get(d, ""), d))


def look_up(domains, primary, backup, deadline, retry_wait=RETRY_WAIT):
    """Look up domains in order until done or out of time. Returns ({domain: names}, {domain: error})."""
    queue = collections.deque((d, 1, 0) for d in domains)  # domain, attempt, not before
    found, errors, reasons, lock = {}, {}, collections.Counter(), threading.Lock()

    def worker():
        while time.time() < deadline:
            with lock:
                if not queue:
                    return
                domain, attempt, not_before = queue.popleft()
            time.sleep(max(0, min(not_before, deadline) - time.time()))
            try:
                names = primary(domain) if attempt <= TRIES else backup(domain)
            except Exception as e:  # noqa: BLE001 - these services are often busy
                with lock:
                    errors[domain] = str(e)
                    reasons[str(e)] += 1
                    if attempt <= TRIES:
                        queue.append((domain, attempt + 1, time.time() + retry_wait))
                    else:
                        print("  FAIL %-28s %s" % (domain, e), flush=True)
                continue
            with lock:
                errors.pop(domain, None)
                found[domain] = names
                print("  ok   %-28s %6d names" % (domain, len(names)), flush=True)

    threads = [threading.Thread(target=worker) for _ in range(WORKERS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if reasons:
        print("failed attempts: " + ", ".join("%dx %s" % (n, r) for r, n in reasons.most_common(6)))
    return found, errors


def previous_names(out):
    if not out.exists():
        return set()
    return {l.strip() for l in out.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}


def write_names(out, source, apps, found, today):
    """Write one data file: each app's root domains, the names found before and the new ones."""
    old = previous_names(out)
    lines = [
        "# App servers discovered from Certificate Transparency logs.",
        "# Generated by scripts/discover_apps.py from apps/%s. Do not edit by hand." % source,
        "# Last discovery: %s" % today.isoformat(),
    ]
    for app, meta in apps.items():
        names = set(meta["domains"])
        for d in meta["domains"]:
            names |= found.get(d, set()) | {n for n in old if n.endswith("." + d)}
        lines += ["", "# %s" % app] + sorted(names)
    new = "\n".join(lines) + "\n"

    def strip(text):
        return [l for l in text.splitlines() if not l.startswith("# Last discovery")]
    if not out.exists() or strip(out.read_text(encoding="utf-8")) != strip(new):
        out.write_text(new, encoding="utf-8")


def main():
    socket.getaddrinfo = ipv4_first
    deadline = time.time() + 60 * MINUTES
    today = datetime.datetime.now(datetime.timezone.utc).date()
    files = {f: json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "apps").glob("*.json"))}
    domains = {d for apps in files.values() for meta in apps.values() for d in meta["domains"]}
    state = ROOT / "data" / "last-checked.json"
    checked = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    due = due_domains(domains, checked, today)
    print("%d app domains, %d due for a check" % (len(domains), len(due)), flush=True)

    found, errors = look_up(due, crt_names, CertSpotter().names, deadline)

    (ROOT / "data").mkdir(exist_ok=True)
    for f, apps in files.items():
        write_names(ROOT / "data" / (f.stem + ".txt"), f.name, apps, found, today)
    checked = {d: day for d, day in checked.items() if d in domains}  # forget removed domains
    checked.update(dict.fromkeys(found, today.isoformat()))
    state.write_text(json.dumps(checked, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    left = [d for d in due if d not in found]
    print("%d checked, %d left for the next run%s" % (len(found), len(left), ": " + ", ".join(left) if left else ""))
    if due and not found:
        sys.exit("every lookup failed, last error: %s" % (list(errors.values()) or ["out of time"])[-1])


if __name__ == "__main__":
    main()
