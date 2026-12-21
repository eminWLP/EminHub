pub mod assets;
pub mod board;
pub mod chat;
pub mod checkpoint;
pub mod code_map;
pub mod decision;
pub mod delivery;
pub mod edit;
pub mod gpu;
pub mod handoff;
pub mod local;
pub mod mcp;
pub mod metrics;
pub mod model;
pub mod notes;
pub mod profile;
pub mod read_only;
pub mod research;
pub mod research_task;
pub mod routing;
pub mod search;
pub mod semantic;
pub mod vault;
pub mod workspace;
pub type Result<T> = std::result::Result<T, &'static str>;
pub fn digest(bytes: &[u8]) -> String {
    use sha2::{Digest, Sha256};
    format!("{:x}", Sha256::digest(bytes))
}

// CSP hashes cover the exact text the HTML parser sees after newline normalization.
pub fn csp_hash(text: &str) -> String {
    use sha2::{Digest, Sha256};
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let digest = Sha256::digest(text.as_bytes());
    let mut encoded = String::new();
    for chunk in digest.chunks(3) {
        let n = (u32::from(chunk[0]) << 16)
            | (u32::from(*chunk.get(1).unwrap_or(&0)) << 8)
            | u32::from(*chunk.get(2).unwrap_or(&0));
        encoded.push(ALPHABET[((n >> 18) & 63) as usize] as char);
        encoded.push(ALPHABET[((n >> 12) & 63) as usize] as char);
        encoded.push(if chunk.len() > 1 {
            ALPHABET[((n >> 6) & 63) as usize] as char
        } else {
            '='
        });
        encoded.push(if chunk.len() > 2 {
            ALPHABET[(n & 63) as usize] as char
        } else {
            '='
        });
    }
    format!("'sha256-{encoded}'")
}
