# CAIN-43 · KSR-113 to KSR-116K: preregistered tests of recursive self-improvement

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

Six frozen, preregistered experiments run on 2026-12-08, with every result published here, including the negative ones. Check the record offline with `python3 -I verify.py` (383 checks); `python3 -I tamper.py` shows that 19 kinds of edits are caught. Independent verifications, reproductions and replications so far: **0**.

## Short answer
The improver did **not** get better at improving. On identical targets, with the same budget and seeds nobody could choose (a drand beacon round fixed in advance), editors evolved for six generations made slightly *worse* editors than the original editor (KSR-116P E1 −0.008, NEGATIVE). On hidden tasks they lost to the fixed editor (KSR-115 X1 −0.034, NEGATIVE). Self-made concepts did not help later discovery (KSR-116 D2 −0.08 to −0.09, NEGATIVE). Some narrower results are positive, listed below.

## Results (two committed salts unless noted; SESOI 0.02, Holm-corrected)
| Experiment | Positive | Negative or null |
|---|---|---|
| KSR-113 regime learning | beats KSR-112 detector on unseen schedules (+0.47), beats textbook BOCPD (+0.12), faster cold start | meta-learning vs plain inheritance −0.03; recursion vs reset with 3× compute −0.02; compounding vs 3× compute null; copy-last beats the KSR-112 learner (correction to KSR-111/112) |
| KSR-114 self-editing editors | beats the weak start (+0.075) and transfers (+0.05); verified exchange beats poisoned trust (+0.34) | does not beat the fixed editor or the best simple operator; editor-quality E null at every generation |
| KSR-115 hidden tasks, GitHub machines, 1 beacon | generation 6 beats generation 1 (+0.054); archive memory beats shuffled (+0.11) | G6 below fixed editor (−0.034), human operator (−0.11), best simple operator (−0.12) |
| KSR-116 cumulative discovery, planning, federation, composition | a planner evolved for 4 generations beats frozen (+0.04), human schedule (+0.07), random; verified exchange beats poisoned (+0.08); a human library helps (+0.06) | own concepts below no memory (−0.08), G4 below G1, zero-shot transfer negative, federation below best isolated lineage, composition below its better half, planner below a person who stays in one deep area (−0.012) |
| KSR-116P paired editors, GitHub machines, 1 beacon | simpler design (no diagnosis, no memory) beats the full design (+0.023) | evolved editor vs original editor −0.008, unseen families −0.006; no acceleration (E9 null) |
| KSR-116K knowledge correction | generation 5 beats the original rule (+0.078), a person's rule (+0.047), textbook Bayes (+0.040); transfers to new algebras | below a Bayes rule given the same development data (−0.008, NEGATIVE); G5 vs G1 +0.013 below SESOI; self-tuned search = fixed search |

All tasks are constructed (symbolic editors, integer-sequence algebra, synthetic schedules). No model calls, $0 API.

## Files
`ksrNNN/` holds frozen code, preregistration and raw results. `REGISTRY.json` lists all 119 claims with separate internal / offline / independent counters. `GATES.md` grades every owner acceptance gate (self-graded). `CORRECTIONS.md` records the corrections. `ksr117/` holds the 30-minute live research cycle (signed hash-chained records; live JSON at `/ksr-observatory.json` on the three CAIN sites).

## Source withdrawn (2026-12-08)
The experiment source was removed from this repository in a later commit, under the CAIN IP policy. `SOURCE_WITHDRAWN.json` lists the SHA-256 of every withdrawn file; these match the hashes committed in each preregistration before the runs. The offline verifier still checks every result from the raw rows. Earlier commits in this repository's history still contain the source. Sealed copy: OMEGA-000002107.
This repository's MANIFEST.json omits the `.github/` workflow files and one Python bytecode cache file (`ksr115/__pycache__/…pyc`, a by-product of running the verifier, not evidence); the sealed copy's manifest lists them.
