---
name: development
description: Develop and verify EminHub code changes.
---
# Development
## When to use
When changing application code or tests.
## Steps
1. Read relevant instructions and code.
2. Implement a coherent change.
3. Run focused tests. Use scripts/kontrol.py once for the full Python suite.
   For Rust changes run the relevant locked offline Cargo tests separately.
## Checkpoints
Ask before destructive changes or publishing. Review the diff before delivery.
## Known errors
Preserve unrelated edits. Diagnose failing tests.
## Delivery
Code and tests in the assigned workspace, with test results and remaining risks.
