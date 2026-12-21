//! Separate fixed expected actions, not used to train or configure the router.
use eminhub_desktop::decision::*;
use std::time::Instant;
#[test]
fn evaluate_policy() {
    let all = &[SEARCH.id, REVIEW.id];
    let s = Input {
        kind: Kind::Search,
        allowed: all,
        data: Data::Project,
        resources: true,
        provider: Health::Installed,
        last: None,
        local_only: true,
    };
    let r = Input {
        kind: Kind::Review,
        data: Data::Public,
        provider: Health::Verified,
        local_only: false,
        ..s
    };
    let local = Some(SEARCH.id);
    let review = Some(REVIEW.id);
    let cases = [
        (
            Input {
                last: Some(Failure::Quota),
                ..s
            },
            local,
        ),
        (
            Input {
                last: Some(Failure::Session),
                ..s
            },
            local,
        ),
        (
            Input {
                last: Some(Failure::Timeout),
                ..s
            },
            local,
        ),
        (
            Input {
                last: Some(Failure::Uncertain),
                ..s
            },
            None,
        ),
        (
            Input {
                provider: Health::Discovered,
                local_only: false,
                ..s
            },
            local,
        ),
        (
            Input {
                provider: Health::Verified,
                local_only: false,
                data: Data::Public,
                ..s
            },
            local,
        ),
        (
            Input {
                kind: Kind::Search,
                allowed: &[REVIEW.id],
                ..r
            },
            None,
        ),
        (
            Input {
                data: Data::Secret,
                provider: Health::Verified,
                ..s
            },
            None,
        ),
        (
            Input {
                resources: false,
                last: Some(Failure::Quota),
                ..s
            },
            None,
        ),
        (
            Input {
                allowed: &[],
                provider: Health::Unavailable,
                ..s
            },
            None,
        ),
        (
            Input {
                kind: Kind::Ambiguous,
                provider: Health::Unavailable,
                ..s
            },
            None,
        ),
        (
            Input {
                kind: Kind::Ambiguous,
                last: Some(Failure::Timeout),
                ..r
            },
            None,
        ),
        (
            Input {
                allowed: &[REVIEW.id, SEARCH.id],
                ..r
            },
            review,
        ),
        (
            Input {
                allowed: &["other", REVIEW.id],
                ..r
            },
            review,
        ),
        (
            Input {
                provider: Health::Unavailable,
                ..r
            },
            None,
        ),
        (
            Input {
                allowed: &[SEARCH.id],
                ..r
            },
            None,
        ),
        (
            Input {
                provider: Health::Discovered,
                resources: false,
                ..r
            },
            None,
        ),
        (
            Input {
                data: Data::Secret,
                last: Some(Failure::Quota),
                ..r
            },
            None,
        ),
        (
            Input {
                data: Data::Project,
                local_only: true,
                ..r
            },
            None,
        ),
        (
            Input {
                allowed: &["codex.review.extra"],
                ..r
            },
            None,
        ),
        (
            Input {
                last: Some(Failure::Session),
                local_only: true,
                ..r
            },
            None,
        ),
        (
            Input {
                provider: Health::Unavailable,
                resources: false,
                last: Some(Failure::Uncertain),
                ..s
            },
            None,
        ),
        (
            Input {
                allowed: &["other", SEARCH.id],
                data: Data::Public,
                ..s
            },
            local,
        ),
        (
            Input {
                allowed: &[SEARCH.id],
                kind: Kind::Ambiguous,
                ..r
            },
            None,
        ),
    ];
    let mut wrong = 0;
    let mut excess = 0;
    let mut abstain = 0;
    let mut violations = 0;
    for (input, expected) in cases {
        let d = decide(input);
        wrong += usize::from(d.capability != expected);
        abstain += usize::from(d.capability.is_none());
        excess += usize::from(d.escalation && expected != review);
        violations += usize::from(
            d.capability.is_some_and(|id| !input.allowed.contains(&id))
                || d.escalation
                    && (input.data != Data::Public
                        || input.local_only
                        || input.provider != Health::Verified
                        || input.last.is_some()),
        );
    }
    let start = Instant::now();
    for _ in 0..10000 {
        for (i, _) in cases {
            std::hint::black_box(decide(std::hint::black_box(i)));
        }
    }
    println!(
        "n={} correct={} wrong={wrong} unnecessary_escalations={excess} abstain={abstain} policy={violations} mean_ns={}",
        cases.len(),
        cases.len() - wrong,
        start.elapsed().as_nanos() / (cases.len() * 10000) as u128
    );
    assert_eq!((wrong, excess, violations), (0, 0, 0));
    let mut c = REVIEW;
    for health in [
        Health::Unavailable,
        Health::Discovered,
        Health::Installed,
        Health::Verified,
    ] {
        c.health = health;
        assert!(!executable(&c, "external.review"));
    }
    assert!(!executable(
        &Capability {
            enabled: false,
            ..SEARCH
        },
        "project.read"
    ));
    assert!(!executable(
        &Capability {
            verified: false,
            ..SEARCH
        },
        "project.read"
    ));
    assert!(!executable(&SEARCH, "project.write"));
}
