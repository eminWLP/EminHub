"""Desktop interface labels."""

TR = {
    "Model verification": "Model doğrulama", "Run local model checks?": "Yerel model testleri çalıştırılsın mı?",
    "Passed": "Başarılı", "model_list": "Model listesi", "chat": "Sohbet",
    "stream": "Akış", "structured": "Yapılandırılmış yanıt",
    "research_and_workspace": "Araştırma ve çalışma alanı", "embedding": "Gömme modeli",
    "Model": "Model", "Refresh models": "Modelleri yenile", "Send": "Gönder",
    "Stop": "Durdur", "New chat": "Yeni sohbet", "Local research": "Yerel araştırma",
    "Build index": "Dizini oluştur", "Index status": "Dizin durumu",
    "Save note": "Not kaydet", "Find notes": "Not ara", "Workspace": "Çalışma alanı",
    "Attach file": "Dosya ekle", "Attach files": "Dosyalar ekle",
    "Save chat": "Sohbeti kaydet", "Load chat": "Sohbeti yükle",
    "Loading models": "Modeller yükleniyor", "Ready": "Hazır",
    "No local models found": "Yerel model bulunamadı", "Generating": "Yanıt üretiliyor",
    "Request failed": "İstek başarısız", "Session save failed": "Oturum kaydedilemedi",
    "Load existing": "Dosyayı yükle", "Review change": "Değişikliği incele",
    "Ask model": "Modele sor",
    "Batch suggestion": "Toplu öneri",
    "Browse files": "Dosyalara göz at", "Search files": "Dosya ara", "Open selected": "Seçileni aç",
    "Save profile": "Profili kaydet",
    "Export chat": "Sohbeti dışa aktar", "Export failed": "Dışa aktarılamadı",
    "Describe the change": "Değişikliği açıkla",
    'Relative paths as JSON, for example ["a.txt","b.txt"]': 'Göreli yolları JSON olarak yaz, örnek ["a.txt","b.txt"]',
    "Apply all displayed changes? A write failure can leave earlier files changed.":
        "Gösterilen değişiklikler uygulansın mı? Yazma hatasında önceki dosyalar değişmiş olabilir.",
    "Send workspace text to the local embedding model and update the configured index?":
        "Çalışma alanı metni yerel embedding modeline gönderilip dizin güncellensin mi?",
    "Select workspace for semantic index": "Semantik dizin için çalışma alanını seç",
    "Model unavailable": "Model kullanılamıyor", "Select a local model first": "Önce yerel bir model seç",
    "Discard unsaved editor changes?": "Kaydedilmemiş düzenlemeler silinsin mi?",
    "Backup file": "Dosyayı yedekle", "Restore backup": "Yedeği geri yükle",
    "Backup created": "Yedek oluşturuldu", "Apply failed": "Uygulanamadı",
    "Environment check": "Ortam denetimi", "Checking environment": "Ortam denetleniyor",
    "Replace the saved session with an empty chat?": "Kayıtlı oturum boş bir sohbetle değiştirilsin mi?",
    "Replace the autosaved session with this chat?": "Otomatik kayıt bu sohbetle değiştirilsin mi?",
    "Question": "Soru", "Research sources": "Araştırma kaynakları",
    "Include files from a selected workspace?": "Seçilen çalışma alanındaki dosyalar kullanılsın mı?",
    "Select workspace for local research": "Araştırma için çalışma alanını seç",
    "Review local reads": "Kaynak okumalarını incele",
    "Approve and answer": "Onayla ve yanıtla",
    "Research failed": "Araştırma başarısız", "Workspace failed": "Çalışma alanı açılamadı",
    "Select workspace": "Çalışma alanını seç", "Review workspace change": "Değişikliği incele",
    "Relative file path": "Göreli dosya yolu", "Approve": "Onayla",
    "Apply this displayed change?": "Gösterilen değişiklik uygulansın mı?",
    "Read failed": "Okuma başarısız", "Review": "İnceleme",
    "No text changes": "Metinde değişiklik yok", "Applied": "Uygulandı",
    "File updated": "Dosya güncellendi", "Proposal failed": "Öneri oluşturulamadı",
    "Select workspace for attachments": "Ekler için çalışma alanını seç",
    "Select up to 8 workspace files": "En fazla 8 dosya seç",
    "Attach text file": "Metin dosyası ekle", "Attachment failed": "Dosya eklenemedi",
    "Note text": "Not metni", "Search text": "Arama metni",
    "Attach note": "Notu ekle", "Delete note": "Notu sil", "Delete selected note?": "Seçili not silinsin mi?",
    "Export notes": "Notları dışa aktar", "Import notes": "Notları içe aktar",
    "Save failed": "Kaydedilemedi", "Load failed": "Yüklenemedi",
}


def translator(language):
    if language not in ("en", "tr"):
        raise ValueError("Unsupported language")
    return (lambda text: TR.get(text, text)) if language == "tr" else (lambda text: text)
