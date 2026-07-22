# Üniversite Instagram Yayın Sistemi

13 üniversite tanıtım hesabına, doğrulanmış kampüs fotoğraflarını zamanlanmış
olarak yayınlayan sistem. Instagram'ın resmî **Content Publishing API**'sini
kullanır (Instagram API with Instagram Login).

## Nasıl çalışır

GitHub Actions her 30 dakikada bir çalışır ve token'ı olan her hesap için
sıradaki fotoğrafı yayınlar:

```
POST /me/media          → medya konteyneri oluştur (image_url + caption)
GET  /{id}?status_code  → FINISHED olmasını bekle
POST /me/media_publish  → yayınla
```

Fotoğraflar bu reponun `fotograflar/` klasöründen `raw.githubusercontent.com`
üzerinden servis edilir — Instagram API'si yerel dosya kabul etmez, herkese
açık bir URL ister.

## Dosyalar

| Dosya | Görev |
|---|---|
| `yayinla.py` | Yayın motoru — bir tur atar |
| `katalog.json` | Üniversite → hesap → fotoğraf listesi |
| `durum.json` | Hangi fotoğraf nereye gitti (her turda güncellenir) |
| `.github/workflows/yayinla.yml` | 30 dakikalık zamanlayıcı |

## Kurulum

Tek bir secret gerekiyor: **`IG_TOKENS`**

```json
{
  "koc": { "token": "IGAA...", "ig_user_id": "178414...", "kullanici": "kockampus2026" },
  "iuc": { "token": "IGAA...", "ig_user_id": "178414...", "kullanici": "iuckampus2026" }
}
```

Ayarla → Secrets and variables → Actions → New repository secret.

## Kullanım

**Kuru çalışma** (hiçbir şey yayınlanmaz, sadece ne yapılacağını yazar):
Actions → Instagram Yayin → Run workflow → `kuru` işaretli.

**Gerçek yayın:** `kuru` işaretini kaldır, ya da zamanlayıcının çalışmasını bekle.

**Durdurmak için:** Actions sekmesinden workflow'u devre dışı bırak.

## Sınırlar

- Hesap başına **24 saatte 100 gönderi** (Instagram API limiti). Her tur
  hesap başına 1 gönderi attığı için 30 dakikalık aralıkta günde 48 olur —
  limitin altında.
- Token'lar **60 gün** geçerli. Süresi dolmadan yenilenmeli.
- GitHub cron dakikası tam tutmaz, yoğunlukta birkaç dakika gecikebilir.

## Fotoğraflar hakkında

Hepsi üniversitelerin kendi resmî sitelerinden ve Wikimedia Commons'tan
toplandı, her biri tek tek görsel olarak doğrulandı. Instagram şartlarına
uyacak şekilde işlendi: JPEG, en-boy oranı 4:5–1.91:1, 8 MB altı.

Oran düzeltmesinde kırpma yapılmadı — eksik kenarlar fotoğrafın bulanık
kopyasıyla dolduruldu, böylece hiçbir içerik kaybolmadı.
