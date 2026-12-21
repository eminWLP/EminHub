# EminHub masaüstü

## Sohbet ve Work

Studio **Sohbet** ile açılır. Üstten **Work** bölümüne geçebilirsin.
Sohbet seçenekleri **Oluştur**, **Öğren** ve **Keşfet**.
Work seçenekleri **Oluştur**, **Hata ayıkla** ve **Yayınla**.
Her seçenek düzenleyebileceğin bir istek hazırlar. Yayınla bir kontrol
listesi ister. Dosya göndermez veya yayın yapmaz.

Work bölümünde yerel model seç ve ne istediğini yaz.
Örneğin “Harcamalarımı toplayan tek sayfalık bir uygulama hazırla.”
Kod bloğundan **Yeni dosyaya kaydet** ile yeni bir dosya adı seç.
Otomatik çalıştırma yoktur.

Mevcut bir dosyayı değiştirmek için önce **Klasör seç**, sonra dosyayı seç.
Gönderdiğin isteğe seçili dosyanın metni eklenir. Klasörün tamamı modele
gönderilmez. Tek bir tamamlanmış kod bloğu geldiğinde **Değişikliği incele**
ile önceki ve önerilen içeriği karşılaştır. Uygulamak için onay ver ve
proje dışında yeni bir işlem günlüğü seç. Geri almak için Dosyalarda ara
bölümünden günlüğü aç. Dosya değişmişse tekrar seç ve yeni öneri iste.

Bu ilk sürüm yerel Ollama kullanır. Büyük dosyalarda ilgili kısmı mesaja
yapıştırabilirsin. Work modu ve uygulama yetkisi arşivden geri yüklenmez.
Bir yanıtta alıntılanan kod sohbeti kaydettiğinde kayda girebilir.

## Studio 0.3.0-preview.1 · Proje merkezi

Defter için **Projelerim** seç. Dar pencerede önce sol üstteki menüyü aç.
Defter hesap, ağ veya model gerektirmez. Notlar, dosya arama, görev devri,
sohbet açma ve donanım bilgileri ana ekranın **Diğer araçlar** menüsündedir.
Açılışta Studio yalnızca yerel model listesini sorgular. Ollama sunucusunu
başlatmak için ayrıca düğmeye basman gerekir.

1. **Yeni proje** ile adı ve hedefi gir. Son doğrulanmış sonuç, kaynak,
   sıradaki adım ve özel notları ekle. **Projeyi kaydet** veya Ctrl+S kullan.
2. Defter açıldığında en son güncellenen projeyi gösterir. Ctrl+K ile proje
   alanlarında ara. **Görevler** projelerin sıradaki adımlarını ve görevlerini listeler.
   Biten işin sonucunu kaydet ve sıradaki adımı güncelle veya temizle.
3. **Dosyalarda ara** ile seçtiğin klasörde bir satırı bul. Metin sonucuna
   tıkladığında alıntı açık proje taslağının kaynak alanına eklenir.
   Araştırma klasörü, sohbet ve ikinci beyin kasası ayrı seçimlerdir.
4. **AI için devir hazırla** içinde görev türünü ve aktarılacak alanları seç.
   Önizlemeyi kontrol et. Yalnızca uygun gördüğün metni kendin kopyala.
   Pano geçmişi veya eşitleme açık olabilir. Elle aktarım ağ isteği yapmaz.
   Yanıtı yapıştırıp bir bölümünü seçerek sonraki adım taslağına al.
   Seçim yoksa 1000 karaktere kadar tüm yanıt kullanılır. Tüm yanıt
   geçicidir ve proje kaydedildiğinde temizlenir. Sonucu kendin doğrula.
5. **Sürüm geçmişi** son 30 sürümü gösterir. Eski sürümü taslağa alıp
   kaydetmek yeni bir sürüm oluşturur. Varsayılan olarak yalnız elle kayıt yapılır.

### Bugün ve Görevler

**Bugün** son proje, doğrulanmış sonuç ve en fazla dört açık görev gösterir.
**Görev ekle** ile her projeye 40 göreve kadar ekle. Toplam görev verisi
JSON olarak 32.000 baytla sınırlıdır. Durum, başlık ve kanıt düzenlenebilir.
Tamamlanan görevde sonuç veya kanıt zorunludur. Bu metnin doğruluğunu kullanıcı
denetler. **Sıraya al** görevin adını sonraki adıma kopyalar. Bu alan bağımsızdır.
**Listeden çıkar** yalnız taslağı değiştirir. Ctrl+S ile yeni sürüm oluştur.
Görev panosu kayıtlı sürümleri gösterir. Eski Markdown kayıtları açılabilir.
Görevli sürümler için 0.3.0 veya daha yeni bir okuyucu kullan.

### AI devri

**İlgili alanları seç** seçilen tarife göre alanları ve en fazla üç açık
görevi önerir. Kanıt metinleri de önizlemeye girebilir. Özel notlar seçim
listesinde yoktur. Kaynak alanına elle aktarılan bilgileri tekrar incele.
İkinci beyinden bir alıntı eklemek ilk 500 karakteri ve kayıt yolunu getirir.
[K1] gibi referanslar önizlemedeki sıraya aittir. Yanıt kontrolü yalnız
numaraların varlığını sınar. Seçimi değiştirirsen numaralar değişebilir.
Yanıtın tek satırlık en fazla 180 karakterini yeni görev olarak ekleyebilirsin.

**OpenRouter ile gönder** isteğe bağlıdır. [Ücretsiz yönlendirici](https://openrouter.ai/openrouter/free)
için kendi hesabının anahtarını yalnız uygulamadaki parola alanına gir.
Her istek öncesinde önizlemeyi incele ve Windows penceresinde onayla.
OpenRouter ücretsiz modellerden birini seçer. Veriler farklı sağlayıcılarda
işlenebilir. Özel içerik gönderme. En fazla 12.000 UTF-16 birimi gönderilir.
Anahtar dosyaya yazılmaz. Uygulama gönderim veya pencere kapanışında alanı temizler.
Oturum sayacı başarılı yanıtları gösterir. Kalan kotayı ölçmez.
Kota dolduğunda elle aktarım kullanılabilir. Otomatik ücretli geçiş yoktur.

### Kesinti sonrası kurtarma

**Son proje taslağını kurtar** seçeneği sohbet kurtarmadan bağımsızdır.
Açıldığında son düzenlemeden yaklaşık yarım saniye sonra proje alanları ve görevler,
özel notlar dahil, Windows hesabıyla DPAPI korumalı tek bir kurtarma kopyasına
yazılır. AI yanıtı dahil edilmez. Dosya konumu %LOCALAPPDATA%\EminHub\studio-project-draft.dat.
Kesinti öncesindeki son tuşlar kaybolabilir. Yeniden açılışta proje sürümü
değişmişse taslak ayrı bir proje olarak açılır. Kaydetme, taslağı bırakma
veya kurtarmayı kapatma başarılı olunca kopyadaki taslak temizlenir.
Aynı anda iki pencere kullanıldığında sürüm çakışması uyarısında elle kaydet.
Bu özellik normal Markdown kayıtlarını ve dışa aktarılan yedekleri şifrelemez.

### Depolama ve taşıma

%LOCALAPPDATA%\EminHub\StudioProjects altında her sürüm yeni bir Markdown
dosyasıdır. Özel notlar devir ekranından çıkarılır fakat dosyada ve proje
yedeğinde **düz metindir**. Eski sürümler otomatik silinmez. Klasörü paylaşma.
Aynı adla birden çok proje olabilir. Defter en çok 200 proje ve toplam 9999
sürüm için tasarlandı. Dosya adlarını ve biçimini elle değiştirme.

**Proje yedeği oluştur** ekrandaki tek sürümü yeni bir .md dosyasına yazar.
Başka bir diske kaydet. **Yedekten yeni proje** bütünlük kontrolünden sonra
ayrı taslak açar. İçeriği inceleyip kaydet. Özet denetimi bozulmayı algılar,
göndereni doğrulamaz. Bu yedek tüm defteri, sohbetleri, kaynak dosyalarını
veya ikinci beyin kasasını içermez. Okunamayan son sürüm listelenmez.
Eski sürümler korunur. Kayıt çakışırsa kendi metnini kopyalayıp Yenile'yi kullan.

**Defter yedekleri** kayıtlı tüm projelerin sürümlerini ve özel notları yeni
bir klasöre kopyalar. Klasörün tamamını ve EminHub-manifest.txt dosyasını
birlikte koru. Yeni bir bilgisayarda ilk projeyi kaydetmeden önce bu klasörü
seçerek geri yükle. StudioProjects klasörü zaten varsa üzerine yazılmaz.
Kurtarma taslağı, harici kaynak dosyaları, sohbetler ve kasa ayrı tutulur.

### Geliştirici kontrolleri

Pano verisini ve sürümü `board.rs`, yedekleri `board/backup.rs` denetler.
`main.rs`, görev ve taslak kodunu (`tasks.js`) ve AI devrini (`bridge.js`)
`board.js` içine yerleştirir. Bu üçü aynı özel kapsamı paylaşır.
Yeni kaynakları `scripts/verify_studio_source.py` içindeki `INPUTS` listesine de ekle.
Proje yolunu
Rust belirler. Arayüzün verdiği dosya yollarını kabul etme. Uygulamada
--board-test ve --board-test --compact geçici dizinle WebView2 akışını
çalıştırır. Normal sohbet testleri --self-test ile korunur.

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
{"kind":"decision","title":"Arama yöntemi","body":"Çevrimdışı kullanım için BM25 seçildi.","source":"docs/arsiv/PLAN.md","next":"Türkçe sorguları doğrula."}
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

### HTML ve IPC sınırları

`main.rs` şablon alanlarını tek geçişte doldurur. Test betikleri yalnızca
öz test modunda ayrı bir script olarak eklenir. Arayüz başlangıcı
`DOMContentLoaded` sonrasında gerçekleşir.

`ipc.rs` normal işler için dört işçi ve 32 bekleme yeri, uzun işler için
iki işçi ve sekiz bekleme yeri kullanır. Kuyruk dolunca arayüz yeniden
deneme bildirimi alır. Kurtarma kayıtları sıralı, sınırlı bir kuyruktan geçer.
Gelen JSON sınırı normal komutlarda 1 MiB, sohbet komutlarında 4 MiB + 64 KiB,
sohbet arşivinde 20 MiB ve video tesliminde 9 MiB'dir.

Arayüzün ortak durumu `app.js` içindeki `state` nesnesindedir. Kapanışta
formlar `data-dirty-watch` ile izlenir ve proje taslağı yazımı tamamlanır.
HTML üreticisi yalnızca gömülü script ve stil bloklarının SHA-256 özetlerine
izin veren CSP oluşturur. Satır içi olaylar ve stil öznitelikleri kapalıdır.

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
