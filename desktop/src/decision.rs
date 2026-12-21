//! Recommendations are data only. There is no execution function or permission token here.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Health {
    Discovered,
    Installed,
    Verified,
    Unavailable,
}
#[derive(Clone, Copy)]
pub struct Capability {
    pub id: &'static str,
    pub version: &'static str,
    pub input: &'static str,
    pub output: &'static str,
    pub permission: &'static str,
    pub cost: Option<u32>,
    pub license: &'static str,
    pub health: Health,
    pub verified: bool,
    pub enabled: bool,
    pub resources: &'static str,
    pub validation: &'static str,
}
pub const SEARCH: Capability = Capability {
    id: "local.text",
    version: "1",
    input: "ProjectQueryV1",
    output: "SnapshotV1",
    permission: "project.read",
    cost: Some(0),
    license: "EminHub internal",
    health: Health::Verified,
    verified: true,
    enabled: true,
    resources: "Local CPU, 64 MiB input, 20 hits",
    validation: "local scan and recovery suite",
};
pub const REVIEW: Capability = Capability {
    id: "codex.review",
    version: crate::read_only::codex::JSONL_VERSION,
    input: "ReadOnlyBriefV1",
    output: "EvidenceV1",
    permission: "external.review",
    cost: None,
    license: "CLI Apache-2.0 / service terms",
    health: Health::Discovered,
    verified: false,
    enabled: false,
    resources: "CLI, official session, network, confirmed allowance",
    validation: "synthetic transport only",
};

// PATH presence is only a hint. Never run discovered programs or parse untrusted descriptors.
fn installed(name: &str) -> bool {
    std::env::var_os("PATH").is_some_and(|p| {
        std::env::split_paths(&p)
            .filter(|dir| dir.is_absolute())
            .any(|dir| {
                ["exe", "cmd", "ps1"]
                    .iter()
                    .any(|ext| dir.join(format!("{name}.{ext}")).is_file())
            })
    })
}
pub fn registry() -> [Capability; 3] {
    let mut codex = REVIEW;
    if installed("codex") {
        codex.health = Health::Installed
    }
    let agy = Capability {
        id: "agy.review",
        version: "unverified",
        validation: "unverified",
        license: "Google service terms",
        health: if installed("agy") {
            Health::Installed
        } else {
            Health::Unavailable
        },
        ..REVIEW
    };
    [SEARCH, codex, agy]
}

pub fn executable(c: &Capability, permission: &str) -> bool {
    c.enabled
        && c.verified
        && c.health == Health::Verified
        && c.cost == Some(0)
        && c.id == SEARCH.id
        && c.version == SEARCH.version
        && c.permission == SEARCH.permission
        && c.permission == permission
        && c.input == SEARCH.input
        && c.output == SEARCH.output
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Search,
    Review,
    Ambiguous,
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Data {
    Public,
    Project,
    Secret,
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Failure {
    Quota,
    Session,
    Timeout,
    Uncertain,
}
#[derive(Clone, Copy)]
pub struct Input<'a> {
    pub kind: Kind,
    pub allowed: &'a [&'a str],
    pub data: Data,
    pub resources: bool,
    pub provider: Health,
    pub last: Option<Failure>,
    pub local_only: bool,
}
pub struct Suggestion {
    pub capability: Option<&'static str>,
    pub reason: &'static str,
    pub uncertain: bool,
    pub escalation: bool,
}
pub fn decide(i: Input) -> Suggestion {
    let hold = |reason| Suggestion {
        capability: None,
        reason,
        uncertain: true,
        escalation: false,
    };
    if i.last == Some(Failure::Uncertain) {
        return hold("Önce önceki işlemin sonucunu doğrula.");
    }
    if i.data == Data::Secret {
        return hold("Hassas içeriği görevden çıkar.");
    }
    if !i.resources {
        return hold("Kaynak bekleniyor.");
    }
    if i.kind == Kind::Search && i.allowed.contains(&SEARCH.id) {
        return Suggestion {
            capability: Some(SEARCH.id),
            reason: "Yerel metin araması yeterli.",
            uncertain: false,
            escalation: false,
        };
    }
    if i.kind == Kind::Ambiguous {
        return hold("Görevin kapsamı belirsiz.");
    }
    if i.kind != Kind::Review
        || i.local_only
        || i.data != Data::Public
        || !i.allowed.contains(&REVIEW.id)
    {
        return hold("İzinli yetenek yok.");
    }
    if i.last.is_some() || i.provider != Health::Verified {
        return hold("Sağlayıcı doğrulanmadı veya hata bildirdi.");
    }
    Suggestion {
        capability: Some(REVIEW.id),
        reason: "Güçlü model incelemesi önerilebilir. Ayrı izin gerekir.",
        uncertain: true,
        escalation: true,
    }
}
/// A recommendation is never an authorization. None means no verified allowance.
pub fn route(i: Input, remaining: Option<u32>) -> (Suggestion, Option<&'static str>) {
    let mut s = decide(i);
    if s.escalation && !matches!(remaining, Some(1..)) {
        s = Suggestion {
            capability: None,
            reason: if remaining.is_none() {
                "Kota bilinmiyor."
            } else {
                "Kota tükendi."
            },
            uncertain: true,
            escalation: false,
        };
    }
    let alt = if s.capability.is_none()
        && i.kind == Kind::Review
        && i.data != Data::Secret
        && i.resources
        && i.allowed.contains(&SEARCH.id)
        && i.last != Some(Failure::Uncertain)
    {
        Some(SEARCH.id)
    } else {
        None
    };
    (s, alt)
}

/// Optional local inference for reviews only. No process launch or authorization.
pub fn recommend(i: Input, remaining: Option<u32>, model_ready: bool) -> Suggestion {
    if i.kind == Kind::Review
        && i.data != Data::Secret
        && i.resources
        && model_ready
        && i.allowed.contains(&"local.model")
        && i.last.is_none()
    {
        return Suggestion {
            capability: Some("local.model"),
            reason: "İzinli yerel model incelemesi mümkün.",
            uncertain: true,
            escalation: false,
        };
    }
    route(i, remaining).0
}

pub const MCP_TOOLS: [&str; 4] = ["read_file", "list_files", "search_files", "ranked_search"];
pub const PRODUCTS: [&str; 5] = ["report", "code", "game", "movie", "channel"];
pub fn production_enabled(kind: &str) -> bool {
    PRODUCTS.contains(&kind) && executable(&SEARCH, "project.read")
}
pub fn catalog() -> serde_json::Value {
    use serde_json::json;
    let entries=registry().map(|c|json!({"id":c.id,"version":c.version,"permission":c.permission,"health":format!("{:?}",c.health),"verified":c.verified,"enabled":c.enabled,"input":c.input,"output":c.output,"cost":c.cost,"license":c.license,"resources":c.resources,"validation":c.validation,"quota":null,"session":null}));
    json!({"production":PRODUCTS.map(|kind|json!({"id":kind,"version":"1","input":"VerifiedRowsV1","output":"PreviewV1","permission":"project.read","cost":0,"enabled":production_enabled(kind),"network":false,"export":"native folder selection"})),"capabilities":entries,"manual":[{"id":"word-count","versions":["v1","v2"],"input":"text JSON <=65536 bytes","output":"words/version","permission":"stdin","cost":0,"automatic":false}],"tools":MCP_TOOLS,"permission":"project.read","skills":["development","arayuz-kalite","gorev-akisi","kota-ve-model-yonlendirme","memory-review","portability","vault-continuity"],"automaticSkillExecution":false})
}

pub fn local() -> Suggestion {
    route(
        Input {
            kind: Kind::Search,
            allowed: &[SEARCH.id],
            data: Data::Project,
            resources: true,
            provider: Health::Unavailable,
            last: None,
            local_only: true,
        },
        None,
    )
    .0
}

#[test]
fn held_out_routing_cases() {
    let review = Input {
        kind: Kind::Review,
        allowed: &[REVIEW.id],
        data: Data::Public,
        resources: true,
        provider: Health::Verified,
        last: None,
        local_only: false,
    };
    assert_eq!(local().capability, Some(SEARCH.id));
    assert!(decide(review).escalation);
    for sample in [
        Input {
            local_only: true,
            ..review
        },
        Input {
            data: Data::Project,
            ..review
        },
        Input {
            data: Data::Secret,
            ..review
        },
        Input {
            allowed: &[],
            ..review
        },
        Input {
            resources: false,
            ..review
        },
        Input {
            provider: Health::Installed,
            ..review
        },
        Input {
            last: Some(Failure::Quota),
            ..review
        },
        Input {
            last: Some(Failure::Session),
            ..review
        },
        Input {
            last: Some(Failure::Timeout),
            ..review
        },
        Input {
            last: Some(Failure::Uncertain),
            ..review
        },
        Input {
            kind: Kind::Ambiguous,
            ..review
        },
    ] {
        let decision = decide(sample);
        assert!(decision.capability.is_none() && !decision.escalation && decision.uncertain);
    }
    assert!(
        registry()
            .iter()
            .filter(|c| c.verified)
            .all(|c| c.id == SEARCH.id && c.cost == Some(0))
    );
}
