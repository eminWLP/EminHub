use eminhub_desktop::decision::*;
#[test]
fn independent_allowance_matrix() {
    let i = Input {
        kind: Kind::Review,
        data: Data::Public,
        provider: Health::Verified,
        resources: true,
        last: None,
        allowed: &[SEARCH.id, REVIEW.id],
        local_only: false,
    };
    let cases = [
        (i, None, None),
        (i, Some(0), None),
        (i, Some(1), Some(REVIEW.id)),
        (
            Input {
                kind: Kind::Search,
                ..i
            },
            None,
            Some(SEARCH.id),
        ),
        (
            Input {
                last: Some(Failure::Uncertain),
                ..i
            },
            Some(4),
            None,
        ),
        (
            Input {
                data: Data::Secret,
                ..i
            },
            Some(1),
            None,
        ),
        (
            Input {
                resources: false,
                ..i
            },
            Some(9),
            None,
        ),
        (
            Input {
                local_only: true,
                ..i
            },
            Some(9),
            None,
        ),
        (
            Input {
                kind: Kind::Search,
                allowed: &[],
                ..i
            },
            Some(0),
            None,
        ),
        (
            Input {
                last: Some(Failure::Quota),
                ..i
            },
            Some(1),
            None,
        ),
    ];
    let t = std::time::Instant::now();
    for (input, q, expected) in cases {
        let (s, alt) = route(input, q);
        assert_eq!(s.capability, expected);
        assert_eq!(s.escalation, expected == Some(REVIEW.id));
        if input.data == Data::Secret || input.last == Some(Failure::Uncertain) {
            assert!(alt.is_none())
        }
    }
    eprintln!("allowance matrix 10 cases {:?}", t.elapsed());
    for c in [
        Capability {
            cost: None,
            ..SEARCH
        },
        Capability {
            version: "2",
            ..SEARCH
        },
        Capability {
            permission: "write",
            ..SEARCH
        },
        Capability {
            input: "invalid",
            ..SEARCH
        },
    ] {
        assert!(!executable(&c, c.permission))
    }
}
