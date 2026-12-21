# EminHub hızlı başlangıç

EminHub, Windows üzerinde kendi bilgisayarında çalışan yerel bir yapay zekâ çalışma alanıdır. Sohbet için Ollama ve indirilmiş bir model gerekir.

## Studio ile başla

Windows paketinin tamamını bir klasöre çıkar ve **EminHub.exe** dosyasını aç.
Studio için Python gerekmez. Kodlama ve sohbet için çalışan bir yerel Ollama
modeli gerekir. Model olmadan **Projelerim** ile defterini kullanabilirsin.

1. **Work** ekranına ne istediğini yaz. Örneğin “Bir yapılacaklar listesi hazırla. Tek HTML dosyasında çalışsın.”
2. Yanıttaki kodu incele. **Yeni dosyaya kaydet** ile boş bir hedef seç.
3. Var olan bir dosya için önce **Klasör seç**, dosyayı seç ve istediğin değişikliği anlat. **Değişikliği incele** ile iki sürümü karşılaştır.

Açılışta **Sohbet** gelir. **Oluştur**, **Öğren** veya **Keşfet** seç.
Üstten **Work** bölümüne geçince **Oluştur**, **Hata ayıkla** ve **Yayınla**
görünür. Yayınla, göndermeden önce düzenleyebileceğin bir hazırlık isteği
oluşturur. Kendi başına yayın yapmaz. [Studio rehberi](../../desktop/README.md#sohbet-ve-work)

## Klasik Python uygulaması · 0.5.0

Ctrl+L ileti alanına döner. Ctrl+S sohbeti kaydeder, Ctrl+O açar, Ctrl+N yeni sohbet başlatır. Akış açıkken Esc yanıtı durdurur. Göndermeden önce bekleyen eki kontrol et. Eki kaldır düğmesi yalnızca bekleyen eki temizler.

Kaynaklarda dosya adından sonraki sayı başlangıç satırıdır. Kaynak yoksa veya metin kesildiyse yanıtı belgeden doğrula. Eski dizini koru ve yeni dizin için farklı bir veritabanı yolu seç. Yeni dizinin durumunu ve örnek bir sorguyu doğruladıktan sonra profilini güncelle.

### Python ile ilk çalıştırma

Python 3.11 veya üstünü ve Ollama'yı kur. Masaüstü arayüzü için Tkinter gerekir. PowerShell'de proje klasöründe çalıştır:

```powershell
ollama pull MODEL_ADI
.\scripts\start.ps1 -Mode doctor
.\scripts\start.ps1 -Mode gui
```

`MODEL_ADI` yerine indirdiğin modelin adını yaz. `doctor` çıktısındaki `next_steps` alanı sorunları gidermek için ilk adımları gösterir.

### Klasik arayüzü kullanma

Masaüstündeki **Workspace** düğmesi tek bir metin dosyasının değişikliğini önce gösterir, ardından onay ister. **Local research** kaynak okuma planını onaya sunar. Notlar, yerel SearxNG araması ve seçilen klasördeki dosyalar kullanılabilir.

Konuşmayı otomatik kaydetmek için `eminhub gui --session C:\Private\chat.json` kullan. Bu dosya konuşmayı düz metin halinde saklar; özel bir konum seç. Not ve semantik dizin veritabanlarını da depo dışında tut.

Modelin önerdiği komutlar otomatik çalıştırılmaz. Semantik arama ayrıca yerel bir embedding modeli gerektirir. Tam şartname karşılaştırması, gerçek model çıkarımı ve temiz Windows kurulum testi henüz tamamlanmadı. Ayrıntılar [ana belgede](../../README.md) ve [yol haritasında](ROADMAP.md).

## Masaüstü seçenekleri

Türkçe düğmeler ve akışlı yanıt için paket kurulumundan sonra şu komutu kullan.

```powershell
eminhub gui --language tr --stream
eminhub doctor --model MODEL_ADI
```

Çalışma alanı penceresinde dosyalara göz atabilir, arama yapabilir ve değişiklik
farklarını inceleyebilirsin. Toplu önerilerde en fazla beş dosya seçilir.
Sohbet ve not yedeklerini özel bir klasörde sakla. Profil kaydet düğmesiyle
başlangıç ayarlarını JSON dosyasına yazabilirsin.

GitHub Actions başarılı olduğunda `eminhub-windows-bundle` çıktısı Windows ZIP
paketini içerir. Çıkardıktan sonra `start.cmd` dosyasını çalıştır. Python 3.11
ve üzeri, masaüstü için Tkinter ve sohbet için Ollama gerekir.
# Kalıcı başlangıç ayarları

## Taşınabilir yedek

Kaydedilmiş sohbetleri `eminhub session find KLASOR "aranan metin"`
ile arayabilirsin. Masaüstündeki Sohbetleri ara menüsü aynı işlemi yapar.
Arama seçilen klasördeki JSON dosyalarıyla sınırlıdır.

Sohbet ve notları yeni bir ZIP dosyasına kaydetmek için
`eminhub backup create --output yedek.zip --session chat.json --notes notes.sqlite3`
komutunu kullan. Kaynaklardan biri isteğe bağlıdır. Geri yüklemek için
`eminhub backup restore yedek.zip --directory yeni-klasor` komutunu kullan.
Hedef klasör önceden bulunmamalıdır. Çıkan `notes.json` dosyasını yeni not
veritabanına `memory --database YENI_DB import notes.json` ile aktar.
Yedek kişisel içerik taşır ve şifrelenmez.

## Windows kurulumu

ZIP paketini çıkardıktan sonra PowerShell ile `install.ps1` dosyasını çalıştır.
Kurulum Python 3.11 veya üstünü ve Tkinter desteğini denetler. Uygulama
dosyaları `%LOCALAPPDATA%\EminHub\app` altına kopyalanır. Güncelleme için
`-Force` kullanılır. Kullanıcı profilleri ayrı tutulur. Python yolu otomatik
bulunamazsa `-PythonPath` ile belirtilebilir. Ollama ayrıca kurulmalıdır.

## Gerçek model doğrulaması

`eminhub status --details` kurulu modellerin bildirilen yeteneklerini ve
model bilgilerini gösterir. Masaüstünde Model ayrıntıları düğmesi seçili
modeli sorgular. Eski Ollama sürümleri yetenek listesi döndürmeyebilir.

Ollama çalışırken `eminhub smoke --model MODEL_ADI` komutunu kullan.
Bu komut sohbet, akış, yapılandırılmış yanıt ve araştırma iş akışını yerel
modelle sınar. İsteğe bağlı `--embedding-model MODEL_ADI` gömme testini ekler.
Testler geçici bir klasör kullanır ve model kaynaklarını tüketir. Masaüstünde
Model doğrulama düğmesi aynı kontrolleri başlatır.

Kurulu modelleri `ollama list` ile gör. Paket kuruluysa aşağıdaki komutla
başlangıç profilini oluşturabilirsin.

```powershell
eminhub configure --model MODEL_ADI
eminhub launch
```

ZIP paketinde aynı işlemler `start.cmd configure --model MODEL_ADI` ve
`start.cmd` ile yapılır. `--with-notes` yerel notları etkinleştirir.
`--save-session` sohbeti otomatik kaydeder. Bu seçenekler kişisel verileri
yerel diskte saklar. Var olan profili değiştirmek için `--force` gerekir.

