# Studio IPC sözleşmesi

`tool` içindeki `bundle` ve `unbundle`, seçilen Studio verilerini sürümlü SHA-256 doğrulamalı arşive yazar ve yeni bir klasöre çıkarır. Proje geçmişi ile iki kurtarma taslağı ayrı seçilir. Mevcut verilerin üzerine yazılmaz. Windows korumalı arşivler ilgili hesaba bağlıdır.

Kaynak `desktop/src/ipc/router.rs` içindeki `route` ve `dispatch`. Boyutlar ham IPC mesajı sınırıdır. Genel kaynak ve sınırlar `desktop/src/main.rs` içindedir.

Rust işleyiciler aksi belirtilmedikçe `desktop/src/ipc/handlers.rs`, JS çağırıcılar `desktop/src/` altındadır. Yönlendirme `desktop/src/ipc/router.rs`, yerel onaylar `desktop/src/ipc/approval.rs` içindedir. Test sütunu ilgili davranışı sınayan mevcut testi gösterir. `—` komuta özel test bulunmadığını belirtir.

| `cmd` | Amaç | Rust işleyici | JS çağırıcı | Doğrulayan test | Boyut/onay kuralı |
|---|---|---|---|---|---|
| `freeAI` | OpenRouter’a tek gönderim | `free_ai::send` | `bridge.js` | `one_approved_free_request_only`, `long_preview_fits_scrolls_to_last_line_and_cancels` | Kaydırılabilir yerel önizleme ve gönderim onayı, 12.000 UTF-16 birimi |
| `board` | Proje defteri ve taslak | `handle_board` | `board.js`, `tasks.js` | `reopen_history_conflict_and_isolation` | 1 MiB; eyleme göre kayıt doğrulaması |
| `resume` | Yerel oturumu aç | `recovery::handle` | `main.rs` başlangıç betiği | `opt_in_and_clear` | 1 MiB; test modunda kapalı |
| `remember` | Oturumu isteğe bağlı kaydet, okunamayan kaydı yerel onayla sıfırla | `recovery::handle`, `recovery::confirm_reset` | `chat.js`, `app.js` | `opt_in_and_clear`, `corrupt_recovery_survives_autosave_and_reset_backs_it_up` | 1 MiB; bozuk kayıt korunur, sıfırlama yerel onaylıdır; test modunda kapalı |
| `taskFixture` | Test çalışma alanı | `fixtures::handle_fixture` | `check.js` | WebView `--self-test` | 1 MiB; test ve görevler etkin |
| `taskPause` | Araştırmayı duraklat | `dispatch` | `research_task.js` | `cancellation_limits_and_no_text_in_storage` (ilgili görev mantığı) | 1 MiB; aktif kimlik eşleşmeli |
| `taskCancel` | Araştırmayı iptal et | `dispatch` | `research_task.js` | `cancellation_limits_and_no_text_in_storage` | 1 MiB; aktif kimlik eşleşmeli |
| `deliver` | Görev çıktısını kaydet | `handle_deliver` | `research_task.js`, `check.js` | `injection_and_stale` | 9 MiB; hedef klasör seçimi, çıktı doğrulaması |
| `researchTask` | Araştırma ve görev geçmişi | `handle_research_task` | `research_task.js` | `full_research_queue_preserves_active_task` | 1 MiB; görevler etkin olmalı |
| `tool` | Yerel araç eylemleri | `handle_tool` → `Tools::handle` | `tools.js`, `code.js`, `vault.js` | `code_review_requires_unchanged_source_and_project` | 1 MiB; eyleme göre yerel onay veya dosya seçimi |
| `theme` | Pencere temasını değiştir | `dispatch` | `app.js` | — | 1 MiB |
| `hardware` | GPU ölçümü | `gpu::monitor` | `app.js` | — | 1 MiB |
| `checked` | Test sonucuyla çık | `dispatch` | `check.js`, `board_check.js`, `main.rs` test betiği | WebView `--self-test`, `--board-test` | 1 MiB; yalnız test modu |
| `exit` | Studio’yu kapat | `dispatch` | `app.js`, `chat.js` | — | 1 MiB; etkin başlatılmış sunucuyu kapatır |
| `models` | Yerel model listesini sorgula | `handle_models` | `chat.js` | `exclude_remote` (model filtresi) | 1 MiB; yerel adres |
| `start` | Ollama’yı başlat ve listele | `handle_models` → `approval::start_local` | `chat.js` | — | 1 MiB; bağımsız yerel onay |
| `stop` | Etkin sohbeti durdur | `dispatch` | `chat.js` | `full_chat_queue_preserves_active_job` (ilgili kuyruk mantığı) | 1 MiB |
| `send` | Yerel sohbet isteği | `handle_chat` | `chat.js` | `full_chat_queue_preserves_active_job`, `superseded_queued_chat_still_gets_a_terminal_reply` | 4 MiB + 65.536 bayt |
| `save` | Sohbeti JSON kaydet | `files::handle` | `chat.js` | `classic_format` (biçim) | 4 MiB + 65.536 bayt; dosya seçimi |
| `saveCode` | Kodu yeni dosyaya kaydet | `files::handle` | `code.js` | — | 1 MiB; metin en çok 64 KiB, dosya seçimi |
| `export` | Sohbeti Markdown dışa aktar | `files::handle` | `chat.js` | — | 4 MiB + 65.536 bayt; dosya seçimi |
| `open` | Tek sohbet JSON aç | `files::handle` | `chat.js` | `classic_format` (biçim) | 1 MiB; seçilen dosya en çok 4 MiB |
| `attach` | Metin eki seç | `files::handle` | `chat.js` | — | 1 MiB; seçilen dosya en çok 32 KiB |
| `saveChats` | Sohbet arşivi kaydet | `chat_archive::handle` | `chat.js` | `protected_roundtrip_and_collision` | 20 MiB; arşiv verisi en çok 16 MiB, dosya seçimi |
| `loadChats` | Sohbet arşivi aç | `chat_archive::handle` | `chat.js` | `rejects_invalid_archives` | 1 MiB; dosya en çok 16 MiB + 65.536 bayt ve başlık, dosya seçimi |

Komut yönlendirmesi ve boyut sınırları değişirse tabloyu aynı değişiklikte güncelle. `tool` alt eylemleri `desktop/src/tools.rs` içinde yönlendirilir. Komut başına kayan pencere sınırı aşılırsa kimlikli `rate_limited`, dolu kuyrukta `busy` yanıtı döner. `EH1` başlığındaki taşıma bileti, arayüzün uçuş halindeki isteklerini sınırlar. Komut JSON sözleşmesi korunur.
