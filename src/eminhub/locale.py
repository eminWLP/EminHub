"""Desktop interface labels."""

TR = {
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
}


def translator(language):
    if language not in ("en", "tr"):
        raise ValueError("Unsupported language")
    return (lambda text: TR.get(text, text)) if language == "tr" else (lambda text: text)
