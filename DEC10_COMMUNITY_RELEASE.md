# December 10 conversational release

## Scope

The conversational main screen keeps ordinary conversation available while a caregiver waits for a buddy. The last menu item is “Just talk with CareConnect.” CareConnect remains clearly identified as a virtual companion. Explicit consent, contact sharing, submissions and administrator decisions still require their normal confirmations.

Support Buddy applications reuse the basic profile's display name and languages, collect the real name separately, and no longer ask about RDSS membership. Every new application requires administrator verification. The registered WhatsApp number appears only in the administrator's verification view.

The Resource Hub contains 79 public entries extracted from the supplied RDSS HTML, with provider links and the source's check date. Provider availability and eligibility must be confirmed directly. Immediate self-harm language is intercepted before ordinary forms and receives a fixed supportive safety response. The verified national support contact is mindline 1771; emergency ambulance information is from SCDF. The supplied SOS entry has not been independently verified through the available hotline lookup and is not activated. This release does not create safety cases, alert staff automatically or promise emergency monitoring.

The AI routing fix preserves a valid answer when optional language metadata is incomplete. The established interface language remains unchanged in that case. Private names, introductions, feedback, credentials and administrator notes remain outside the routing classifier.

## Feedback and reports

An optional role-specific, one-line feedback invitation accompanies the contact-link message. A feedback invitation is stored only after the provider accepts that link delivery; this is not proof of reading. Each participant can submit once for their own connection. Feedback is administrator-visible, uses an internal reporting identifier rather than a raw phone number, and is written as text to prevent spreadsheet formula injection.

The statistics workbook has an additional sortable Connection feedback table. It includes all retained submitted feedback, independently of the requested statistics date range. Its dates are native Excel dates in Singapore time. The new table expands beyond its initial 200 rows. Existing dashboard worksheets and charts were preserved. The original template's formula conventions remain unchanged; the generic spreadsheet checker flags those same legacy conventions in both templates. The added feedback table contains no formulas.

Three-year retention includes the new tables. Retention of downloaded/offline files remains RDSS's responsibility.

## Administrator removal

After an approved-number/PIN login, “Manage Support Buddies” opens a profile for review. Removal requires a fresh explicit numbered confirmation and rejects changed or expired reviews. It deletes the buddy application/profile, related connection requests and future contact-link permissions. Queued related notifications and stale list snapshots are removed. The ordinary caregiver account/basic profile remains. Already shared phone numbers and external WhatsApp conversations cannot be recalled. A minimal administrator action record remains for accountability.

## Offline files

The blank RDSS bookkeeping workbook is separate from the bot. Connections, participant contacts and follow-up records share a connection reference. The Onboarding SOP tab explains consent/contact confirmation, boundaries, follow-up and closure. RDSS must fill in its actual contact person and operating hours before issuing the SOP. This file does not automatically import database records or notify anyone.

## Activation gate — not executed

1. Back up the explicitly approved target database and verify a restore before migration.
2. Keep `COMMUNITY_EXPERIENCE_ENABLED=false` during migration. Existing basic-profile and connection-request-v2 migrations must already be present.
3. On an approved target, run `community_schema.sql` with stop-on-error enabled; rerun to verify idempotency. It is additive and transactional.
4. Release the reviewed code, resource catalogue and `CareConnectStatistics_Community.xlsx` together.
5. Enable `COMMUNITY_EXPERIENCE_ENABLED=true`, with `BASIC_PROFILE_ENABLED=true` and `CONNECTION_REQUEST_V2_ENABLED=true`. Readiness checks require the new tables and template. Existing match-chat/reporting/notification flags retain their separate meaning.
6. Verify readiness and test both roles in WhatsApp, including a valid current Meta token. Confirm admin-only verification number visibility, a delivered contact link, optional feedback and a downloaded workbook.
7. Roll back application behavior by disabling the new feature flag; retain additive tables and data. Do not drop tables as an automatic rollback.

No live database migration, real-account removal, WhatsApp message, Render configuration change or deployment was performed for this release.

## Validation

Synthetic PostgreSQL integration tests use only the verified local disposable cluster and clean up their schemas. The suite covers existing privacy/consent races, language/routing, applications, matching, contact permission, notifications, exports and the new features. Real OpenAI checks use made-up messages only and bypass database persistence. Final counts and API results are recorded in the release handover.

Final evidence: 394 full-suite checks passed, followed by 13 new-feature checks after the final generated-reply protection change. All 12 real routing examples passed after the language-metadata fix. Three real conversational replies (English, mixed English/Malay and Simplified Chinese) were generated successfully and reviewed. These are bounded checks, not a guarantee of every possible AI response or an end-to-end live WhatsApp delivery test. The offline workbook passed its saved typography/layout checks; original statistics worksheet/chart/drawing bytes were preserved across 35 package parts.
