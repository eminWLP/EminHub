# EminHub Studio

Projelerini, sohbetlerini ve yerel bilgi arşivini Windows’ta tek bir çalışma alanında yönet.

![EminHub Studio sohbet ekranı](docs/screenshots/studio-chat.png)

## Neden EminHub?

- **Ücretsiz yerel çalışma** — Studio’nun yerel özellikleri ücretli API gerektirmez.
- **Kontrol sende** — Arka planda ajan çalışmaz. Ollama isteğe bağlıdır ve başlatılması onay ister.
- **Yerel onay** — Dış gönderimler ve dosya düzenlemeleri önizleme ve onay akışından geçer.

## 60 saniyede başlat

Windows x64, Rust 2024 araç zinciri, PowerShell ve Microsoft Edge WebView2 Runtime gerekir. Depo kökünde

```powershell
./scripts/build-desktop.ps1 -Preview
./dist/EminHub-Studio/EminHub.exe
```

İlk derleme ve testler daha uzun sürebilir. Bağımlılıklar önbellekteyse `-Offline` ekleyebilirsin. Sohbet için yerel bir model kullanmak istersen Ollama’yı kurup modelleri yenile. **Projelerim** proje defterini, **Diğer araçlar → İkinci beyin** yerel not arşivini açar.

![EminHub Studio proje defteri](docs/screenshots/studio-projects.png)

Görüntüler çalışan WebView2 uygulamasından, kişisel veri içermeyen örnek sohbet ve projelerle alındı. Sohbet örneği canlı model yanıtı değildir.

## Yerel veri ve güvenlik

Ana arayüz SHA-256 tabanlı CSP kullanır. IPC işlemleri sınırlı kuyruk ve işçilerle yürür. Projeler yerel defterde, notlar SQLite ve Markdown depolarında tutulur. İkinci beyin içindeki Studio yedeği seçilen verileri şema ve SHA-256 bütünlük denetimiyle yeni klasöre geri yükler. Düz metin yedekleri koru. Windows koruması seçilirse yedek ilgili Windows hesabına bağlıdır.

İsteğe bağlı dış sağlayıcı kullanıldığında onaylanan metin sağlayıcıya gönderilir. Sağlayıcının koşulları ve kotası geçerlidir. Ayrıntılar için [güvenlik rehberine](docs/SECURITY.md) bak.

## Doğrulama

```powershell
python scripts/gate.py --fast
python scripts/gate.py --full
```

Tam kapı temiz paket, WebView2, ham IPC yükü, pencere düzenleri ve izole geri alma kontrollerini içerir. Gerçek Ollama yanıtı, yerel klasör seçici, çoklu monitör ve fiziksel DPI okunabilirliği, gerçek kurulumda geri alma ayrıca elle doğrulanmalıdır.

## Mimari

```mermaid
flowchart LR
    D["desktop/ · EminHub Studio"] --> L["Yerel SQLite, dosya, arama ve onay"]
    P["src/eminhub/ · Python"] --> C["Dondurulmuş uyumluluk katmanı"]
```

[Studio rehberi](desktop/README.md) · [IPC sözleşmesi](docs/IPC_CONTRACT.md) · [Geliştirme](docs/DEVELOPMENT.md)

## Lisans

Henüz kök dizinde lisans dosyası bulunmuyor. Dağıtımdan önce proje sahibinin lisans seçimi gerekiyor.
