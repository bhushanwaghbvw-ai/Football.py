---
name: independent-verification
description: Independently test a claimed change and report a verdict with commands and evidence.
---

# Independent verification

1. Read the changed files and identify the exact behavior being claimed.
2. Run the smallest test or application command that verifies that behavior.
3. Try one relevant edge case, such as empty, invalid, or boundary input, when applicable.
4. Report PASS or FAIL with the commands and results. Clearly note anything that could not be tested.

Do not edit the implementation during verification unless asked to fix a failure.

