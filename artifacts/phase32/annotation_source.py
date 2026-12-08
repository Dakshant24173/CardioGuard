"""Manually authored gold labels; no parser/NLP imports or inferred labels.

Offsets are calculated mechanically from the author's explicit source/mention
quotations. Regeneration refuses to replace the frozen dataset or gold hash.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

SR, AF, ST, SB = "sinus_rhythm", "atrial_fibrillation", "sinus_tachycardia", "sinus_bradycardia"


def g(mention, finding=None, polarity="positive", certainty="definite", temporal="unspecified",
      source=None, occurrence=1, severity=None, rate=None, location=None, status=None):
    return dict(mention=mention, finding=finding, polarity=polarity, certainty=certainty,
        temporal_context=temporal, source=source, occurrence=occurrence, severity=severity,
        rate_or_qualifier=rate, location=location,
        normalization_status=status or ("normalized" if finding else "unrecognized"))


def r(category, text, *claims, error=None):
    return dict(categories=category.split(), input=text, gold=list(claims), expected_error=error)


# Each expectation below is authored directly from the annotation specification.
REPORTS = [
    r("simple", "Sinus rhythm.", g("Sinus rhythm", SR)),
    r("simple", "Atrial fibrillation.", g("Atrial fibrillation", AF)),
    r("simple", "Sinus tachycardia.", g("Sinus tachycardia", ST)),
    r("simple", "Sinus bradycardia.", g("Sinus bradycardia", SB)),
    r("simple safeguards", "Normal ECG.", g("Normal ECG", status="partially_normalized", rate="Normal")),
    r("simple safeguards", "Irregular rhythm.", g("Irregular rhythm", status="partially_normalized")),
    r("simple safeguards attributes", "Tachycardia at 120 bpm.", g("Tachycardia", rate="120 bpm", status="partially_normalized")),
    r("simple safeguards", "Bradycardia.", g("Bradycardia", rate="Bradycardia", status="partially_normalized")),
    r("coordination", "AF and sinus tachycardia.", g("AF", AF, source="AF"), g("sinus tachycardia", ST, source="sinus tachycardia.")),
    r("coordination negation", "No AF or sinus tachycardia.", g("AF", AF, "negative"), g("sinus tachycardia", ST, "negative")),
    r("coordination negation", "Neither AF nor sinus bradycardia.", g("AF", AF, "negative"), g("sinus bradycardia", SB, "negative")),
    r("coordination negation", "AF and sinus tachycardia are absent.", g("AF", AF, "negative"), g("sinus tachycardia", ST, "negative")),
    r("coordination negation", "Sinus rhythm but no AF.", g("Sinus rhythm", SR, source="Sinus rhythm"), g("AF", AF, "negative", source="no AF.")),
    r("coordination ambiguous", "No AF and sinus rhythm.", g("AF", AF, "negative"), g("sinus rhythm", SR, "unknown", "uncertain", status="partially_normalized")),
    r("coordination safeguards", "Sinus tachycardia and bradycardia.", g("Sinus tachycardia", ST, source="Sinus tachycardia"), g("bradycardia", source="bradycardia.", rate="bradycardia", status="partially_normalized")),
    r("coordination temporal", "History of AF and sinus tachycardia.", g("AF", AF, temporal="historical"), g("sinus tachycardia", ST, temporal="historical")),
    r("uncertainty", "Possible AF.", g("AF", AF, certainty="possible")),
    r("uncertainty", "Probable sinus bradycardia.", g("sinus bradycardia", SB, certainty="possible")),
    r("uncertainty", "Suspected atrial fibrillation.", g("atrial fibrillation", AF, certainty="possible")),
    r("uncertainty negation", "Cannot exclude AF.", g("AF", AF, certainty="possible")),
    r("uncertainty negation", "AF cannot be ruled out.", g("AF", AF, certainty="possible")),
    r("uncertainty negation", "AF has not been excluded.", g("AF", AF, certainty="possible")),
    r("uncertainty ambiguous", "AF?", g("AF", AF, "unknown", "uncertain", status="partially_normalized")),
    r("uncertainty ambiguous", "AF is not confirmed.", g("AF", AF, "unknown", "uncertain", status="partially_normalized")),
    r("temporal", "History of AF.", g("AF", AF, temporal="historical")),
    r("temporal", "Previously sinus tachycardia.", g("sinus tachycardia", ST, temporal="historical")),
    r("temporal", "Currently sinus rhythm.", g("sinus rhythm", SR, temporal="current")),
    r("temporal", "Now AF.", g("AF", AF, temporal="current")),
    r("temporal negation", "No history of AF.", g("AF", AF, "negative", temporal="historical")),
    r("temporal", "AF resolved.", g("AF", AF, temporal="historical")),
    r("temporal ambiguous", "AF, timing unclear.", g("AF", AF, temporal="uncertain")),
    r("temporal coordination", "Previously AF, now sinus rhythm.", g("AF", AF, temporal="historical", source="Previously AF"), g("sinus rhythm", SR, temporal="current", source="now sinus rhythm.")),
    r("temporal formatting", "History:\nAF\nCurrent:\nSinus rhythm.", g("AF", AF, temporal="historical", source="AF"), g("Sinus rhythm", SR, temporal="current", source="Sinus rhythm.")),
    r("temporal uncertainty", "Possible history of AF.", g("AF", AF, certainty="possible", temporal="historical")),
    r("attributes unknown", "Mild ST depression in V2–V4.", g("ST depression", severity="Mild", location="V2–V4", status="partially_normalized")),
    r("attributes", "Severe sinus bradycardia.", g("sinus bradycardia", SB, severity="Severe", status="partially_normalized")),
    r("attributes", "AF, HR=110 bpm.", g("AF", AF, rate="HR=110 bpm")),
    r("attributes abbreviations", "AF with RVR.", g("AF", AF, rate="RVR")),
    r("attributes", "Rate: 72 bpm.", g("Rate: 72 bpm", rate="Rate: 72 bpm", status="partially_normalized")),
    r("attributes unknown", "Marked T-wave inversion in leads II, III and aVF.", g("T-wave inversion", severity="Marked", location="in leads II, III and aVF", status="partially_normalized")),
    r("attributes coordination uncertainty", "Possible AF, mild ST depression in V2.", g("AF", AF, certainty="possible"), g("ST depression", certainty="possible", severity="mild", location="V2", status="partially_normalized")),
    r("attributes", "Sinus rhythm at 78.5 bpm.", g("Sinus rhythm", SR, rate="78.5 bpm")),
    r("attributes temporal", "Prior AF at 90 bpm.", g("AF", AF, temporal="historical", rate="90 bpm")),
    r("attributes negation", "No severe ST elevation in V1–V3.", g("ST elevation", "", "negative", severity="severe", location="V1–V3", status="partially_normalized")),
    r("abbreviations", "SR.", g("SR", SR)),
    r("abbreviations", "STACH.", g("STACH", ST)),
    r("abbreviations", "SBRAD.", g("SBRAD", SB)),
    r("abbreviations", "Sinus tachy.", g("Sinus tachy", ST)),
    r("abbreviations", "Sinus brady.", g("Sinus brady", SB)),
    r("abbreviations formatting", "A. fib.", g("A. fib", AF)),
    r("abbreviations formatting", "A‑fib.", g("A‑fib", AF)),
    r("abbreviations safeguards unknown", "ST; SB.", g("ST", polarity="unknown", certainty="uncertain", source="ST;"), g("SB", polarity="unknown", certainty="uncertain", source="SB.")),
    r("unknown", "Brugada pattern.", g("Brugada pattern", polarity="unknown", certainty="uncertain")),
    r("unknown negation", "No atrial flutter.", g("No atrial flutter", polarity="negative")),
    r("unknown uncertainty", "Possible epsilon wave.", g("Possible epsilon wave", certainty="possible")),
    r("unknown attributes", "Mild mysterious repolarization pattern in V5.", g("Mild mysterious repolarization pattern in V5", polarity="unknown", certainty="uncertain", severity="Mild", location="V5", status="partially_normalized")),
    r("repetition", "AF. AF.", g("AF", AF, source="AF."), g("AF", AF, source="AF.", occurrence=2)),
    r("repetition negation", "AF. No AF.", g("AF", AF, source="AF."), g("AF", AF, "negative", source="No AF.")),
    r("repetition temporal", "Prior AF. Current AF.", g("AF", AF, temporal="historical", source="Prior AF."), g("AF", AF, temporal="current", source="Current AF.")),
    r("repetition uncertainty", "Possible AF. Definite AF.", g("AF", AF, certainty="possible", source="Possible AF."), g("AF", AF, source="Definite AF.")),
    r("ambiguous", "AF cannot.", g("AF", AF, "unknown", "uncertain", status="partially_normalized")),
    r("ambiguous", "No", g("No", polarity="unknown", certainty="uncertain")),
    r("negation ambiguous", "No definite AF.", g("AF", AF, "unknown", "uncertain", status="partially_normalized")),
    r("formatting", "Impression:\n• Sinus rhythm.\n• No AF.", g("Sinus rhythm", SR, source="Sinus rhythm."), g("AF", AF, "negative", source="No AF.")),
    r("formatting", "1. AF\n2) No sinus tachycardia.", g("AF", AF, source="AF"), g("sinus tachycardia", ST, "negative", source="No sinus tachycardia.")),
    r("formatting temporal", "Past history:\r\n- AF\r\nCurrent ECG:\r\n- SR.", g("AF", AF, temporal="historical", source="AF"), g("SR", SR, temporal="current", source="SR.")),
    r("formatting uncertainty", "Possible findings:\n- AF\n- Sinus bradycardia.", g("AF", AF, certainty="possible", source="AF"), g("Sinus bradycardia", SB, certainty="possible", source="Sinus bradycardia.")),
    r("formatting negation", "No evidence of:\n• AF\n• ST elevation.", g("AF", AF, "negative", source="AF"), g("ST elevation", polarity="negative", source="ST elevation.", status="partially_normalized")),
    r("formatting", "  🫀 Sinus rhythm.  ", g("Sinus rhythm", SR, source="🫀 Sinus rhythm.")),
    r("formatting abbreviations", "AF isn’t excluded.", g("AF", AF, certainty="possible")),
    r("formatting attributes", "ST–T changes in V2–V3.", g("ST–T changes", location="V2–V3", status="partially_normalized")),
    r("safeguards unknown", "AFTER assessment.", g("AFTER assessment", polarity="unknown", certainty="uncertain")),
    r("input_validation", ""),
    r("input_validation", " \n\t "),
    r("input_validation", None, error="TypeError"),
    r("input_validation", 123, error="TypeError"),
    r("input_validation", ["AF"], error="TypeError"),
    r("input_validation", {"report":"AF"}, error="TypeError"),
    r("input_validation", "AF\x00", error="ValueError"),
    r("input_validation", "\ud800", error="ValueError"),
]


def locate(text, quote, occurrence=1, start=0):
    for _ in range(occurrence):
        found = text.index(quote, start)
        start = found + len(quote)
    return found, found + len(quote)


def build():
    reports = []
    for number, authored in enumerate(REPORTS, 1):
        row = dict(case_id="r{:03d}".format(number), categories=authored["categories"],
            original_report=authored["input"], expected_error=authored["expected_error"], claims=[])
        for ordinal, label in enumerate(authored["gold"], 1):
            source = label["source"] if label["source"] is not None else authored["input"]
            start, end = locate(authored["input"], source, label["occurrence"])
            mention_start, mention_end = locate(authored["input"], label["mention"], start=start)
            assert start <= mention_start < mention_end <= end
            claim = {key: label[key] for key in ["finding","polarity","certainty","temporal_context","severity","rate_or_qualifier","location","normalization_status"]}
            # Empty finding literal in one unknown example is an authoring
            # shorthand for explicit null, never a parser-derived label.
            if claim["finding"] == "": claim["finding"] = None
            claim.update(gold_id="g{:03d}".format(ordinal), source_start=start, source_end=end,
                original_text=source, mention_start=mention_start, mention_end=mention_end)
            row["claims"].append(claim)
        reports.append(row)
    return dict(dataset_version="synthetic-annotations-1.0", synthetic_only=True,
        annotation_method="Manually specified labels/source quotations; only character-offset arithmetic is generated. No parser imports or output-derived gold.",
        clinical_validation=False, reports=reports)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    dataset = root / "annotated_reports.json"
    payload = json.dumps(build(), indent=2, ensure_ascii=True).encode("utf-8")
    with dataset.open("xb") as stream: stream.write(payload)
    freeze = dict(dataset_version="synthetic-annotations-1.0", frozen_utc=datetime.now(timezone.utc).isoformat(),
        dataset_sha256=hashlib.sha256(payload).hexdigest(), authoring_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        guidelines_sha256=hashlib.sha256((root.parents[1]/"docs/phase3_2_annotation_guidelines.md").read_bytes()).hexdigest(),
        advanced_parser_executed_before_freeze=False)
    with (root/"annotation_freeze.json").open("x", encoding="utf-8") as stream: json.dump(freeze,stream,indent=2)
    print(json.dumps(dict(reports=len(build()["reports"]),claims=sum(len(r["claims"]) for r in build()["reports"]),**freeze),indent=2))
