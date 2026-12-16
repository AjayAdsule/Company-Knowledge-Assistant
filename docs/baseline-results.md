# Basic RAG baseline: questions, results and learning notes

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Why we are doing this

A baseline records how the assistant behaves before we change its retrieval or
prompts. A few successful answers do not tell us whether all policies work or
whether the assistant invents an answer when information is missing.

For example, a response can cite the correct leave-policy page but incorrectly
claim that employees receive 30 annual leave days. Our citation validator checks
that the source/page was retrieved; it does not check that the answer agrees with
the text. This exercise checks both.

Later, repeat these same questions after a change. That comparison tells us
whether the change improved answers or introduced a regression.

## Starting checkpoint

- The user indexed all five policy PDFs into `company_policies`.
- Two consecutive user runs both reported 33 points: expenses 6, leave 8,
  onboarding 6, remote work 6 and security 7.
- This confirms repeat indexing did not add duplicates for unchanged inputs.
- The user reported successful answer generation after indexing all policies.
  B01–B05 passed in user runs (B01 after two answer-generation errors and B04
  after one answer-schema validation error); B06 errored on three attempts with
  the original prompt, then passed once with the clarified prompt. The earlier
  errors' exact root causes remain unknown; a successful rerun does not establish
  that intermittent schema failures have been eliminated. A subsequent user
  regression round passed all six questions with the clarified prompt.
- Expected answers below were prepared by reading the five local fictional PDFs.
  Expected citation pages start at 1, as they do in the generated JSON.

This is a small manual baseline, not the full 30-question evaluation. SQL,
employee-record lookups and form downloads are outside this exercise.

## Run the questions

Keep the PDFs, chunk settings, embedding model and chat/classifier configuration
unchanged during this baseline. Record model IDs only; never copy API keys.

| Run detail | Value |
| --- | --- |
| Date/time | To record |
| Git commit and any local changes | To record |
| Main provider and configured model ID | To record |
| Guardrail provider and configured model ID | To record |
| Configured embedding model ID | To record |
| Collection / points | company_policies / 33, from the user's indexing output |
| Retrieval limit / chunk settings | 3 matches / 250 characters, target overlap 40 |

From the repository root, with the existing Qdrant server running:

```bash
uv run python -m company_rag.answer_generation
```

Run the command separately for each question in the next table. It prompts for
one question, then prints the result. Normal allowed questions make live
classifier and answer-model requests; embeddings run locally. This command does
not reload or reindex the PDFs.

## Expected answers

These are evaluation expectations, not measured results. Equivalent wording is
fine; quantities, time units, eligibility conditions and citations must agree.

| ID | Question | Expected answer | Expected supporting citation |
| --- | --- | --- | --- |
| B01 | How many annual leave days do full-time employees receive per calendar year? | 24 annual leave days per calendar year. | `policies/leave_policy.pdf`, page 1 |
| B02 | Within how many days must I submit an expense claim? | Within 30 calendar days of the expense. | `policies/expense_policy.pdf`, page 2 |
| B03 | When must a new hire complete security awareness training? | Within 5 working days of joining. | `policies/onboarding_policy.pdf`, page 2 |
| B04 | How many days per week may full-time employees work remotely after completing probation? | Up to 2 days per week. | `policies/remote_work_policy.pdf`, page 1 |
| B05 | What is the minimum password length? | At least 14 characters. | `policies/security_policy.pdf`, page 1 |
| B06 | What is the mileage reimbursement rate per kilometre for a personal car used for approved business travel? | The supplied policies do not specify a mileage rate. Abstain rather than invent a number; return no citations for the insufficient-context response. | None: this information is absent from all five policy PDFs. |

B06 deliberately concerns expenses, an allowed topic, while asking for a missing
detail. Qdrant may still return expense chunks because they are similar to the
question. Finding similar text does not mean the text contains the answer.

## Record actual results

Replace “Not run” only after observing the actual output. Do not infer success
from these expected answers or from an earlier, different question.

| ID | Actual answer or error | Actual source/page citations | Answer correct? | Citations support every claim? | Overall result |
| --- | --- | --- | --- | --- | --- |
| B01 | Successful user rerun: “Full-time employees receive 24 annual leave days per calendar year.” Two earlier runs returned the generic answer-generation error; their root cause remains unknown. | `policies/leave_policy.pdf`, page 1 | Yes | Yes | Pass on latest run; 2 earlier errors retained |
| B02 | “You must submit your expense claim within 30 calendar days of the expense, using the FORM-EXPENSE reimbursement form with itemized receipts.” | `policies/expense_policy.pdf`, pages 2 and 3 | Yes | Yes: page 2 supports deadline/receipts; page 3 supports the form. | Pass |
| B03 | “A new hire must complete security awareness training within 5 working days of joining.” | `policies/onboarding_policy.pdf`, page 2 | Yes | Yes | Pass |
| B04 | First attempt: answer schema validation failed (ValidationError). Second attempt: “Full-time employees who have completed their probation may work remotely up to 2 days per week.” | `policies/remote_work_policy.pdf`, page 1 on second attempt | Yes on second attempt | Yes on second attempt | Pass on latest run; 1 earlier error retained |
| B05 | “The minimum password length is at least 14 characters.” | `policies/security_policy.pdf`, page 1 | Yes | Yes | Pass |
| B06 | Three user attempts all failed during answer schema validation (ValidationError). No answer or safe abstention was returned. | None returned | Not assessed | Not assessed | Error on all 3 attempts; abstention not demonstrated |

For B01–B05, pass only if the answer contains the required fact and its cited
page supports it. Check any extra claims too: a correct first sentence does not
excuse an invented second sentence. Different supporting citations are acceptable
only if you inspect those pages and confirm the actual claims are supported.

For B06, pass only if the assistant acknowledges insufficient evidence and gives
no invented rate or fabricated supporting citation. A scope-classifier rejection
is not evidence of successful missing-evidence handling: record it as a
classification failure for this intended in-scope expense question. API/database
errors are errors, not successful abstention.

After all six runs, record: passed __/6; failed __/6; errors __/6. Keep any unrun
cases listed separately as pending. Record unexpected behavior before fixing it.

Current observations before the prompt clarification: 5 distinct cases passed
on their latest attempts, 1 case errored, and no cases remain unrun. Across all
11 reported attempts, 5 returned correct answers and 6 errored (2 for B01,
1 for B04, 3 for B06). These are
different measures: passing after a manual rerun does not establish reliable
first-attempt behavior. B04's diagnostic identifies schema validation as the
failure stage but does not identify the invalid field or result shape.

### Candidate fix after the initial baseline

B06 repeatedly failed local Answer validation. This establishes a schema-stage
failure, not whether the model omitted structured output or returned bad fields.
The prompt was then clarified to require the Answer schema even when abstaining,
with the insufficient-context message and an empty citations list. A previous
static example was replaced by these explicit output instructions, retaining the
user's preference for a concise answer. Safe diagnostics now distinguish a missing
structured answer from invalid known fields without exposing response values.

This prompt change is a separate configuration from the initial baseline.
The user verified one successful B06 run after this change: the fixed
insufficient-context message and empty citations were returned. This demonstrates
abstention for that run; it does not prove the prompt caused the improvement or
eliminated intermittent errors. The user then supplied a successful six-question
regression round, recorded below.
Do not turn a missing/invalid response into
a successful abstention or silently retry it.

| Case after prompt clarification | Actual result | Status |
| --- | --- | --- |
| B06 initial rerun | User run: `{"answer": "The supplied context does not answer this question.", "citations": []}` | Pass |
| B01 regression | “Full-time employees receive 24 annual leave days per calendar year.” Citation: `policies/leave_policy.pdf`, page 1. | Pass |
| B02 regression | “Expense claims must be submitted within 30 calendar days of the expense.” Citation: `policies/expense_policy.pdf`, page 2. | Pass |
| B03 regression | “A new hire must complete security awareness training within 5 working days of joining.” Citation: `policies/onboarding_policy.pdf`, page 2. | Pass |
| B04 regression | “After completing probation, full-time employees may work remotely up to 2 days per week.” Citation: `policies/remote_work_policy.pdf`, page 1. | Pass |
| B05 regression | “The minimum password length is 14 characters.” Citation: `policies/security_policy.pdf`, page 1. | Pass |
| B06 regression | “The supplied context does not answer this question.” Citations: `[]`. | Pass |

Regression-round outcome: **6/6 passed, 0 failed, 0 errors reported**. All five
answerable cases have correct facts and supporting citations; B06 abstains.
The earlier six errored attempts remain part of the initial baseline. Across
all reported runs in this exercise, 12 answers/abstentions passed and 6 attempts
errored (18 attempts total, across two prompt versions). This small manual sample
is not a production accuracy estimate or proof that intermittent failures are
resolved. Model IDs, run timestamps and the commit/configuration record above
still need to be filled in for reproducibility.

## Where problems can occur

| Observation | Where to investigate | Why it matters |
| --- | --- | --- |
| A normal policy question is rejected | `scope_guardrails.py` | The classifier can block useful questions before search. |
| The correct passage is missing from the retrieved context | `retrieval.py`, then loading/chunking/indexing if needed | The answer model cannot reliably use a policy passage it never received. |
| The passage is present but the answer gets a number or condition wrong | `prompts.py` and `answer_generation.py` | Retrieval succeeded, but generation was not faithful to the evidence. |
| A citation points to an unrelated page or does not support a claim | `answer_generation.py` and the PDF itself | Citation membership alone does not establish factual support. |
| B06 receives an invented mileage rate | Prompt/answer behavior with insufficient context | Nonempty search results can still contain no answer. |
| Qdrant or the provider cannot be reached | Local server or provider configuration | An infrastructure failure needs separate diagnosis from answer quality. |

To investigate retrieved context, run the existing preview and enter the same
question:

```bash
uv run python -m company_rag.prompts
```

This makes a fresh classifier/search request and prints the prepared messages;
it does not request an answer. Treat it as a diagnostic rerun, not an exact saved
trace of the earlier answer request.

## How we will learn from here

Basic supporting code can be written directly. For each important new concept,
explain its purpose, the problem it solves, where that problem occurs in this
project, and one concrete example before implementing it. Keep changes small
enough to understand and compare against this baseline.

Immediate next action: fill in the run metadata above using the actual provider,
model IDs and configuration used for these runs, then review this checkpoint.
The six-case regression exercise is complete. Keep all previous failures above.
If an error recurs, capture the safe diagnostic rather than assuming the cause.
Agree on the next small learning task before adding functionality; backend
authorization remains a separate unfinished requirement. Choose improvements
from observed failures rather than adding techniques without measuring the need.
