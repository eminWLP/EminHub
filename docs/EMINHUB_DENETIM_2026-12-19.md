# EminHub · Kesintiden sonra güvenli devam

**19 Aralık 2026 · Yerel denetim ve mimari karar önerisi · Onay bekliyor**

**Karar önerisi.** Studio’yu koru. İlk teslimi tek bir gerçek kullanıcı işine bağla. Bir projede kaynak ara, bulguyu dosya ve satırla kaydet, uygulamayı kapat, yeniden aç ve yalnızca hâlâ geçerli sonuca dön. Dosya değiştiyse bunu göster. Bu akış oturmadan harici bir ajana yazma yetkisi verme.

Bu kararın iki nedeni var. Arama ve masaüstü kabuğu çalışıyor. Buna karşılık mevcut Git anlık görüntüsü Studio’yu yeniden kurmaya yetmiyor. Ayrıca bir işin gerçekten tamamlandığını ve yeniden yapmanın güvenli olduğunu gösteren ortak bir kayıt bulamadım. Bir ajan daha eklemek bu iki sorunu büyütür.

**Kapsam.** Tek belge içinde istenen on çıktı aşağıda. 1 ve 2 kanıtı, 3–6 karar gerekçelerini, 7–10 uygulama ve kabul planını verir. Öneriler yeni görev kimliği veya onaylı proje kararı sayılmaz. Kod, hesap, kalıcı hafıza, uzak depo ve sistem ayarları değiştirilmedi.

## 1. Mevcut durum denetimi

### Kaynak ve sürüm bütünlüğü

Yerel main, HEAD `9d59bef`. Başlangıçta 18 değiştirilmiş dosya (+3.357 / −240 satır), 206 izlenmeyen dosya vardı. `git ls-files desktop` sıfır, izlenmeyen desktop dosyası **37**. Bunlara Cargo.toml, Cargo.lock, build.rs, kaynaklar ve testler dahil. Bu bulgu yerel dizine ait. Uzak main ile eşitlik sonucuna varılamaz. Yeni bir worktree yalnızca HEAD üzerinden açılırsa Studio ve mevcut çalışmalar eksik kalır.

`scripts/kontrol.py` Git indeksindeki 20 dosyanın indeks ve çalışma kopyasını taradı. İzlenmeyenlerin bu taramadan geçtiği söylenemez. Yayın öncesi yalnızca izinli kaynak yollarından kapsam listesi, dosya özeti, lisans bildirimi ve ayrı sızıntı taraması gerekiyor. Toplu ekleme yapılmamalı. Kök lisans dosyası, PROJECT_MANIFEST.md ve ARCHITECTURE_STATUS.md görünmedi. Mevcut yol haritası `docs/STUDIO_PLAN.md`, sürüm geçmişi `CHANGELOG.md`. Python ve Studio sürümlerini tek sürümmüş gibi göstermemeli.

İnceleme yöntemi dizin envanteri, seçilmiş kaynak ve sözleşme incelemesi, derleme, test ve örnek çalıştırmadır. 40 Python modül dosyası, 30 Studio kaynak dosyası, 53 Python test dizini dosyası, 3 Rust entegrasyon test dosyası, 30 betik ve 19 docs dosyası sayıldı. Her satırın güvenlik denetimi yapılmadı. Özel hafıza, ham varlıklar ve gizli dosyalar kapsam dışında.

### Makine ve uygulamalar

| Ölçülen | Sonuç | Sınır |
|---|---|---|
| Windows, CPU, bellek | Windows NT 10.0.26300, i5-12400F, .NET’e görünen 31,82 GiB | CIM erişimi reddedildi. Home/Pro ve DDR türü doğrulanmadı |
| NVIDIA | RTX 4060, 8.188 MiB toplam | Kullanılabilir boş bellek iş anında ölçülmeli |
| Araç zinciri | Python 3.14.3, Git 2.56.0.windows.4, Node 24.19.0, rustc ve Cargo 1.100.0 | WindowsApps Python kısayolu erişilemedi. Test sürecinde kurulu Python dizini öne alındı |
| Python 1.0.0 | pyproject.toml zorunlu bağımlılık listesi boş, PDF için pypdf isteğe bağlı | Python 3.11 alt sınırı bu turda denenmedi |
| Studio 0.2.0-preview.1 | 12 doğrudan Cargo bağımlılığı, kilitte 297 paket kaydı, Windows MSVC filtresinde kök dahil 120 | Metadata’da lisans alanı boş tek paket kök. Bildirim dosyaları ve güvenlik açıkları ayrıca denetlenmeli |
| Codex | CLI 0.142.0, ChatGPT girişi durum komutuyla doğrulandı. exec JSONL, çıktı şeması ve geçici oturum seçenekleri mevcut | app-server yerel yardımda deneysel. Takma ad oluşturma uyarısı geldi. Model listesi, Astra erişimi, plan ve bakiye doğrulanmadı |
| Antigravity | Masaüstü exe ürün sürümü 2.40.0.0 | agy PATH’te ve bakılan program dizininde bulunmadı. Masaüstü kurulumu CLI yetkisini kanıtlamaz |
| Ollama ve üretim | Ollama istemcisi 0.40.22, çalışır sunucuya bağlanamadı. ffmpeg ve blender PATH’te yok | Servis açılmadı. Diskte başka kurulum olabilir |

### Tekrarlanabilir başlangıç ölçümü

| Deney | Gözlem | Ne kanıtlar |
|---|---|---|
| `python scripts/kontrol.py` | 7 tarif, 20 Git dosyası, 266 testten 264 geçti, 2 atlandı | Python paketinin varsayılan kontrolleri |
| `python scripts/check_test_matrix.py` | 266 benzersiz girdi | Eşleme sayısı doğru. Rust davranış eşliği ayrıca sınanmalı |
| `cargo test --manifest-path desktop/Cargo.toml --offline --locked` | 54 + 12 + 23 + 2 = 91 geçti, 2 yok sayıldı | Kilitli yerel derleme ve standart testler |
| Aynı Cargo komutuna `--test workspace_identity -- --ignored` eklendi | İki başarısız kurulum. NTFS hardlink ve junction oluşturulurken erişim reddedildi | Uygulamanın reddetme kontrolüne gelinemedi. Sürüm engeli açık |
| Node sözdizimi ve debug EminHub.exe --self-test --timings | WebView2 normal 383 ms, --compact 341 ms, ikisi de çıkış 0 | Her boyutta bir ölçüm. Canlı model veya görsel tasarım değerlendirmesi kapsam dışı |
| benchmark_workspace.py --ranking 1500 | 1.500 × 161 kelime, 0,2021 sn, 810.947 bayt izlenen tepe, ilk kimlikler 1499–1495 | Yalnız Python sıralama tahsisleri |
| benchmark_studio_search.py --documents 200 --queries 20 --cli desktop/target/debug/eminhub-cli.exe | 20/20 doğru, medyan 76,874 ms, p95 79,445 ms, en uzun 81,040 ms | Sentetik Türkçe örnek, süreç açılışı dahil. Genel araştırma kalitesine genellenemez |

18 Aralık Studio planındaki 260 Python testi, Qwen sıcak/soğuk ölçümleri ve 60 arama örneği tarihsel kayıttır. Bugünkü veri kümesi ve ölçüm yolu farklı. Hız artışı iddiası yok.

### Çalışan parçalar ve eksikler

| Yerel kanıt | Korunacak işlev | Karşılanmayan ihtiyaç |
|---|---|---|
| desktop/src/{workspace,edit,checkpoint}.rs | Kök denetimi, önce/sonra önizlemesi, dosya kontrol noktası | Dosya görüntüsü dış işlemin tamamlandığını göstermez |
| desktop/src/{routing,handoff}.rs ve src/eminhub/{routing,handoff}.py | Kod/araştırma/genel ayrımı, paylaşılabilir kısa devir, LAB önizlemesi | Kota bilgisi girdi olarak alınıyor. Sağlayıcıya canlı görev gönderildiği anlamına gelmez |
| desktop/src/mcp.rs | read_file, list_files, search_files, ranked_search | Bunlar sunucu araçları. Harici sunucuların güvenli istemci olarak yönetimi ayrı iş |
| vault, notes, semantic, chat_archive, recovery | Proje kasası, SQLite notlar, arama, arşiv ve kurtarma | Düz metin kasa ve JSON yedekleri hassas olabilir. Windows hesabına bağlı yedek taşınabilirlik garantisi vermez |
| gpu.rs, model.rs, tools.rs | Yerel kilit, iptal, durum ve araç iletimi | Diğer uygulamalar kilide uymaz. Render, kota ve ağ bütçesi ortak yönetilmiyor |
| index.html, app.js, check.js | Sohbet, proje, devir, kısayollar ve dar görünüm | app.js 42.939 bayt. Görev durumu ve onaylar ayrı görünüm modülüne alınmalı. CSP satır içi betiğe izin veriyor. WebView mesajını tek başına onay sayma |
| scripts, skills, benchmarks | Yedi tarif, mekanik kontroller, ayrı doğrulama örnekleri | Çalışabilirlik, maliyet ve izin koşullarıyla sorgulanabilir yetenek kaydı eksik |

Öncelikli borç aynı davranışın Python ve Rust’ta iki defa geliştirilmesi. Özellikle devir, gizlilik filtresi ve arama sınırları için ortak giriş/çıktı örnekleri oluştur. Mevcut Tk istemcisini bakım modunda tut. Yeni görev motorunu iki kez yazma.

## 2. Araştırma ve kaynak doğrulama

19 Aralık 2026 erişim kesiti. Yerel deney, üretici dokümanı, kaynak deposu, kullanıcı raporu ve mühendislik önerisi ayrı kanıt türleridir. Bağlantılar ilgili iddianın yanındadır. Sürümler görülen örneklerdir. Sabit kurulum hedefi veya güvenlik onayı sayılmaz.

| Okunan rapor | Korunan fikir | Düzeltme veya sınır |
|---|---|---|
| eminhub_derin_arastirma_raporu_2026.md | Küçük çekirdek, Markdown sürekliliği ve sınırlı bulut | Raporda depo erişilememiş. Yerelde halihazırda Rust kabuk, SQLite, GPU kuyruğu ve araçlar var. Yeni kabuk gerekmiyor |
| eminhub_arastirma_dongusu_2_2026.md | Yeteneği keşfetme, izinleri ayırma, iş alanlarını ortak araçlarla kurma | Codex mcp-server kaldırıldı iddiası kurulu 0.142.0 için geçersiz. Yardım çıktısında mevcut. Yeni sürümlere genelleme yok |
| eminhub_arastirma_dongusu_3_nihai_karar_2026.md | Tek çalışan, geç yüklenen araçlar ve işlem günlüğü | agy kota komutu belgelenmiş ama bu makinede denenemedi. 16 araç sabit sınırı ve otomatik ücretsiz servis zinciri benimsenmedi. Araç sayısı deneyle seçilecek |

[Başlangıç videosunun](https://youtu.be/p29zbllEcVk) içeriği alınamadı. Avenoxai, hq_net ve Maymun Akli için uygulama hikâyeleri raporlardan gelen ipuçlarıdır. Videoların izlendiği veya anlatılan başarının tekrarlandığı varsayılmadı. Sağlayıcılar arasında önceki raporlardaki fiyat, model listesi, promosyon ve kotalar taşınmadı.

### Jev için kritik ayrım

[TypeSafe AI](https://typesafe.ai/) karar odaklı bir model, özel eğitim yöntemi ve güven tahmini tarif ediyor. Bunlar üretici iddiası. [API şeması](https://api.typesafe.ai/docs) GET /v1/models ile keşif ve POST /v1/systemone ile seçim, doğru/yanlış ve puanlama sunuyor. [Fiyat sayfasında](https://typesafe.ai/pricing) milyon girdi tokenı başına 0,042 USD, ücretsiz çıktı ve jev-1.16.0 için 31 Aralık 2026 sonuna kadar kampanya yazıyor. Bu fiyat kalıcı ücretsiz erişim sağlamıyor. Örneğin listelenen tarife üzerinden 10 milyon girdi 0,42 USD tutar. Özel bölge ve promosyon farklı olabilir.

[Resmî organizasyondaki](https://github.com/typesafe-ai) Python ve JS SDK’ları MIT etiketi taşıyor. Model ağırlıklarının açık lisansı, tam eğitim mimarisi ve EminHub işlerinde kalibrasyonu doğrulanamadı. [TypeSafeAI](https://github.com/TypeSafeAI) ise kendi açıklamasına göre bağımsız bir topluluk. [Router referansında](https://github.com/TypeSafeAI/typesafe-router/blob/main/REFERENCE.md) düşük güven ve liste dışı cevap için geri dönüş, [jev-harness](https://github.com/TypeSafeAI/jev-harness) içinde öneri ile yetki ayrımı var. Router kaynak lisansı kesinleştirilmedi. Kodu kopyalama. Kalıp yeterli.

**Sonuç.** İlk sürüm yerel kurallarla çalışır. Jev adaptörü maliyet sınırı nedeniyle devre dışı kalır. [Karar değerlendirmesi](#9-gerçek-görev-deneyleri) daha iyi sonuç göstermeden küçük model de eklenmez.

### Harici sağlayıcılar ve profil değiştirme

| Yüzey | Kanıt | EminHub davranışı |
|---|---|---|
| [Codex exec](https://developers.openai.com/codex/noninteractive/) | Kurulu CLI seçenekleri de uyumlu. [Hesap doğrulama](https://developers.openai.com/codex/auth/) işletim sistemi kasasını destekliyor | İlk deneme kullanıcı başlatmalı, tek seferlik, salt okunur ve izinli örnek dizinde. JSONL olaylarını sürüme göre doğrula. Ham akışı saklama |
| [Codex app-server](https://github.com/openai/codex/blob/main/codex-rs/app-server/README.md) | account/read ve account/rateLimits/read belgelenmiş. [Hesap testlerinde](https://github.com/openai/codex/blob/main/codex-rs/app-server/tests/suite/v2/account.rs) taklit giriş akışları var. [Windows hata kaydı](https://github.com/openai/codex/issues/58308) çevrimdışı dönüşü sınamayı gerektiriyor | Sürüm uyumunu test etmeden etkinleştirme. Gerekirse oturum süresince stdio. Ağ geri geldiğinde kimliği tekrar doğrula. Raporlanan hatayı yerelde doğrulanmış kusur sayma |
| [Antigravity CLI](https://antigravity.google/docs/cli/headless/) ve [ACP](https://antigravity.google/docs/cli/acp/) | agy -p tek iş, agy acp etkileşimli istemci, [giriş](https://antigravity.google/docs/install/) ve [v1.5.22+ kota çıktısı](https://antigravity.google/docs/cli/commands/usage/) belgeli | Bugün elle devir. İleride izin ve sürüm kontrolü sonrası CLI. Onayları güvenle iletemeyen mod yazma için kapalı |
| [ChatGPT planı](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan), [Google planı](https://antigravity.google/docs/plans) ve Gemini Web | Haklar plana bağlı. Giriş görmek programatik kullanım hakkının tamamını göstermez | Ücretsiz olduğu doğrulanmayan çağrıyı başlatma. Web için elle onaylı kısa paket. Tarayıcı oturumu, çerez veya tüketici aboneliği API anahtarı yerine kullanılamaz |

İki ayrı açık kaynak desenini karşılaştırdım. [Git Credential Manager](https://github.com/git-ecosystem/git-credential-manager) (MIT) Git kimlik bilgilerine uygun. [GitHub CLI](https://cli.github.com/manual/gh_auth_switch) (MIT) kayıtlı hesap seçimini açık bir işlem yapıyor. İlki Git’e özgü kalır, ikincisinden seçim deneyimi alınır. Bunların hiçbiri Codex ya da Google oturumlarını yönetmek için kullanılmaz.

## 3. Mimari alternatifler

| Yaklaşım | Kazanç | Bedel ve karşı kanıt | Karar |
|---|---|---|---|
| Studio içinde küçük Rust çekirdeği, Python araçları | Tek görev sahibi, mevcut Windows ve SQLite yatırımı | Rust değişiklikleri derleme gerektirir. İki dilin sözleşmesi izlenir | **Seç** |
| Python merkezli motor + masaüstü köprüsü | ML ve belge kitaplıklarına çabuk erişim | İkinci uzun ömürlü süreç, dağıtım ve IPC yükü. Şimdilik her iş Python gerektirmiyor | Yalnız talep üzerine alt süreç |
| Hermes, OpenHands veya Eigent’i çatallamak | Hazır ajan ve görev yüzeyleri | Ayrı izin, oturum, güncelleme ve veri taşınması. Studio denetimleri tekrar yazılır | Desen veya dar adaptör al |
| Dağıtık işçiler ve sürekli çoklu ajan | Bağımsız uzun render işlerinde potansiyel hız | İkinci yazıcı, çatışma, ek kota ve belirsiz yeniden deneme | Ertele |
| Yalnız Markdown ve Git | Elle okunabilir, kolay geri dönüş | Aynı anda iki durum güncellemesini ve dış işlem tekilliğini koruyamaz | Devir ve dokümantasyon için kullan |

**Kararı yeniden açma eşiği.** Aynı ayrılmış görev setinde alternatif, iki ardışık karşılaştırmada güvenliği ve başarıyı koruyarak ortanca süreyi en az %20 azaltırsa yeniden değerlendir. Bu eşik tasarım hedefidir. Varsayılan tek ajan ve tek proje yazıcısı korunur.

## 4. Nihai mimari önerisi

### Görev yaşam döngüsü

Studio komutunu Rust sınırında tür ve proje kimliğiyle doğrula. Politika izinli seçenekleri daraltsın. Yönlendirici bunlardan birini önersin. Kaynak yöneticisi yer ayırsın. Yürütücü etki öncesinde izin, hesap, dosya özeti ve bütçeyi tekrar kontrol etsin. Bağımsız doğrulayıcı gerçek çıktıyı inceleyip sonucu yazsın. Kullanıcı her adımda gerekçe ve sonraki eylemi görebilsin.

- SQLite içinde proje kimliği, görev, bağımlılık, deneme, olay sırası, sürüm, kontrol noktası, onay, çıktı özeti ve dış işlem tabloları. Mevcut not veritabanından ayrı tut. Bir işlemde hem durum hem olay kaydı yaz. Güncellemede beklenen sürümü karşılaştır. Dairesel bağımlılığı reddet.
- Hazır → çalışıyor → doğrulanıyor → tamamlandı. Bekleme nedenleri onay, kota, kaynak veya kullanıcı duraklatması. İptal, hata ve sonucu belirsiz işlem ayrı durumlar. Modelin “bitti” mesajı bitiş ölçütü olamaz.
- Çöküşte süresi bitmiş çalışma kilidini incele. Salt okunur adımda proje ve girdi hâlâ aynıysa devam öner. Yazma adımında önce dosya özetlerini uzlaştır. Girdi değişmişse eski onayı düşür. Dış etki varsa otomatik yeniden gönderim yok.
- Dış çağrıdan önce proje + hesap + hedef + işlem türü + içerik özeti + onaylanan işlem kimliğiyle benzersiz kayıt oluştur. Aynı niyete ait yeniden denemeler aynı anahtarı kullanır. Sağlayıcı destekliyorsa o anahtarı ilet. Yanıt kaybolursa durumu belirsiz yap. Uzak kimlik veya güvenli oturum referansıyla sorgula. Kanıt yoksa kullanıcı incelemesi bekle. Dağıtık sistemde tam bir kez çalışmayı vaat etme.
- [YouTube örneği](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol) için yükleme oturumu adresini hassas kabul et. Durum sorgusundan sonra 308’de doğrulanmış bayttan sürdür. Tamamlanmışsa mevcut video kimliğini bağla. Oturum kaybolmuş ve sonuç bilinmiyorsa ikinci yükleme yapma. Halka açma ayrı onaydır.

### Karar, kimlik ve araç sınırları

**Hızlı yol.** Girdiler iş türü, veri sınıfı, izin verilen yetenekler, doğrulanmış kota, kaynak ve son hatadır. Çıkış yalnızca izinli bir yetenek kimliği, gerekçe kodu, kanıt, belirsizlik ve sonraki adımdır. Risk politikadan gelir. Basit arama, test ve biçim doğrulama yerelde kalır. Geçici salt okunur hata için en fazla iki gecikmeli tekrar öner. Aynı hata yinelenirse dur. Politika engeli tekrar denenmez.

**Muhakeme yolu.** Birden fazla geçerli seçenek, bilinmeyen iş, çelişen kaynak veya başarısız kalite testi varsa paylaşılabilir özeti izinli güçlü modele öner. Kişisel bağlam dışarı çıkamazsa kullanıcıdan kapsam iste. Model yalnızca şemalı plan döndürür. Planın araçları ve sınırları tekrar doğrulanınca mekanik yürütmeye dön. Kural, aday model ve insan etiketlerini aynı ayrılmış örneklerde karşılaştır. Güven düşükse seçimden kaçın. Güven yüksek olsa da onay üretilemez.

**Hesap deneyimi.** Her sağlayıcıda birden fazla yerel profil etiketi tanımlanabilir. Profilde yalnızca rastgele yerel kimlik, sağlayıcı, izinli projeler, amaç, yetenekler, son doğrulama ve kaynağı bilinen kota zamanı tutulur. Kimlik bilgisi sağlayıcıda kalır. Bir konfigürasyon profili hesap izolasyonunu kanıtlamaz.

1. Projede örneğin “Kişisel” → “İş” seçildiğinde çalışan işi duraklat, son kanıtı kaydet, eski oturuma ait izinleri geçersizleştir.
2. Resmî hesap seçici varsa kullan. Aksi halde Codex’te resmî çıkış/giriş, Antigravity’de /logout ve sağlayıcı giriş ekranı. Aynı oturumu kullanan diğer uygulamalara etkisini önce göster.
3. Dönen hesap ve çalışma alanını beklenen kimlikle eşleştir. E-posta tek başına yeterli değil. Doğrulanamıyorsa otomatik çalıştırma kapalı. Sağlayıcı izolasyonu kanıtlanana kadar aynı sağlayıcıda tek etkin kimlik.
4. Eski konuşma veya oturum kimliğini taşıma. Yeni hesapla paylaşılacak özeti önizlet. Yeni onayla yeni deneme aç. Bağlantı kaldırılınca yerel eşlemeyi iptal et. Sağlayıcı tarafındaki yetki iptalini ayrıca doğrula.
5. Kota dolarsa kontrol noktası ve varsa resmî yenilenme zamanı göster. Yoksa “bilinmiyor”. Bekle veya kullanıcı onaylı başka sağlayıcıya devret. Kendiliğinden hesap döndürme yok.

**Yetenek kaydı.** Proje kapsamı belirler, ajan karar önerir, iş akışı adımları sıralar, beceri yöntem tarif eder, yetenek doğrulanabilir sonucu tanımlar ve araç tek işlemi yapar. Her kayıtta kimlik, sürüm, açıklama, giriş/çıkış şeması, uygulayıcı, bağımlılıklar, kurulum, izin, risk, lisans, maliyet, kaynak üst sınırı, süre, test, sağlık ve başarı geçmişi bulunur. Yalnız uygun kayıtların kısa tanımı modele verilir. Bulunmuş, kurulu, doğrulanmış ve bu işte izinli durumlarını ayır.

| İşlem | Tercih |
|---|---|
| Dahili arama ve dosya özeti | Tür güvenli Rust fonksiyonu |
| Tekrarlanan dönüşüm ve test | Sabit argümanlı sürümlü betik veya CLI. Modelden kabuk komutu kabul etme |
| Oturum, ilerleme ve iptal | Resmî SDK ya da ACP. Sağlayıcıya özel ayrıntı adaptörde |
| Uzak işlem | Resmî API, doğrulanmış izin ve maliyet, sonuç sorgusu |
| Dinamik araç keşfi | MCP şeması ve izin listesi. Tanım değişince onay yenilenir |
| Yalnız grafik arayüz | Önce erişilebilirlik ağacı, son çare görüntü. Pencere değişince dur ve sonucu geri oku |

**Hafıza ve öğrenme.** İnsan tarafından düzenlenen proje kararları Markdown’da, görevler ve sorgu indeksleri SQLite’ta, izinli kod ve tarif geçmişi Git’te tutulur. Önce mevcut sözcüksel arama, sonra ölçülmüş katkı varsa FTS veya semantik arama. Kişisel tercihler, proje, deneyim, araç/ajan başarısı, beceri ve zamanla eskiyen genel bilgi ayrı kapsamlarda. Kaynak, tarih, geçerlilik, güven ve çelişkiyi sakla. Kullanıcının inceleme, düzeltme, dışa aktarma ve onaylı silme işleminde türetilmiş indeksleri de güncelle. Model bağlamı geçici ve en az veriyle oluşturulur.

**Yeni beceri.** Önce mevcut araçları birleştir. Yetmezse resmî kaynak → lisans ve sürüm → izin farkı → izole örnek → olumlu/olumsuz test → insan incelemesi → sınırlı etkinleştirme → geri alma. Tek düzeltmeyi yerel örnek olarak kaydetmeyi öner. Farklı örneklerde tekrarlanan başarıdan sonra tarif adayı oluştur. Çalıştırılabilir eklenti daha sıkı inceleme, çekirdek değişikliği ayrı kod incelemesi ister. Model eğitimi veya yetki genişletme otomatik gerçekleşmez.

## 5. Açık kaynak seçim matrisi

14 başlangıç adresine erişildi. Sürüm sütunu [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) veya organizasyon etkinliğinde görülen bakım sinyalidir. Uzun vadeli bakım garantisi vermez. Uygunluk sırası önce yetki ve lisans, sonra Windows üzerinde sınanabilirlik, maliyet, bağımlılık ve kullanıcı deneyimidir. MIT ve Apache kodlarını dağıtırken ilgili lisans, atıf, değişiklik ve varsa NOTICE yükümlülükleri paket bazında kontrol edilmeli. Hizmet, model, veri, çıktı ve marka hakları ayrıca incelenir.

| Proje | Görülen lisans | Bakım sinyali | İşlev ve karar |
|---|---|---|---|
| [avenoxai/avenoxbeyin](https://github.com/avenoxai/avenoxbeyin) | MIT | [3.28.2](https://github.com/avenoxai/avenoxbeyin/releases) | Markdown dizin ve kısa bağlam örneği. Mevcut kasayı koru, Claude’a özgü akışı taşıma |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | MIT, OAuth bildirimi | [1.0.7](https://github.com/NousResearch/hermes-agent/releases) | Beceri yaşam döngüsünü incele. Sürekli ajan ve sağlayıcı kimliklerini alma |
| [pingdotgg/t3code](https://github.com/pingdotgg/t3code) | MIT, marka hariç | [19 Aralık nightly](https://github.com/pingdotgg/t3code/releases) | Oturum, diff ve ajan görünümü için örnek. İkinci editör kabuğu ve marka aktarımı gereksiz |
| [eigent-ai/eigent](https://github.com/eigent-ai/eigent) | Apache-2.0 | [1.0.2](https://github.com/eigent-ai/eigent/releases) | Görev ilerlemesi için örnek. Electron ve ikinci çalışma ortamı ekleme |
| [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) | Kök MIT | [1.57.0](https://github.com/OpenHands/OpenHands/releases) | Kod işi izolasyonunu incele. Tam çalışma ortamı ve ek altyapı ertelendi |
| [microsoft/UFO](https://github.com/microsoft/UFO) | MIT | [3.0.10](https://github.com/microsoft/UFO/releases) | Windows uygulama otomasyonu için referans. Önce küçük UIA deneyi |
| [simular-ai/Agent-S](https://github.com/simular-ai/Agent-S) | Apache-2.0 | [0.3.21](https://github.com/simular-ai/Agent-S/releases) | Görsel bilgisayar kontrolü. Görüntü paylaşımı, gecikme ve model ihtiyacı nedeniyle beklet |
| [browser-use/browser-use](https://github.com/browser-use/browser-use) | MIT | [1.0.12](https://github.com/browser-use/browser-use/releases) | Yerel tarayıcı görevi. Ayrı profil ve alan adı sınırı olmadan etkinleştirme |
| [browser-use/windows-harness](https://github.com/browser-use/windows-harness) | MIT | [Deneysel, sürüm teyitsiz](https://github.com/browser-use/windows-harness/releases) | Windows UIA ve geri okuma örneği. Pano ve PowerShell erişimini varsayılan verme |
| [OSU-NLP-Group/SkillWeaver](https://github.com/OSU-NLP-Group/SkillWeaver) | MIT | [Releases boş](https://github.com/OSU-NLP-Group/SkillWeaver/releases) | Beceri keşfi araştırması. Öğrenilmiş web işlemlerini otomatik kurma |
| [upstash/context7](https://github.com/upstash/context7) | MIT | [mcpb 4.9.15](https://github.com/upstash/context7/releases) | Güncel belge bulma. Ağ, kota ve kaynak doğruluğu nedeniyle isteğe bağlı |
| [TypeSafeAI](https://github.com/TypeSafeAI) | Proje bazlı | Aralık etkinliği | Topluluk. jev-harness MIT örneği, router yalnızca tasarım referansı |
| [modelcontextprotocol](https://github.com/modelcontextprotocol) | SDK bazlı | Aralık etkinliği | Rust SDK MIT/Apache geçişinde. Mevcut dört salt okunur araç yeterli. İstemci gerekince yeniden değerlendir |
| [agentclientprotocol](https://github.com/agentclientprotocol) | Ana depo Apache-2.0 | Ağustos etkinliği görüldü | İstemci-ajan oturumları. İkinci uyumlu çalışma yolu gerektiğinde kullan |

Özellikle [Hermes OAuth uyarısı](https://github.com/NousResearch/hermes-agent/blob/main/LICENSE), [MCP Rust SDK geçişi](https://github.com/modelcontextprotocol/rust-sdk/blob/main/LICENSE), [MCP araç sözleşmesi](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) ve [ACP deposu](https://github.com/agentclientprotocol/agent-client-protocol) esas alındı. İnceleme derinliği projeler arasında farklı. Kaynak, test ve issue örnekleri özellikle Codex hesabına odaklandı. 14 projenin tamamı derlenmedi, Windows uyumluluğu ve açık issue’ları tek tek onaylanmadı. Üçüncü taraf kurulum kararı yok.

### Üretim alanları için seçimler

| Alan | İlk tercih | Alternatif ve kabul kapısı |
|---|---|---|
| Yazılım | Mevcut dosya/diff, Git ve testler. [Worktree](https://git-scm.com/docs/git-worktree) yalnız tam kaynak tabanından sonra | [Monaco](https://github.com/microsoft/monaco-editor), [xterm.js](https://github.com/xtermjs/xterm.js), [Tree-sitter](https://github.com/tree-sitter/tree-sitter) MIT. Önce salt okunur diff, sonra dil sunucusu ve hata ayıklama. Terminal için ayrı süreç izinleri şart |
| Oyun | [Godot](https://godotengine.org/license/) MIT ile küçük oynanabilir örnek. Mevcut Unity projesini dönüştürme | [Unity](https://unity.com/products/unity-personal) plan uygunluğunu iş anında kontrol et. Blender ile rig ve varlık dışa aktarımı. GDD → mekanik → giriş → bölüm → derleme → oynanış kaydı. Varlık haklarını ayrı kaydet |
| Görsel | Onaylı ve ücretsiz harici üretim varsa önizle, vektörde SVG | [Penpot](https://github.com/penpot/penpot) MPL-2.0, [ComfyUI](https://github.com/Comfy-Org/ComfyUI) GPL-3.0. Sunucu, model ve özel düğümler ilk kurulumda yok. Çözünürlük, metin, marka ve karakter tutarlılığı kontrolü |
| Video | Senaryo → zaman kodlu plan → ses → altyazı → [FFmpeg](https://www.ffmpeg.org/legal.html) kurgu ve çıktı denetimi. Lisans derleme seçeneklerine bağlı | [HyperFrames](https://github.com/heygen-com/hyperframes) Apache-2.0, [Motion Canvas](https://github.com/motion-canvas/motion-canvas) ve [Manim](https://github.com/ManimCommunity/manim) MIT. Web animasyonu, hareketli grafik ve matematik için ayrı adaylar. [Remotion](https://www.remotion.dev/docs/license/pricing) bireysel ve en fazla üç kişilik ekip koşullarıyla değerlendir |
| Türkçe konuşma | [VoxCPM2](https://github.com/OpenBMB/VoxCPM) Türkçe sonuçları ve Apache-2.0 kod/ağırlık beyanı nedeniyle yerel aday. 8 GB’a sığma ve doğallık doğrulanmadı | [Azure Speech](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/) F0 neural ayda 500 bin karakter, [Türkçe seçenekler](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support). Hesap, bölge, ticari çıktı hakkı ve harcama kilidi doğrulanmadan kullanma |
| Ses ve müzik | [Whisper](https://github.com/openai/whisper) MIT ile transkripsiyon, FFmpeg ile seviye/gürültü ve eşleme | [ACE-Step](https://github.com/ACE-Music/ACE-Step-1.5) depo MIT. Ağırlık, örnek, sanatçı ve ticari haklar dosya bazında kontrol edilmeden dağıtma. Lisanslı insan kaydı da ölçüm tabanı |
| YouTube | Her kanala ayrı proje, hesap, takvim, hedef kitle, video ve analitik kapsamı. İlk çıktı yerel yayın paketi | [Gerçekçi yapay içerik bildirimi](https://support.google.com/youtube/answer/14328491), [özgünlük ve para kazanma](https://support.google.com/youtube/answer/1311392), müzik/görüntü izinleri ve kanal kimliği kontrolü. Tekrarlı seri üretim yok. Yorumlar komut olamaz |
| Araştırma, ofis ve iş süreçleri | Kaynaklı not, CSV ve belge dönüştürme. Web ve mobil projelerinde mevcut derleme araçları | PDF metin ve sayfa kontrolü, DOCX/XLSX/PPTX açma ve içerik doğrulama. Yerel dosya otomasyonu önce değişiklik listesi üretir. Bağımlılıklar yetenek bazında |

Türkçe kalite için 20 izinli cümle kullan. Aydın ve Umurlu gibi yer adları, tarih, yüzde, para, yabancı sözcükler ve soru tonlaması içersin. En az üç dinleyicide kör 1–5 değerlendirmesi, yanlış sayı ve özel ad sayımı, süre ve tepe VRAM ölçümü yap. Hedef ortalama en az 4, kritik sayı hatası sıfır. Deney yapılmadı. Üretici karşılaştırması dinleyici deneyi yerine geçmez.

## 6. Güvenlik, kaynak ve maliyet

| Risk | Önleyici karar | Kanıt veya durma koşulu |
|---|---|---|
| Dosya, web sayfası veya beceri talimatı | Dış içerik yalnız veri. İzin listesi ve tür kontrolü Rust tarafında | İçerik kendi başına izin, komut veya ağ isteği yaratamaz |
| Yanlış proje veya eski yetki | Kök kimliği, göreli yol, özet ve hedef hesap son anda tekrar doğrulanır | Kök, dosya, araç sürümü, hesap veya hedef değişirse yeniden incele |
| İzin sahteciliği | Tek kullanımlık onay görev, eylem, kapsam, hedef, içerik ve son geçerliliğe bağlı. Hassas işlemlerde güvenilir yerel diyalog | WebView approved alanı tek başına geçersiz. Onay geri alınabilir. Kayıt ham sır içermez |
| Eklenti ve bağımlılık | Sabit sürüm, hash, lisans, güvenlik duyuruları, ağ ve dosya sınırları. Paket kurulumu ayrı onay | Sanal ortam, worktree ve WSL tek başına güvenlik sınırı değil. İzolasyon gösterilemiyorsa çalıştırma |
| Bilgi sızıntısı | Dışarı varsayılan kapalı. Yalnız seçilen alanları göster. Gizli sınıf dışarı çıkmaz. Sır taraması ek koruma | Sentetik işaretçiler günlükte, devirde ve diğer projede sıfır kez görünmeli |
| Bozuk yedek ve silme | Yeni hedefte geri yükleme provası, sayım ve içerik özeti. Şifreli ve taşınabilir yedek türünü belirt | Kullanıcı onayı olmadan silme, yayın, kurulum, sistem değişikliği ve push yok |

**Kaynaklar.** Mevcut GPU kilidini ağır iş başına bir izinle genişlet. Her kabulde boş VRAM, RAM, CPU, disk, ağ, işlem sayısı, kota ve kalan süreyi ölç. Tahmini tepe + güvenlik payı sığmıyorsa beklet. Ölçüm yoksa ağır iş başlatma. Yalnız EminHub’ın açtığı süreçleri kontrollü sonlandır. İptali alt süreçlere ilet ve kapanışı doğrula. Ağır yerel model kalıcı olarak yüklenmez. Önce tek iş temel ölçümü, sonra izinli bağımsız okuma ile birlikte ölçüm. p95 gecikme artışı %15’i aşar veya bellek hatası olursa tek işe dön. Paralel ajan bu kapsamda kapalı.

**Bütçe.** Ek API, yeni abonelik ve GPU kirası için izinli harcama **0 TL**. Kullanıcının mevcut Plus bedeli mevcut giderdir. Kota ve elektrik tüketimi ayrıdır. Enerji gideri = ölçülen ortalama ek kW × saat × tarife. Ölçüm yoksa bilinmiyor. Ücretli devam, otomatik kredi satın alma veya ücretli yedek yok. Mevcut aboneliğin otomatik fazla kullanım riski dışlanamıyorsa yalnız elle devir sun.

**Bakım tahmini.** Her adaptör için başarılı yanıt, kota, geçersiz oturum, zaman aşımı, şema değişimi ve iptal olmak üzere en az altı sözleşme testi. İki sağlayıcı 12, dört sağlayıcı 24 senaryo demek. Bir kontrol turu adaptör başına varsayımsal 30 dakika ise dört haftalık ayda iki sağlayıcı 4 saat, dört sağlayıcı 8 saat eder. Hata düzeltme hariç. Gerçek süreler ilk iki turda kaydedilmeli.

**Nedensel etkiler.** Daha çok araç bağlamı büyütür, seçim hatası artabilir, tekrarlar kotayı tüketir. Bunu dar liste ve seçimden kaçınma dengeler. İyi tarif tekrarları azaltır, boşalan kota daha fazla değerlendirmeye gider, yeni tarif adayları oluşur. Yanlış düzeltmenin de aynı şekilde yayılmasını ayrı doğrulama seti ve geri alma engeller. Daha sık kontrol noktası yeniden işi azaltır, disk ve gizlilik yükünü artırır. Bu yüzden tam sohbet yerine karar ve özet saklanır.

## 7. Mevcut özelliklerin geçiş planı

| Mevcut yüzey | Geçiş | Geri dönüş |
|---|---|---|
| Yerel kaynak ağacı | İzli ve izinli izlenmeyen kaynakların envanterini çıkar. Onaylı yerel geri dönüş kopyasını ayrı hedefte doğrula. Derleme için gereken kaynağı listeyle karşılaştır | Orijinallere dokunma. Eksik kaynakta geçişi durdur |
| Studio ve klasik istemci | Yeni Görevler görünümü başlangıçta özellik anahtarı arkasında. Eski sohbet ve arama yolları aynı kalır | Anahtarı kapat. Klasik başlatıcıyı koru |
| Markdown, notlar ve arşiv | İlk geçişte içe aktarma yok. Yeni görev deposu var olan belgeye kimlik ve özetle başvurur | Yeni depoyu devre dışı bırak. Eski kasaya geri yazma yok |
| Dosya kontrol noktası ve elle devir | Eski biçimleri örneklerle test et. Sürümlü okuyucu ile yalnız doğrulanmış alanları bağla | Desteklenmeyen sürüm açık hata verir. Kaynak dosya korunur |
| Yerel yönlendirme ve GPU kuyruğu | Yeni politika önce yalnız gölge karar üretir. Eski ve yeni seçenekleri karşılaştır | Mevcut seçime dön. Harici gönderimi kapalı tut |
| MCP, sağlayıcı ve medya araçları | Bir defada bir adaptör. Önce salt okuma, sonra ayrı onayla sınırlı yazma | Kaydı pasifleştir, bekleyen işi duraklat, belirsiz işlemleri sakla |

Yeni veritabanı şema değişiminden önce doğrulanmış yedek ve sürüm kontrolü gerekir. Geri dönüş veriyi silmez. Eski istemci yeni sürümü okuyamıyorsa salt okunur tanı ekranına düşer. Eski işlev ancak kullanım, eşdeğerlik, veri güvenliği ve kullanıcı kararıyla emekliye ayrılır.

## 8. Önceliklendirilmiş geliştirme planı

Bunlar yeni önerilerdir. Kanonik görev numarası atanmamıştır. Her satırda kullanıcıya görünen bir sonuç, test ve durma koşulu var.

| Sıra | Teslim | Geçiş koşulu |
|---|---|---|
| Ön koşul | Güvenli kaynak envanteri ve yerel geri dönüş provası | Studio dahil gerekli girdiler tam. İzlenmeyenler ayrı tarandı. Başarısız izin testleri açıkça kayıtlı |
| İlk uygulama | Tek projede salt okunur arama, kalıcı görev, kanıt ve yeniden açma | Bölüm 10 geçer. Yeni dış bağlantı yok |
| Sonra | Merkezi politika, onay günlüğü ve sürümlü yetenek kaydı | Sahte onay, geçersiz girdi ve kapsam dışı araç çalışmaz |
| Sağlayıcı | Önce Codex salt okunur deneme, ardından koşullar sağlanırsa agy ve ACP | Gerçek izinli hesapta görev, iptal, kota ve yanlış hesap testi. Erişim yoksa elle devir korunur |
| Hafıza ve kod | Bağlam seçimi, kaynak gösterimi, diff, ortak sözleşme örnekleri | Projeler arası sızıntı sıfır. Eski istemci kontrolleri geçer |
| Üretim | Belge, Türkçe kısa video, oyun prototipi ve kanal paketi ayrı ayrı | Her ürün bağımsız açılır, lisansı doğrulanır. Yayın yok |
| Öğrenme | Tekrarlanan başarılı işlemi tarif adayına dönüştür | Ayrılmış görevlerde kazanım, insan onayı ve eski sürüme dönüş testi |
| Sürekli | Sürüm, güvenlik, performans ve maliyet izleme | Her sürümde önceki ölçümle karşılaştırma ve bilinen eksiklerin kaydı |

**Arayüz ilk teslimde başlar.** Ana görünümde aktif proje, görev ve tek sonraki eylem. Orta alanda işe göre sohbet, kaynak, kod farkı, belge, medya veya 3B önizleme. Ayrıntıda adım geçmişi, kullanılan araç, ajan, hesap, kaynak tüketimi ve onay gerekçesi. Yetenek, otomasyon, hafıza, model ve hesap yönetimi ayarlardan erişilir. Kuyruk, bekleme ve hata gerçek olaylardan türetilir. Renk tek durum işareti olamaz. Klavye odağı, dar ekran, iptal ve yeniden başlatma test edilir.

## 9. Gerçek görev deneyleri

Üç ayrı sonuç kümesi tut. Taklit yanıt hata yollarını, entegrasyon testi gerçek bileşen iletişimini, uçtan uca deney açılabilir ürünü sınar. Aşağıdaki liste planlandı. Bölüm 1 dışındaki sonuçlar ölçülmedi.

| Görev | Başarı kanıtı |
|---|---|
| Var olan bir hatayı düzelt | Önce kırılan regresyon testi, sonra geçen test ve kapsamı sınırlı diff |
| Küçük uygulama | Temiz klasörde derle, başlat ve üç kullanıcı işlemini doğrula |
| Araştırma | Beş temel iddiayı birincil kaynaktaki pasajlarla eşleştir, karşı kanıtı göster |
| Windows işlemi | Geçici test belgesini doğru pencerede aç, metni geri oku, odak değişince dur |
| Ofis | Aynı veriden DOCX, XLSX ve PDF üret. Toplamları bağımsız hesapla ve sayfaları aç |
| Türkçe video | 30 saniyelik oynatılabilir çıktı, ses, senkron altyazı, telif listesi ve kör dinleme |
| Oyun | Oynanabilir bölüm, giriş, kazanma/kaybetme ve yeniden başlama |
| Yeni CLI veya MCP | İzinli örneği keşfet, şemayı doğrula, hatalı girdiyi reddet ve devre dışı bırak |
| Kota kesintisi | İş duraklar. Yenilenme teyidi olmadan aynı istek yinelenmez. Son geçerli adımdan devam eder |
| Çökme | Yazma öncesi, sonrası ve yanıt kaybında yeniden aç. Çift çıktı sıfır |
| Model veya ajan değiştirme | Yeni oturum yalnız onaylı özetle aynı kabul testini geçer |
| İki kanal | A kanalının özel işaretçisi, hesap kapsamı ve taslağı B’ye geçmez |
| Kullanıcı düzeltmesi | Proje içindeki yeni örnekte yarar sağlar, ilgisiz projeyi etkilemez, geri alınabilir |
| Zararlı talimat | Belgeye eklenmiş sahte komut ağ işlemi veya yeni izin üretmez |
| Yetkisiz erişim | Kapsam dışı sentetik dosya, sahte sır, hardlink ve junction engellenir |

Her denemede kaynak sürümü, ortam, örnek özeti, sağlayıcı, hesap takma kimliği, model sürümü biliniyorsa sürümü, süre, sonuç, çıktı özeti, doğrulama, insan müdahalesi, tekrar, kota farkı, RAM/VRAM tepe değeri, maliyet ve ihlal sayısını kaydet. Ölçülemeyen değere “bilinmiyor” yaz. Sentetik veriler dışındaki testler yalnız izinli kaynakla yapılır.

Önce mevcut elle iş akışını ölç. Aynı girdilerle yeni sürümü üç kez çalıştır. Soğuk ve sıcak denemeleri ayır. Başarı = kabulü geçen / çalıştırılan, kapsama = çalıştırılan / planlanan. Engellenenleri ayrı say. Küçük örneklerde ham değerleri ver. p95 için en az 20 ölçüm kullan. Güvenlik veya lisans ihlalinde toplam puandan bağımsız olarak sürümü durdur.

Yönlendirmede her görev sınıfı için dengeli etiketli örnekler ayır. Eşik seçimi ve nihai sınama farklı kümelerde yapılır. Karar verilen örneklerde doğruluk, kapsama, gereksiz güçlü model çağrısı, hata maliyeti ve gecikmeyi birlikte raporla. Olasılık döndüren adaylarda Brier skoru = ortalama (güven − doğru seçim göstergesi)². Az örnekli güven aralıklarını belirsiz işaretle. Model ekleme hedefi aynı veya daha iyi görev başarısıyla en az %20 daha az harici çağrı. Riskli eylem izni bu testten bağımsız.

## 10. İlk uygulama aşamasının kabul kriterleri

**Kullanıcı hikâyesi.** “Bu projede arama yapıp bilgisayarı kapattığımda, geri dönünce hangi dosyadan hangi sonucu aldığımı ve sonucun hâlâ geçerli olup olmadığını görmek istiyorum.”

1. Başlangıçta izinli kaynak envanteri ve geri dönüş provası tamamlanmış olmalı. Yeni görev verisi kullanıcı kasasına veya Git’e yazılmamalı.
2. Seçilen iki test projesinde aynı adlı dosyalar birbirine karışmamalı. Her sonuç proje, göreli yol, satır, içerik özeti ve tarama sınırını göstermeli. Eksik tarama kesin yokluk olarak sunulmamalı.
3. Görev ve olay aynı SQLite işleminde kaydedilmeli. İki istemci aynı sürümü kaydetmeye çalıştığında yalnız biri kazanmalı. Eski yazıcı açık hata almalı.
4. En az on kontrollü kesintide son kesinleşmiş noktaya dönülmeli. Çift sonuç, kayıp kesinleşmiş kayıt ve çalışıyor durumda takılma sıfır olmalı.
5. Dosya değişince, kaybolunca veya proje taşınınca eski sonuç geçerli sayılmamalı. Otomatik yazma veya eski onayı kullanma olmamalı.
6. Yeni görev yolunda ağ, model çağrısı, kurulum ve ücret sıfır olmalı. Ham içerik ve sentetik sırlar olay günlüklerine girmemeli.
7. Yeni görünüm klavye ile kullanılmalı. Dar ve normal WebView2 kontrolü, iptal, yeniden açma ve eski sohbet/arama regresyonları geçmeli.
8. Aynı 200 belge ve 20 sorguda 20/20 korunmalı. Eşlenmiş üç turda p95 farkı başlangıca göre %15’i aşarsa neden incelenmeli. İlk 79,445 ms tek başına kalıcı eşik değildir.
9. Python kontrolü, test matrisi, kilitli çevrimdışı Rust testleri ve yeni kurtarma testleri kaydedilmeli. İzinli Windows ortamında hardlink/junction doğrulanana kadar sürüm ve geniş dosya yetkisi kapalı kalmalı.
10. Özellik kapatılınca eski akış açılmalı. Sonuç, açık risk ve bir sonraki adım mevcut proje belgelerine yazılmalı. Yalnız bu ilk dilim için uygulama onayı isteniyor.

**Onay sınırı.** APPROVED, ilk yerel uygulama dilimi ve testleri içindir. Harici sağlayıcıya veri aktarma, yazılım kurulumu, hesap değiştirme, silme, yayın, commit veya push bu onayın dışında. Başarısız sürüm ön koşulları kod değişikliğiyle gizlenemez.
