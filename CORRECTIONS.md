# Corrections and disclosures
1. **KSR-111/112.** In every condition the copy-last arm `G2_FULL` beat the headline schedule learner, and no hypothesis compared the two. KSR-113 Z1 measured it: +0.058 / +0.065, CONFIRMED. The original records are unchanged.
2. **KSR-113.** The preregistration file was written before the sealed run, but a stale git lock delayed its commit until after launch (commit 6eb0e41f9).
3. **KSR-114.** The first freeze had an indentation error and nothing ran under it. It was fixed, smoke-tested and refrozen with new salts before launch.
4. **KSR-116.** 23 of 1,000 exact re-checks failed. All 23 were expressions undefined beyond 48 terms (division by zero), none was a wrong value; they come from the SHUFFLED and scrambled control arms.
5. **IDs.** The paired-editor and knowledge-correction studies were first written in folders numbered 120 and 128, which belonged to another session. They were renamed KSR-116P and KSR-116K before publication. The other session's claim note in ksr128 was overwritten by mistake and replaced with a placeholder.
6. **Governance tests.** 4 tests in `tests/test_e346l.py` fail because a lift now requires a configured anchor (`ANCHOR_FAILED NOT_CONFIGURED`). This is a fail-closed refusal; the tests were not weakened.
