# December beta patch

Prepared from Rohan's feedback queue and the 16-page beta feedback PDF received on 24 December 2026. Deployment requires Rohan's separate approval.

## What changed

- CareConnect now answers the original substantive message when the main-menu AI classifier routes it to conversation. It no longer discards that message in favour of an opening greeting. Ordinary requests to be heard also preserve an existing AI chat or pending match instead of silently starting another buddy search.
- Menu choices use `1)` rather than automatic numbered-list formatting. Saved user wording is protected from this formatting change.
- One short command section replaces repeated navigation reminders. `main` and `menu` open the relevant main menu; `back` remains contextual in forms and resources. Authenticated admins can use `logout`. Exact PIN values still work even if they look like aliases.
- AI profile wording says “Continue with CareConnect AI”. Core Malay, Chinese and Tamil command labels have a local fallback when translation is unavailable. Malay translation instructions use natural wording and distinguish afternoon from evening. Chat-ready messages point to the button without inventing a different button label.
- Administrators verify the applicant, enter their full name and confirm **verification and approval together**. Consent, current review version and named verification remain required. Both verification and approval are audited in one database transaction.
- Resources retain all 79 supplied entries. All safe HTTP and HTTPS links are displayed; six confirmed outdated addresses have current primary-provider replacements, with original addresses preserved in `original_links`.
- Added medical/diagnosis and patient support group categories, paged search results, fewer duplicate organisations in searches and local multilingual search terms. Resource details return to the original results page. All links per entry are retained.
- RDSS support now offers Financial schemes and Psychosocial/emotional support. Six supplied schemes include the PDF's exact form/guide URLs. Counselling, siblings and marriage support routes are available. No unsupported claim is made that a particular specialist service is guaranteed.
- Repeated “verify everything” resource disclaimers are removed. Financial forms are explicitly labelled as supplied versions; FY2027 amounts/dates are omitted by Rohan's instruction pending final RDSS information.
- Urgent-support wording uses plain WhatsApp text rather than raw Markdown telephone markup. Emergency/SOS/text contact details came from RDSS's supplied PDF/HTML; the connected helpline lookup independently returned national mindline's phone contact. No automatic RDSS incident recording or human-dispatch promise is added.

## Delivery recovery: explicit activation required

Apply `reply_recovery_schema.sql` to the authorised target **before** setting `REPLY_RECOVERY_ENABLED=true`.

1. Take a private database backup using the existing approved procedure.
2. Run migration preflight with rollback, then apply after approval. The script is additive and idempotent and rejects incompatible columns/keys.
3. Deploy the tested code and set `REPLY_RECOVERY_ENABLED=true` on the Web Service. Do not enable it against a database missing the migration.
4. Check service health and perform the controlled two-phone journey, including both choices and languages.
5. If rollback is needed, turn the switch off and restore the previous code release. Keep the additive table; do not drop existing tables or reset user data.

The recovery path serialises each sender and records the prepared display reply before attempting delivery. Definitive provider rejection permits a bounded retry of that reply, **never a rerun of the state-changing handler**. Long text is sent in bounded parts; successful parts are not resent after a later definite failure. Unknown/ambiguous sends are not automatically repeated. The next interaction provides a safe route back to the menu/status. Chat links recheck current consent and eligibility on every delivery attempt.

Private admin, application, profile and AI conversation text is not copied into the recovery payload. Those retries use a fresh, generic navigation notice. Public display replies awaiting delivery may be retained for up to 24 hours of age and are cleared on the next recovery-enabled processing activity; successful/superseded payloads are cleared immediately. Recovery metadata is included in the existing three-year retention scope. There is no new import-time migration or worker.

## Feedback traceability

- PDF A: CareConnect AI label.
- B: explicit visible choice markers; real WhatsApp Web visual confirmation remains part of UAT.
- C: compact commands, main/menu aliases and translated presentation.
- D / Kai: definitive-send failure recovery and idempotency; the original live incident's root cause remains unproven without deployed SHA and incident logs.
- E: natural Malay translation guidance, time-label distinctions and actual-model review.
- F–G: RDSS financial and psychosocial/emotional submenus.
- H: clear plain-text urgent-support presentation; no automatic escalation.
- I: complete entry links, bounded pages and long-text delivery.
- J–K: duplicate navigation hints removed.
- L: application Back remains the previous application step.
- M: resource Back returns within the resource journey, including the original search page from item details.

## Checks and practical limits

The tests use a disposable loopback PostgreSQL cluster and invented accounts. External WhatsApp deliveries are mocked. Actual OpenAI checks use synthetic text and the authorised API credits. No operational database changes, live WhatsApp sends or Render deployment are part of this patch preparation.

The resource link audit includes 78 distinct supplied catalogue/form URLs. Automated status codes alone do not prove a page is broken: some official pages return anti-bot challenges, rate limits or local certificate errors. Confirmed replacements are documented in `resource_link_updates.json`. Remaining blocked/unavailable pages, including the MyLegacy equipment page, need a normal-browser check or an RDSS-approved replacement; these are tracked in the audit results rather than shown as repeated warnings to caregivers.

Coverage numbers and final test results are in the patch audit under the project workspace. Coverage is evidence of exercised paths, not a claim that every possible message, language or failure has been proven safe. Admin views continue to use English and keep private administrative fields out of AI routing. Real Meta delivery timing, WhatsApp Web rendering and the original live failure require the controlled UAT/deployment review. The existing synchronous webhook architecture can still take several seconds for an AI turn; a larger asynchronous-queue redesign would require a separate review.

The beginner handover guide/clean-code download labelled `0fe53bf` describe the preceding release. Refresh the handover package for this patch after deployment approval; the extra recovery migration/switch above must be included.
