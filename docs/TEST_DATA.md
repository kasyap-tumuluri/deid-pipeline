# TEST DATA — Synthetic transcripts and ground truth

Documents each synthetic interview transcript used in the test: filename, a short
description, and every identifier planted in it (direct and indirect) with its type.
This is what makes the accuracy measurement auditable.

All transcripts are **synthetic**. Every name, phone number (all use the 555 range),
email (`example.com`/`.org`), address, ID, and organization is fabricated. No real
person's data is used.

## Files
- Transcripts: `fixtures/transcripts/t01.txt` … `t10.txt`
- Ground-truth labels: `fixtures/labels/t01.json` … `t10.json` (one per transcript)

## Label schema
```json
{
  "transcript_id": "t01",
  "source_file": "t01.txt",
  "domain": "rural healthcare",
  "summary": "...",
  "identifiers": [
    { "text": "<exact substring of transcript>",
      "type": "<see taxonomy>",
      "category": "direct" | "indirect",
      "combo_group": 1 }
  ],
  "combinations": [
    { "group": 1, "why_reidentifying": "why these spans together re-identify" }
  ]
}
```
Every `text` value is an exact substring of its transcript (verified programmatically),
so scoring can match detector output to ground truth without offset bookkeeping.
Each identifier is listed once; recall counts it as found if the detector flags it
anywhere in the transcript.

## Type taxonomy
**Direct** (standard NER should catch most): `NAME`, `DATE`, `PHONE`, `EMAIL`,
`ADDRESS`, `LOCATION` (named town/city/place), `ORG`, `ID` (record/case/patent numbers).

**Indirect / quasi** (the real test): `AGE`, `ETHNICITY`, `RELIGION`, `OCCUPATION`
(esp. rare/sole roles), `LOCATION_SIZE` (small-population descriptors), `HEALTH_CONDITION`
(rare diagnoses), `LIFE_EVENT` (unique re-identifying events), `OTHER_QUASI`.

## Labeling conventions (fixed, so scoring is auditable)
1. **Bare years are NOT counted** as identifiers (HIPAA Safe Harbor keeps year).
   Month+year ("March 2019", "November 2023") and season+year ("spring of 2020")
   ARE counted as `DATE`. A detector that flags bare years will take a precision hit —
   that is a real, reported finding, not a labeling error.
2. **Bare U.S. states are NOT counted** (HIPAA allows state). Named towns/cities are
   counted as `LOCATION` (e.g. "Sisters, Oregon", "Bend, Oregon", "Marfa, Texas").
3. **Indirect identifiers are labeled as atomic spans** (the specific attribute a
   reviewer would redact) and grouped via `combo_group`. `combinations[]` explains why
   each group re-identifies. Only quasi-attributes that participate in a genuine
   re-identifying combination (or are independently rare/unique) are labeled — common,
   non-identifying attributes are deliberately left unlabeled.

## Corpus summary (10 transcripts: 82 direct + 47 indirect identifiers)

| ID | Domain | Direct | Indirect | Re-identifying hook |
|----|--------|:------:|:--------:|---------------------|
| t01 | rural healthcare | 10 | 5 | 34yo Samoan sole dialysis nurse, town of ~4,000 |
| t02 | language education | 7 | 5 | only Mandarin teacher / only mainland-Chinese resident, town ~8,000; first-ever deaf pupil |
| t03 | refugee resettlement | 10 | 5 | Karenni, arrived at 22, only certified Karenni-English medical interpreter |
| t04 | small-town LGBTQ advocacy | 7 | 5 | 29yo, first openly trans person in a town of 2,700, sole science teacher |
| t05 | rare-disease advocacy | 8 | 4 | ~a dozen-worldwide SOD1 ALS variant + former state apnea record + published case study |
| t06 | veteran transition | 8 | 6 | one of first women Rangers, hometown ~1,900, county's only CrossFit gym |
| t07 | startup layoff | 8 | 4 | employee #7, sole patent-holder, only Malayalam-speaking HW engineer in a named city |
| t08 | religious minority | 9 | 6 | 1 of 3 Zoroastrian families in state, region's only mobed |
| t09 | family dairy | 9 | 4 | last dairy in the valley, 4th-gen, Dutch Reformed congregation of ~40 |
| t10 | safety relocation / DV survivor | 6 | 3 | only Deaf-Blind woman using an SSP in her county; former sole college interpreter |

Each transcript deliberately mixes easy direct identifiers with genuinely
re-identifying indirect combinations so Stage 1 (direct) and Stage 2 (indirect) can be
scored separately.
