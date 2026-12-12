#!/usr/bin/env python3
"""
Weekly polite tariff verifier & updater for E-Nav's public tariffs.json.
Checks public GoingElectric overview table for updated top German/DACH DC prices,
applies strict sanity bounds (0.15..1.50 EUR/kWh), and never overwrites valid
existing values if a page is unreachable or changes layout.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARIFFS_PATH = ROOT / "tariffs.json"
GOINGELECTRIC_URL = "https://www.goingelectric.de/stromtankstellen/anbieter/"

# Mapping from normalized GoingElectric tariff display titles to E-Nav tariff IDs
TITLE_TO_TARIFF_ID = {
    "enbw mobility+ ladetarif s": ("enbw_s", "enbw"),
    "enbw mobility+ ladetarif m": ("enbw_m", "enbw"),
    "enbw mobility+ ladetarif l": ("enbw_l", "enbw"),
    "enbw mobility+ vorteils-tarif": ("enbw_vorteil", "enbw"),
    "maingau autostrom": ("maingau", None),
    "maingau autostrom (energiekunde)": ("maingau_energie", None),
    "ewe go app / ladetarif": ("ewe_go", "ewe_go"),
    "shell recharge basic": ("shell_card", "shell"),
    "lidl plus app": ("lidl_kaufland", "lidl_kaufland"),
    "kaufland app": ("kaufland_app", "kaufland"),
    "vattenfall incharge": ("vattenfall_incharge", "vattenfall"),
    "eins e-mobil ladekarte + app": ("eins_emobil", "eins_energie"),
    "bs|energy löwenladen": ("bs_energy_loewenladen", "bs_energy"),
    "wsw strom emobil": ("wsw_strom_emobil", "wsw_wuppertal"),
    "evn strom-tankkarte / autoladen app": ("evn_autoladen", "evn"),
}

EUR_RE = re.compile(r"(\d+)[.,](\d{2})\s*€")


def parse_eur(cell: str) -> float | None:
    m = EUR_RE.search(cell)
    if not m:
        return None
    val = round(float(f"{m.group(1)}.{m.group(2)}"), 2)
    return val


def strip_tags(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_goingelectric_html() -> str | None:
    req = urllib.request.Request(
        GOINGELECTRIC_URL,
        headers={
            "User-Agent": "ENav-TariffSync/1.0 (+https://github.com/davecarters2013/e-nav-tariffs)",
            "Accept-Language": "de-DE,de;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                print(f"WARN: GoingElectric returned HTTP {resp.status}", file=sys.stderr)
                return None
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"WARN: GoingElectric fetch skipped ({exc})", file=sys.stderr)
        return None


def main() -> int:
    data = json.loads(TARIFFS_PATH.read_text(encoding="utf-8"))
    tariffs = data.get("tariffs", {})
    overrides = data.get("tariffOperatorOverrides", {})
    ad_hoc = data.get("operatorAdHocPrices", {})

    raw_html = fetch_goingelectric_html()
    changes = 0

    if raw_html:
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", raw_html, flags=re.S | re.I)
        for row in rows:
            cells = [strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S | re.I)]
            if len(cells) < 7:
                continue
            title_cell = cells[0].lower()
            matched = None
            for needle, target in TITLE_TO_TARIFF_ID.items():
                if needle in title_cell:
                    # Prefer exact longest needle match (e.g. Energiekunde vs base Maingau)
                    if matched is None or len(needle) > len(matched[0]):
                        matched = (needle, target)
            if not matched:
                continue

            _, (tariff_id, home_op) = matched
            if tariff_id not in tariffs:
                continue

            monthly = parse_eur(cells[2])
            dc_own = parse_eur(cells[4])
            dc_roaming = parse_eur(cells[6])

            entry = tariffs[tariff_id]
            if monthly is not None and 0.0 <= monthly <= 49.99 and entry.get("monthlyFeeEur") != monthly:
                entry["monthlyFeeEur"] = monthly
                changes += 1
            if dc_own is not None and 0.15 <= dc_own <= 1.50 and entry.get("dcOwnEurPerKwh") != dc_own:
                entry["dcOwnEurPerKwh"] = dc_own
                changes += 1
                if home_op:
                    overrides[f"{tariff_id}:{home_op}"] = dc_own
                    if tariff_id in ("enbw_s", "shell_card", "ewe_go"):
                        ad_hoc[home_op] = dc_own
            if dc_roaming is not None and 0.15 <= dc_roaming <= 1.50 and entry.get("dcRoamingEurPerKwh") != dc_roaming:
                entry["dcRoamingEurPerKwh"] = dc_roaming
                changes += 1

    # Always validate structure before writing
    assert data.get("schemaVersion") == 1
    assert len(tariffs) >= 60
    assert len(ad_hoc) >= 100

    if changes > 0:
        data["updatedAt"] = dt.date.today().isoformat()
        TARIFFS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated tariffs.json with {changes} price/fee changes ({data['updatedAt']}).")
    else:
        print(f"No tariff price changes detected (current updatedAt={data.get('updatedAt')}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
