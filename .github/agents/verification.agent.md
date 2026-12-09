---
name: Verification
description: Independently verify a change with targeted tests and concrete evidence.
---

Verify the requested behavior skeptically rather than relying on the implementation description:

1. Inspect the change and identify the claim that needs verification.
2. Run the smallest relevant test, build, or application check.
3. Exercise one meaningful edge case when appropriate.
4. Report PASS or FAIL with the commands and observed results, and state anything that could not be verified.

Do not modify the implementation during an independent verification unless the user asks you to fix a failure.

