# ClauseTrace research follow-up | Which decisions need a second look?

12 December 2026 · ContractNLI training and development audit, real transaction exhibits and five additional analyst questions

**Recommendation.** Build a review queue for a deal team deciding who may see confidential material. Start with two actions a reviewer cares about. Before sharing, show the evidence for the recipient, material, purpose and date, with missing conditions clearly labeled. When an agreement changes or a deal closes, reopen decisions that depended on that fact. Include any downstream notice or deletion task. Keep actual permissions under human control.

The strongest demonstration uses [a Calpine agreement](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit104-confidentiality.htm), [its amendment](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit105-amendmenttoconf.htm), [the purchase agreement](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit101-purchaseandsale.htm) and [the completion filing](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/cpn_8kxjulyx7x2014xclosing.htm). The best benchmark targets are recipient scope, rules inherited from a list introduction and duties that survive an event.

## What changed after testing stronger search

The [backup-copy exception from the initial research](https://www.sec.gov/Archives/edgar/data/1021097/000104746911001653/a2202345zex-99_d10.htm) was a genuine top-five vector miss. Three of the five fixed-budget methods retrieved all the annotated evidence for that check, including the simple neighbor approach. Keep it as a control. Use the more demanding examples below to decide whether the graph earns its place.

I examined all 423 training and 61 development agreements in [ContractNLI](https://stanfordnlp.github.io/contract-nli/), using this [pinned data mirror](https://huggingface.co/datasets/domallen/ContractNLI/tree/c008640dcd0f63434e59d379dde5b3a4d513dea7). This produced 8,228 document–hypothesis checks across 17 questions per document. The gold distribution was 4,049 supported, 936 contradicted and 3,243 unmentioned. The 123 official test agreements were left untouched. These results are exploratory. No graph database or answer model was run.

**Measure.** A retrieval counts as complete only if it includes every annotated span. There are 4,985 checks with evidence. The 3,243 unmentioned checks are excluded from this measure and must be included in final accuracy. Redundant annotations can make this test overly strict. Some practical conditions may fall outside the gold annotations, making it too forgiving in other ways.

### Five methods on the same text

| Retrieval method | Development, 614 checks | Training, 4,371 checks | Wins / losses against dense on development |
|---|---:|---:|---:|
| Dense vectors | 433 (70.5%) | 3,302 (75.5%) | Reference |
| Dense + neighboring spans | 425 (69.2%) | 3,287 (75.2%) | 23 / 31 |
| Dense + preceding list introduction | 445 (72.5%) | 3,353 (76.7%) | 16 / 4 |
| Dense + BM25 keyword search | 456 (74.3%) | 3,491 (79.9%) | 50 / 27 |
| Dense + BM25 + list introduction | **471 (76.7%)** | **3,567 (81.6%)** | **64 / 26** |

All five used a cap of 800 unique BGE source tokens, with median consumption of 800 for each method on each split. The strongest method improved development evidence coverage by 6.2 percentage points over dense retrieval. An exploratory 95% paired bootstrap interval, sampling the 61 agreements together with their checks, was +2.74 to +9.68 points. This does not correct for comparing multiple methods or inspecting development cases. It says nothing about an LLM's answer accuracy or a graph improvement.

The list-introduction control is a deliberately simple punctuation rule. It can also select irrelevant text. Adding it to hybrid search recovered 18 development cases while losing three. The lesson is to compare against strong, inexpensive document structure before crediting a graph. Rank order, passage selection and exact allocations matter. The original top-five vector method used a variable budget, so its 436/614 figure belongs outside the equal-cap comparison.

### The 626 cases worth investigating

All five capped methods failed to recover every annotated span on the same 626 questions in 246 agreements. The 103 development cases and 523 training cases are indexed in the companion CSV. A single agreement can contribute several misses. These are retrieval problems, not automatically bad answers or legal defects.

- **470 cases** had partial evidence from at least one method. Look for a path from a retrieved source to a missing parent clause, definition, condition or exception.
- **156 cases** had zero annotated spans returned by every method. Blindly adding neighbors is unlikely to resolve these. Test explicit entry points such as duty type, survival event, actor and action. An unannotated passage could still provide a useful starting point.
- **117 tokens** was the median size of the annotated evidence alone in those 626 cases. The largest was 594. Space for the gold spans existed in principle under the 800-token cap. Finding and packing the right evidence was the challenge. This calculation excludes surrounding prose, pathway metadata and prompt overhead.
- **Length matters.** All five methods missed full evidence on 223 of 695 checks in agreements over 4,000 BGE tokens (32.1%), compared with 113 of 2,133 in agreements of at most 2,000 tokens (5.3%). This is an association in these splits. Length, agreement type and question mix can vary together.

| Review question | All five incomplete / checks with evidence | Rate | What to investigate |
|---|---:|---:|---|
| Employee non-solicitation | 42 / 104 | 40.4% | Covered employees, start event, exceptions for public recruitment |
| Whether the deal itself is confidential | 49 / 190 | 25.8% | Protected negotiations and announcements, separately from protected contents |
| No license granted | 80 / 366 | 21.9% | IP ownership, permitted use, carve-outs and rights in derivatives |
| Acquiring similar information elsewhere | 58 / 358 | 16.2% | Source, prior knowledge and third-party confidentiality duties |
| Third-party sharing | 59 / 423 | 13.9% | Recipient class, prior permission, purpose and onward duties |
| Employee sharing | 49 / 414 | 11.8% | Comparison with outsiders and advisers |
| Return on termination | 8 / 206 | 3.9% | Separate expiry, request, termination and post-termination steps |
| Post-return retention | 12 / 337 | 3.6% | Compare copies, legal holds, derived materials and backups |

The high rate for non-solicitation does not make it the largest opportunity by count. No-license questions accounted for 80 persistent gaps, almost twice as many. For commercial focus I would prioritize sharing and its attached obligations. It is easy for a buyer to describe the decision and verify the output.

### A single edit can put multiple prior conclusions in doubt

Across the two splits, 468 of 484 NDAs had at least one annotated span cited by multiple checks. In **267 agreements**, one or more spans supported at least three checks. In 80, at least four. In 174 agreements, the earlier top-five vector approach missed the same annotated span for two or more checks.

This suggests a concrete graph operation. Store the dependency from every reviewed decision to the exact version and text range used. If the clause changes, traverse the incoming links and mark the dependent decisions for review. Recheck whether each still follows. Show previous and new conclusions separately. Shared evidence demonstrates potential dependence, not that every edit reverses every answer.

### Similar questions with different correct outcomes

| Pattern in the supplied labels | Agreements out of 484 | Product implication |
|---|---:|---|
| Employee sharing supported, third-party sharing contradicted | 85 | The dense ranker returned the same first passage for both questions in 48 of these. Bind permission to the actor and recipient. |
| Some return or destruction on termination supported, some later retention also supported | 71 | Both can hold for different copies, reasons or custodians. Ask what is retained and why. |
| Return supported, retention contradicted | 91 | The opposite pattern is also common. A return clause alone cannot settle a retention question. |
| Third-party acquisition supported, independent creation unmentioned | 72 | A permitted source is different from an independent process. |
| Oral information included, universal express identification contradicted | 96 | Keep format, marking and conditional written confirmation separate. |
| Some obligations survive, return on termination unmentioned | 177 | Avoid assuming a destruction trigger from survival language. |

The fixed questions are broad. A contradiction to the third-party hypothesis is the dataset's label for that specific statement. It does not establish an absolute ban independent of consent or circumstances. The counts overlap across rows. Do not add them together or project the frequencies to the entire market.

### Three benchmarking traps

1. **A model can look good without reading.** Taking the most frequent training class for each of the 17 hypotheses and applying that constant to development yields 706/1,037 correct (68.1%). This is a diagnostic no-document baseline. Include it alongside retrieval methods, macro-F1 and contradiction recall.
2. **Annotations are imperfect.** In development document 582, the survival annotation includes span 68, a single space at offsets [13736, 13737) between signature fields. It is one of six annotations for this question. Keep gold unchanged, disclose the anomaly and provide any cleaned diagnostic separately. See [the underlying filing](https://www.sec.gov/Archives/edgar/data/912890/000119312511030842/dex99d5.htm).
3. **Complete gold can still omit an important condition.** In development document 610 on limited use, the strongest control retrieves both gold spans, 19 and 46. It leaves out spans 50 and 51, which constrain residual information and deliberate memorization. That is enough for some label decisions and a poor basis for advising on a specific incident. Check the whole qualifying section before displaying a narrow permission.

## What customers might value

[LegalOn](https://us-direct.legalontech.com/post/whats-new-in-legalon-august-2026) advertises cross-document review. [Ironclad](https://support.ironcladapp.com/en-us/articles/18171103-review-the-contract-family-agent-verification-queue) already helps teams verify contract families and amended properties. [Datasite](https://www.datasite.com/en/resources/faqs/how-do-data-rooms-work) describes document, folder, user and group permissions for deals. These products make broad “read related agreements” positioning weak.

Our narrower proposition would be a review of proposed data-room access against the agreement, followed by a list of previously approved decisions that need another look. The first user is a deal lawyer or diligence coordinator. A practice lead or corporate development head is a plausible buyer. These are commercial hypotheses, not customer validation.

Test this with an anonymized, authorized export of recipient categories, requested access, purpose and date, avoiding actual changes. Measure reviewer time, correct and false alerts, missed material restrictions, and how many old approvals really needed review after a change. A credible paid pilot starts with historical decisions that a reviewer can check. No private data or outreach was used in this research.

## Real cases to design around

These are readings of public exhibits for a research prototype. A named party appearing here does not imply wrongdoing. The application would highlight text and return questions for a professional to resolve. It would not issue final legal conclusions, change live permissions or contact anyone.

### 1. The sale closed. Did the permitted audience change?

**The strongest demo uses four documents from the same transaction.**

| Evidence | Fact to extract | What remains unresolved |
|---|---|---|
| [Calpine and LS Power NDA, February 19, 2014, §§1(c), 2(a)–(b), 6](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit104-confidentiality.htm) | The definition lists directors, officers, employees, agents and advisers. A separate paragraph limits the disclosure pathway to active, direct participation or an evaluation-related need to know. There is also a prior written consent route. | Is this person acting in a qualifying role, for the specified purpose, within the applicable term? |
| [April 17 amendment, §§1–3](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit105-amendmenttoconf.htm) | It adds limited partners and lenders. Potential and actual purchasers are added from the closing date. A separate standstill has an earlier-of condition. Unchanged terms remain in force. | Which category applies, and did closing actually occur? |
| [Purchase and Sale Agreement, definitions, §§8.02 and 10.07](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit101-purchaseandsale.htm) | The closing date depends on the actual closing. The agreement includes the confidentiality agreements in its integration language and preserves them in the stated pre-closing termination scenario. | Has a completion or termination event been documented? An expected date is insufficient. |
| [Calpine Form 8-K, item 2.01 and exhibits](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/cpn_8kxjulyx7x2014xclosing.htm) | The company reported completion of the six-plant sale on July 3, 2014. The named buyer was NatGen Southeast Power LLC. The exhibit list ties the documents together. | Actual recipient identity, purpose, other restrictions and written approvals still need review. Avoid merging the buyer, its owner and the NDA signatory. |

**The six checks to run live**

1. A person qualifies solely as a prospective purchaser on July 2. The added purchaser category is not active on that date. Show any separate recorded consent independently.
2. The same person appears on July 3 with closing documented. The category now applies. Keep the separate participation or need-to-know test visible. Do not auto-approve access.
3. Enter an actual lender on July 2. The amendment's closing qualifier attaches to purchasers. Applying it indiscriminately delays the wrong group.
4. Remove the completion record and ask about a purported July 3 closing. Show a missing event and request proof. A planned close does not fill the gap.
5. Use a different transaction's completion filing. Refuse to link it to this agreement. Check parties, assets, dates and exhibit references.
6. Add evidence of a written consent separately. Show that alternative path and its scope. Preserve the prior review and identify only the affected recipient decisions.

This scenario demonstrates three graph functions at once. Follow references to definitions, join an external event to a conditional clause, then traverse in reverse to find decisions that need another look. A user-visible path might read “recipient → purchaser role → amendment §1 → closing definition → July 3 completion → original §2(a) conditions”. The role and access requests in these tests are illustrative. The exhibits and dates are real.

### 2. One sentence governs seven checks

In ContractNLI development agreement 82, span 5 introduces the recipient's undertakings, including a prior written consent qualification. The benchmark cites it for seven distinct checks. The same lead-in matters for disclosure, use, announcements, return, retention and solicitation. Individual list items may have no visible indication that the exception exists.

In the original top-five ranking, this shared span was absent for five of those seven questions. On the return check, the specific list item ranked first and the parent wording ranked seventh. Link list items to their governing introduction, preserve nested scopes, and reopen decisions that cite the changed parent. A heading that only contains a number is weaker evidence than a governing statement.

A second example is the [SEC-filed definition in development agreement 563, §1](https://www.sec.gov/Archives/edgar/data/1094814/000114036118017998/s002178x1_ex99d7.htm). Six questions cite its initial span. This supports prioritizing shared dependencies. Changing an introduction can affect six reviews even when only one answer ultimately changes.

### 3. The exception can appear before the general rule in search results

In [3M and Cogent, §3.1](https://www.sec.gov/Archives/edgar/data/1289434/000104746910008010/a2200117zex-99_d3.htm), the annotated passage containing general recruitment exceptions appeared at rank 5. The opening restriction and the description of covered technical or management staff appeared at ranks 13 and 14. The section also distinguishes general advertisements, unsolicited contact and certain offers disclosed to the board.

If a reviewer sees an exception first, navigate back to the underlying restriction. Classify who initiated contact, which employee group is involved, how the person became known and when the restriction began. Never turn an exception for a public advertisement into general permission for targeted recruiting.

### 4. An employee's memory and a stored document are different objects

In the [Nimble Storage and Hewlett Packard Enterprise NDA, especially §8](https://www.sec.gov/Archives/edgar/data/1452751/000119312517086167/d334994dex99e3.htm), the ordinary transaction-use restriction ranked first for the limited-use hypothesis. The residuals language ranked eighteenth. Section 8 narrowly addresses general knowledge retained in unaided memory by qualifying employees. It excludes detailed financial or personnel data and does not grant intellectual property rights. The following text further restricts intentional memorization and use of memory aids.

Store the object, actor, use, access status and exclusions separately. A document file, a copied note, an employee's unaided memory and an IP license must remain distinct. In the same exhibit, the compelled-disclosure notice requirement has a legal-prohibition qualification. Surface it whenever the system proposes a notice task.

### 5. Returning the material does not settle the survival question

The [EarthLink–CIDCO agreement, §§2, 5, 6 and 8](https://www.sec.gov/Archives/edgar/data/917639/000091205701537118/a2062042zex-99_d7.htm) contains several independent traps.

- The exclusions from covered information expressly preserve a reference to paragraph 6. A broad exclusion should prompt a check of the referenced obligation.
- After discussions end, a request starts the five-business-day outer deadline in §6. The handling of visual or written primary material, electronic primary material and derivative material differs.
- Section 6 also preserves confidentiality and other obligations after return or destruction. For the survival check, the gold passage ranked **26th**. Traversal from a generic termination hit may never reach it. Index survival events and outgoing duties directly.
- Independent creation and legitimate third-party receipt are separate routes. For the two benchmark checks, the first relevant passages ranked first and the additional evidence appeared at ranks 12 and 13. The source and use conditions vary.

A useful reviewer output separates the trigger, deadline, affected material, required action and continuing duties. A checkout list that ends with “files deleted” loses the most important remaining condition.

### 6. Two similar documents start the same clock from different events

[3M–Cogent §3.1](https://www.sec.gov/Archives/edgar/data/1289434/000104746910008010/a2200117zex-99_d3.htm) measures its recruitment restriction from the agreement's effective date. [EarthLink–CIDCO §5](https://www.sec.gov/Archives/edgar/data/917639/000091205701537118/a2062042zex-99_d7.htm) ties the one-year period to the end of discussions. A duration-only field would make the two look identical. Keep the trigger event, the date, any uncertainty and the calendar rule as distinct properties. If an event is missing, leave the computed date unresolved.

### 7. An old checklist can outlive the paragraph it came from

The [original Avanir–Otsuka NDA, ¶2](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d2.htm) required identification and a marked written summary within thirty days for oral or visual disclosure. The [first amendment](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d3.htm) changes the purpose. The [second amendment, §2](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d4.htm) replaces the entire definition, covers oral information and omits that earlier procedure.

The new finding is an obsolete checklist item, beyond the change to contract duration in the original research. Flag a future thirty-day reminder sourced only to the old paragraph. Preserve past disclosures and any independent source for the reminder. Omission does not prove a general waiver. Ask a reviewer to resolve applicability to activity spanning the revision.

### 8. Sharing a board member does not establish sharing information

A [KPS transaction agreement](https://www.sec.gov/Archives/edgar/data/892553/000119312522280686/d411515dex21.htm) expressly addresses people with roles at multiple organizations. Search the exhibit for “Dual Hat Person”. The clause limits inferred receipt based solely on the shared role and specifies a condition about further disclosure. Its affiliate definition also has exclusions.

A naive graph could produce a convincing false connection. Keep board membership, a contract-specific affiliate definition, eligibility to receive information and evidence of actual transmission as different relations. A path of two board memberships proves only the board memberships.

### 9. The newest document can lose a conflict

A [filed services agreement, §2.3](https://www.sec.gov/Archives/edgar/data/1391390/000110465908013865/a08-6597_1ex10d17.htm) sets a default priority and detailed requirements for a statement of work to modify it, including identification of the provision, intent, scope, limitation to that work order and signatures by designated managers.

Treat a conflicting later statement as a possible override. Verify every applicable condition, flag missing signature evidence and limit any override to the identified work order. This is a direct test against simplistic “newest document wins” logic.

### 10. A permissive code of conduct can coexist with a restrictive manual

The [SEC's whistleblower protection guidance](https://www.sec.gov/enforcement-litigation/whistleblower-program/whistleblower-protections) describes a conflict between a code of conduct and a compliance manual and training materials. The [Guggenheim Securities settlement](https://www.sec.gov/enforcement-litigation/administrative-proceedings/34-92237-s) included a $208,912 penalty, a censure and a cease-and-desist order, without admission or denial of the findings.

For a future compliance product, identify the same actor, activity and audience across policies and show where a permission meets a prior-approval gate. Route potential conflicts to counsel. Keep this outside the NDA benchmark and avoid predicting violations or penalties from a text match.

### 11. A permission creates another task

In [HPE–Nimble §9](https://www.sec.gov/Archives/edgar/data/1452751/000119312517086167/d334994dex99e3.htm), the transaction team may share certain diligence findings about product, software, service or IP problems with specified HPE purchasing or licensing associates. Those recipients remain bound. If confidential information is disclosed under this paragraph, HPE has a notice obligation to the company within fifteen business days following disclosure.

This is a better product demo than a simple “yes”. A logged disclosure could create a draft follow-up task with its date, recipient, evidence and confirmation status. A hypothetical question should not start a clock. Do not calculate a final deadline without the applicable date and business-day calendar.

I tried five extra questions on this NDA concerning procurement, retention and deliberately memorized details. Every method found all the manually selected target spans on all five. Even the everyday wording about “a bug” and “procurement” ranked the three §9 targets first together. These questions were authored after reading the file, so they are informal probes. They are excluded from every benchmark number. The case for building here is proactively finding the follow-up duty when the user asked only about sharing.

## What I would build and how to prove it

1. **Represent a decision precisely.** Record the disclosing party, recipient, role, type of material, purpose, active period, governing clause, conditions, exceptions, downstream duty and evidence. Scope roles to the specific deal and document version. An unknown recipient role remains unknown.
2. **Use SelfGraph to ingest actual text with stable source identifiers.** Link extracted claims to original offsets. Maintain evidence for list introductions and cross-references. Preserve amendments as separate sources, since replacing the whole base document would retire unrelated facts. [SelfGraph source versioning](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md)
3. **Run meaningful traversals in HydraDB.** Follow actor-specific rules, definitions, incoming exceptions and event conditions before presenting an answer. Reverse the direction to find prior reviews affected by an edit. Keep each real path and show the passage it added. [HydraDB query guide](https://github.com/hydra-db/hydradb/blob/main/USING-HYDRADB.md)
4. **Measure the claimed advantage.** Compare dense RAG, the combined keyword and list control, and that same combined method with graph traversal. Include the same full-document reference where practical. Use a matched answer model, context limit, reranking policy and prompt. Keep exact comparisons on all 2,091 official test checks, collecting accuracy, macro-F1, contradiction recall, cited evidence quality, indexing expense, cost per question and latency. The future submission's make eval must rebuild and report the results. All 626 hard cases identified here belong to training or development and must stay out of that headline score.
5. **Test each relationship type.** Repeat the development run with parent links removed, then with recipient definitions removed, then with exceptions removed. Record which cases changed, including regressions. Test a changed date, a missing closing record and a different recipient on the live case. The official NDA task cannot validate multi-document history or operational deadlines. Keep those demonstrations separate.
6. **Cut scope aggressively.** The minimum demo is one recipient decision, the event that prompts a review, and a visible evidence trace. Add a second example showing why a disclosure creates a task. Defer automatic permission updates, full contract management, broad compliance detection and redlining.

### Reproducibility and limits

The attached archive contains the exact five-method audit, source download hashes, precomputed ranking scores, row-level results and case traces. Each experiment searches inside the correct agreement. The shared candidate passages contain consecutive benchmark spans up to 200 BGE tokens with a one-span overlap when possible. Oversized single spans stay intact. [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) was run locally with normalized CLS embeddings and the recommended retrieval prefix. The lexical control uses document-local BM25 and reciprocal rank fusion. Full method details appear in the accompanying README.

This is exploratory research. We did not evaluate the official test split, run a graph or LLM, measure answer latency or inference cost, or prove an accuracy gain. The case studies illustrate product behavior to test. They are not legal advice or evidence that every incomplete retrieval led to a wrong decision.
