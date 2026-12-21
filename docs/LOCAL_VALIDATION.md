# Yerel kabul günlüğü · 20 Aralık 2026

## 21 Aralık 2026 · Studio 0.3.0-preview.1

- Paket scripts/build-desktop.ps1 -Offline -Preview ile üretildi.
  Normal Rust çalışmasında 140 geçti. Üç bağlantı testi ayrıca --ignored
  ile çalıştırıldı ve geçti. Python kontrolü 268 geçti, atlanan yok.
- --board-test ve --self-test hem varsayılan hem --compact boyutunda geçti.
  ZIP ayrı klasöre açıldı ve içindeki EminHub.exe --board-test çıkış kodu 0.
- ZIP SHA-256 değeri 678A7CD8480A31501133B3AA46E76E30E01146548E02E4FF808F02274F3F628A.
  İçerik EminHub.exe, eminhub-cli.exe, WebView2Loader.dll ve README.md.
- Sentetik proje, bozuk yedek, sürüm çakışması, görev kanıtı, kurtarma,
  numaralı alıntı ve çevrimdışı API hatası sınandı. Canlı model bağlantısı,
  yeni Windows profili, fiziksel güç kesintisi ve görsel erişilebilirlik
  doğrulanmadı. Test özel klasörleri üretim verisinden ayrıdır.

## Önceki Studio teslimi

Kökten `desktop\target\debug\EminHub.exe` açılır. Dosyalarda ara → Klasör seç → Araştırma görevi. Arama yap, geçerli satırları işaretle, tür seç, **Plan oluştur** ve **Planı çalıştır**. Önizleme başlığı açılır. Dosyanın düğmesiyle yeni hedef klasör seçilir. Mevcut adın üzerine yazılmaz. Video için ayrıca **Videoyu oluştur** gerekir. Klasik arayüz anahtarı `--no-research-tasks`.

| Faz | Durum | Kanıt ve açık kabul maddesi |
|---|---|---|
|4|Engellendi|Üç Windows bağlantısı oluşturulamadı. Gerçek alt süreçle taklit JSONL, zaman aşımı, araç reddi ve iptal geçti. Aynı şemalı SQLite ikamesi, tüm yan dosya yarışları ve Job Object atama öncesi boşluk açık.|
|5|Kısmi|Aynı SQLite işlemi, tek proje yazıcısı, 20 kayıtlık sayfa, tek kaynak görev bağımlılığı, satır kontrol noktası, tekrar açma, eski yazıcı reddi, iptal ve değişmiş kaynak sınandı. Dış işlem uzlaştırması yok.|
|6|Kısmi|Yeni bağımsız kümede 12 doğru, 0 yanlış, 1 yerel araç, 2 yerel model, 2 harici öneri, 7 çekimser. 0 beklenmeyen yükseltme ve izin ihlali. Tek debug turu toplam 56,2 µs. Gerçek model çalıştırılmadı.|
|7|Devam ediyor|Codex 0.142.0 ve ChatGPT durumu görüldü. Studio kendi doğrulamadığı kota ve oturumu bilinmiyor gösterir. agy bulunamadı. Kalıcı profil yönetimi yok.|
|8|Kısmi|Beş üretim türü ve MCP adları ortak statik katalogda. Dinamik güven zinciri yok.|
|9|Devam ediyor|Kelime sayıcı 2/4 → 4/4 → 2/4. Otomatik terfi yok. Kullanıcı düzeltme deposu ve onay akışı açık.|
|10|Kısmi|Özel Win32 mesaj penceresi ve geçici WebView2 profili. Gerçek ön plan geçişi ve genel masaüstü kontrolü açık.|
|11|Kısmi|Studio satır numaralarından küçük bir Rust programı üretip kaydediyor. Derleme, günlükle düzeltme ve geri alma ayrı testlerde. Genel geliştirme döngüsü Studio içinde yok.|
|12|Kısmi|TXT, kaçış uygulanmış HTML ve CSV. Satır, kaynak özeti, eskimiş alıntı ve enjeksiyon denetimi. Otomatik çelişki çözümü ve bağımsız ofis uygulamasıyla açma yok.|
|13|Kısmi|Studio WebM kaydı ve VTT. Ayrı OpenCV testinde 640×360, 45 kare, üç ton, 1,86 sn ve en fazla 15,73 ms fark. Türkçe ses ve insan dinleme testi yok.|
|14|Kısmi|Orbit sabit HTML oyunu. Kazanma, kaybetme ve yeniden başlatma ayrı WebView2 testinde. Godot bulundu. Yeni oyun üretimi ve insan değerlendirmesi açık.|
|15|Kısmi|Orbit için kaynak listesi, açıklama, sahne taslağı, altyazı ve video. İki kanal yalnız örnek paketlerde. Studio kanal yönetimi ve yükleme yok.|
|16|Kısmi|Normal ve dar görünümde beş plan, yeniden açma, düğme odağı ve dosya yazma sınandı. Özellik kapalı akış geçti. Tam klavye ve ekran okuyucu denetimi açık.|
|17|Kısmi|Süreç ağacı örneklemesi ve mevcut GPU kilidi. Tüm işlere zorunlu bütçe uygulanmıyor.|
|18|Devam ediyor|Tek sentetik proje ile beş tür. Pencere boyutları bağımsız görev sayılmaz. Gerçek kullanıcı kabulü yok.|
|19|Kısmi|Yerel yazıcı devri, kota, iptal, çakışma ve satır kontrol noktası sınandı. Canlı ajan devri yok.|
|20|Engellendi|Temiz derleme ve geri yükleme geçti. Kurulum, kaldırma ve yayın yapılmadı.|

### Tekrar ve ölçümler

- `cargo test --manifest-path desktop/Cargo.toml --locked --offline --no-fail-fast` ile 126 geçti, 3 atlandı. Ayrı Windows denemesi için aynı komuta `-- --ignored` ekle. Bağlantı kurmaya izinli, izole NTFS geçici alanı gerekiyor. Hardlink ve veritabanı bağlantısı Win32 5, junction kurulumu başarısız. Gerçek erişim engeli doğrulanamadı. SQLite 10 ve taramadan devam 10 kontrollü kesinti. Fiziksel güç kesilmedi.
- `python scripts/kontrol.py` ile 264 geçti ve 2 atlandı. `python scripts/check_test_matrix.py` ile 266 kayıt. Git taraması yalnız izlenen 20 dosyayı kapsar. `python scripts/arsiv/local_acceptance.py` sonucu dist/acceptance-yvb82c5g/results.jsonl.
- `cargo build --manifest-path desktop/Cargo.toml --locked --offline --bins --example orbit_check` ve `python scripts/arsiv/studio_product_check.py`. Araç mevcut psutil kullanır. Yalnız aynı yerel derlemenin x64 WebView2 yükleyicisini sabit SHA-256 ile doğrulayıp gerekirse boş hedefe kopyalar. Sistem kurulumu yapmaz.
- Temiz kaynak kanıtı dist/rollback/studio-verify/restore/desktop/target/debug/studio-results-*/runs.jsonl. Normal/dar/kapalı açılış 446/390/399 ms. Normal test 8 süreç, 536391680 bayt örneklenmiş toplam RSS, yaklaşık 7,67 CPU sn ve 6,05 sn duvar süresi. Ortak bellek mükerrer sayılabilir. Anlık sistem GPU 1179/8188 MiB, boş disk 235,6 GB. Ek zorunlu maliyet 0 TL.
- İlk JS birleştirmesi sözdizimi hatası verdi. Açık çalıştırılabilir dosya tekrar derlemeyi engelledi. Ayrı hedefte yükleyici eksikliği 3221225781 verdi. Dosya doğrulamasında Win32 yol biçimi uyuşmadı. Ana dizin tanıtıcıları sabitlenip kanonik dizine izinli ad eklenerek tekrar kontrol edildi. Bu düzeltmelerin ardından testler geçti.
- Otomasyonda klasör seçici yerine geçici test hedefi kullanıldı. Tamamlanan görev kaynak seçimini kesinleştirir. Önizlemeler tekrar oluşturulur. Kaydedilmemiş video saklanmaz. WebM başlık ve kodek kontrolü güvenilmeyen medyayı bütünüyle doğrulamaz.
- Önceki arşiv studio-before 236/236. dist/rollback/studio-delivery kapsamında 240 izinli kaynak, 19 izlenen ve 221 izlenmeyen. Gizli yollar, hafıza, kişisel medya, kimlik verileri ve hedef çıktıları hariç. Yeni boş hedefte inventory.json ile boyut ve SHA-256 denetlenir. Git tek başına yeterli değildir.
- [Codex giriş](https://developers.openai.com/codex/auth/) ve [Antigravity CLI](https://antigravity.google/docs/cli/reference/). Harici sağlayıcıya canlı görev gönderilmedi. Yayın kapalı.

## 19 Aralık 2026 tarihli önceki kayıt

## Faz 4–8

Başlangıç kopyası dist/rollback/phase4-start. Faz 3 ve yeni arşiv 229/229, 19 izlenen ve 210 izlenmeyen. Git dışındaki Studio gerekli. Kabul ölçüsü ayrı boş hedefte yol, boyut ve SHA-256 eşitliği. Windows bağlantı üretimi üç testte engellendi. İlişkisiz geçerli SQLite dosyası reddedildi. Benzer şema ve yan dosya yarışı açık. Önceden atanmış Job Object için yeni Win32 başlatıcı gerekecek. Mevcut atanma öncesi boşluk sürüyor. CLI 0.142.0 yardımında JSON, ephemeral, sandbox ve output-schema var. ChatGPT oturumu saptandı. Harcama ve kişisel veri sınırı doğrulanamadı. Gerçek sağlayıcı kapalı.

SQLite geçmişinde revizyon imleci ve filtre kullanılır. Silme yok. Ham iş veritabanı aktarımı ve sürümler arası geri yükleme ayrı kullanıcı kararı gerektirir. Bir dış işlem için proje, eylem, içerik ve hedefe bağlı anahtar ve tekil deneme kimliği saklanmalı. Zaman aşımında sağlayıcı makbuzu karşılaştırılmadan tekrar yok. Yerel önizleme herhangi bir yayın yetkisi taşımaz.

Karar önerisi ve yetki ayrı. Hızlı yerel yol deterministik. Derin inceleme önerisi için kota bilgisi gerekli. Hesap etiketi gerçek kimlik kanıtı sayılmaz. Seçim sözleşmesi bellekte sürümlü, değişiklik eski kapsamı düşürür. Sağlayıcı doğrulama zamanı, model ve kota bilinmiyor. Manuel resmi giriş dışında oturum işlemi yok. Yetenek kataloğu CLI capabilities ile okunur. MCP araç adları ortak, beceriler açıklayıcı, otomatik yüklenmez.

## Faz bazında kabul ve kalan işler

Durumlar bu çalışma ağacı içindir. Eski raporlar tarihsel kayıttır. Kullanıcı verileri ve kurulu sürüm değişmedi.

| Faz | Durum | Kanıt ve açık sınır |
|---|---|---|
|4|KOŞULLU TAMAMLANDI|229/229 geri yükleme. Gerçek Windows alt süreci ve taklit JSONL, alt süreç ağacı zaman aşımı, bozuk akış, araç, oturum ve kota reddi. Üç bağlantı testi ENGELLENDİ. Canlı çağrı yok. Sürüm sabiti kurulu ikiliyi çalıştırma anında doğrulamaz.|
|5|KOŞULLU TAMAMLANDI|24 kayıt 20+4, durum filtresi, seçili ve etkin iş ayrımı. Şema, izolasyon, eski yazıcı ve iptal testleri. SQLite işlem öncesi ve sonrası 10, gerçek taramadan devam 10. Fiziksel güç kesintisi yok. Genelleştirilmiş bağımlılık ve dış işlem uzlaştırma yürütücüsü yok.|
|6|TAMAMLANDI|13+24 eski sentetik örnek ve ayrı 10 kota senaryosu. Yeni kümede 10 doğru, 8 çekimser, 0 yanlış ve beklenmeyen yükseltme, denenen kurallarda 0 ihlal. Tek debug ölçümü 35,5 µs toplam. Eski decide temel öneridir, kota denetimi route içinde. Model karşılaştırması yok.|
|7|DEVAM EDİYOR|Yanlış hesap, amaç, sağlayıcı ve proje reddi ile bağlantı kaldırma testleri bellek içi sözleşmede. Gerçek profil yönetimi ve kalıcı denetim kaydı yok. agy PATH üzerinde yok.|
|8|KOŞULLU TAMAMLANDI|Ortak MCP adları, sabit beceri listesi, CLI kataloğu. Sürüm, maliyet, izin ve şema negatif testleri. Otomatik keşif veya yükleme yok.|
|9|DEVAM EDİYOR|Manuel word-count keşfi ve aynı dört örnekte ASCII v1 2/4, Unicode v2 4/4, geri seçim 2/4. Yanlış tip, yetki alanı ve bilinmeyen sürüm reddi. Kullanıcı düzeltme deposu ve otomatik terfi yok.|
|10|DEVAM EDİYOR|Özel Win32 mesaj penceresi metin değişikliği ve tekrar okuma, yanlış hedef, geçersiz odak, süre ve iptal. Gerçek ön plan geçişi denenmedi. Chrome Crashpad başlamadı. Ayrı geçici WebView2 ile yerel sayfa geçti.|
|11|TAMAMLANDI|local_build Unicode klasöründe hatalı programı derledi ve başarısız çalışmayı gördü. Rust Plan önizleme, günlük, düzeltme, yeniden derleme, çıktı 5, kullanıcı satırı ve birebir geri alma geçti. Genel terminal açılmadı.|
|12|DEVAM EDİYOR|Sentetik üç satır, 35 toplamı, karşıt gözlem, tarih ve kaynak özeti. CSV erişimi kapalı, aynı içerik izinli txt ile okundu. Eksik ve kapsam dışı kaynak reddi. HTML ve CSV üretildi. Ofis biçimleri, bağımsız görsel denetim açık.|
|13|KOŞULLU TAMAMLANDI|İlk ses akışında sessizlik kayboldu. Kesintisiz zaman tabanıyla yeniden üretildi. WebView2 ve OpenCV ile 640×360 VP8, Opus, 44 kare, üç ton, 1,86 s, en büyük fark 10,1 ms. İnsan dinleme, Türkçe sayı, tarih, isim, soru ve doğallık açık.|
|14|KOŞULLU TAMAMLANDI|Orbit özgün 2D Canvas. WebView2 örneği derlendi, sol üç hamle kayıp, yeniden başlatma ve sağ üç hamle kazanç. Varlık konumu karelerden ölçüldü. İnsan oynanış değerlendirmesi ve 3D yok.|
|15|DEVAM EDİYOR|atlas ve luna ayrı klasörlerde aynı sentetik video ve ayrı kimlikli manifest. Önizleme anahtarları farklı, gönderim kapalı. Gerçek kanal izolasyonu, belirsiz makbuz ve analitik aktarımı sınanmadı.|
|16|KOŞULLU TAMAMLANDI|Normal 389 ms, dar 347 ms, özellik kapalı 366 ms tek başlangıç ölçümleri. Geçmiş, filtre, duraklatma, devam ve proje geçişi geçti. İptal bu turda başlamadan oldu. Üretim panelleri ve tam erişilebilirlik denetimi yok.|
|17|DEVAM EDİYOR|GPU sıra kilidi, bekleyen iptali ve serbest bırakma mevcut testleri geçti. RTX 4060 8188 MiB, anlık boş 7117 MiB. Başka uygulamalar kontrol edilmiyor. Ağ ve toplam süreç ağacı maliyeti ölçülmedi.|
|18|DEVAM EDİYOR|Dört yerel entegrasyon 0,31 / 0,02 / 0,04 / 2,70 s. Python RSS anlık 27,2–51,9 MB. Gerçek müşteri görevi veya genel başarı oranı yok.|
|19|DEVAM EDİYOR|Kota kesintisi simülasyonu 22. satır, yeniden açma, yeni yazıcı, eski yazıcı reddi ve iptal geçti. Gerçek ajan veya hesap geçişi yok.|
|20|DEVAM EDİYOR|Temiz geri yükleme ağacında kilitli çevrimdışı debug derlemesi 56,86 s. Sonraki şema ve test değişiklikleri çalışma ağacında tekrar derlendi. Yayın kapalı.|

## Test matrisi ve tekrar

- cargo test --manifest-path desktop/Cargo.toml --locked --offline ile 122 geçti, 3 atlandı. Zorunlu ayrı denemelerde hardlink, junction ve SQLite link kurulumu başarısız. Windows izinli ortamda bağlantıyı oluşturup hedefi, tanıtıcıyı, üst dizini, WAL/SHM/journal yarışlarını ve yeniden adlandırmayı tekrar sınamak gerekiyor. Güvenlik sonucuna geçer verilmedi.
- Ara turda tek yazıcı başarılı oldu fakat ikinci hata OLD değildi. İlk hatanın kökü kesinleşmedi. 100+100 tekrarda oluşmadı. Şema okuması geçiş işlemi içine taşındı. Kontrol sırasında ortadan kalkan yan dosyada tüm kontroller baştan bir kez yapılıyor. Değişiklik sonrası 40+40 geçti. Sonraki iş hata türünü veri içermeyen aşama koduyla kaydetmek ve izinli NTFS testini tamamlamak.
- İlk doğrudan Python keşfinde modül yolu hatası vardı. python scripts/kontrol.py ile 264 geçti ve 2 atlandı. check_test_matrix 266 benzersiz kaydı doğruladı. Git taraması 20 izlenen dosyayla sınırlı. Arama 1000 belgede aynı 20 sorguda üç kez 20/20, medyan 303–309 ms.
- cargo build --locked --offline --manifest-path desktop/Cargo.toml --bins --example orbit_check ardından python scripts/arsiv/local_acceptance.py. Mevcut psutil, numpy ve cv2 gerekir. Çıktılar dist/acceptance-zqnfkeig içinde. results.jsonl süre ve bellek ölçümlerini tutar. Ham veriler sentetiktir. Yeni çalıştırma yeni dizin oluşturur.
- dist/rollback/phase4-delivery altında inventory.json ve sources.zip. 236 izinli kaynak, 19 izlenen ve 217 izlenmeyen. Gizli yollar, hafıza ve şablonları, çalışma alanı, kullanıcı medyası, kimlik verileri, derleme ve test çıktıları hariç. Boş restore hedefine geri açılır. Geri dönüşte önce ayrı dizine açıp farkları incele. Çalışma ağacının üzerine topluca kopyalama.

## Seçenekler ve kararlar

Mevcut Rust ve SQLite tek yazıcı sınırını korur. Yeni servis ve ikinci görev motoru yok. WebView2 yerel test profili ile kullanıcı tarayıcısına ihtiyaç bırakmadı. Win32 yalnız kendi deneme penceresinde kullanıldı. UI Automation ve COM başka uygulamalar için ek hedef ve izin sözleşmesi gerektirir. Mevcut düzenleme günlüğü Monaco veya xterm ekleme ihtiyacını kaldırdı.

- [Codex](https://developers.openai.com/codex/noninteractive/) ve [Job Objects](https://learn.microsoft.com/windows/win32/procthread/job-objects). Salt okunur çalışma tek başına ağ veya veri izolasyonu kanıtlamaz. [agy](https://antigravity.google/docs/cli/reference/) resmî manuel giriş gerektirir.
- [Jev fiyatları](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) ile [MIT örnek ekosistemi](https://github.com/VoltAgent/typesafe-jev-ecosystem/blob/main/LICENSE) ayrı. Model ağırlığı lisansı doğrulanmadı. Ücretli bağımlılık eklenmedi.
- [YouTube](https://developers.google.com/youtube/data/determine_quota_cost) varsayılan günlük 100 arama, 100 video ekleme ve diğer uçlara toplam 10000 birim. Hesap kotası bilinmiyor. Yükleme ve yayın için ayrı kullanıcı kararları gerekir.
- [Godot MIT](https://godotengine.org/license/) CLI bulundu. Mevcut Unity projelerine dokunulmadı. Blender ve FFmpeg PATH içinde bulunmadı. Yeni oyun motoru veya 3D işlem zinciri yerine mevcut WebView kullanıldı.
- [FFmpeg](https://ffmpeg.org/legal.html) derlemeye göre LGPL/GPL, [Motion Canvas](https://github.com/motion-canvas/motion-canvas/blob/main/LICENSE) ve [Whisper](https://github.com/openai/whisper/blob/main/LICENSE) MIT, [Remotion](https://www.remotion.dev/docs/license/pricing) kullanım koşullu. Penpot, HyperFrames, Manim, Azure Speech, VoxCPM ve ComfyUI için Windows, lisans, model hakları, güncel ücretsiz kullanım ve bakım birlikte doğrulanmadı. Hiçbiri etkinleştirilmedi. Ek API ve kurulum maliyeti 0 TL.
