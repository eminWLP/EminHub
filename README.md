# EminHub Studio

EminHub Studio, Windows üzerinde projelerini, sohbetlerini ve dosya çalışmalarını yerel olarak yönetmeni sağlayan bir masaüstü uygulamasıdır.

## Neden EminHub?

- **Tamamen ücretsiz** — Studio yerel işlevleri için ücretli hizmet gerektirmez. İsteğe bağlı dış sağlayıcıların kendi koşulları vardır.
- **Arka planda ajan çalıştırmaz** — Ollama isteğe bağlıdır ve kullanıcı tarafından başlatılır.
- **Yerel onay** — Dış gönderimler ve dosya düzenlemeleri kullanıcı onayı gerektirir.

## 60 saniyede başlat

Windows x64, Rust 2024 destekleyen araç zinciri, PowerShell ve Microsoft Edge WebView2 Runtime gerekir. Depo kökünde

```powershell
./scripts/build-desktop.ps1 -Preview
./dist/EminHub-Studio/EminHub.exe
```

İlk derleme ve testler 60 saniyeden uzun sürebilir. Bağımlılıklar önceden önbelleğe alınmışsa derlemeye `-Offline` ekleyebilirsin. GNU derlemelerinde `WebView2Loader.dll` çalıştırılabilir dosyanın yanında kalmalıdır.

Studio Sohbet ile açılır. Proje defteri için **Projelerim**, dosya çalışmaları için **Work** bölümünü aç. Yerel model kullanmak istersen Ollama gerekir.

## Mimari

```mermaid
flowchart LR
    D["desktop/ · EminHub Studio"] --> L["Yerel SQLite, dosya, arama ve onay"]
    P["src/eminhub/ · Python"] --> C["Dondurulmuş uyumluluk katmanı"]
```

## Güvenlik ve gizlilik

Studio, ana arayüzde SHA-256 tabanlı CSP kullanır ve `unsafe-inline` izni vermez. IPC işleri sınırlı işçi havuzlarında yürür. Dosya değişiklikleri önizleme ve onay akışından geçer. İsteğe bağlı dış gönderimlerde içerik sağlayıcıya iletilir. Hassas veri paylaşmadan önce önizlemeyi incele.

## Rehberler

- [Studio kullanım ve derleme rehberi](desktop/README.md)
- [Mimari](docs/ARCHITECTURE.md)
- [Güncel Studio planı](docs/STUDIO_PLAN.md)
- [Geliştirme ve doğrulama](docs/DEVELOPMENT.md)
- [Güvenlik](docs/SECURITY.md)
- [Tarihsel belgeler](docs/arsiv/)

Python uyumluluk araçları ve testleri korunur. Python denetimini çalıştırmak için Git ve Python 3.11+ gerekir.

```powershell
python scripts/kontrol.py
```

## Lisans

Kök dizinde lisans dosyası bulunmuyor. Dağıtımdan önce proje sahibinin lisans seçimi gerekiyor.
