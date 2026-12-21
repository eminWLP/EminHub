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
