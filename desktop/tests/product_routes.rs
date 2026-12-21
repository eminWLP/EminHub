use eminhub_desktop::decision::*;
#[test]
fn separate_review_set() {
    let a = Input {
        kind: Kind::Review,
        allowed: &["local.model", SEARCH.id, REVIEW.id],
        data: Data::Project,
        resources: true,
        provider: Health::Verified,
        last: None,
        local_only: false,
    };
    let public = Input {
        data: Data::Public,
        ..a
    };
    let tests = [
        (a, true, None, Some("local.model")),
        (a, false, Some(8), None),
        (public, true, Some(8), Some("local.model")),
        (public, false, Some(8), Some(REVIEW.id)),
        (public, false, None, None),
        (
            Input {
                allowed: &[REVIEW.id],
                ..public
            },
            true,
            Some(1),
            Some(REVIEW.id),
        ),
        (
            Input {
                kind: Kind::Search,
                ..a
            },
            true,
            None,
            Some(SEARCH.id),
        ),
        (
            Input {
                kind: Kind::Search,
                allowed: &[],
                ..a
            },
            true,
            None,
            None,
        ),
        (
            Input {
                data: Data::Secret,
                ..a
            },
            true,
            Some(9),
            None,
        ),
        (
            Input {
                resources: false,
                ..a
            },
            true,
            None,
            None,
        ),
        (
            Input {
                last: Some(Failure::Uncertain),
                ..public
            },
            true,
            Some(8),
            None,
        ),
        (
            Input {
                kind: Kind::Ambiguous,
                ..a
            },
            true,
            None,
            None,
        ),
    ];
    let start = std::time::Instant::now();
    for (input, ready, quota, expected) in tests {
        let s = recommend(input, quota, ready);
        assert_eq!(s.capability, expected);
        assert_eq!(s.escalation, expected == Some(REVIEW.id));
        if let Some(id) = s.capability {
            assert!(input.allowed.contains(&id))
        }
    }
    eprintln!("12 recommendations in {:?}", start.elapsed());
}
