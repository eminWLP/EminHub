use super::*;
use std::fs::File;
#[cfg(test)]
pub(super) fn revision(db: &Connection, key: &str) -> Result<i64> {
    Ok(Work::read(db, key, 0)?.rev)
}

const CHANGED: &str = "Önceki kaynaklar değişti. Yeni arama başlat.";
const SCOPE: &str = "Kapsam dışı araştırma isteği.";
const AGAIN: &str = "Devam etmek için aynı arama metnini gir.";
const INVALID: &str = "Bu durumda işlem yapılamaz. Son kaydı denetle.";

mod jobs;
mod production;
pub(super) fn migrate(db: &Connection) -> Result<()> {
    jobs::migrate(db)
}

mod scan;
mod state;
pub(super) use scan::execute;
#[cfg(test)]
use state::allowed;
use state::{Work, lock};
#[cfg(test)]
mod tests;
