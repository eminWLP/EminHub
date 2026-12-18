# EminHub masaüstü

## Studio sürümü

ZIP dosyasını tümüyle çıkarıp **EminHub.exe** dosyasını aç. Kaynaktan
derlerken `./scripts/build-desktop.ps1 -Preview` komutu yeni paketi
`dist\EminHub-Studio` klasöründe oluşturur. Eski paket ayrı tutulur.

### 17 Aralık 2026 · Studio güncellemesi

Windows başlığında ve görev çubuğunda mor E simgesi kullanılır. ZIP içindeki
dosyaları birlikte çıkar. Kaynak ağacından çalıştırmak için
`./scripts/start.ps1 -Mode studio` kullan. Klasik başlatıcı korunur.

- Üst çubuktan tema değiştir. GPU kartına basarak son ölçümü yenile.
  Yerel Ollama işleri aynı Windows profilindeki Studio işlem kilidini paylaşır.
  GPU ölçülemezse ya da boş alan tahmini yetersizse CPU seçeneği istenir.
  Harici uygulamalar ve diğer Ollama istemcileri bu kilidi kullanmaz.
- Ayarlardan etkin taslağın metnini ve kasa yolunu ayrı ayrı kaydetmeyi
  seçebilirsin. Windows kullanıcı koruması kullanılır. Ekler kaydedilmez.
  Model profilini açmak yalnızca model seçimini değiştirir.
- Ctrl+K içindeki Studio yedeği kasa, seçili not veritabanı, açık sohbetler
  ve iki ayarı ayrı ayrı alır. Ekler, taslaklar, kapalı sohbetler ve diğer
  Markdown belgeleri kapsam dışındadır. En fazla 128 MiB ve 100 sohbet.
  JSON düz metindir. .ehbak Windows hesabına bağlıdır. Profil kaybı durumunda
  açılamayabilir. Geri yüklenen dosyalar yeni klasörde düz metin olarak bulunur.
- Dosyalarda ara bölümünde proje, kasa ve not aramasını birlikte seçebilirsin.
  **Klasör seç → Proje kasasını aç** o proje için ayrı bir görev, karar ve
  oturum listesi açar. Kayıtlar proje klasörünün dışında, yerel uygulama
  verilerindeki EminHub/Projects altında düz metin Markdown olarak tutulur.
  Kasa yedeğini bu panelden ayrıca al. Genel kasa, SQLite ve sohbetler
  proje kasasına otomatik taşınmaz. Aynı adlı farklı klasörler ayrıdır.
  Klasörü taşırsan yeni bir kasa açılır. Eski kayıtları silmez.
  Ayarlarda **Son proje klasörünü hatırla** seçilirse Windows hesabıyla
  korunan yerel kayda yol ve klasör kimliği eklenir. Seçeneği kapatmak
  bağlantıyı kaldırır, Markdown kayıtlarını korur.
  **Proje dosyaları + proje kasası** yalnızca seçilen projeyi arar.
  Genel kasaya ve SQLite notlarına da bakmak istersen bunların belirtildiği
  ayrı arama seçeneğini kullan. Düzenleme ve kasa formu taslakları açık
  pencerede proje başına ayrılır. Kapanıştan önce kaydet.
  Anlamsal ve hibrit arama için yerel gömme modeli ve SQLite dizini gerekir.
  Güncelleme eski dizini korur. Web sorgusu ayrıca onaylanır.
- Düzenleme önizlemesinde tek eşleşme içeren 1–5 UTF-8 dosya desteklenir.
  Onaydan önce her dosyanın tamamını incele. Günlük düz metindir. Kesinti
  sonrasında aynı projeyi seçip **Kurtarma için günlüğü incele** ile
  önceki metinleri kontrol et. Yalnızca güvendiğin günlüğü aç. Özetler
  kaynak kimliğini doğrulamaz. **Özgün metinleri ayrı klasöre çıkar** ile
  proje dışında yeni bir klasöre numaralı TXT kopyaları ve dosya eşlemesini
  içeren index.json yazılır. Projedeki dosyalar değişmez.
- Ayarlar ekranında ve `eminhub-cli.exe --version` çıktısında paket sürümünü
  görebilirsin. Taslak koruması açıksa kapanışta son yazma işlemi beklenir.
  Kaydetme başarısız olduğunda tekrar deneyebilir veya kaydetmeden çıkabilirsin.
- Yeni CLI komutları için `eminhub-cli.exe --help` kullan. Medya doğrulamada
  yalnızca güvenilir ffprobe.exe yolunu seç. Ölçüm kaydı her seferinde yeni
  bir dosyaya çıkar. Önceki sürümün JSON kayıtları korunur.

### İlk oturum

1. **Ctrl+K** ile İkinci beyin panelini aç. Varsayılan klasör
   `%LOCALAPPDATA%\EminHub\Vault`. Son kasayı hatırlama kapalıysa sonraki
   açılışta tekrar seçmen gerekir. Özel ve yerel bir klasör kullan.
2. **Yeni kayıt** ile görev, karar, not, oturum özeti veya gelen kutusu
   kaydı oluştur. Kaynak alanına bir dosya adı ya da bağlantı yazabilirsin.
   Bağlantılar kendiliğinden açılmaz. **Son yanıtı al** yalnızca son asistan
   yanıtından taslak hazırlar. Kaydetmeden önce içeriği gözden geçir.
3. Kayıtları Türkçe metinle ara. Bir başlığı açıp **Kaynağıyla taslağa ekle**
   düğmesine bas. Mesaj gönderilmeden taslakta kalır. Tam konuşma otomatik
   saklanmaz. Tam sohbet için Ctrl+S kullan.
4. Açık bir görevi tamamladığında asıl dosya korunur. Ayrı bir Markdown
   kaydı tamamlanan sürümün SHA-256 özetini tutar. Görev içeriği değişirse
   yeni sürüm açık görünür. Bu kontrol imza veya kimlik doğrulaması sağlamaz.

Obsidian'da aynı klasörü kasa olarak açabilirsin. Listede ve yedekte yalnız
üst dizindeki EminHub adlandırma biçimine uyan Markdown dosyaları yer alır.
Dosya adını değiştirmek kaydın listeden çıkmasına neden olabilir. Diğer
Obsidian notlarını **Dosyalarda ara** ile inceleyebilirsin. Liste sayfası 50
kayıttır. Tarama sınırı 10.000 dizin girdisi ve 64 MiB metindir.

### Yedek ve devir

**Kasayı yedekle** ile kasa dışında yeni bir JSON seç. **Yeni klasöre geri yükle**
ile bu dosyayı seçtikten sonra hedef üst klasörü belirle. Uygulama burada
yalnızca yeni bir `EminHub-Kasa` klasörü oluşturur. Var olan klasörle
birleştirmez. JSON yedeği 96 MiB ile sınırlıdır. SQLite notları, sohbet
dosyaları ve diğer uygulamaların belgeleri bu yedeğe girmez. Kasa ve
yedekler düz metindir. Güvenilmeyen içerikleri Obsidian'da açmadan incele.

Komut satırında `eminhub-cli.exe vault KLASÖR SORGU open` açık işleri,
`session` filtresi oturumları getirir. En yeni 50 eşleşme döner. UTF-8 JSON
girdisi ile kayıt oluşturmak için `eminhub-cli.exe capture KLASÖR --approve`
kullan. Örnek girdi aşağıdadır.

```json
{"kind":"decision","title":"Arama yöntemi","body":"Çevrimdışı kullanım için BM25 seçildi.","source":"docs/PLAN.md","next":"Türkçe sorguları doğrula."}
```

Depodaki `skills/vault-continuity/SKILL.md` bir ajanla kaldığın yerden
devam etmek için isteğe bağlı yönergedir. Kurulum veya dışarıya otomatik
gönderim yapılmaz. Bir ajana bir klasörün tamamını açmadan önce izinlerini incele.

Windows x64 üzerinde `dist\EminHub-Studio\EminHub.exe` dosyasını aç.
GNU derlemesinde `WebView2Loader.dll` dosyası aynı klasörde kalmalı.
Uygulama Microsoft Edge WebView2 Runtime kullanır. Python gerektirmez.

Ollama kapalıysa ana ekranda **Ollama’yı başlat** seçeneği görünür.
Bu düğme yalnızca kullanıcının standart Windows kurulumundaki Ollama'yı
çalıştırır. Farklı bir konuma kurduysan Ollama’yı ayrıca açıp üst menüden
modelleri yenile. Bağlantı adresi `127.0.0.1:11434`. Model indirilmez.

## Kullanım

- Ctrl+N yeni bir sohbet açar. Sol sütundaki arama mesajları ve taslakları
  tarar, eşleşen metni gösterir.
- Ctrl+Shift+S veya üç nokta menüsündeki **Bu alanı arşivle** ile
  seçili alandaki açık sohbetleri, model seçimlerini ve mesaj taslaklarını yeni bir .ehchat
  dosyasına kaydet. Kapanış ekranından da kaydedebilirsin. Kayıt sonrasında
  pencere açık kalır. Ekler ve diğer formlar arşive girmez.
- **Sohbet arşivini aç** mevcut sohbetleri korur, aynı içeriği tekrar eklemez
  ve arşivdeki etkin sohbete döner. Sınır 100 sohbet ve 16 MiB.
  Windows hesabına bağlı koruma kullanılır. Profil kaybında arşiv açılmayabilir.
  Başka makineye aktarım için tek sohbeti düz metin JSON olarak kaydedebilirsin.
- Proje seçtiğinde **Sohbet ve görev devri** listesinden genel alana veya
  bu pencerede açtığın diğer sohbet alanlarına dönebilirsin. Alan değiştirmek
  dosya erişim izni vermez. Dosya araması için proje klasörünü yeniden seç.
  Her alanın sohbetleri, ekleri ve devir taslakları ayrı tutulur. Paylaşım
  seçimi alan değiştiğinde temizlenir. Önceki .ehchat arşivleri genel alanda
  açılır. Proje arşivleri kimliklerine göre ayrı bir alanda açılır. Proje
  arşivlerini okumak için 0.2.0-preview.1 veya sonrası gerekir.
- Görev devrinde kota durumunu seçip paylaşılabilecek metni işaretle.
  Hedef veya seçenek değişince önizleme ve paylaşım seçimi sıfırlanır.
  Codex veya Antigravity önerildiğinde inceleyip metni kopyalayabilirsin.
  Otomatik gönderim yapılmaz. Gizli bilgi denetimi tüm biçimleri yakalayamaz.
- **Görevi kaydet ve kaldığın yerden sürdür** alanında her satıra bir
  göreli dosya yolu gir. En çok beş UTF-8 metin dosyası seçebilirsin.
  Proje dışına yeni bir JSON kaydet. Görev metni, dosya adları ve SHA-256
  özetleri düz metindir. Kaynakların içeriği ve izinler kayda eklenmez.
  **Kaydı incele** mevcut projeyle karşılaştırır. Farklı klasörlerde aynı
  içerik eşleşebilir. Doğru projeyi seçtiğini denetle. Taslağı almak için
  boş bir görev formu kullan. Dış paylaşım kapalı başlar.
- Enter gönderir. Shift+Enter yeni satır ekler. Escape yanıtı ekranda
  durdurur. Sunucuda başlamış bir işlem bir sonraki veriye kadar sürebilir.
- Hızlı mod varsayılan olarak açıktır. Desteklemeyen modellerde kapat.
- Ataş simgesi tek bir UTF-8 metin dosyası ekler. Sınır 32 KB.
  Dosya yalnızca o isteğe eklenir. Yanıtta alıntılanan metin geçmişte kalır.
- Ctrl+S veya sağ üst menü sohbeti yeni bir JSON dosyasına kaydeder.
  Var olan dosyaların üzerine yazılmaz. Klasik uygulamanın sürüm 1 JSON
  kayıtlarını açabilirsin. Markdown çıktıları yalnızca okuma içindir.
- Pencere kapanınca açık sohbetler bellekte kalmaz.
  Kişisel karşılama için isteğe bağlı `EMINHUB_NAME` ortam değişkeni kullanılır.

## Kapsam ve derleme

Sol menüde **Dosyalarda ara**, **Kalıcı notlar** ve **Görev devri** bulunur.
Metin araması Türkçe harfleri destekler. BM25 seçeneği sonuçları kelime
sıklığına ve metin uzunluğuna göre sıralar. Düz aramada ifade aynen aranır.
Bir sonuca tıklamak taslağa en fazla 500 karakter ekler. Bu alıntı mesajla
birlikte sohbet geçmişinde kalır. Gizli bilgi içeren sonuçları gönderme.

Notlar varsayılan olarak `%LOCALAPPDATA%\EminHub\notes.sqlite3` içinde
düz metin tutulur. Klasik EminHub veritabanını da seçebilirsin. Kaydetme
seçilen veritabanına yeni satır ekler. JSON yedeği tüm notları kapsar.
Görev devri elle girilen kota bilgileriyle yerel öneri üretir. Codex
ve Antigravity'ye bağlanmaz. Otomatik görev gönderimi yoktur.

Rust sohbet çekirdeği en çok 7 tamamlanmış tur ve yeni mesajı, toplam
32.000 karakterle sınırlar. Mesaj başına 8192 karakter, ek için 32 KB ve
JSON biçiminde 16.000 karakter sınırı uygulanır. Modelin kendi bağlamı
daha kısa olabilir.

## Rust komut satırı

Aşağıdaki örneklerde PowerShell çalışma dizini depo köküdür. ZIP paketinde
iki uygulama aynı klasörde bulunur. Yolları kendi dosyalarına göre değiştir.

```powershell
$cli = ".\dist\EminHub-Studio\eminhub-cli.exe"
& $cli --help
& $cli status
& $cli chat qwen3:8b "Türkçe kısa bir özet yaz" --fast
& $cli files .\docs
& $cli ranked .\docs "görev devri"
& $cli mcp .\docs
```

MCP komutu standart girdiden satır başına bir JSON-RPC isteği bekler.
Okuma, listeleme, düz arama ve BM25 araması sunar. İstemciye yalnızca
paylaşmaya uygun bir kök ver. Kök altındaki izinli metin dosyalarını
okuyabilir. Özel dizin ve bağlantı filtreleri metin içindeki sırları ayıklamaz.
Tarama en çok 10.000 dizin girdisini ve 64 MiB metni inceler. Dosya sınırı 1 MiB.

- `route` ve `auto` klasik general, code, research JSON eşlemesini okur.
  İlki seçimi gösterir, ikincisi yerel modele tek mesaj gönderir.
- `notes`, `note-add`, `notes-backup` ve `notes-restore` SQLite notlarıyla
  çalışır. Geri yükleme için yeni bir veritabanı yolu gerekir.
- `checkpoint` bir ile beş dosyanın SHA-256 özetli kopyasını kökün dışında
  oluşturur. `checkpoint-review` dosyaları değiştirmeden karşılaştırır.
- `index` en fazla 50 dosya ve 1000 metin parçası için yeni bir SQLite
  dizini oluşturur. Dizin metin içerir. Kök dışında özel bir yerde sakla.
  Yerel bir gömme modeli gerekir. `semantic` ve `hybrid` sorguları kaynak
  özeti değişen parçaları atlar. Yenilemek için yeni bir dizin oluştur.
- `handoff` standart girdiden görev JSON'u alır. Örnek girdi
  `{"kind":"code","goal":"Testleri incele","shareable":false}`.

## Klasik araçlar

Gelişmiş araştırma planı ve klasik toplu düzenleme,
tam profil ve medya yönetimi ile klasik
taşınabilir yedekleme için Python uygulamasını kullan. Rust uygulaması
Python kaynaklarını değiştirmez veya çalıştırmaz.

## Derleme ve doğrulama

Rust çekirdeği pencereyi, yerel HTTP bağlantısını, yanıt akışını ve
dosya seçimlerini yönetir. WebView2 içindeki HTML, CSS ve JavaScript
derleme sırasında uygulamaya gömülür. Arayüz bir web sunucusu gerektirmez.

Depo kökünde Rust 2024 uyumlu bir araç zinciriyle çalıştır.

```powershell
./scripts/build-desktop.ps1 -Preview
./dist/EminHub-Rust/EminHub.exe
```

Bağımlılıklar önbellekteyse derleme komutuna `-Offline` eklenebilir.
Derleme betiği Rust testlerini ve WebView2 içindeki arayüz testini çalıştırır.
Ollama açık ve qwen3:8b kuruluysa gerçek model testi ayrıca çalıştırılabilir.

```powershell
$p = Start-Process -FilePath .\dist\EminHub-Studio\EminHub.exe -ArgumentList '--self-test','--live' -PassThru
$p.WaitForExit()
$p.ExitCode
```

Sıfır başarıyı, 2 kontrol hatasını, 3 zaman aşımını gösterir.

Python uyumluluk testi için `python scripts/verify_rust.py --preview` çalıştır.
`--vectors` seçeneği geçici yerel HTTP sunucusunda sentetik gömme testi
ekler. Test geçici bir yerel bağlantı noktası seçer. Normal kullanımda
Ollama bağlantısı 11434 üzerindedir. `EMINHUB_OLLAMA_PORT` ile farklı
bir yerel bağlantı noktası seçilebilir.

## Karar karşılaştırma ve LAB

İkinci beyin ekranında aynı başlıkla yeni bir karar kaydettiğinde son on
eşleşmeyi inceleyebilirsin. Taslak veya görüntülenen kayıtlar değişirse tekrar
incelemen gerekir. Bu kontrol içeriklerin anlamını değerlendirmez.

Görev devrinde kayıtlı LAB çalışma alanı kimliğini gir ve LAB isteğini önizle.
Kopyalama düğmesi lab_delegate_task için workspace_id ve prompt alanlarını
panoya alır. Görev metnini ve kimliği kontrol et. Uygulama isteği göndermez.

## Kod sembolleri ve karar incelemesi

Dosyalarda ara bölümünde Kaynak listesinden Kod sembolleri seçeneğini seç.
İsteğe bağlı bir sembol adı gir. Sonuçlar tanım satırlarını ve tam sözcük
eşleşmesine dayalı olası kullanımları gösterir. Bu tarama tür çözümlemesi
yapmaz. En fazla 200 metin dosyası ve 100 tanım tarama sonucuna alınır.
Tarama sınırına ulaşılırsa daha dar bir klasör seç.

CLI karşılığı

    eminhub-cli.exe code-map KLASOR SEMBOL

Aynı başlıklı bir karar kaydedilirken Studio önce mevcut kararları gösterir.
Başlık eşleşmesi içerik çelişkisini kanıtlamaz. Taslağı değiştirmek inceleme
onayını geçersiz kılar.
Kod haritası ayrıca use, import ve include satırlarını gösterir. Bunlar metin tabanlı adaylardır. Modüller arası kesin bağımlılık çözümlemesi yapılmaz.
