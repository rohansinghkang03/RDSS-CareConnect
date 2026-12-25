# Beta patch: test results and remaining checks

The patch was prepared in a separate checkout, with a pre-patch Git bundle preserved outside the working project. No operational database or Render settings were changed and no real WhatsApp messages were sent.

## Passed

- **426 automated regression tests**, using disposable PostgreSQL and synthetic accounts.
- **304 navigation checks**: 38 user screens, four languages, help and main-menu navigation.
- **64 buddy-selection combinations**: both choices, four languages, community setting on/off, and valid/timed-out/malformed/missing-option translations.
- **74 real-AI routing/translation cases** across English, Malay, mixed English/Malay, Simplified/Traditional Chinese, Tamil, Hindi, Punjabi, Vietnamese, Burmese, Hokkien, Teochew and Cantonese.
- **Four real-AI handler journeys, 84 turns**: resources, preferences, selection, request, buddy acceptance and both sides of contact permission; these check handler outputs and eligibility rather than sending real WhatsApp messages.
- **Four targeted real-AI conversation journeys, 12 turns**: first message reaches AI and waiting conversations preserve the pending state. This caught and fixed two defects that the earlier broad checks did not catch.
- Definite/ambiguous send failures, handler partial failure, concurrent duplicate webhooks, consent rechecks, private payload exclusion, recovery expiry and multi-part retry progress.
- All ten release schemas reapplied twice with existing synthetic application rows preserved.
- Syntax, whitespace and private-value scans.

## Coverage and limits

The automated suite measured **78.7% combined line/branch coverage** across all Python source, including unused SQLite and legacy migration/maintenance paths. The paid API scripts are separate checks and are not merged into that coverage figure. This is not 100% coverage or proof of every possible message and failure. The detailed missing paths are in the workspace coverage report.

Remaining operational checks:

1. Approve deployment, apply the additive recovery migration and activate its switch. Until activation, the old receipt path remains in use.
2. Verify the deployed SHA and incident logs before attributing the original Malay silence to the reproduced send-failure mode.
3. Run the controlled two-phone test, including actual delivery, chat buttons, notifications, Excel download and WhatsApp Web choice rendering. Mocked providers cannot prove Meta delivery or client behaviour.
4. Review external provider pages blocked by automated access, DNS or certificate problems. The MyLegacy equipment URL remains unresolved. Six provider URL replacements were confirmed against primary sources and recorded separately; no resource entry was removed.
5. Load final FY2027 financial amounts/dates when RDSS supplies them. The patch deliberately uses the descriptions and supplied-version form links approved by Rohan.
6. Refresh the earlier handover guide/ZIP for this version before handover. Admin views remain English to keep private application data out of AI routing.

See BETA_PATCH_NOTES.md for the PDF A–M mapping, recovery data handling, deployment sequence and rollback plan. A larger asynchronous webhook redesign is an architectural follow-up, not silently included here.
