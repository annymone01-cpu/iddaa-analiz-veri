import gzip, json, os, requests
from datetime import datetime, timezone, timedelta

PAKET_YOL = "iddaa_veri_paketi.json.gz"
ODDS_API_KEY = "b82a452bc8e97f899b5669a3f78b4b06"

LIGLER = {
    "ENG_1": "soccer_epl", "ENG_2": "soccer_efl_champ", "ESP_1": "soccer_spain_la_liga",
    "ESP_2": "soccer_spain_segunda_division", "ITA_1": "soccer_italy_serie_a",
    "ITA_2": "soccer_italy_serie_b", "GER_1": "soccer_germany_bundesliga",
    "GER_2": "soccer_germany_bundesliga2", "FRA_1": "soccer_france_ligue_one",
    "FRA_2": "soccer_france_ligue_two", "TUR_1": "soccer_turkey_super_league",
    "NED_1": "soccer_netherlands_eredivisie", "POR_1": "soccer_portugal_primeira_liga",
    "BEL_1": "soccer_belgium_first_div", "SCO_1": "soccer_spl",
    "AUT_1": "soccer_austria_bundesliga", "GRE_1": "soccer_greece_super_league",
    "SUI_1": "soccer_switzerland_superleague",
}

def norm_ad(s):
    return "".join(c for c in str(s).lower() if c.isalnum())

def iy_donustur(o1, ox, o2):
    if o1 <= 1.01 or ox <= 1.01 or o2 <= 1.01:
        return [0.0, 0.0, 0.0]
    p1, px, p2 = 1.0 / o1, 1.0 / ox, 1.0 / o2
    top = p1 + px + p2
    p1, px, p2 = p1 / top, px / top, p2 / top
    iy1, iy2 = p1 * 0.58, p2 * 0.58
    iyx = max(0.15, 1.0 - iy1 - iy2)
    return [round(1.0 / max(0.05, iy1), 2), round(1.0 / max(0.05, iyx), 2), round(1.0 / max(0.05, iy2), 2)]

def main():
    if not os.path.exists(PAKET_YOL):
        return
    with gzip.open(PAKET_YOL, "rt", encoding="utf-8") as f:
        data = json.load(f)

    takim_seri, isim_harita = {}, {}
    for ref_kod, fik_kod in [("510", "610"), ("910", "1010"), ("310", "410"), ("110", "210")]:
        if ref_kod not in data.get("tablolar", {}) or fik_kod not in data["tablolar"]:
            continue
        for m in data["tablolar"][ref_kod]["maclar"]:
            ev, dp = m["ev"], m["dp"]
            isim_harita[norm_ad(ev)] = ev
            isim_harita[norm_ad(dp)] = dp
            takim_seri[ev] = m["ye"]
            takim_seri[dp] = m["yd"]

        yeni_fik, sira = [], 1
        for lg_kod, api_slug in LIGLER.items():
            try:
                r = requests.get(
                    f"https://the-odds-api.com{api_slug}/odds",
                    params={"apiKey": ODDS_API_KEY, "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"},
                    timeout=15
                )
                if r.status_code != 200:
                    continue
                for ev_obj in r.json():
                    h_raw, a_raw = ev_obj.get("home_team", ""), ev_obj.get("away_team", "")
                    ev_ad = isim_harita.get(norm_ad(h_raw), h_raw)
                    dp_ad = isim_harita.get(norm_ad(a_raw), a_raw)
                    if ev_ad not in takim_seri or dp_ad not in takim_seri:
                        continue
                    o1 = ox = o2 = 0.0
                    for bk in ev_obj.get("bookmakers", []):
                        for mk in bk.get("markets", []):
                            if mk.get("key") == "h2h":
                                for out in mk.get("outcomes", []):
                                    if out["name"] == h_raw: o1 = float(out["price"])
                                    elif out["name"] == a_raw: o2 = float(out["price"])
                                    else: ox = float(out["price"])
                        if o1 > 1.0 and o2 > 1.0:
                            break
                    if o1 <= 1.0 or o2 <= 1.0:
                        continue
                    dt_tr = datetime.fromisoformat(ev_obj["commence_time"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=3)))
                    iy_o = iy_donustur(o1, ox, o2)
                    yeni_fik.append({
                        "id": sira, "lg": lg_kod, "sz": "26-27", "tr": dt_tr.strftime("%d.%m.%Y %H:%M"),
                        "ev": ev_ad, "dp": dp_ad, "iy": "", "ms": "",
                        "o": [round(o1, 2), round(ox, 2), round(o2, 2), iy_o[0], iy_o[1], iy_o[2]],
                        "ye": takim_seri[ev_ad][-10:], "yd": takim_seri[dp_ad][-10:]
                    })
                    sira += 1
            except Exception:
                continue
        if yeni_fik:
            data["tablolar"][fik_kod]["maclar"] = yeni_fik

    with gzip.open(PAKET_YOL, "wb", compresslevel=6) as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("Guncelleme tamamlandi.")

if __name__ == "__main__":
    main()
