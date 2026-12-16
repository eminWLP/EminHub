# EminHub çalışma kaydı

## GPT-6 Luna başlangıç komutu

EminHub deposunda teknik sorumlu olarak çalış. Önce AGENTS.md varsa oku. Ardından docs/LUNA_PLAN.md ve docs/LUNA_STATUS.md dosyalarını oku. Uzak main ile yerel durumu karşılaştır. İlk açık ve uygulanabilir adımdan başla. Planı tekrar yazmakla yetinme. Kodu, testleri ve belgeleri birlikte geliştir. Her tamamlanan adımı ayrı olarak GitHub'a aktar, aynı commit için Windows sonuçlarını doğrula. Normal uygulama kararlarında tekrar onay bekleme. Dosya değişikliği, araştırma ve gizlilik için uygulamanın kullanıcı onaylarını koru. Engelli işleri gerekçesiyle kaydet ve bağımsız işlere devam et. Oturum sonunda doğrulanmış sonuçları, değişen dosyaları, açık riskleri ve bir sonraki somut işi bu kayda işle. Sürüm numarasını kabul ölçütleri karşılanınca değiştir.

## 16 Aralık 2026 · Plan başlangıcı

- Son doğrulanmış uygulama sürümü 1.0.0. Kaynak [1c79f17](https://github.com/eminWLP/EminHub/commit/1c79f176de4fac764fcefed0cdeca1a3d1870873). [Windows CI](https://github.com/eminWLP/EminHub/actions/runs/49800539679) geçti.
- Önceki geliştirme sırasında başlatılan ayrı bir yük koşusu 3.602,41 saniyede dört işçiyle 715 + 716 + 715 + 716 döngü tamamladı. Bu koşunun tam kaynak revizyonu doğrulanmadı. 1.0.0 kabul kanıtı olarak kullanma.
- İlk açık iş [1.0.1 başlangıç envanteri ve sürüm doğrulaması](LUNA_PLAN.md). CI sabit sürümünü, kaynak başlatıcıyı ve eski PYZ davranışını test et.
- Açık kanıtlar arasında gerçek Ollama, iki saat kesintisiz yük, temiz Windows hesabı, gerçek modelle hibrit kıyaslama ve orijinal şartname bulunuyor.
- Bu kayıt planlama durumunu gösterir. Yeni sürüm uygulaması henüz başlamadı.

## Her adımda güncellenecek alanlar

| Alan | Kaydedilecek bilgi |
| --- | --- |
| Durum | Bekliyor, sürüyor, engelli veya doğrulandı |
| Kapsam | Plan bölümünün adı, değişen davranış ve ilgili dosyalar |
| Kanıt | Test komutu, geçen ve atlanan testler, commit ve CI bağlantısı |
| Risk | Açık neden, etkilenen davranış ve geri dönüş yolu |
| Devam | İlk uygulanabilir iş ve o işin bitiş ölçütü |
