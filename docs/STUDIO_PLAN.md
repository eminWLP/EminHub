# EminHub Studio sürekli geliştirme ve sürüm planı

## 21 Aralık 2026 · Sohbet ve Work

Kullanıcı yapılacak işi kendi sözcükleriyle tarif eder. Oyun, video veya
başka bir çıktı için ayrı araç araması gerekmez. Work ekranı ilk olarak
yerel Ollama ile çalışır. Mevcut Codex deneyi yalnız sentetik veriyi sınar.

```mermaid
flowchart LR
 A[Açılış] --> S[Sohbet]
 S --> T[Oluştur · Öğren · Keşfet]
 S <--> B[Work]
 B --> W[Oluştur · Hata ayıkla · Yayınla]
 B --> C[İsteğini yaz]
 B --> D[İstersen dosya seç] --> C
 C --> E[Öneriyi incele]
 E -->|Düzelt| C
 E -->|Onayla| F[Kaydet]
 F --> G[Sonucu kontrol et]
```

### Uygulama sırası ve kabul ölçütleri

| Adım | Teslim | Bittiğini nasıl anlarız? |
|---|---|---|
| 1. Test temeli | Tek komut, aşama ve hata özeti | Hata veya süre aşımı başarısız sayılır. Özel içerik rapora girmez. |
| 2. Sade ekran | Sohbet ve Work | Proje kartı, üretim türü veya şablon seçmeden soru yazılabilir. Arama ve geçmiş korunur. |
| 3. Tek dosya | Yerel model, önizleme, onay, geri alma | Model yolu belirleyemez. Kullanıcı başka klasöre geçtiğinde veya kaynak değiştiğinde eski öneri uygulanmaz. |
| 4. Proje bağlamı | Klasör haritası ve kaynak seçimi | Ajan gerekli dosyaları önerir. Kullanıcı bağlamı görür ve çıkarabilir. Özel dosyalar kapsam dışındadır. |
| 5. Çok dosyalı iş | Küçük plan, dosya bazında fark ve seçim | Onaysız yazma olmaz. Kesinti sonrası kullanıcı özgün dosyaları kurtarabilir. |
| 6. Ajan bağlantısı | Yerel model ve isteğe bağlı Codex | Gerçek bağlantı, oturum, kota ve veri aktarımı kullanıcıya gösterilir. Onaysız dış çağrı ve otomatik sağlayıcı değişimi yoktur. |
| 7. Sonucu doğrula | Projeye uygun testler ve hata düzeltme | Kullanıcı çalışacak işlemi önceden görür. Üretilen komutlar otomatik çalışmaz. Geçmeyen test açıkça görünür. |
| 8. Süreklilik | Kaldığın yerden devam | Kapanış, bağlantı kesintisi ve iptalde son onaylı dosya korunur. Aynı değişiklik iki kez uygulanmaz. |
| 9. Dağıtım | Temiz derleme, erişilebilirlik, katkı rehberi ve lisans kararı | Aynı pakette 20 ardışık normal/dar pencere denemesi, klavye ve yüzde 150 ölçek kontrolü geçer. Yayın ayrıca onaylanır. |

İlk üç adım tek dosyalı çalışma için temel oluşturur. Sonraki adımlar planlanmıştır.
Hazır örnekler geriye uyumluluk testlerinde kalır. Örnek şablonun çalışması,
ajanın kullanıcının isteğine uygun bir ürün geliştirdiğini kanıtlamaz.

### Başlangıç ölçümü

Önizleme paketinde 20 tekrarda 4 başlangıç ve 3 medya hatası gözlendi.
Ayrı hata ayıklama derlemesinde 12 tekrar geçti. Farkın nedeni kesinleşmedi.
Ölçümler aynı çalıştırılabilir dosya ve aynı koşullar altında tekrarlanmalı.

## Proje merkezi — ilk çalışan akış

[Tasarım hedefi](EMINHUB_TASARIM.html) ve [çalışan sürüm](../desktop/README.md)
ayrı izlenir. İlk akış açılış, sürümlü Markdown defteri, proje arama,
dosyadan alıntı, açık adımlar, elle AI devri, tek sürüm yedeği ve geçmişi kapsar.
Defter ile mevcut araştırma klasörü, sohbet ve kasa arasında otomatik
bağ kurulmaz. 0.3.0 önizlemesinde
proje başına 40 görev, durum filtreleri, kaynak numarası kontrolü, tüm
defter yedeği ve tek istekle sınırlı OpenRouter seçeneği var. Arama bellekte.
Kalan kota tahmin edilmiyor. Kurtarma için çocuk süreç yazma sonrası
normal kapanış yapmadan sonlandırılıp kaydı ana süreçte açıldı.

Açık kontroller arasında kullanıcı onaylı canlı API denemesi, fiziksel güç
kesintisi ve yeni Windows hesabında görsel erişilebilirlik incelemesi var.
Testlerde sahte ağ hatası kullanılır. Gerçek anahtar testlere eklenmez.

## 21 Aralık 2026 — Kalite planı

Tamamlanan incelemede uzun arama terimleri, sonuç sınırı, CR satır numaraları,
CR önizlemesi ve Yunanca sigma için düzeltmeler doğrulandı. Python 268,
Rust 129 test geçti. Üç Rust testi atlandı. Kurulu sürüm değiştirilmedi.

Aşağıdaki işler planlanmıştır. Her adımda tek senaryo seç, başlangıç
ölçümünü kaydet, düzeltmeyi yap ve aynı veriyle yeniden ölç.

| Sıra | Alan | Kabul ölçütü |
|---|---|---|
| 1 | Veri bütünlüğü | Geçici çalışma alanında kayıt sırasında kesinti ve yeniden açma dene. Son onaylı içerik eksiksiz geri gelsin, yarım çıktı başarı sayılmasın. |
| 2 | Yedekleme ve taşıma | Temiz klasöre geri yüklenen örnek dosyaların sayısı ve içerik özetleri kaynakla aynı olsun. Bozuk yedek mevcut dosyaya dokunmasın. |
| 3 | Gizlilik ve izinler | Sentetik özel dosyalar arama, model bağlamı, günlük ve aktarım çıktısına girmesin. Yazma için geçerli onay ve değişmemiş kaynak gereksin. |
| 4 | Sürüm bütünlüğü | İzlenmeyen kaynakları sınıflandır. Temiz kopyada çevrimdışı derleme, test ve paket içeriği kontrolünü tekrarla. Yerel kullanıcı verisini dışarıda tut. |
| 5 | Arama ve mimari | İki istemcide ortak veri kümesiyle Unicode, satır, sıralama ve sınır sonuçlarını karşılaştır. Bilinçli farklılıkları belgele. |
| 6 | Performans | 64 MiB tarama ve 10.000 aday senaryolarında tepe bellek, p95 gecikme ve iptal süresini kaydet. Tam satır saklamanın maliyetini ölç. |
| 7 | Model kalitesi ve maliyet | Sabit Türkçe görevlerde kaynak doğruluğu, yanıt süresi ve maliyeti karşılaştır. Kota bittiğinde veya sağlayıcı yokken izinsiz dış istek oluşmasın. |
| 8 | Arayüz ve erişilebilirlik | Arama, önizleme, iptal, geri dönüş ve teslim akışlarını yalnız klavyeyle ve yüzde 150 ölçekle tamamla. Odak görünür kalsın. |
| 9 | Uzun çalışma | Bir saatlik yerel denemede görev sayısı, bellek, iptal ve yeniden başlatma sonuçlarını raporla. Kayıp veya çift teslim olmasın. |
| 10 | Yayın ve bakım | Test matrisi, atlanan test gerekçeleri, sürüm notları ve geri dönüş denemesi doğrulansın. Kurulum ve yayın ayrıca onay gerektirir. |

## 20 Aralık 2026 — Studio üretim kabulü

Beş üretim planı ortak görev motoruna bağlandı. 126 Rust ve 264 Python testi geçti. Ayrıntılı sınırlar ve tekrar komutları [kabul kaydında](LOCAL_VALIDATION.md). Sıradaki iş izinli NTFS bağlantı testini tamamlamak ve video teslimini ayrı kalıcı aşama olarak kaydetmek. Canlı sağlayıcı, kurulum ve yayın kapalı.

Ölçütler aynı proje ve revizyonda kayıtlı kaynaklardan türetme, önizleme, yeniden açma, değişmiş kaynakta durma, yeni dosyaya kullanıcı kontrollü kaydetme, normal ve dar WebView2 ile kapalı özellik denetimi. Harici çağrı ve yayın kapalı. Önceki teslim aşağıda tarihsel kayıttır.

## 19 Aralık 2026 — Faz 4–20 yerel teslim

122 Rust ve 264 Python testi geçti. Üç Windows bağlantı deneyi engellendi. Canlı sağlayıcı ve yayın kapalı. Yerel üretim prototipleri ayrı kabul aracında. Ayrıntılar, teknik borç ve sonraki adım [LOCAL_VALIDATION.md](LOCAL_VALIDATION.md) içinde.

Önce kaynak geri yükleme, Windows bağlantı ve süreç sınırları. Ardından kalıcı geçmiş, kota ve yetenek yetkileri için negatif testler. Yerel üretimde çıkış dosyası yeniden açılmalı ve içerik bağımsız doğrulanmalı. Normal ve dar Studio ile kapalı özellik modu, kaynak bütçesi, kesinti ve temiz derleme teslim kapılarıdır. Harici hesap, kredi ve veri sınırı kanıtlanmadan canlı çalışma kapalı. Faz sonuçları [yerel doğrulama kaydında](LOCAL_VALIDATION.md).

## 19 Aralık 2026 — Faz 3 · Görev geçmişi ve salt okunur sağlayıcı

Faz 2 arşivi ile phase3-before kopyası 225/225 doğrulandı. Başlangıçta Git dizininde
20 yol, 18 yerel değişiklik ve 212 izlenmeyen dosya var. Tasarım kararı proje başına
tek yazıcıyı korumak, görev kimliğini proje kapsamına bağlamak ve her kontrol
noktasını aynı SQLite işleminde tarihçeye eklemek. Harcama ve araç sınırı
doğrulanamadığı sürece canlı Codex çağrısı kapalı kalacak.

### Faz 3 teslim kapsamı

Bu bölüm önceki fazlardaki tek kayıt sınırını günceller. Yerel debug derlemesi kullanıldı. Kurulu Studio, hesaplar ve sistem ayarları değişmedi. Yayın kapalı.

**Kullanım.** Dosyalarda ara → Klasör seç → Araştırma görevi → Yeni arama. Görev geçmişinden eski bir kayıt seçildiğinde kaynağın güncel özetiyle kayıtlı özet karşılaştırılır. Bu işlem aramayı çalıştırmaz. Yarım kalmış görevde aynı sorguyu tekrar girip **Devam et** seçilirse önceki dosya zinciri ve varsa yarım dosya doğrulanır. Kullanıcı yeni bir arama başlatsa bile eski duraklatılmış iş seçilebilir. İptal edilen iş tekrar başlatılamaz. Sonuçları görmek için yeniden açma ile devam işlemi arayüzde ayrı belirtilir. Uzun taramalarda ilerleme olayı SQLite kesinleştikten sonra görünür. Kullanıcı sorgusu ve satır alıntısı saklanmaz. Devam için tutulan sorgu özeti anonimlik garantisi vermez.

### Tasarım ve karşı seçenekler

| Alan | Karar | Sonuç ve sınırlama |
|---|---|---|
| Görevler | Mevcut rusqlite ile şema 3. jobs tablosunda rastgele 128 bit kimlik, proje, revizyon, durum, imleç, sağlayıcı ve varsa sonuç. Proje ve kimlik değişimi tetikleyiciyle reddedilir. history olayında job_id bulunur | Tek proje kilidi ve revizyonu eşzamanlı yazıcıları sınırlar. Çakışan başka iş de yeniden yükleme gerektirebilir. Birden fazla bağımsız kayıt var, eşzamanlı ajan yok |
| Geçiş | Sürümsüz ve sürüm 2 şemalar tek işlemde yükselir. Son tamamlanmış sonuç ve farklı bir aktif imleç ayrı taşınır. Eski history olaylarında bilinmeyen kimlik boş kalır | Önceden üzerine yazılmış sonuçlar geri üretilemez. Hatalı geçişin geri alınması test edildi. Başarılı şema 3’ü eski sürüme indirme uygulanmadı. Eski ve yeni uygulamayı aynı görev veritabanında dönüşümlü kullanma |
| Tutarlılık | Görev, geçmiş, imleç ve tamamlanmış sonuç aynı işlemde güncellenir. Eski yazıcının güncellemesi reddedilir. Kesintiden sonra kilit alınırsa yarım iş duraklatılır | Ayrı bir kuyruk servisi yeni arıza noktası yaratırdı. Tek veritabanında tekrarlanan özet ve büyüyen geçmişin disk maliyeti var. Geçmiş henüz sayfalanmıyor |
| Sağlayıcı | Resmî CLI için std::process, serde_json ve mevcut windows-sys paketinin JobObjects, Threading, Security özellikleri. Cargo.lock aynı. Yeni SDK, arka plan servisi ve paket yok | Alt süreç standart girdiye sabit test sorusu verilmeden önce Windows iş grubuna bağlanır. İptalde grubun kapanışı ve süreç dönüşü kontrol edilir. Süreç doğumu ile gruba bağlama arasında küçük bir aralık kalır. Bu mekanizma ayrıcalık veya ağ izolasyonu sağlamaz |
| Karar ve kayıt | Mevcut kurallar ve yetenek kaydı. Yerel metin için etkinlik, doğrulama, çalışma durumu, maliyet, kimlik, sürüm ve izin denetimi var | PATH varlığı yalnız kurulum sinyali. Codex ve agy etkin değil. agy bulunamadı. Karar çıktısı yetki vermez. Harici öneriler otomatik çağrıya dönüşmez. Model, yeni sunucu ve otomatik indirme yok |

Kaynaklar arasında [SQLite günlük ve kilit riskleri](https://www.sqlite.org/howtocorrupt.html), [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [rusqlite](https://github.com/rusqlite/rusqlite) ve [Codex](https://github.com/openai/codex) var. Mevcut MIT ve Apache-2.0 lisanslı bileşenlerin sürüm ve bakım sınırları korundu. Kod lisansı hizmet erişimi veya ücret güvencesi sağlamaz.

### Codex sınırı ve test kanıtı

- `codex --version` 0.142.0. `codex login status` ChatGPT girişi gösterdi. PATH takma adı oluşturma uyarısı var. CLI yardımında exec, --json, --ephemeral, --ignore-user-config, --sandbox read-only ve --output-schema görüldü. [Sürüm kaydı](https://github.com/openai/codex/releases/tag/rust-v0.142.0) ve [exec belgesi](https://developers.openai.com/codex/noninteractive/) ile karşılaştırıldı. Güncel belge kurulu sürümün tüm davranışını garanti etmez.
- **Canlı çalıştırma 0/1.** [Kredi koşulları](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business) uyarınca uygun hesaplarda kredi tüketimi mümkün. Ücretli devamı kesin olarak engelleyen hesap kanıtı ve salt sentetik veriyle sınırlandırılmış araç ortamı doğrulanamadı. Salt okunur kip tek başına yeterli değil. Canlı yol etkinleştirilmedi. Oturum dosyası, anahtar veya token okunmadı. Hesap değişimi ve tekrar yok.
- Beklenen giriş `synthetic-color` projesinde UTF-8 `red\nblue\ngreen`, son satırda yeni satır yok. Soru birden başlayan satırlarda blue değerinin konumu. Beklenen JSON `{"project":"synthetic-color","source_hash":"08ca39cfd5a2bc4ed7e401ece33909c566a59336b4b9a099910dc2c6f69948e5","line":2}`. Taşıma sözleşmesinde sabit istem kullanılır. Genel amaçlı komut veya kullanıcı projesi kabul edilmez.
- Gerçek alt süreç, taklit sağlayıcı. Testte kurulu rustc ile izole geçici klasöre derlenen fixture çalıştı. thread.started → turn.started → item.completed/agent_message → turn.completed → akış sonu ve başarılı kapanış arandı. Yanlış satır, eksik akış, bozuk JSONL, beklenmeyen araç olayı, kota, oturum, hata çıkışı, zaman aşımı ve iptal sınandı. Toplam akış sınırı 64 KiB. Ham stderr saklanmaz. Yalnız stderr ile bildirilen hatalar genel süreç hatası kalabilir. Yeni CLI olay türleri güvenli duruş gerektirir.

### Windows güvenliği

NTFS üzerinde sentetik klasörlerde normal ad değişimi, açık tanıtıcıdan okuma, önceki kanıtın geçersizleşmesi ve 30 üst dizin değiştirme turu sınandı. Açık dosyanın nihai yolu ve bağlantı sayısı mevcut Rust sınırında kontrol edilir. SQLite kullanımında ana dosyanın ve uygulama dizinlerinin silme paylaşımı kapalı tanıtıcıları tutulur. Ana dosya ve Research dizini yeniden adlandırılamadı. Bağlantı kapatıldığında değiştirilen geçersiz ana dosya reddedildi. Journal, WAL ve SHM yerine koyulan dizinler reddedildi. Bu sonuçlar tüm yarışları kanıtlamaz. Özellikle yan dosyaların denetimden sonra değişmesi ve geçerli başka bir SQLite dosyasının çevrimdışı ikamesi çözülmüş sayılmıyor.

İzinli, izole Windows ortamında depo kökünden çalıştırılabilen testler aşağıdadır. Bağlantı üretimi başarısızsa erişim reddi sonucuna varılamaz.

```powershell
cargo test --manifest-path desktop/Cargo.toml --locked --offline --test workspace_identity -- --include-ignored
cargo test --manifest-path desktop/Cargo.toml --locked --offline --lib storage_checks -- --include-ignored
```

İlk düzenek dosya hardlink’i ve incelenmiş dizinin junction ile değiştirilmesini kapsar. İkincisi ana SQLite ve üç yan dosya adına sırayla gerçek hardlink kurmayı dener. İlk oluşturma başarısız olduğunda sonraki örnekler koşmaz. Reparse point ve açılış anı yarışlarının tamamı için izinli Windows doğrulaması gereklidir.

### Ölçümler

| Durum | Sonuç |
|---|---|
| Geçti | Başlangıçta 107 Rust ve 264 Python. Son Rust testinde 75 + 13 + 1 + 23 + 2 + 1 = 115 geçti. Son Python 264 geçti. Matris 266 benzersiz giriş. Kilitli çevrimdışı debug derlemesi ve üç JS sözdizimi denetimi geçti |
| Geçti | 10 SQLite işlem sınırı ve 10 yarım tarama kesintisi. Aynı kayda yarışan iki yazıcı 40/40, ayrı görevleri değiştiren iki yazıcı 40/40. Kimlik sabitliği, farklı proje reddi, eski revizyon, iptal, bilinmeyen sonuçta otomatik yeniden deneme yasağı, geçiş ve işlem geri alma sınandı |
| Geçti | Normal WebView2 344 ms ve dar 341 ms. İkisinde de duraklatma, devam ve iki kayıttan eski olanı seçme geçti. İptal isteği başlatmadan önce ulaştı. Özellik kapalı 355 ms. Sohbet ve arama öz denetimleri korundu |
| Geçti | Sıralı arama 200 belge, 20 aynı sorgu × 3 tur. Her tur 20/20. Başlangıç p95 61,775 / 59,072 / 61,817 ms. Son p95 61,356 / 60,971 / 60,981 ms. Süreç açılışı dahil, geçmiş yazma hariç |
| Geçti | Önceki 13 karar senaryosu ve ayrı 24 sentetik örnek. 24 doğru, 0 yanlış, 8 seçim, 16 beklenen çekimserlik, 0 gereksiz güçlü model önerisi, 0 politika ihlali. Gerçek model çağrısı 0. 240.000 bellek içi kararda ortalama yaklaşık 34 ns. Bu ölçüm model kalitesi veya uçtan uca gecikme değildir |
| Atlandı | Varsayılan çalıştırmada 2 Python ve 3 Rust. Canlı Codex denemesi maliyet ve araç sınırı nedeniyle başlatılmadı |
| Başarısız | Ayrı çalıştırılan aynı 3 Rust testi bağlantı oluşturma aşamasında durdu. Dosya ve SQLite hardlink için Windows hata 5, junction için erişim engeli |
| Doğrulanamadı | Gerçek bağlantılara karşı uygulama davranışı, fiziksel güç kesintisi ve canlı sağlayıcı çıktısı. Sürüm yayını kapalı |

### Dosya bütünlüğü ve sonraki adım

`dist/rollback/phase3-before` 225 kaynak, `dist/rollback/phase3-final` 229 kaynak içerir. Her dizinde inventory.json, sources.zip ve bağımsız restore ağacı var. Boyut ve SHA-256 kontrolleri her giriş için uygulanır. Git çalışma kopyasındaki izinli kaynak, belge, test, tarif, sentetik benchmark, araç ve genel varlık manifesti kapsamda. Önceki fazdaki dışlamalar korunur. Gizli yollar, Git geçmişi, kişisel hafıza, kimlik bilgileri, özel medya, kullanıcının görev veritabanı ve derleme çıktıları kapsam dışı. Bu kaynak kopyaları kişisel veri kurtarma arşivi değildir. Git taraması yalnız 20 izlenen yol içindir. Ek envanter denetiminde 11 eski sentetik test eşleşmesi var. Fark denetimi başlangıç arşiviyle aynı oturumda yapıldı.

Öncelik gerçek bağlantı ve yan dosya yarışlarını izinli Windows ortamında doğrulamak. Sonrasında ancak harcama sınırı ve araç izolasyonu kanıtlanırsa yeni yetkilendirmeyle canlı uyumluluk sınanabilir. Kaynak geçmişinin sayfalanması ve yerel veritabanının sürüm düşürme stratejisi teknik borçtur.

## 19 Aralık 2026 — Faz 2 · Yerel görev yürütme

Başlangıçta 18 değişiklik ve 209 izlenmeyen dosya vardı. Önceki 40 öğeli arşiv doğrulandı.
`dist/rollback/phase2-before` içinde 222 izinli dosya, bunlardan 39'u Studio. Ayrı hedefte
boyut ve SHA-256 eşleşmesi 222/222. Arşiv özeti d9add3364398a62a4f02b163db1da8b060ebe1c7bfcd14187572442ec6065bab.
Önceki sonuç korundu. İlerleme ve durum ayrı, sürümlü SQLite tablolarında tutuluyor.
Harici yürütme kapalı. Kesinti sonrası devam açık kullanıcı eylemi gerektirir.

### Teslim ve kullanım

Dosyalarda ara → Klasör seç → Araştırma görevi → Ara ve kaydet. **Duraklat** ilerlemeyi saklar. Aynı klasörde **Son kaydı denetle** son tamamlanan kanıtları tekrar okur. **Devam et** için aynı sorguyu yaz. **Görevi iptal et** kaldığı noktadan devamı kapatır. Yeni bir arama ayrı bir kullanıcı eylemidir. Açık arama görünümünü kapatmak duraklatma ister. Uygulamayı zorla kapatmak son kesinleşmemiş adımları kaybettirebilir. Kaydedilmemiş sorgu metnini geri getirmez.

Bu bölüm aşağıdaki ilk teslim kaydının yerini alır. Proje başına bir güncel iş ve bir son tamamlanmış sonuç var. Birden çok bağımsız görevin arşivi yok. Durum ve önceki sonuç ayrı gösterilir. Örneğin iptal edilen yeni aramanın altında görünen doğrulanmış satırlar önceki tamamlanan kayda aittir. Çalışma sırasında gösterilen metin istek durumudur. Kayıtlı durum ve sayaçlar işlem dönüşünde veya yeniden denetlemede güncellenir.

### SQLite ve kesinti sözleşmesi

- Sürümsüz eski task/event tabloları yerinde kalır. Tek işlemle work/history ve user_version 2 eklenir. Tanınmayan sürüme yazılmaz. Eski 7. sonuç yeniden açıldı, 8. sonuç yazıldı, eski olay korundu.
- Proje kimliği kök yolu ve dosya sistemi kimliğine bağlı. Her değişimde beklenen sonuç sürümü ve görev revizyonu sınanır. IMMEDIATE işlemi görev ve geçmişi, bitişte ayrıca sonucu ve olayı birlikte yazar. Proje başına işletim sistemi kilidi canlı yazıcının yanlışlıkla kesilmiş sayılmasını önler. İki sürümü aynı veritabanında eşzamanlı çalıştırma.
- İlk dosya, her 16 dosya, her 8.192 satır ve duraklatma kontrol noktasıdır. Sıralı dosya yolu ve içerik özetlerinin zinciri ile yarım dosyanın özeti yeniden hesaplanır. Önceki baytlar doğrulama için yeniden okunur. Eşleştirme tamamlanan dosya ve satırları atlar. Sıra veya içerik değişmişse devam reddedilir. Yeni arama başlatılabilir. Eski tamamlanan sonuçların her biri bağımsız doğrulanır.
- Sorgu ve alıntı metni kalıcı kayda yazılmaz. Aktif işin normalize sorgu özeti, dosya konumları, özetleri ve sınırlı ara sonuçları yerel SQLite içindedir. Özet anonimlik sağlamaz. Kısa sorgular tahmin edilebilir. Son durumda imleç özet bilgisine indirgenir. Fiziksel güvenli silme iddiası yoktur.
- Durum geçişleri aşağıdadır. Bekleme ve belirsizlik durumları sözleşmede yer alır. Dış etki üreten canlı yürütücü yoktur.

| Durum | İzin verilen sonraki durumlar |
|---|---|
| İlk iş, tamamlandı, başarısız, iptal edildi | Yalnız yeni istekle hazır |
| Hazır | Çalışıyor, onay veya kaynak bekliyor, iptal edildi, başarısız |
| Onay bekliyor, kaynak bekliyor | Hazır, iptal edildi, başarısız |
| Çalışıyor | Yeni kontrol noktası, duraklatıldı, doğrulanıyor, başarısız, iptal edildi, onay veya kaynak bekliyor, sonucu belirsiz |
| Duraklatıldı | Açık devamla çalışıyor, iptal edildi, başarısız |
| Doğrulanıyor | Tamamlandı, duraklatıldı, başarısız, iptal edildi, sonucu belirsiz |
| Sonucu belirsiz | Otomatik geçiş yok. Dış uzlaştırma bu teslimde yok |

### Güvenlik sınırı ve Windows doğrulama listesi

Araştırma yolu sadece seçilen proje içinde metin okur. İzinli mesaj alanları dışındaki alanlar reddedilir. Kaynaktaki talimatlar veri kalır. WebView approved değeri yetki vermez. Eski SearxNG web aramasında Rust tarafında hedef, sorgu ve 60 saniye sınırına bağlı tek kullanımlık yerel pencere gerekir. Proje kapsamı eşleşir. Gerçek dış sorgu gönderilmedi. Bu onay genel amaçlı yetkilendirme altyapısı değildir.

C: NTFS olarak ölçüldü. Geçici dosyalar oluşturulup yeniden adlandırılabiliyor. Ayrı Windows denemesinde hardlink oluşturma hata 5, junction oluşturma erişim engeli verdi. Hangi koruma katmanının engellediği kesinleştirilemedi. Yönetici yetkisi, koruma değişikliği ve izin aşımı denenmedi. Dosya açılmadan yol bileşenlerinin reparse bayrakları, açıldıktan sonra aynı tanıtıcıdaki bağlantı sayısı, tür ve nihai yol denetleniyor. Normal dosya adını değiştirme deneyinde açık tanıtıcı eski içeriği, yeni okuma yeni içeriği verdi. Bu sonuç tüm yarış koşullarını kapsamaz.

İzinli, izole Windows oturumunda sentetik verilerle aşağıdakiler tamamlanana dek geniş dosya izinleri ve sürüm yayını kapalıdır.

1. `cargo test --manifest-path desktop/Cargo.toml --locked --offline --test workspace_identity -- --ignored` komutunda her iki bağlantı gerçekten oluşmalı ve uygulama erişimi reddetmeli.
2. İnceleme ile açma arasındaki dizin değişimi, açma sonrası bağlantı eklenmesi, üst dizin değişimi ve eşzamanlı yeniden adlandırma tekrar edilmeli. Kapsam dışı verinin okunmadığı ve değişmediği doğrulanmalı.
3. SQLite dosya yolu ve yan dosyaların kontrol ile yeniden açılış arasındaki değişim riski ayrıca sınanmalı. Şu anki ön kontrol bütün yarışları kapattığı iddiasını taşımaz.

### Teknik karar ve kaynaklar

| Bileşen | Tercih ve gerekçe |
|---|---|
| Görev ve eşzamanlılık | [rusqlite](https://github.com/rusqlite/rusqlite) MIT ve mevcut paketli [SQLite işlemleri](https://www.sqlite.org/lang_transaction.html) yeniden kullanıldı. Windows üzerinde kilit ve gerçek süreç kesintisi sınandı. Yeni veri tabanı motoru veya [Tokio](https://github.com/tokio-rs/tokio) MIT çalışma zamanı eklemek tek yerel yazıcı için gereksiz bakım getirir. Durum tablosu ve dosya imleci projeye özgü |
| Windows | Mevcut Windows API denetimleri ve standart Rust dosya kilidi. [Bağlantı türleri](https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions) ve [tanıtıcıdan nihai yol](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew) ile karşılaştırıldı. Ek sürücü veya ayrıcalık yok |
| Sağlayıcı | [Codex CLI 0.142.0](https://github.com/openai/codex/releases/tag/rust-v0.142.0) yerel sürümle eşleşiyor. Yardımda read-only, --ephemeral, --json ve --output-schema var. PATH takma adı uyarısı sürüyor. [Resmî exec belgesi](https://developers.openai.com/codex/noninteractive/) JSONL olaylarını anlatıyor. Kod Apache-2.0, hizmet koşulları ayrı. Tam ajanı çatallamak yerine yalnız türlendirilmiş sözleşme tercih edildi. Ham JSONL dönüştürücü, CLI çağrısı, oturum ve gerçek kota denemesi yok |
| Karar ve yetenek | [Topluluk yönlendiricisi](https://github.com/TypeSafeAI/typesafe-router) kapalı seçim kümesi için örnek. Lisans ve bağımlılık belirsizliği nedeniyle kod alınmadı. Basit Rust kuralları maliyetsiz ve sınanabilir. Mevcut yedi tarif ve dört MCP okuma aracına otomatik çalıştırma eklenmedi. Yerel arama, Codex ve agy için türlendirilmiş kayıtlar var. Keşif, kurulum, sağlık, doğrulama ve izin ayrı. Yeni aday doğrulanmadan yürütücüye bağlanamaz |
| Arayüz | Mevcut WebView2 ve rfd kullanıldı. Yeni web çalışma zamanı, paket, servis veya model eklenmedi |

Sadece yerel arama önerisi kullanıcı akışına bağlı. Genel karar kuralları araç izni vermez. 13 sabit örnek yerel seçimi, varsayımsal uygun inceleme önerisini ve 11 çekimser kalma durumunu sınar. Bu örnekler bağımsız saha ölçümü değildir. Model eklenmedi. Gelecekte ayrı, etiketli görevlerle başarı, gereksiz çağrı ve maliyet ölçülmeli. agy PATH üzerinde bulunmadığı için kullanılamıyor. Masaüstü uygulaması CLI yerine geçmez.

### Son doğrulama

| Durum | Kanıt |
|---|---|
| Geçti | İlk kontrolde Python 264 ve Rust 96. Son kontrolde Python 264 geçti, 266 test girdisi. Rust 69 + 13 + 23 + 2 = 107 geçti. Kilitli çevrimdışı debug derlemesi ve üç JS sözdizimi kontrolü geçti |
| Geçti | Önceki 10 işlem sınırı kesintisi ve yeni 10 gerçek tarama kesintisi. Yeni süreçler ilk dosyadan sonra kapandı, yeniden açılışta duraklatılmış görüldü, açık devamla üç sonuç tek kez üretildi. Dosya ortasında satırdan devam ve 20 sonuç sınırında kesilmiş doğrulama ayrıca geçti |
| Geçti | 40 ek iki yazıcılı yarışta tek kazanan. Eski revizyon, iptal sonrası devam, yanlış sorgu, yanlış proje, değişmiş/eksik/bozuk kaynak, sentetik talimat, eski onay ve veritabanı geçişi sınandı |
| Geçti | Normal 363 ms, dar 392 ms, kapalı özellik 376 ms. İlk ikisinde duraklatma ve devam görüldü. İptal isteği tarama başlamadan ulaştı. Kayıtlı işi iptal etme Rust testinde sınandı |
| Geçti | 200 belgede aynı 20 sorgu üç turda 20/20. p95 87,857 / 81,248 / 81,270 ms. Toplam 60 çalıştırma, 20 benzersiz sorgu |
| Geçti, taklit | Başlatma, olay sırası, iptal, zaman aşımı, kota, oturum, beklenmeyen olay, eksik akış, yanlış proje ve geçersiz satır. Sağlayıcı süre sınırına uymalı. Kilitlenen gerçek süreç üzerinde zorunlu durdurma doğrulanmadı |
| Atlandı | Varsayılan Python 2, Rust 2 |
| Başarısız | Ayrıca zorlanan iki Rust bağlantı testi kurulumda durdu. Varsayılan atlananlarla aynı iki test |
| Doğrulanamadı | Bağlantılarla gerçek erişim reddi, fiziksel güç kaybı, gerçek sağlayıcı, ağ ve yerel onay penceresinin uçtan uca gönderim davranışı |

### Kopyalar ve kalan işler

Son kopya `dist/rollback/phase2-final` altında 225 dosya içerir. Her iki yeni dizinde inventory.json, sources.zip ve boş hedefe açılmış restore bulunur. Seçim Git indeksi ve yok sayılmayan çalışma kopyasındaki desktop, src, tests, scripts, skills, docs, benchmarks, tools, kök proje belgeleri, pyproject.toml ve assets altındaki yalnızca README ile manifest dosyasını kapsar. Gizli yollar, Git geçmişi, .github, yerel hafıza, hafıza şablonları, workspaces, ortam ve anahtar dosyaları, özel medya, uygulama verisi, önbellekler, derleme ürünleri ve bağımlılık paketleri hariç. Sızıntı desenlerinin 11 eşleşmesi test ve doğrulama örneklerinde incelendi. Bunlar tam bilgisayar veya kişisel veri yedeği değildir. Geri dönüş için yeni bir klasöre açıp envanterle karşılaştır. Eski program ve yeni program aynı görev veritabanına eşzamanlı yazmamalı.

Fark incelemesi aynı oturumda başlangıç kopyasına göre yapıldı. **Sonraki öncelik** gerçek bağlantı ve yarış testlerini izinli Windows ortamında tamamlamak. Sonra sağlayıcı yetkisi verilirse sürüme bağlı JSONL ayrıştırma, gerçek süreç iptali ve sadece izinli örnekle salt okunur sınama değerlendirilebilir. Bu aşamada canlı yürütme kapalı.

## 19 Aralık 2026 — Yerel araştırma görevi

[Denetim raporu bölüm 10](arsiv/EMINHUB_DENETIM_2026-12-19.md) için ilk yerel uygulama. Kaynak ve debug derlemesi güncellendi. Kurulu Studio ve dağıtım paketi değiştirilmedi. Yayın kapısı kapalı.

### Kullanım ve davranış

Dosyalarda ara → Klasör seç → Araştırma görevi. Metni gir, Enter veya **Ara ve kaydet** ile çalıştır. Aynı projeyi yeniden seçip görünümü açınca son kesinleşmiş kayıt denetlenir. **Son kaydı denetle** kaynakları tekrar okur. Tab ile ilerlenebilir. İptal kesinleşmiş işlemi geri almaz. Kayıtlar proje başına tek son aramayla sınırlı. Yarım taramaya kaldığı satırdan devam edilmez. Eski kayıt korunur. Yeni ve önceden eşleşmemiş dosyalar için yeniden arama gerekir.

- Veritabanı `%LOCALAPPDATA%\EminHub\Research\tasks.sqlite3`. Proje anahtarı, sürüm, göreli yollar, satır, eşleşme konumu, SHA-256, taranan dosya sayısı ve kapsam bilgisi yerelde düz metin tutulur. Yol adları hassas olabilir. Sorgu ve alıntı saklanmaz. Olay tablosunda proje anahtarı, sürüm, eşleşme sayısı ve zaman var. Kasa yedeği bu depoyu içermez.
- Araştırma yolu yerel Rust metin taraması ve SQLite kullanır. Model, dış ağ, kurulum, abonelik ve ek ücret yok. Bu tespit yeni yolun kod incelemesine dayanır. Tüm uygulamanın ağ trafiği ölçülmedi.
- İzinli metin dosyaları, en fazla 10.000 girdi, 1 MiB/dosya, 64 MiB tarama bütçesi, 20 satır. Kısıtlı tarama uyarısı yokluk kanıtı sayılmaz. Dosya değiştiğinde, kaybolduğunda veya erişim kesildiğinde eski alıntı gösterilmez. Taşınan proje yeni kimlik alır.
- Aynı sürüm için tek yazıcı SQLite IMMEDIATE işlemi içinde kaydı ve olayı kesinleştirir. Eski sürüm açık hata verir. Devre dışı bırakmak için `EminHub.exe --no-research-tasks` kullan. Görünüm ve ilgili IPC kapanır. Veriler silinmez.

### Kaynak koruması ve doğrulama

Başlangıçta 18 değiştirilmiş, 207 izlenmeyen dosya vardı. Yerel geri dönüş dizini `dist/rollback/studio-20261219/` Git kapsamı dışındadır. `inventory.json` yol, boyut ve SHA-256 içerir. `sources.zip` içinde 37 izlenmeyen Studio kaynağı, bu plan, CHANGELOG ve derleme testinde kullanılan doğrulama JSON’u var. Arşiv SHA-256 değeri `868277845382dad32f9c80db1d658d075ec7a2921373802a13a1e41f8635066e`. Ayrı restore klasöründe 40/40 dosya özgün kopyayla eşleşti. Bu, tüm çalışma alanının yedeği değildir. Sızıntı desenleri üç test satırını işaretledi (handoff.rs 119/121 ve python_contracts.rs 198). Test bağlamı kontrol edildi, içerikler rapora alınmadı.

Geri dönüşte önce özelliği kapat. Kaynak geri dönüşü gerekirse arşivi boş hedefe aç, envanterle doğrula ve yeni çalışmaları ayrı tut. Yeni research_task.rs ve research_task.js eski arşivde yoktur. Önceden var olan dosyaların üzerine doğrudan yazma.

| Deney | Gözlenen sonuç |
|---|---|
| Kilitli çevrimdışı Cargo testleri | 96 geçti, 2 varsayılan atlama |
| Ayrı Windows bağlantı deneyi | **2 başarısız**. hardlinks_are_rejected için Windows hata 5, junction_substitution_after_review için New-Item erişim engeli. İki test de bağlantı kurulumunda durdu. Güvenlik davranışı doğrulanmadı |
| Python kontrolü ve matris | 266 girdiden 264 geçti, 2 atlandı. Matris 266 benzersiz girdi. Git taraması yalnız 20 indeks dosyasını kapsıyor |
| Yerel görev testleri | Aynı dosya adında iki proje, taşınma, değişim, eksik dosya, uzun satır, boyut sınırı, bozuk UTF-8, iptal ve sentetik işaretçinin depoda bulunmaması geçti |
| Çakışma ve kesinti | İki yazıcı 40 ek tekrarda tek kazanan. Alt süreç 5 kez COMMIT öncesi, 5 kez hemen sonrası sonlandırıldı. 10/10 son kesinleşmiş kayıt ve olay sayısı tutarlı. Fiziksel elektrik kesintisi denenmedi |
| WebView2 debug ve Node | Normal 380 ms, dar 400 ms, özellik kapalı 371 ms. Çıkışlar 0. İlk ikisinde gerçek geçici projede odak, form gönderimi, dialog yeniden açma ve iptal doğrulandı. JS sözdizimi geçti |

Son debug ikilileriyle `scripts/arsiv/benchmark_studio_search.py --documents 200 --queries 20` eşlenmiş karşılaştırması. Bu deney süreç başlatma dahil mevcut sıralı CLI aramasının regresyonunu ölçer. Görev kaydı yazma süresini ölçmez.

| Tur | Önce p95 ms | Sonra p95 ms | Fark | Doğru önce / sonra |
|---|---:|---:|---:|---|
| 1 | 91,122 | 86,025 | −%5,59 | 20/20 · 20/20 |
| 2 | 81,834 | 83,817 | +%2,42 | 20/20 · 20/20 |
| 3 | 80,559 | 79,313 | −%1,55 | 20/20 · 20/20 |

Hiçbir tur %15 artış eşiğini aşmadı. İkinci turda önce yeni ikili çalıştırıldı. Önceki ikili arşiv klasöründe before.exe olarak korundu. Karşılaştırma ve fark incelemesi aynı oturumda yapıldı.

**Sıradaki doğrulama** izinli ve izole bir Windows ortamında `cargo test --manifest-path desktop/Cargo.toml --locked --offline --test workspace_identity -- --ignored` komutunu yeniden çalıştırmak. İki test geçene kadar sürüm ve daha geniş dosya yetkisi kapalı.

## 18 Aralık 2026 · Yerel doğrulama

- Temiz kaynak derlemesi, normal ve dar WebView2, akış ve cihaz iptali,
  geçici kurulum ve kurulu dosya denetimi geçti. ZIP SHA-256 değeri
  `f3f5e81b7954cb28bfcac173ada12735e871bf7c1da9a2db1887a8aba3f9b2ee`.
- Studio klavye denetimleri ve eski sonuçların kaldırılması yerel WebView2
  testlerinde doğrulandı. [İnceleme dalındaki iş akışı](https://github.com/eminWLP/EminHub/actions/runs/50232553495)
  yalnızca o daldaki Python testlerini ve paketini kapsıyor.
- 260 Python testinden 258'i geçti. Windows bağlantı izinleri nedeniyle
  hardlink ve junction testleri atlandı. Temiz Windows kurulumu ayrıca sınanmalı.
- Yukarıdaki ZIP'ten kurulan Studio ile Qwen3:8b ilk metni soğuk başlatmada
  48.816 ms sonra gösterdi. Aynı istemin 10 sıcak tekrarında ilk metnin
  ortanca süresi 202,5 ms (185–259 ms), yanıtın tamamlanma süresi 291,5 ms
  (273–346 ms) oldu. İptal sonrası yeni yanıtın ilk metni 266 ms sürdü.
  Aynı istemin önbellekten yararlanması mümkün. Farklı istemlerle günlük
  sohbet hızını ve uzun bağlam performansını ayrıca ölçmek gerekir.
- Dört işlemle on turda eski içeriğe dayanan 30 yazma girişimi reddedildi.
- Python metin aramasında 60 sentetik sorgunun tamamında tarama tamamlandı.
  İlk beş sonuçta kaynak yakalama oranı %96, satır yakalama oranı %90 oldu.
  Cevabı olmayan 10 sorguda yanlış eşleşme olmadı. İki cevaplı sorguda
  sonuç bulunamadı. Doğrulama kümesi ayar yapmak için kullanılmamalı.
  Uzun süreli sentetik testin sonucu için tamamlanma kaydı ve bellek örnekleri
  ayrıca doğrulanmalı.

18 Aralık 2026 · Windows x64 · Yerel çalışma ağacı

## Sürekli geliştirme ilkesi

EminHub için bitiş tarihi, son sürüm veya sabit aşama sayısı yoktur.
Her teslimin ölçülebilir bir bitiş koşulu vardır. Bir teslim tamamlandığında
sonuçları bir sonraki geliştirme kararına temel olur. Yeni ihtiyaçlar ortaya
çıktıkça çalışma alanları eklenebilir, birleştirilebilir veya yeniden açılabilir.

### Her sürümden sonra

1. **Sonucu değerlendir.** Hangi kullanıcı işinin kolaylaştığını, hangi
   hataların sürdüğünü ve hangi varsayımların yanlış çıktığını kaydet.
   Ölçüm yoksa bilinmiyor olarak işaretle. Kişisel içerikleri rapora taşıma.
2. **İş listesini yenile.** Kullanıcı geri bildirimlerini, test açıklarını,
   teknik borcu, bağımlılık değişikliklerini ve yeni fikirleri birlikte incele.
   Liste boşsa günlük iş akışını baştan sona dene ve en çok zorlanılan
   adımı belirle. Yeni özellik için yeterli gerekçe yoksa bakım ve güvenilirliğe dön.
3. **Öncelik seç.** Veri kaybı, gizlilik ihlali ve çalışmayan temel akışlar
   önce gelir. Diğer işleri kullanım sıklığı, beklenen fayda, maliyet ve
   geri alınabilirliğe göre sırala. Bir iş engelliyse gerekçesini kaydet
   ve bağımsız bir işe geç.
4. **Küçük bir değişikliği doğrula.** Başlangıç ölçümünü, beklenen sonucu,
   kabul testini ve geri dönüş yolunu belirle. Sonucu önceki sürümle karşılaştır.
   Fayda sağlamayan denemeleri varsayılan hâle getirme.
5. **Devam noktasını bırak.** Değişiklik günlüğünü ve ilgili test kayıtlarını
   güncelle. Aşağıdaki tabloya sıradaki somut işi, nedenini ve başarı ölçütünü
   yaz. Yeni sürümde aynı döngüyü tekrarla.

Model, donanım, ücretsiz kullanım koşulları veya kullanıcı öncelikleri
değiştiğinde sürüm sonunu beklemeden ilgili kararı yeniden değerlendir.
Ücretsiz çalışma, yerel veri kontrolü ve dış paylaşım onayı korunur.

### Güncel iş listesi

18 Aralık 2026 saat 04.18'de başlayan yerel doğrulama turu saat 05.19'a
kadar sürüyor (Türkiye saati). Bu aralıkta aynı çalışma ağacında ikinci
bir tur başlatma. Bu not belirtilen saatten sonra geçersizdir.

| Durum | İş ve gerekçesi | Başarı ölçütü |
|---|---|---|
| Doğrulandı | Yerel Studio kaynaklarını ayır. | Kurulum ve iptal betikleri dahil 51 seçili girdiden boş dizinde çevrimdışı paket üretildi. |
| Yerelde sınandı | Sürümü uygulamada göster ve paket doğrulamasını CI sürecine bağla. | Cargo sürümü, arayüz ve CLI eşleşiyor. Uzak CI henüz çalıştırılmadı. |
| Yerelde sınandı | Kesintiden sonra kullanıcı verisini kurtar. | Özgün metinler ayrı dizinde açılıyor. İki yerel paket arasında geri dönüş sınandı. Fiziksel güç kesintisi sınanmadı. |
| Yerelde sınandı | Projeye özel kasa ve son klasöre dönüş. | Aynı isimli klasörlerde görevler ve kasa araması ayrıldı. Genel SQLite, sohbet ve devir kapsamları hâlâ ayrı ele alınmalı. |
| Yerelde sınandı | Türkçe arama performansını ölç ve iyileştir. | 1.000 sentetik belgede 100 doğru sorgu. Sıralı CLI ölçümünde p95 363,162 ms'den 190,999 ms'ye düştü. |
| Yerelde sınandı | Proje için sohbet ve görev devrini ayır. | İki pencerede yapılan WebView2 sınamalarında sohbet, ek ve devir alanları diğer projeye taşınmadı. |
| Yerelde ölçüldü | Gerçek model ve arayüzle günlük akışı ölç. | İlk metin ve tamamlanma canlı modelde, iptal ve yeniden deneme sentetik akışta ölçüldü. |
| Yerelde sınandı | Projeye bağlı görev devrinde kaynak değişimini algıla. | Yeniden açılan kayıtta aynı, değişmiş ve kayıp kaynaklar birlikte doğrulandı. Okunamayan metin ayrı gösteriliyor. |
| Yerelde ölçüldü | İlk yanıt gecikmesini ayrıştır. | Model yükleme ve bellekte tekrar ölçüldü. Canlı iptal sonrası taslakla yeni istek tamamlandı. |
| Yerelde ölçüldü | Bellekteki modelde iptal ve tekrar. | --compare --cancel ile iptal sonrası ilk metin 239 ms. |
| Yerelde sınandı | GPU kilidini beklerken kuyruk durumunu göster. | Rust kilit ve iptal testleri geçti. WebView2 ve sentetik sunucuyla iki denemede yeniden istek 481 ve 562 ms bekledi. Eski bildirimler yok sayıldı. |
| Yerelde sınandı | Kuyruk zaman aşımını, kilit hatasını ve iptali ayır. | 40 ms sınırla zaman aşımı ve yeniden deneme geçti. WebView2 testinde ikinci istek 241 ms bekledi. Modelin bellekte olup olmadığı kilit alındıktan sonra sorgulandı. |
| Birim testi geçti | Cihaz seçiminde iptali kaydet. | İptal edilen işlem başlamadan kilit bırakıldı. Sonraki işlem GPU kullanabildi. |
| Yerelde sınandı | Bellek sorgusunda iptali arayüzden doğrula. | Sentetik sunucuda /api/ps geciktirildi. Yalnız yeniden deneme /api/chat isteği gönderdi. İki iptal senaryosu temiz paket kontrolüne eklendi. |
| Yerelde sınandı | Projeye dönmek için açık araştırma penceresinden geçiş ekle. | 12 geliştirme derlemesi ölçümünde ilk model listesi isteğinin işlenmesine kadar medyan 388 ms, proje sohbetine geçiş 9,4 ms. Alıntı, taslak ve ek ayrımı sınandı. |
| Yerelde sınandı | Sohbet yedekleme kapsamını göster. | Alan değişince sohbet seçimi temizleniyor. Önceki alandaki taslak korunuyor. Emoji sınırı arşivle uyumlu. |
| Sürüyor | Dayanıklılık ve kurtarma kayıtlarını denetle. | Studio döngülerinin sıra, iptal, gecikme ve bellek örneklerini incele. Eksik süreyi tamamlanmış sayma. |
| Ortam bekliyor | Windows dosya bağlantısı korumalarını doğrula. | İzinli NTFS ortamında iki test de atlanmadan geçer. |
| Yerelde ölçüldü | Başlatma ve proje geçişini paketlenmiş sürümde ölç. | 15 normal ve 15 dar pencere açılışında çevrimdışı model listesi isteğine kadar medyan 341 ve 334 ms. Projeye geçiş 6 ve 8,5 ms. Bu test model yüklemiyor. |
| Yerelde sınandı | Normalleştirme sonucu kayan arama alıntılarını düzelt. | Beş farklı Unicode önekiyle iki arama türü geçti. 9.000 belgede 240 doğru sorgu. Metin tamponunu tekrar kullanınca medyan 1.755,654 ms'den 1.568,129 ms'ye indi. |
| Yerelde sınandı | İki uygulamada görev kaynaklarını karşılaştır. | Ters sıra, Türkçe, CRLF, aynı, kayıp, değişen ve okunamayan kaynaklarla dört karşılaştırma geçti. |
| Yerelde sınandı | Kurtarma ve çakışma testlerini tekrarla. | 600 saniyelik ayrı testlerde 191 geri alma ve 494 kesinti döngüsü. Ayrıca dört bağımsız yazıcıyla 100 turda 300 eski yazma reddedildi. |
| Yerelde sınandı | Paketlenmiş sürümde sorguları denetle. | 9.000 belgede 120 benzersiz sorgu doğru dosya, satır ve alıntıyı buldu. CLI SHA-256 özeti kaydedildi. |
| Yerelde sınandı | Arama sınırlarını göster. | Studio uyarısı ve CLI durum komutları sınandı. Eski CLI çıktısı korunuyor. |
| Sürüyor | Genişletilmiş dayanıklılık döngüsünü ölç. | Geçici veride sohbet hazırlığı, görev devri, arama ve geri yükleme sınanıyor. Tamamlanma kaydı ve bellek örnekleri denetlenecek. |

### Son yerel tur · 18 Aralık 2026

Birleşik --compare --cancel denemesi 66,2 sn sürdü. Yüksüz başlangıçta
ilk metin 45.011 ms, bitiş 60.662 ms. Bellekte tekrar 161 / 252 ms.
Bellekte iptal denemesinde ilk metin 198 ms, arayüz iptali 3 ms,
yeniden gönderimden ilk metne 239 ms, bitişe 334 ms. Tek örnekte
hem model hem istem önbelleği sıcak olabilir. GPU bekleme süresi henüz
ayrı ölçülmedi. Bu veriler standart ayarları değiştirmek için yeterli değil.

Qwen3 8B, Windows debug, aynı istemle bir çift ölçüm. Yerel /api/ps ile
modelin başlangıçta yüklenmediği ve ikinci denemede bellekte olduğu doğrulandı.
İlk metin ve tamamlanma sırasıyla 44.698 / 60.355 ms ve 202 / 291 ms.
İstem önbelleği etkisi ayrıştırılmadı. Kalıcı model ayarı değiştirilmedi.

Ayrı canlı --cancel denemesinde OLLAMA_KEEP_ALIVE=0 ile ilk metin
47.875 ms, arayüzde iptal 2 ms, yeniden gönderimden ilk metne 60.579 ms,
tamamlanmaya 76.233 ms. Bu süreler modelin durma anını göstermez.
Dar WebView2, sentetik iptal ve canlı tekrar geçti. Rust 75 ve Python 233
test geçti, her dilde iki test atlandı. Denemeler yerel debug derlemesinde.

### İlk ölçüm · 18 Aralık 2026

Windows debug derlemesi, tek WebView2 denemesi. Gönder düğmesinden
ilk boş olmayan metnin arayüzde işlenmesine 47.725 ms, yanıt sonuna
65.166 ms geçti (yerel Qwen3 8B). Sunucu başlangıcı dahil test 69,0 sn.
Bu tek örnekten tipik hız veya gecikmenin nedeni çıkarılamaz.

Sentetik yerel sunucuda ilk metin 133 ms, iptal düğmesinin arayüzde
işlenmesi 2 ms, tekrar gönderimden ilk metne 654 ms ve bitişe 660 ms.
İki istek eşleşti. İptal süresi modelin durma süresini ölçmez.
75 Rust ve 233 Python testi geçti. Her iki dilde ikişer test atlandı.
Yerel araç zincirinde rustfmt bulunmadığı için biçim denetimi yapılamadı.
Yeni paket üretilmedi.

### Önceki yerel tur · 17 Aralık 2026

Studio 0.2.0-preview.1, dist/verified içinde 956d3638121a son ekli ZIP
ve JSON raporu. Temiz kaynak derlemesinde 74 Rust testi, Python'da 233 test
geçti. Her dilde ikişer bağlantı testi atlandı. Normal, dar ve geçici kurulum
WebView2 denetimleri geçti. 96 yönlendirme ve 16 gizli bilgi örneğinde
iki istemci eşleşti. Temiz Windows ve uzak CI henüz doğrulanmadı.

Ara derlemede 20 çevrimdışı uygulama sınamasının p95 süresi 419,44 ms.
Bu süre açılış, sentetik arayüz etkileşimi ve kapanışı birlikte kapsar.
Sıcak dosya önbelleğiyle yapılan arama karşılaştırması ayrı bir CLI
ölçümüdür. Eşzamanlı derleme sırasındaki ilk p95 771,147 ms ölçüldü.
Önceki çekirdek denemesinde 120 saniyede 25 tur tamamlandı. İki saatlik
masaüstü dayanıklılık hedefi açık.

### Önceki temiz paket

`python scripts/verify_studio_source.py` ile Studio 0.1.0 derlendi.
Paket ve girdi özetleri dist/verified altında 628f9ac94eb2 son ekli ZIP
ve JSON dosyalarında. Normal ve dar WebView2 kontrolleri, 66 Rust ve
231 Python testi geçti. İki dilde ikişer Windows bağlantı testi atlandı.
Eski paket korundu. Temiz Windows, Git kopyası ve uzak CI henüz doğrulanmadı.

## Güncel uygulama sırası · 17 Aralık 2026

Bu bölüm iş sırasını belirler. Aşağıdaki eski denetimler tarihsel kanıttır.
Bir özellik kodda bulunduğunda, kullanıcı akışı sınandığında ve sürüm adayı
doğrulandığında ayrı ayrı kayda geçer. Güncel aşama paket doğrulaması.

**Ürün hedefi** — Emin bilgisayarı açtığında kaldığı projeye dönebilsin.
Son kararı ve sıradaki işi kaynağıyla bulsun, gerekirse bir ajandan yardım
alsın, değişikliği inceleyip uygulasın. Uygulama kapanırsa işini kurtarabilsin.
Bu akışın kayıt, arama ve kurtarma bölümleri Python, internet ve Ollama
olmadan çalışmalı. Ücretli API, barındırma ve GPU kiralama gerekmeyecek.

### İlk teslim · Kaynaktan kurulabilen Studio

1. Git'in izlediği içerikle çalışma ağacını karşılaştır. Yerel incelemede
   desktop altında 0 izlenen, 36 izlenmeyen dosya var. Önceden yapılmış
   değişiklikleri koru. Kaynaklar, kilit dosyası, derleme betikleri, belge,
   örnek ve testler için izin listesi çıkar. Kişisel hafıza, kullanıcı
   profili, ham medya, arşivler ve çalışma günlüklerini dışarıda tut.
2. Geçici, boş dizine yalnızca izin verilen girdileri kopyala. Önceki
   target ve dist dizinlerinden yararlanmadan kilitli derleme yap.
   Eksik dosya ve beklenmeyen özel veri için olumsuz test ekle.
3. Studio sürümünü Cargo.toml üzerinden paket adına, uygulama bilgisine
   ve sürüm raporuna bağla. Klasik Python paketinin sürümünü ayrı tut.
   Derleyici sürümü, kaynak özeti, dosya listesi ve SHA-256 kaydedilsin.
   Aynı işlevi sağlayan iki derlemenin bayt bayt eşit olduğunu varsayma.
4. Mevcut Windows CI işine Clippy, Studio paket denetimi ve uygun ortamda
   WebView2 sınaması ekle. Masaüstü oturumu yoksa sonucu bekliyor olarak
   işaretle. Yerel deneme ve uzak CI kanıtlarını ayrı tut.
5. ZIP'i boş klasöre çıkar. Python kurulu olmayan temiz Windows oturumunda
   EXE ve CLI açılışını, WebView2 eksikliği açıklamasını, çevrimdışı not
   oluşturma, arama ve tekrar açmayı doğrula. Eski paketi koru.

**Çıkış koşulu** — İzin listesinden tek komutla çalışan paket, eşleşen
dosya özetleri, kurulum kaydı ve başarısız durumda geri dönüş talimatı.
Eksik kanıt varsa önizleme etiketi kalır. Dış paylaşım ayrı onay gerektirir.

### Mevcut önceliklere göre sonraki teslimler

| Sıra | Kullanıcının elde edeceği sonuç | Doğrulama ve geri dönüş |
|---|---|---|
| Veri güvenliği | Onayladığı dosyanın yalnızca incelediği sürümü değişir. Güncelleme kesilirse yarım kalan işlemi görebilir. | İzinli NTFS ortamında hardlink ve junction testlerini çalıştır. Önizlemeden sonra dosyayı değiştir, yazma sırasında süreci durdur, hedef çakışması ve bozuk yedek dene. Kök dışında sıfır yazma, özgün veya kurtarılabilir içerik ve eski sürümle açılış zorunlu. |
| Projeye dönüş | Başlangıç ekranında son proje, açık işler, son karar ve kaynakları görünür. İlk açılışta boş durum, örnek akış ve yerel model durumu anlaşılır. | İki sentetik projede aynı adlı belgeler oluştur. Proje değiştirip yeniden başlat. Arama, taslak, not, sohbet ve devirde diğer projeden sıfır kayıt gelsin. Eski klasörleri otomatik taşımadan elle açmayı koru. |
| Kaynaklı arama | Tek aramada not, görev ve dosya sonuçları bulunur. Sonuç belgeyi ve ilgili satırı açar. Gömme modeli yoksa metin araması kullanılabilir. | Sabit Türkçe doğrulama kümesinde önceki sonuçları aynı koşullarda tekrarla. Silinen dosyaları ve yanıtsız sorguları dene. Yeni dizini ayrı üret, doğrulama başarısızsa eski dizine dön. |
| Ajanlar arasında devam | Kullanıcı yerel model, Codex veya Antigravity için hedefi, ilgili kaynakları, son testi ve kalan işi tek ekranda inceleyebilir. | Kota bilinmiyor, kota bitti, çevrimdışı ve eski kaynak senaryolarını dene. Sağlayıcı veya içerik değişince onayı yenile. Onaysız dış istek ve otomatik komut çalıştırma sıfır olmalı. Elle aktarım her zaman açık kalsın. |
| Ortak çekirdek ve modüller | Masaüstü, CLI ve MCP aynı erişim kurallarını kullanır. İsteğe bağlı modül durduğunda Studio açık kalır. | Mevcut Rust kütüphanesinden başla. Her istemcide aynı sentetik girdilerle sonuçları karşılaştır. Sahte modülle zaman aşımı, iptal, yeniden başlatma ve VRAM sınırı dene. CreatorForge kaynağı ve gerçek giriş çıkış biçimi doğrulanınca adaptörü bağla. Modül devre dışıyken temel iş akışı geçmeli. |
| Günlük kullanım ve sürüm | Klavyeyle kullanım, ekran okuyucu, yüksek ölçekleme, karanlık tema ve isteğe bağlı sistem tepsisi tutarlı çalışır. | 620 × 510 pencere, %125 ve %150 ölçek, Türkçe giriş, odak sırası ve gerçek çıkış sınanır. Tepsiyi kapatma seçeneği korunur. Aynı adayla iki saatlik kullanıcı akışı ve güncellemeden geri dönüş tamamlanır. |

### Mimari kararlar ve ölçüm

- Önce mevcut Rust kütüphanesinde proje kimliği, erişim, yedekleme ve
  işlem durumunu ortaklaştır. Arayüz seçim ve önizlemeyi yönetsin. Ayrı bir
  arka plan sürecine ancak birden çok istemci ya da modül için ölçülmüş
  ihtiyaç varsa geç. Varsayılan olarak ağ dinleyicisi açma.
- Projeye dönüşte yalnızca açıkça seçilen kökü ve izin verilen kaynakları
  kullan. Geçmişi saklamak isteğe bağlı olsun. Windows hesabına bağlı
  arşiv ile başka makineye taşınabilen dışa aktarımı farklı anlat.
- RTX 4060, i5-12400F ve 32 GB RAM üzerinde model kapalıyken ve açıkken
  ayrı ölç. Önerilen başlangıç hedefleri, 20 soğuk açılışta kullanılabilir
  ekran için p95 en fazla 3 saniye, 1.000 sentetik belgede 100 sıcak metin
  sorgusunda p95 en fazla 500 ms ve iptal geri bildirimi en fazla 1 saniye.
  Bunlar ölçülmüş sonuçlar değildir. Model yüklenmesi ile ilk yanıtı ayrı raporla.
- Mevcut iki saatlik betik sentetik Rust çekirdeğini çalıştırıyor. Ayrı
  masaüstü koşusunda gerçek WebView2, sohbet, iptal, proje değişimi, arşiv,
  yeniden açma ve Ollama bağlantı kaybını döngüye al. Süre, bellek, hatalar
  ve son başarılı adımı kaydet. Kesilen koşuların sürelerini toplama.
  Çökme, kalıcı kilitlenme, veri kaybı veya proje sızıntısı sürümü durdurur.
- Her teslimde değişiklik günlüğü, test matrisi ve bu bölüm güncellensin.
  Kanıt satırında kaynak özeti, ortam, komut, geçen/başarısız/atlanan
  kontroller, kalan risk ve geri dönüş yolu yer alsın.

## 17 Aralık · Sohbet arşivi güncellemesi

Studio, açık sohbetleri ve taslakları ayrı bir .ehchat dosyasında saklayıp
doğrudan arayüze geri alabiliyor. Arşiv isteğe bağlı ve Windows hesabına bağlı.
Ekler dahil değil. Otomatik tam geçmiş kaydı yok. Studio yedeğinin biçimi değişmedi.

66 Rust ve 228 Python testi geçti. İki Python testi atlandı. Ayrı çalıştırılan
iki Rust bağlantı testi Windows izinleri nedeniyle hazırlıkta başarısız oldu.
Normal ve dar WebView2 testleri, sentetik vektörlerle Python uyumluluğu ve
ZIP içerik doğrulaması geçti. Sonraki adım izinli Windows ortamında bağlantı
testlerini ve temiz kurulumdan yükseltme senaryosunu doğrulamak.

## 17 Aralık · Önceki yerel uygulama durumu

Aşağıdaki ilk denetim tarihsel başlangıçtır. Güncel paket için dist içindeki
EminHub-Studio-Windows-x64.zip.sha256 dosyasını esas al.

- Rust paketi, simge, görev çubuğu, normal ve 620 × 510 WebView2 sınamaları geçti.
  64 Rust testi ve 228 Python testi geçti. Her iki dilde iki Windows bağlantı
  testi izin bekliyor. Rust CI bu testleri zorunlu çalıştıracak şekilde ayarlı.
- Seçimli birleşik yedek, Windows koruması, etkin taslak, kasa tercihi, yerel
  model profili, arama ve dosya düzenleme akışları eklendi. Günlükler düz
  metin. Yarım dosya yazımı otomatik onarılmıyor. Tam sohbet arşivi dahil değil.
- Türkçe doğrulamada 60 sorgu ile Recall@5 0,96, satır geri çağırma 0,94,
  MRR@5 0,917 ve 10 yanıtsız sorguda sıfır yanlış sonuç ölçüldü.
  Gerçek Qwen3 sohbeti geçti. Gömme testi sentetik.
- Test envanterinde 28 ad eşleşmesi, 2 izin bekleyen test, 160 olası
  karşılık, 10 klasik paket testi ve 30 eşlenmemiş senaryo var.
  Candidate sütunu incelenecek kodu gösterir. Davranış eşitliği kanıtı değildir.
- Ürün şartnamesi 1.4.1 ile karşılaştırmada Rust istemcilerinin işlem kilidi
  ve VRAM kontrolü mevcut. Bağımsız Core, CreatorForge adaptörü ve gerçek
  modül süreçlerinin yaşam döngüsü, sistem tepsisi, proje bazlı birleşik
  hafıza ve tüm klasik araçların taşınması açık. Bu çalışma ağacında
  CreatorForge kaynağı bulunmuyor.
- Temiz Windows, güncellemeden geri dönüş, uzak CI, ekran okuyucu,
  gerçek gömme modeli, büyük kasa karşılaştırması ve iki saatlik kesintisiz
  kabul testi tamamlanmadan genel sürüm doğrulanmış sayılmamalı.
  scripts/arsiv/test-studio-soak.ps1 sentetik çekirdek döngüsünü çalıştırır.
  İlk koşu 164 turdan sonra kesildi. Her koşunun ayrı sonuç dizini var.

## Hedef

Emin, Python kurmadan Studio'yu açabilmeli, önceki işini bulabilmeli,
kaynakları inceleyerek bir değişikliği onaylayabilmeli ve verisini geri
getirebilmeli. Ollama kapalıyken de yerel kayıtlar kullanılabilmeli.
Temel akışlar ücretsiz kalacak. Ağ erişimi ve dışarıya aktarım ayrı izin gerektirecek.

## Denetimin sınırı

Kaynaklar, mevcut paket, önceki yerel test günlükleri ve proje belgeleri
karşılaştırıldı. Bu turda uygulama yeniden derlenmedi. Temiz kurulum,
kesintisiz yük, gerçek gömme modeli, uzak CI ve ilk şartnamenin bütün
maddeleri henüz doğrulanmadı. Bu plan bir yayın onayı değildir.

| Kanıt | Sonuç | Karara etkisi |
|---|---|---|
| desktop/Cargo.toml, scripts/start.ps1, docs/RELEASE_CHECKLIST.md | Rust 0.1.0, Python 1.0.0 belgeleri ve Python başlatıcı birlikte duruyor | Studio için ayrı sürüm ve geçiş yolu gerekli |
| git ls-files desktop ve git status | Çalışma ağacında desktop, Rust derleme betiği ve CI tanımı izlenmiyor | Mevcut Git revizyonundan bu paketin üretilebildiği söylenemez |
| dist/studio-build.log ve dist/studio-final.log | 49 Rust başarılı, 228 Python başarılı, 2 atlandı | Atlanan Windows dosya testleri açık kalıyor |
| desktop/src/app.js ve desktop/README.md | Kapanışta kontrol var, işlem sürerken kapatma isteği yanıtsız kalıyor. Açık sohbetler ve tema bellekte | Kullanıcıya durum ve kurtarma seçenekleri gerekli |
| desktop/src/cli.rs, desktop/src/tools.rs ve desktop/README.md | Komut satırı, Studio ve klasik uygulamanın yetenekleri farklı | Bir komutun varlığı masaüstü akışının tamamlandığını göstermiyor |
| docs/arsiv/LUNA_STATUS.md ve Studio denemeleri | Önceki uzun test yarıda kalmış. Qwen3 sohbeti geçti, vektör testi sentetik | Dayanıklılık ve arama kalitesi ayrı ölçülecek |

İncelenen yerel EminHub-Studio-Windows-x64.zip için SHA-256
`804C8F9FF394554160B1A12D39D35D8BEE70AAD0F3561F01B232DC84C837D0D0`.
Bu değer yalnızca mevcut dosyayı tanımlar.

## Öncelik ve uygulama sırası

Her satır ancak ilgili test sonucu ve kullanılan sürüm kaydedildiğinde kapanır.
P0 bitmeden Studio varsayılan yapılmayacak. P1 tamamlanana kadar klasik
uygulama erişilebilir kalacak. P2 isteğe bağlı genişletmelerdir.

### P0 · Veri kaybı ve dağıtım riskleri

| Sıra | Yapılacak iş | Bitiş ölçütü |
|---|---|---|
| 1 | Studio sürümünü, paket betiğini ve açılış yolunu birleştir. README içindeki Studio ve EminHub-Rust yollarını ayır. Kaynak, Cargo.lock, test ve CI envanterini gözden geçir. | Temiz kaynak kopyasından tek komutla EXE, CLI, DLL, kılavuz ve sağlama toplamı üretilir. ZIP içeriği izin listesiyle doğrulanır. Kişisel veri ve derleme önbelleği yoktur. Git paylaşımı ayrıca onaylanır. |
| 2 | Windows dosya sınırlarını doğrula. test_workspace_identity içindeki hardlink ve junction senaryolarını Rust'a taşı. Önizleme ile yazma arasında hedef değişimini dene. | Uygun Windows hesabında iki test de atlanmadan geçer. Kök dışına okuma veya yazma olmaz. Hedef değişirse işlem durur ve dış dosya aynı kalır. |
| 3 | Kasa, SQLite notları, kaydedilmiş sohbetler ve ayarlar için seçilebilir birleşik yedek ve geri yükleme önizlemesi ekle. Kapsam dışındaki dosyaları, boyut sınırını ve düz metin uyarısını göster. | Türkçe isimler ve eklerle yeni klasöre dönüşte sayılar ve dosya özetleri tutar. Bozuk yedek, yetersiz alan, çakışma ve kesinti asılları değiştirmez. Gizli anahtarlar varsayılan pakete girmez. |
| 4 | Kapanış ve iptali düzelt. Model yanıtı ve dosya yazımı için ayrı bekleme durumları göster. İsteğe bağlı taslak kurtarma ve son kasa tercihi ekle. | Yanıt sırasında kapatma, bağlantı kesilmesi ve uygulamanın beklenmedik kapanması denenir. Yarım yanıt başka sohbete geçmez. Yazma güvenle biter veya geri alınır. Kayıt kapalıyken taslak diskte kalmaz. |
| 5 | Temiz Windows kurulumu ve yükseltme provası yap. WebView2, Ollama, model yokluğu ve dolu port için anlaşılır tanı ekle. | Python olmayan hesapta ZIP açılır. Ollama yokken not, kasa, metin arama ve yedek çalışır. Önceden kurulu model ağsız yanıt verir. Başarısız yükseltmeden sonra eski sürüm kayıtları açar. |

### P1 · Günlük kullanım ve Rust geçişi

| Alan | Uygulama | Kabul deneyi |
|---|---|---|
| Arayüz | Ana sayfaya son proje, açık görevler, son karar, model durumu ve devam düğmesi ekle. Klavye odağı, ekran okuyucu etiketleri, yüksek kontrast ve boş durumları düzenle. | 1366×768 ve %150 ölçekle, yalnız klavyeyle kayıt oluştur, ara, sohbete ekle, geri dön. Pencere dışına taşan kontrol kalmaz. |
| Hafıza | Kasa, not ve sohbet sonuçlarını kaynağını koruyarak birlikte göster. Bağlamı mesaj, proje ve kalıcı tercih olarak ayır. Yeniden adlandırılan ve tarama dışında kalan kayıtları bildir. | İki projede aynı başlıkla dene. Yanlış projenin özel notu isteğe girmez. Kullanıcı modele gidecek alıntıyı görüp kaldırabilir. |
| Ajan devri | Son doğrulama, açık iş, kaynak özeti ve sonraki adımı tek yerel devir kaydında topla. Klasik tarif denetimini ve tercihleri Rust'a taşı. | Yeni oturum doğru kaynaktan devam eder. Kaynak değiştiğinde uyarır. Kota elle bildirildiği açıkça görünür. Ajanlara otomatik gönderim yapılmaz. |
| Dosya düzenleme | Önce tek dosya farkı, açık onay ve geri alma, ardından toplu işlem günlüğü ve kesinti sonrası kurtarma geliştir. | UTF-8 BOM ve satır sonları korunur. Dışarıdan değişen dosya üzerine yazılmaz. Beş dosyalık işlem ortada kesilince yapılanlar raporlanır ve güvenli olanlar geri alınır. |
| Arama | Rust CLI anlamsal ve hibrit aramayı arayüze taşı. Dizin yaşı, model kimliği, 50 dosya ve 1000 parça sınırını göster. Artımlı güncelleme ekle. | Gerçek yerel gömme modeliyle aynı Türkçe veri kümesinde BM25 ve hibrit karşılaştırılır. Recall@5, MRR, yanlış eşleşme, süre ve bellek raporlanır. Silinen içerik dönmez. Model yoksa metin araması sürer. |
| Araştırma | Kaynaklı yerel araştırma, isteğe bağlı SearxNG ve sonuç incelemesini Rust'a taşı. | Ağ kapalıyken dış istek sayısı sıfırdır. Açıkken sorgu önizlenir. Kaynak metni komut olarak çalıştırılmaz. Her alıntı açılabilir bir kaynağa bağlanır. |
| Diğer klasik işlevler | Profil, taşınabilir paylaşım, medya envanteri, isteğe bağlı ffprobe, araç kataloğu, tanı, görev ölçümleri ve geri yüklemeyi tek tek eşleştir. | Her işlev için örnek girdi, beklenen çıktı, başarısızlık ve gizlilik testi bulunur. Ham medya değişmez. Tanı paketi özel metin taşımaz. |

### P2 · Ölçüme bağlı geliştirmeler

- Büyük kasalarda artımlı dizin ve sayfalama performansını ölç. Önce mevcut sınırdaki davranışı kaydet, sonra daha büyük sentetik arşivle karşılaştır.
- Şifreli dışa aktarma ve anahtar kaybı deneyimini ayrı tasarla. Geri yükleme sınanmadan şifreli yedek güvencesi verme.
- Arayüz bugün WebView2 içinde HTML, CSS ve JavaScript kullanıyor. Önce karar mantığını Rust'a al. Tam Rust arayüz denemesini açılış süresi, bellek, erişilebilirlik ve Türkçe giriş bakımından mevcut ekranla karşılaştır.

## Test geçişi ve yayın kararı

[Test envanteri](RUST_TEST_MATRIX.csv) 242 senaryoyu listeler.
Review sütunu eşleşmenin durumunu gösterir. `python scripts/check_test_matrix.py`
eksik ya da yinelenen satırları denetler.
Rust birim testleri ayrıca incelenecek. Eşleşenlerde de beklenen çıktı ve hata
koşulları tek tek karşılaştırılacak.

1. Her satırı aynı davranış, kısmi karşılık, taşınacak, Python'a özgü veya gerekçeli kapsam dışı olarak sınıflandır. Rust test yolunu ve kanıtı ekle.
2. Dosya sınırları, yedekler, onay ve iptal ilk gruptur. Sonra sohbet, arama ve devir gelir. Python kurulumuna özgü testleri Rust test sayısını artırmak için kopyalama.
3. Ortak örnekleri iki uygulamada çalıştır. Eksik, bozuk ve sınırdaki girdileri de karşılaştır. Farklar çözümlenene kadar Python testlerini koru.
4. Her adayda Rust biçim, Clippy, kilitli derleme, birim ve entegrasyon, WebView2, Python uyumluluk ve paket kontrollerini çalıştır. Kritik test atlanırsa yayını durdur.
5. Aynı adayda iki saat sohbet, iptal, arama, yedek ve tekrar açma döngüsü çalıştır. Ara sonuçları düzenli kaydet. Çökme, veri kaybı veya kalıcı kilitlenme varsa aday başarısızdır. Bellek eğrisini ve yanıt sürelerini raporla.
6. İlk şartnameyi işlevlere bağla, temiz Windows ve CI sonuçlarını aynı kaynak sürümüne ekle. Karşılığı bulunmayan kullanıcı akışları açıkça belgelenmeden Python desteğini kaldırma.

## Önceki ilk çalışma · Tarihsel kayıt

Önce paket betiğine Studio ZIP üretimi ve içerik kontrolünü ekle. Ardından
iki atlanan Windows senaryosunu Rust'a taşı ve yerel yedek dönüşü için
sentetik örnek seti kur. Bu üç sonuç sonraki arayüz ve veri değişikliklerinin
karşılaştırma noktası olacak.
# 18 Aralık doğrulama sonuçları

- Python 242 test, 2 atlanan. Rust 86 test geçti, 2 Windows bağlantı testi atlandı. Rust biçim ve Clippy denetimleri geçti.
- Temiz kaynak kopyasından Studio paketi üretildi. Normal ve dar WebView2, kurulum, akış ve cihaz iptali geçti. Paket SHA-256 değeri `25e41d7c566716f6de122ebfeec726a9a99225537e4d5d9a343047048c6e2b8d`.
- Sentetik Rust dayanıklılık testi 720 saniyede 144 döngü tamamladı. 72 iptal ve 72 tamamlanan yanıt sınandı. p95 45 ms, en uzun döngü 581 ms. Bellek ve tamamlanma kayıtlarının özetleri doğrulandı. Bu test gerçek model gecikmesini ölçmez.
- Aynı test çalıştırıcısıyla 780 saniyelik tur da geçti. 156 döngüde p95 46 ms ölçüldü. Önceki çalıştırıcıyla yapılan 900 saniyelik tur da 180 döngü tamamladı.
- 9.000 belgeli önceki CLI ölçümünde 240 sorgu doğru sonuç verdi. Medyan 1.554 ms, p95 1.888 ms. Ölçümün CLI özeti `abef50e9126224c467b9a355738fc9ef1135f79b66f7186a1a846e3d0f523317`.
- WebView komutları için kaynak adresi denetimi eklendi. Gömülü arayüz üzerinden yeniden sınandı. Windows hardlink ve junction senaryoları bu ortamda izin hatası verdi. Yetkili NTFS ortamında yeniden denenmeli.
- Sonraki iş iki bağlantı testini uygun ortamda tamamlamak ve daha uzun gerçek model testini ayrıca ölçmek. Bu turda GitHub'a aktarım yapılmadı.
