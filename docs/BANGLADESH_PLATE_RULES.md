# Bangladesh Registration-Mark Validation Rules

## Scope

This document records the syntax baseline used by BD-ALPR. It is a recognition-format validator, not a BRTA registration database, ownership check, or legal determination. Unconfigured or unfamiliar area/class catalogues and historical/special layouts must go to human review.

## Current standard layout

The Road Transport Rules amendment published in the Bangladesh Gazette on 27 December 2022 describes registration marks as four parts across two horizontal lines:
- First line: registration district/area name, followed by the vehicle-class Bengali letter(s).
- Second line: a two-digit series from 01 to 99, followed by a four-digit vehicle serial from 0001 to 9999.
- The Gazette's Sixth Schedule contains 72 registration-area names and its Seventh Schedule defines the Bengali class symbols and permitted series ranges. These values are now stored as versioned reference data in src/bdalpr/alpr/validation/catalogues.py. The official metro abbreviations are canonicalized through explicit aliases.

The Motor Vehicles Ordinance, 1983 section 34(3) also describes the mark as district/area letters, class letter(s), and a number of up to four digits. The 2022 rules provide the more detailed current two-line pattern used by this parser.

## Parser behavior

- Normalizes Unicode to NFC, whitespace and dash variants.
- Parses area and class from line one and series/serial from line two.
- Accepts Bengali digits as canonical input. Western/ASCII digits are normalized for display but force review.
- Enforces the two-digit series and four-digit serial ranges.
- Applies Schedule 7 class-symbol series ranges: ই is 11–60; ঈ is 61–99; other reused symbols use the union of their published ranges (11–99).
- Series 01–10 are reserved for replacement of pre-computerized registrations and therefore always require human review.
- Unknown area/class values force review when a configured catalogue is present.
- If the catalogues are not configured, syntactically valid plates still require review.
- The default pipeline validator uses the versioned 2022 Gazette catalogue. The catalogue version is recorded in structured stage output.
- Unsupported, historical, diplomatic, temporary or otherwise special layouts are not silently rejected as ordinary plates and are never auto-accepted by this baseline; they are routed to review.
- A syntactically accepted result does not prove registration, ownership, tax/fitness validity or authenticity.

## Outstanding reference-data work

- Import the complete, legally current Sixth Schedule area-name list and the applicable vehicle-class symbol table from the official Gazette.
- Version the catalogues with source issue/effective date and preserve superseded historical values for legacy plate recognition.
- Add explicit temporary, diplomatic, dealer, defence and historical format profiles only when supported by authoritative source documents and labeled training/evaluation examples.
- Add OCR normalization rules for Bangla conjuncts, diacritics and character confusions, but keep raw OCR hypotheses available for audit.

## Sources

- Bangladesh Government Press, official Gazette PDF, S.R.O. 367-Law/2022, Road Transport Rules 2022, Rule 36 and Sixth/Seventh Schedules (27 December 2022): https://www.dpp.gov.bd/upload_file/gazettes/47240_91814.pdf
- The Motor Vehicles Ordinance, 1983, section 34(3), Bangladesh Laws: https://bdlaws.minlaw.gov.bd/act-654/section-22251.html
- BRTA legislative information portal: https://brta.gov.bd/pages/legislative-informations
