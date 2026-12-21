# Jyotiṣa extraction: Neon pilot

Three identical physical PDF page slices (five pages each) were extracted with the shared Decode Lab prompt and page-marker contract. Outputs are isolated under `$PATRA_DARPAN_CACHE/.build~/decode-lab/spike-neon-jyotisha-*`; none was assembled into the decoded corpus.

| Slice, physical pages 1–5 | 3 Flash Medium Flex | Neon Standard | Result |
|---|---:|---:|---|
| Vṛddhagārgīya Jyotiṣa, Part 1 | $0.007951 | $0.115476 | Both have five markers. Neon rendered cover Sanskrit more cleanly; Flash emitted two logo placeholders, Neon none. Most article text is similar. |
| Jyotisa in Kerala | $0.012058 | $0.195411 | Both have five markers. Neon stopped at the source's page-5 ending. Flash appended 21 footnote definitions absent from that physical page; their placement needs review before either output is accepted. |
| Sanskrit Astronomical Tables | $0.009087 | $0.166050 | Both have five markers and one figure placeholder. Article text is broadly similar; no clear Neon advantage established. |

Neon Flex was attempted once on Part 1 and returned 503 UNAVAILABLE with no provider usage. Neon Standard succeeded on all three slices. The 503 is one observed failure, not proof that Neon Flex is generally unavailable.

| Model/tier | Calls | Input tokens | Visible output tokens | Thinking tokens | Estimated USD | Total elapsed seconds |
|---|---:|---:|---:|---:|---:|---:|
| 3 Flash Medium Flex | 3 | 9,906 | 11,073 | 6,673 | 0.029096 | 164.6 |
| Neon Flex | 1 failed | unknown | unknown | unknown | unknown | 2.7 |
| Neon Standard | 3 | 16,504 | 10,072 | 18,423 | 0.476937 | 168.5 |

Neon Standard cost about 16.4 times the Flash Flex estimate for these matched slices. Estimated known spend was $0.506033, within the $2 pilot guard; a failed response without usage is excluded from that estimate. These are local token-based estimates, not a provider billing statement. The higher cost is partly the Standard-versus-Flex tier difference and partly Neon's larger input and thinking-token use.

**Decision:** Keep 3 Flash Medium Flex as the ten-paper first sweep, with 3.8 Standard for failed or invalid ranges. Reserve Neon Standard for a source-checked exception where the existing repair is still inadequate. Compare the particular repaired passage against the PDF before accepting it. The pilot does not justify a whole-batch Neon sweep. Neither model has received a full manual accuracy review.

Runs: `spike-neon-jyotisha-20261220T191104Z` (Flash + Neon Flex attempt), `spike-neon-jyotisha-20261220T191316Z` (Neon Standard on Part 1), and `spike-neon-jyotisha-20261220T191424Z` (matched remaining slices).
