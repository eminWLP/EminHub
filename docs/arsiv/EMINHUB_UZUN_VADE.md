# EminHub | Teknik denetim ve uzun vadeli geliştirme

[Sürekli geliştirme planı](../STUDIO_PLAN.md) güncel öncelikleri belirler.
Buradaki ay aralıkları ilk tahminleri gösterir. Her değerlendirmede sonraki
dönem yeniden planlanır. On ikinci aydan sonra da bakım, araştırma ve yeni
özellik geliştirme aynı döngüyle sürer.

16 Aralık 2026 · Windows · Python 3.12 · Yerel çalışma ağacı

## Karar

**Ücretsiz hibrit çalışma.** Codex ve Antigravity sınırlı ücretsiz haklarıyla günlük iş akışına katılır. Yerel araçlar hazırlık ve doğrulamayı üstlenir. Zor görevler için bulut ajanı seçilebilir. Bütün görevlerin donanımda çözülebileceği varsayılmaz. [Görev devri kılavuzu](AJAN_DEVRI.md) mevcut işleyişi açıklar.

- İlk aşamada elle bildirilen kota ve açık paylaşım seçimiyle yerel görev önizlemesi kullan. Mevcut P0 sorunları kapanana kadar sadece ayıklanmış metin paylaş. Özel proje kökünü dış ajana açma.
- İlk ayda 10 gerçek görev için yalnız yerelde süre, yeniden açıklama sayısı, kota kesintisi ve kabul testi sonucunu kaydet. Gizli metinleri ve hesap bilgilerini ölçüme katma. Görev türüne göre öneri sırasını sonuçlara göre düzelt.
- 2–3. ayda kullanıcının kaydettiği görev özetine sürüm, kaynak özeti ve son başarılı test ekle. Kota değiştiğinde aynı işi yeniden üretmeden devret. Kaynak değiştiyse yeniden incelet.
- 4. aydan itibaren yalnız resmî, ücretsiz planla uyumlu yöntem varsa kota göstergesini bağla. Bilinmeyen durum için elle seçimi koru. Dış gönderim onayı sağlayıcıya ve gösterilen içeriğe bağlı olsun. Ücretli krediye otomatik geçiş yapma.

İlk hedef, bir işi Codex’te başlatıp Antigravity veya Ollama ile sürdürürken sadece seçilen bilgilerin taşınmasını sağlamak. Kod ve genel tarifler paylaşılabilir. Kişisel kurallar ve çalışma çıktıları varsayılan olarak yerelde kalmalı. Mevcut sürümde gerçek özel notlarla paylaşım yapmadan önce aşağıdaki P0 sorunlarını çöz.

Bu belge bir uygulama planıdır. Denetim sırasında ürün kodu düzeltilmedi. Eski yol haritalarındaki sürüm numaraları ve CI sonuçları bu yerel ağacın kabul kanıtı sayılmamalı.

## Kanıt ve kapsam

- Yerel ana dal 9d59bef. Denetim öncesi 18 izlenen dosyada değişiklik ve 103 izlenmeyen dosya vardı. origin tanımlı, main için izlenen uzak dal yok. Uzak depoya gönderim yapılmadı.
- Python unittest ile 171 testten 169’u geçti. Hardlink ve junction testleri Windows erişim izni yüzünden atlandı. git diff --check temizdi, izlenmeyen dosyalar bu kontrolün dışında.
- Ek deneyler geçici klasör, uydurma işaret metni ve sahte model ile yapıldı. Bunlar mevcut test paketine henüz eklenmedi. Özel verinin gerçekten internete çıktığına dair bulgu yok.
- İnceleme odağı veri akışı, saklama, arşiv, Git, araçlar, arama ve kullanıcı arayüzü. Her yürütme yolu, donanım ve üçüncü taraf sürümü test edilmedi. Aşağıdaki liste kesin bir hatasızlık garantisi vermez.
- P0 gerçek özel veri ve yayın öncesi, P1 günlük kullanım öncesi, P2 ölçek ve bakım için. Deney, kod incelemesi ve eksik kabul kanıtları ayrı gösterildi.

## Deneyle doğrulanan sorunlar

| Öncelik | Kod ve gözlem | Düzeltme ve kabul testi |
|---|---|---|
| P0 | cli.py 446–546. A’da /attach ile ek bağlandı, /load ile B açıldı. B’nin ilk model çağrısında A’nın işareti görüldü. | Oturum geçişini tek işlem yap. Başarılı geçişte tüm bekleyen bağlamı temizle. Ret ve bozuk dosyada eski sohbet ve ek kalsın. /files, /context ve /clone için de tekrarla. |
| P0 | cli.py 289 ve doctor dalı. doctor --share-preview sahte tanı ayrıntısındaki işareti bastı. | Filtreyi doğru komuta taşı. CLI stdout ve stderr üzerinde ad, yol, model adı, istem ve hata metninin görünmediğini test et. |
| P0 | clone.py memory_proposal ve context_pack. Yeni konunun ilk kuralı dizine kopyalanıyor. Hiç konu seçmeden hazırlanan pakette özel işaret bulundu. | Paylaşılabilir dizinde yalnızca açıkça onaylanmış nötr başlıklar tut. Özel dizin ayrı olsun. Boş seçimde hassas özet veya başlık sayısı sıfır. |
| P0 | clone.py files ve export. Git dışındaki memory/local-topic.md normal ZIP’e girdi. | Paylaşım ve özel yedek ayrı işlemler olsun. Paylaşım varsayılanında kişisel notlar ve türetilmiş bilgiler yok. ZIP içeriğini açıp işaret ara. |
| P0 | chat.py send. Tek mesaj için seçilen ek sonraki model isteğinde tekrar görüldü. Mesaj içeriğine gömülen ek geçmişle birlikte kaydedilebilir. | Geçici model girdisini kalıcı sohbetten ayır. Kullanıcı ayrıca seçmedikçe ikinci istekte, kayıtta ve dışa aktarımda ham ek bulunmasın. Model yanıtındaki alıntılar için ayrıca uyar. |
| P1 | cli.py 289. Başarılı sahte smoke raporundan sonra tanımsız share_preview alanı AttributeError üretti. | smoke seçeneklerini ayır. Gerçek CLI girişinde başarılı ve hatalı raporların JSON ve çıkış kodunu test et. |
| P1 | clone.py audit. identity.md içeriği tek kelimeyle değiştirildiğinde denetim başarılı kaldı. | Boş bölüm, eksik gerekçe, geçersiz konu, dizinsiz not ve yinelenen bağlantıyı reddet. |
| P1 | clone.py restore. Sadece üç kök dosyası ve tutarlı özetleri olan arşiv açıldı. Aynı klasör audit kontrolünü geçemedi. | Dışa ve içe aktarımda aynı sürümlü sözleşmeyi kullan. Eksik tarifte hedef oluşmasın. |
| P1 | clone sync-preview yerel main üzerinde Git 128 ile durdu. | Uzak dal yoksa salt okunur durum ve kurulum açıklaması göster. Kendiliğinden uzak dal bağlama. |
| P2 | benchmarks. İlk 35 sorgu ile ayrılmış 25 sorguda iki ortak ifade var. | conversation history ve restore checkpoint yerine yeni, daha önce ayarlamada kullanılmamış örnekler yaz. Tüm kümeler arasında normalleştirilmiş sorgu ve anlam ailesi denetimi yap. |

## Kod incelemesinde görülen riskler ve ürün boşlukları

| Öncelik | Yer | Etki ve gerekli değişiklik |
|---|---|---|
| P0 | clone.py 110–165, clone_ui.py export | Önizleme, denetim ve paketleme farklı zamanlarda dosya okuyor. Aynı baytların özetli listesini onaylat. Değişirse yeniden sor. |
| P0 | clone.py 235–294 | Git onayı HEAD ve URL özetine bağlı. Hedef dal ile uzak dalın beklenen revizyonu onaya dahil değil. İkisini de sabitle, hedefi okunabilir biçimde göster. Yerel izleme kaydı eskimişse dur. |
| P0 | .gitignore, clone.py | identity, preferences ve index paylaşılabilir sayılıyor. İçeriğin kişisel hale gelmesini desen taraması güvenilir biçimde ayıramaz. Genel şablon ve gerçek profil ayrı köklerde tutulmalı. Git geçmişine giren bilgi sonradan ignore ile kaybolmaz. |
| P0 | clone.py, clone_ui.py, knowledge.py | Bazı katalog ve varlık okumaları Workspace denetiminden geçmiyor. Genel arama Git dışındaki normal klasörleri de okuyabilir. MCP, otomatik arama, özet ve ZIP için aynı izin listesini uygula. |
| P1 | clone.py restore | Doğrudan hedefe yazım yarım klasör bırakabilir. Geçici kardeş dizin, tam doğrulama, tek adımda yayımlama ve hata temizliği ekle. İçe alınan ajan talimatlarını etkinleştirmeden önce incelet. Sağlama toplamı kaynağı doğrulamaz. |
| P1 | clone.py export | Toplam sınır dosyalar belleğe alındıktan sonra kontrol ediliyor. Okuma sırasında dosya sayısı ve toplam bayt bütçesi uygula. Sınırı aşan ve desteklenmeyen adları sessizce atlama. |
| P1 | clone.py memory_proposal | Aynı konu tüm dosyayı yeniden yazıyor. Elle yazılan ek açıklamalar kaybolabilir. Eski özeti ve özgün alanları koru. CLI onayını incelenen farkla eşleştir. |
| P1 | memory.py, context.py | SQLite notları ve Markdown kuralları birbirinden bağımsız. Otomatik notlar Markdown tercihlerini izlemiyor. Onaylı kuralları Markdown’da, serbest notları ayrı tut. Eski notlardan geçiş isteğe bağlı ve geri alınabilir olsun. |
| P1 | memory.py import_file, export | Çakışma kopyası aynı metin ve tarihli farklı kayıtları tek sayabilir. Yedek kimliği ve kaynak not kimliği kullan. Dışa aktarımda tüm satırlar boyut denetiminden önce yükleniyor. Akışlı yaz. |
| P1 | gui.py, cli.py | Tekrar açma, taslak, ek ve otomatik kayıt yolları ayrı. Terminal açılışında SessionGuard ve yükleme iki okumaya dayanıyor. Taslaklar sohbet nesnesine bağlı, oturum değişince geri bulmak zor. Ortak oturum servisi ve kayıp testi ekle. |
| P1 | batch.py, checkpoint.py | Kurtarma geçici dizinde ve yalnızca var olan dosyaları kapsıyor. Yeni dosyaları, işlem aşamasını ve son özetleri içeren yerel kayıt oluştur. Kesintiden sonra dış değişikliği ezmeden kurtarma sun. |
| P1 | mcp_server.py | Fazla uzun satır sunucuyu kapatıyor. Çok derin JSON için ayrı hata yönetimi eksik. Bozuk girdiden sonraki geçerli ping için kabul testi ekle. |
| P1 | assistant.py, cli.py | Sabit araç şeması kapalı kaynakları da sunabiliyor. CLI tüm okumalara tek onay alıyor. Sadece açık araçları sun, sorgu ve hedef başına seçim uygula. |
| P1 | clone.py, tools/contract_audit.py | Araç çalıştırma yalnız contract-audit için sabit kodlu. Bağımsız script daha dar kontrol yapıyor. Katalog kaydı ile yürütülen işlevi eşleştir. İki denetimin kapsamını arayüzde ayır. |
| P1 | workspaces/, AGENTS.md | Ajan klasörü ve yazılı talimat tek başına izolasyon sağlamıyor. Uygulamada izinli kök ve ham varlık koruması, dış ajanlarda kendi dosya izinleri ve ayrı çalışma klasörü kullan. |
| P2 | clone_ui.py | Yeni menüde İngilizce metinler, doğrudan disk ve Git çağrıları, standart çıktı yönlendirmesi var. Bağlam yalnız görüntüleniyor. Türkçe, arka plan işi ve tek mesaja ekleme ekle. |
| P2 | skills/, clone.py | Otomatik keşif doğrulanmadı. Tarif denetimi yalnız başlıkları arıyor. Ad, açıklama, ilgili araçlar ve teslim klasörünü doğrula. Tek kaynaktan istemci uyarlaması üret. |
| P2 | assets/manifest.json | Liste boş. Alan biçimi denetleniyor, gerçek dosya özeti eşleşmesi ölçülmüyor. Yerel dosya eşleme ve eksik medya raporu ekle. |
| P2 | scripts/, docs/ | Windows uygulama paketi ve çalışma alanı ZIP’i farklı amaçlar taşıyor. İlk açılışta şablon kurulumunu ve bağımsız geri yüklemeyi ayrı test et. Önceki sürüm raporlarını tarihsel olarak işaretle. |

## Muadillerden alınacak yöntemler

Bu bir belge karşılaştırmasıdır. Aynı donanımda ürünler arası hız veya maliyet testi yapılmadı. Listelenen araçlar zorunlu bağımlılık olmayacak.

| Kaynak | İncelenen yöntem | EminHub kararı |
|---|---|---|
| [OpenClaw](https://docs.openclaw.ai/concepts/memory) | Dosya tabanlı hafıza ve gözden geçirilen aktarım | Kalıcı kural tek Markdown kaynağında. Günlüklerden otomatik kişisel kural üretme. |
| [Aider](https://aider.chat/docs/git.html) | Git değişikliklerini ayırma ve geri alma | Kullanıcı değişikliklerini ayıran işlem kaydı. Son işi seçerek geri al, otomatik push yapma. |
| [AnythingLLM](https://docs.anythingllm.com/chatting-with-documents/introduction) | Çalışma alanı belgesi, konuşma ve sabitlenen belgeler | Kullanıcıya bu mesaj, bu proje ve kalıcı tercih kapsamlarını göster. |
| [Open WebUI](https://docs.openwebui.com/tutorials/maintenance/offline-mode/) | Çevrimdışı kurulum ve bağımlılık hazırlığı | Önceden kurulu modelle ağsız test. Model yokken not, arama ve paketleme çalışmalı. |
| [Agent Skills](https://agentskills.io/specification) ve [Antigravity](https://antigravity.google/docs/customization-discovery/) | Tarif biçimi ve keşif yolları | Önce açık dosya yolu, sonra izinli ortamda istemci keşif testi. Otomatik keşif başarısızsa doğru dosya yolunu göster. |

## Uygulama takvimi

Süreler tek geliştirici ve ücretsiz ajan kotaları için önerilen takvim aralıklarıdır. İlk iki hafta sonunda harcanan süre ve hata sayısıyla yeniden tahmin et. Bir sonraki aşamaya geçmek için kabul örneklerini çalıştır.

1. **İlk 72 saat · özel veri koruması.** Önce yukarıdaki deneyleri otomatik başarısız testlere çevir. CLI oturum geçişini, geçici ekleri, doctor ve smoke dallarını düzelt. Paylaşım ZIP’i ve Git hedefi güvenli olana kadar gerçek kişisel veriyle yayın yapma. Her düzeltmede eski sürümde başarısız, yeni sürümde geçen test sakla.
2. **1–2. hafta · paylaşım ve kurtarma.** Genel şablonları kullanıcı alanından ayır. Git, ZIP, arama, MCP ve model girdisi için aynı kapsam kurallarını uygula. Yeni Git tabanını mevcut yerel değişiklikleri koruyarak karşılaştır. Kabul için iki sentetik profil, iki dal ve iki klasör arasında izinsiz geçiş sıfır olmalı. ZIP’in son dosyasında hata, değişen kaynak ve iptalde eski veriler aynı kalmalı.
3. **3–6. hafta · kontrollü hafıza.** Kimlik, tercih, proje ve serbest notların sahipliğini tanımla. Konu güncellemesinde kullanıcıya önceki ve yeni metni göster. İçe aktarımı kopyada dene. Kabul için aynı aktarımı iki kez çalıştır, elle eklenen alanları koru, dizini silip kaynaktan yeniden oluştur ve sonuçları karşılaştır.
4. **7–10. hafta · taşınabilir tarifler ve araçlar.** Geliştirme, hafıza ve taşıma tariflerine somut örnekler ekle. Tekrarlayan işler için dosya özeti, medya envanteri ve teslim doğrulama araçları oluştur. FFmpeg varsa yerel medya bilgisi okuma isteğe bağlı olsun. Üçüncü tekrarda öneri üret, kullanıcı incelemeden araç etkinleştirme. İki ajan aynı görevi ayrı klasörlerde yaparken ham dosya özetleri değişmemeli.
5. **11–16. hafta · ajan geçişi ve masaüstü.** Türkçe ilk açılış, seçilen kaynaklar, tahmini bağlam boyutu, geçici ek ve tek tıkla geri alma. Codex ve Antigravity’de aynı 10 sentetik işi ayrı başlat. Ollama’da aynı dosya paketini dene. Kabul için 10/10 görevde doğru tarif ve izin kapsamı, yasaklı erişim sıfır. Cevap kalitesini ayrı değerlendir.
6. **5–6. ay · arama ve donanım.** i5-12400F, RTX 4060 ve 32 GB RAM üzerinde gerçek VRAM bilgisini ölç. Mevcut Qwen3 8B ile başla. Yerel gömme modeli varsa aynı belgelerde metin, anlamsal ve hibrit aramayı karşılaştır. Otomatik indirme yok. Soğuk başlangıç, ilk görünür sözcük, toplam süre, p95, RAM ve VRAM raporla. Tek seferde bir ağır model işiyle başla.
7. **7–9. ay · taşıma ve sürüm kalitesi.** Windows 3.11–3.13 matrisi, Türkçe ve boşluklu kurulum yolu, temiz hesap, önceki sürümden yükseltme ve geri dönüş. Dört işçiyle 7.200 saniye kesintisiz yük, 100 iptal ve bağımsız süreçlerle aynı dosya yarışı. Önceki 82 dakikalık kesintiyi kabul kanıtına ekleme. Her sonuçta kaynak özeti ve paket özeti kaydet.
8. **10–12. ay · bakım ve karşılaştırma.** Aylık geri yükleme, izin denetimi ve performans karşılaştırması. İkinci cihazda kişisel verisiz kurulum dene. Model ve servis değişiminde önceki kabul setini tekrarla. Kullanılmayan bağımlılıkları ölç, yalnız somut fayda gösteren özellikleri varsayılan yap.

## Ölçüm ve kararlar

16 Aralık yerel metin araması, limit 5. Süreler tek koşunun milisaniye değerleridir. Cevapsız sorular Recall ve MRR dışında.

| Küme | Sorgu | Recall@5 | MRR | Cevapsızlarda yanlış eşleşme | Medyan | p95 |
|---|---:|---:|---:|---:|---:|---:|
| İlk | 35 | 0,969 | 0,953 | 0/3 | 18,77 | 23,39 |
| Geliştirme | 75 | 0,867 | 0,839 | 0/15 | 17,71 | 20,11 |
| Ayrılmış | 25 | 0,900 | 0,900 | 0/5 | 17,55 | 18,85 |

Kümeler farklı güçlükte. Sonuçlar sürümler arası gerileme kanıtı sunmaz. Küçük sentetik belge seti kişisel belge kalitesini temsil etmez. Ayrılmış kümenin iki sorusu eski sette de var. Yeni değerlendirme için en az 50 görülmemiş sorgu, 10 cevapsız örnek ve farklı proje klasörleri kullan. Beklenen dosyaya ek olarak doğru satır aralığını da ölç.

- Hibriti açmak için aynı kümede Recall veya MRR artmalı, öteki gerilememeli, yanlış eşleşme artmamalı. En az beş tekrarın gecikmesini ve bellek maliyetini raporla.
- Kullanışlılık için bir işi yeniden başlatırken kaç dosya seçildiğini, kaç kez aynı bilgi yazıldığını ve hedefe ulaşma süresini ölç. İlk ayı referans al. Altıncı ay hedefi aynı 10 görevde ortanca hazırlık süresini %30 düşürmek.
- Ücret sınırı zorunlu abonelik, ücretli API ve kiralık GPU için 0 TL. Mevcut donanımın elektriği, internet ve depolama maliyetleri bu ölçütün dışında. Yerel temel akış ücretsiz plan kotalarına bağlı çalışmamalı.
- Sürüm kararı için tüm P0 deneyleri geçmeli, atlanan iki Windows dosya testi izinli bir ortamda çalışmalı ve temiz kurulum geri dönüşü kanıtlanmalı. Gerçek GitHub gönderimi veya bulut yüklemesi ayrıca açık onay gerektirir.

## İlk geliştirme oturumu

Önce tests/test_cli_session.py içinde başarılı ve reddedilen geçişi, tests/test_doctor.py ve tests/test_smoke.py içinde gerçek CLI çağrılarını, tests/test_clone.py içinde seçilmemiş özel konunun bağlam ve ZIP dışında kaldığını test et. Ardından cli.py, chat.py ve clone.py değişikliklerini ayrı incele. Her adımda odaklı test, tam takım, git diff --check ve yeni dosya envanteri çalıştır. Hatalı geçişte eski oturumu tut. Özel dosyaları test çıktısına ve CI kayıtlarına yazma.
