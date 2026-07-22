# -*- coding: utf-8 -*-
"""Instagram yayin motoru — GitHub Actions icinde calisir.

Her calistirmada TEK TUR atar: token'i olan her hesap icin sirada bekleyen
bir fotografi yayinlar. Hangi hesabin nerede kaldigi durum.json'da tutulur
ve tur sonunda repoya geri commit edilir.

Ortam degiskenleri:
  IG_TOKENS  -> {"slug": {"token": "...", "ig_user_id": "...", "kullanici": "..."}}
  KURU       -> "1" ise hicbir sey yayinlanmaz, sadece ne yapilacagi yazilir

Instagram Content Publishing akisi:
  POST /me/media          -> konteyner olustur
  GET  /{id}?status_code  -> FINISHED olmasini bekle
  POST /me/media_publish  -> yayinla
"""
import datetime as dt
import json
import os
import random
import sys
import time
from pathlib import Path

import requests

KOK = Path(__file__).parent
API = "https://graph.instagram.com/v23.0"
RAW = os.getenv("RAW_KOK", "")  # orn. https://raw.githubusercontent.com/kullanici/repo/main
KURU = os.getenv("KURU", "") == "1"

# Hesaplar arasi bekleme (saniye). Hepsi ayni anda atmasin diye.
GECIKME_MIN, GECIKME_MAX = 15, 45

# Bir hesabin iki gonderisi arasindaki EN AZ sure (dakika).
# GitHub cron'u garanti etmedigi icin zamanlama buna gore yapiliyor:
# workflow sik tetiklenir, gercek araligi bu esik belirler. Boylece
# atlanan tetiklemeler bir sonrakinde telafi edilir.
ARALIK_DK = int(os.getenv("ARALIK_DK", "60"))


def yukle(ad, varsayilan):
    p = KOK / ad
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return varsayilan


def cagir(yontem, yol, token, **params):
    params["access_token"] = token
    url = f"{API}{yol}"
    r = (requests.post(url, data=params, timeout=90) if yontem == "POST"
         else requests.get(url, params=params, timeout=90))
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"ham": r.text[:300]}


def altyazi(uni_adi, dosya):
    """Fotografin kategorisine gore altyazi uret."""
    if "dis-cephe" in dosya:
        govde = f"{uni_adi} kampüsü."
    elif "ic-mekan" in dosya:
        govde = f"{uni_adi} — kampüsten bir kare."
    else:
        govde = f"{uni_adi}'nde kampüs yaşamı."
    etiket = "#üniversite #kampüs #üniversiteadayı #tercihdönemi"
    return f"{govde}\n\n{etiket}"


def yayinla_tek(slug, bilgi, token_bilgi, durum):
    """Bir hesap icin siradaki fotografi yayinla."""
    yayinlanan = durum.get(slug, {}).get("yayinlanan", [])
    kalan = [f for f in bilgi["fotograflar"] if f not in yayinlanan]
    if not kalan:
        print(f"  [{slug}] tum fotograflar yayinlandi ({len(yayinlanan)}/{len(bilgi['fotograflar'])})")
        return None

    # Aralik kontrolu — cron ne siklikta tetiklenirse tetiklensin,
    # bir hesap ARALIK_DK dakikadan sik gonderi atmaz.
    son = durum.get(slug, {}).get("son_yayin")
    if son:
        gecen = (dt.datetime.now(dt.timezone.utc)
                 - dt.datetime.fromisoformat(son)).total_seconds() / 60
        if gecen < ARALIK_DK:
            print(f"  [{slug}] son gonderiden {gecen:.0f} dk gecti "
                  f"({ARALIK_DK} dk bekleniyor) — atlandi")
            return None

    dosya = kalan[0]
    url = f"{RAW}/fotograflar/{slug}/{dosya}"
    cap = altyazi(bilgi["universite"], dosya)
    token = token_bilgi["token"]

    print(f"  [{slug}] {dosya}  ({len(yayinlanan) + 1}/{len(bilgi['fotograflar'])})")
    print(f"          {url}")

    if KURU:
        print("          KURU CALISMA — yayinlanmadi")
        return None

    # kota kontrolu
    kod, g = cagir("GET", "/me/content_publishing_limit", token, fields="config,quota_usage")
    if kod == 200 and g.get("data"):
        d = g["data"][0]
        kul = d.get("quota_usage", 0)
        top = (d.get("config") or {}).get("quota_total", 100)
        if kul >= top - 1:
            print(f"          KOTA DOLU ({kul}/{top}) — atlandi")
            return None

    # 1) konteyner
    kod, g = cagir("POST", "/me/media", token, image_url=url, caption=cap)
    if kod != 200 or "id" not in g:
        print(f"          HATA konteyner ({kod}): {str(g)[:250]}")
        return None
    kid = g["id"]

    # 2) islenmesini bekle
    for _ in range(30):
        kod, g = cagir("GET", f"/{kid}", token, fields="status_code")
        if g.get("status_code") == "FINISHED":
            break
        if g.get("status_code") == "ERROR":
            print(f"          HATA isleme: {g}")
            return None
        time.sleep(4)
    else:
        print("          HATA: konteyner FINISHED olmadi")
        return None

    # 3) yayinla
    kod, g = cagir("POST", "/me/media_publish", token, creation_id=kid)
    if kod != 200 or "id" not in g:
        print(f"          HATA yayin ({kod}): {str(g)[:250]}")
        return None

    print(f"          YAYINLANDI — id {g['id']}")
    return dosya


def main():
    if not RAW:
        print("HATA: RAW_KOK ortam degiskeni yok.")
        return 1

    katalog = yukle("katalog.json", {})
    durum = yukle("durum.json", {})
    try:
        tokenlar = json.loads(os.environ["IG_TOKENS"])
    except KeyError:
        print("HATA: IG_TOKENS secret'i tanimli degil.")
        return 1

    aktif = [s for s in katalog if s in tokenlar]
    print(f"Tur basliyor — {len(aktif)} aktif hesap\n")

    degisti = False
    for i, slug in enumerate(aktif):
        sonuc = yayinla_tek(slug, katalog[slug], tokenlar[slug], durum)
        if sonuc:
            k = durum.setdefault(slug, {})
            k.setdefault("yayinlanan", []).append(sonuc)
            k["son_yayin"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            degisti = True
        # son hesaptan sonra bekleme
        if i < len(aktif) - 1 and not KURU:
            bekle = random.randint(GECIKME_MIN, GECIKME_MAX)
            print(f"          ...{bekle}s bekleniyor\n")
            time.sleep(bekle)

    if degisti:
        (KOK / "durum.json").write_text(
            json.dumps(durum, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\ndurum.json guncellendi")

    print("\nOZET")
    for slug in aktif:
        y = len(durum.get(slug, {}).get("yayinlanan", []))
        t = len(katalog[slug]["fotograflar"])
        print(f"  {slug:<10} {y:>2}/{t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
