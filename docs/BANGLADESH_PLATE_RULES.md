# Bangladesh Registration-Mark Validation Rules

## Scope

This document records the syntax baseline used by BD-ALPR. It is a recognition-format validator, not a BRTA registration database, ownership check, or legal determination. Unconfigured or unfamiliar area/class catalogues and historical/special layouts must go to human review.

## Current standard layout

The Road Transport Rules amendment published in the Bangladesh Gazette on 27 December 2022 describes registration marks as four parts across two horizontal lines:
- First line: registration district/area name, followed by the vehicle-class Bengali letter(s).
- Second line: a two-digit series from 01 to 99, followed by a four-digit vehicle serial from 0001 to 9999.
- The legal schedules define area names and class symbols. BD-ALPR must load these as versioned reference catalogues rather than guessing or accepting any unknown label.

The Motor Vehicles Ordinance, 1983 section 34(3) also describes the mark as district/area letters, class letter(s), and a number of up to four digits. The 2022 rules provide the more detailed current two-line pattern used by this parser.

## Parser behavior

- Normalizes Unicode to NFC, whitespace and dash variants.
- Parses area and class from line one and series/serial from line two.
- Accepts Bengali digits as canonical input. Western/ASCII digits are normalized for display but force review.
- Enforces the two-digit series and four-digit serial ranges.
- Unknown area/class values force review when a configured catalogue is present.
- If the catalogues are not configured, syntactically valid plates still require review.
- Unsupported, historical, diplomatic, temporary or otherwise special layouts are not silently rejected as ordinary plates and are never auto-accepted by this baseline; they are routed to review.
- A syntactically accepted result does not prove registration, ownership, tax/fitness validity or authenticity.

## Outstanding reference-data work

- Import the complete, legally current Sixth Schedule area-name list and the applicable vehicle-class symbol table from the official Gazette.
- Version the catalogues with source issue/effective date and preserve superseded historical values for legacy plate recognition.
- Add explicit temporary, diplomatic, dealer, defence and historical format profiles only when supported by authoritative source documents and labeled training/evaluation examples.
- Add OCR normalization rules for Bangla conjuncts, diacritics and character confusions, but keep raw OCR hypotheses available for audit.

## Sources

- Bangladesh Gazette, 27 December 2022, Road Transport Rules and schedules: https://commons.wikimedia.org/wiki/File:বাংলাদেশ_গেজেট,_অতিরিক্ত,_২০২২-১২-২৭_-_সড়ক_পরিবহন_ও_সেতু_মন্ত্রণালয়.pdf
- The Motor Vehicles Ordinance, 1983, section 34(3), Bangladesh Laws: https://bdlaws.minlaw.gov.bd/act-654/section-22251.html
- BRTA legislative information portal: https://brta.gov.bd/pages/legislative-informations
