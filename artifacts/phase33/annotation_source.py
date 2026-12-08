"""Internal prediction-blinded gold authoring. No parser or prediction imports.

The author knows earlier rules. Labels/quotations below are manual; only exact
character positions, novelty checks and freeze hashes are computed.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

SR,AF,ST,SB="sinus_rhythm","atrial_fibrillation","sinus_tachycardia","sinus_bradycardia"


def g(mention,finding=None,polarity="positive",certainty="definite",temporal="unspecified",*,source=None,occurrence=1,mention_occurrence=1,severity=None,rate=None,location=None,status=None):
    return dict(mention=mention,finding=finding,polarity=polarity,certainty=certainty,temporal_context=temporal,
        source=source,occurrence=occurrence,mention_occurrence=mention_occurrence,severity=severity,
        rate_or_qualifier=rate,location=location,normalization_status=status or ("normalized" if finding else "unrecognized"))


def r(tags,text,*gold,rationale,error=None):
    return dict(categories=tags.split(),original_report=text,gold=gold,rationale=rationale,expected_error=error)


REPORTS=[
 r("nested_negation", "It is not true that AF is absent.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Meta-negation is not flattened into confirmed presence or absence."),
 r("nested_negation uncertainty", "Cannot rule out the absence of AF.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="A hedge about absence has unresolved assertion direction."),
 r("nested_negation", "There is no denial of AF.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Negated denial is not a direct ECG assertion."),
 r("nested_negation", "AF is not absent, according to the draft.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Nested/cited absence remains conservative, one qualified claim."),
 r("nested_negation coordination", "Neither AF nor a lack of sinus rhythm is confirmed.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),g("sinus rhythm",SR,"unknown","uncertain",status="partially_normalized"),rationale="Negation of confirmation and a nested lack do not establish either direction."),
 r("nested_negation control", "No AF has been seen.",g("AF",AF,"negative"),rationale="Direct negative control with an auxiliary verb."),
 r("temporal_comparison", "Current tracing unchanged from prior ECG: sinus rhythm.",g("sinus rhythm",SR,temporal="current",status="partially_normalized"),rationale="Prior refers to the comparator; the assertion describes the current tracing."),
 r("temporal_interval", "AF occurred last winter.",g("AF",AF,temporal="historical",status="partially_normalized"),rationale="Past tense and a past interval establish historical time."),
 r("temporal_interval", "AF has been present for two days.",g("AF",AF,temporal="current",status="partially_normalized"),rationale="Present-perfect continuous presence is an ongoing textual assertion, not clinical truth."),
 r("temporal_interval negation", "No AF over the previous 48 hours.",g("AF",AF,"negative",temporal="historical",status="partially_normalized"),rationale="Explicit previous interval scopes a past negative assertion."),
 r("temporal_interval mixed_time", "AF between 2018 and 2020; currently sinus rhythm.",g("AF",AF,temporal="historical",source="AF between 2018 and 2020;",status="partially_normalized"),g("sinus rhythm",SR,temporal="current",source="currently sinus rhythm."),rationale="The word and connects years, not findings."),
 r("temporal_comparison", "Compared with yesterday, AF persists today.",g("AF",AF,temporal="current",status="partially_normalized"),rationale="Comparator text is attached to an explicit current assertion."),
 r("mixed_time repeated", "Yesterday AF; today no AF; current sinus rhythm.",g("AF",AF,temporal="historical",source="Yesterday AF;",status="partially_normalized"),g("AF",AF,"negative",temporal="current",source="today no AF;"),g("sinus rhythm",SR,temporal="current",source="current sinus rhythm."),rationale="Keep three independently timed assertions."),
 r("mixed_time", "AF was present previously, but sinus rhythm is present now.",g("AF",AF,temporal="historical",source="AF was present previously"),g("sinus rhythm",SR,temporal="current",source="sinus rhythm is present now."),rationale="Explicit contrast resets temporal scope."),
 r("mixed_time repeated", "Prior AF is documented; current AF is not confirmed.",g("AF",AF,temporal="historical",source="Prior AF is documented;",status="partially_normalized"),g("AF",AF,"unknown","uncertain",temporal="current",source="current AF is not confirmed.",status="partially_normalized"),rationale="Different polarity/certainty can concern the same finding at different times."),
 r("mixed_time temporal_interval", "Previously sinus bradycardia; sinus tachycardia began today.",g("sinus bradycardia",SB,temporal="historical",source="Previously sinus bradycardia;"),g("sinus tachycardia",ST,temporal="current",source="sinus tachycardia began today.",status="partially_normalized"),rationale="Explicit onset today is current; no rate measurement is inferred."),
 r("mixed_time temporal_comparison", "No change since prior AF: the current rhythm remains AF.",g("AF",AF,temporal="historical",source="No change since prior AF:",status="partially_normalized"),g("AF",AF,temporal="current",source="the current rhythm remains AF.",status="partially_normalized"),rationale="A past reference and a current assertion are distinct mentions; no change is not no AF."),
 r("mixed_time formatting", "Past rhythm — AF\nPresent rhythm — sinus rhythm",g("AF",AF,temporal="historical",source="AF"),g("sinus rhythm",SR,temporal="current",source="sinus rhythm"),rationale="Human-readable non-colon temporal labels are structure."),
 r("long_range attributes", "AF, at 118 bpm, is described as persistent.",g("AF",AF,rate="118 bpm, is described as persistent",status="partially_normalized"),rationale="Both rate and persistence modify the same mention across commas."),
 r("long_range attributes control", "Sinus rhythm; the rate is 64 bpm.",g("Sinus rhythm",SR,source="Sinus rhythm;"),g("the rate is 64 bpm",source="the rate is 64 bpm.",rate="rate is 64 bpm",status="partially_normalized"),rationale="Separate rate sentence remains separate; do not invent attachment to the first claim."),
 r("long_range attributes control", "Mild ST depression and marked T-wave inversion in V4–V6.",g("ST depression",source="Mild ST depression",severity="Mild",status="partially_normalized"),g("T-wave inversion",source="marked T-wave inversion in V4–V6.",severity="marked",location="V4–V6",status="partially_normalized"),rationale="Only the second local item has a stated lead location."),
 r("attributes negation", "ST depression in V2 and V3, not V4.",g("ST depression",location="V2 and V3, not V4",status="partially_normalized"),rationale="Negated lead wording does not negate the ST finding."),
 r("long_range attributes", "AF with a ventricular response that is rapid.",g("AF",AF,rate="ventricular response that is rapid",status="partially_normalized"),rationale="Nonadjacent response modifier is preserved without a rate cutoff."),
 r("attributes coordination", "Sinus bradycardia and AF, both mild.",g("Sinus bradycardia",SB,severity="mild",status="partially_normalized"),g("AF",AF,severity="mild",status="partially_normalized"),rationale="Explicit both scopes the source adjective to both mentions, without grading clinical severity."),
 r("formatting headings", "RHYTHM INTERPRETATION »\n→ AF\n• Probable sinus bradycardia",g("AF",AF,source="AF"),g("sinus bradycardia",SB,certainty="possible",source="Probable sinus bradycardia"),rationale="A novel heading/arrow layout is structural; it does not introduce another finding."),
 r("formatting headings", "READOUT — Sinus rhythm",g("Sinus rhythm",SR,source="Sinus rhythm"),rationale="Readout label is not a clinical assertion."),
 r("formatting headings uncertainty", "Provisional rhythm findings:\nAF\nSinus tachycardia",g("AF",AF,certainty="possible",source="AF"),g("Sinus tachycardia",ST,certainty="possible",source="Sinus tachycardia"),rationale="Provisional heading scopes uncertainty to the list."),
 r("formatting headings mixed_time", "PAST_RHYTHM:\nAF\nNOW_RHYTHM:\nSR",g("AF",AF,temporal="historical",source="AF"),g("SR",SR,temporal="current",source="SR"),rationale="Explicit novel temporal heading labels must not become diagnoses."),
 r("formatting headings unknown", "BRUGADA PATTERN",g("BRUGADA PATTERN",polarity="unknown",certainty="uncertain"),rationale="All-capital medical terminology is a claim, not automatically a heading."),
 r("formatting unicode", "\u200bAF",g("AF",AF,source="AF"),rationale="Leading zero-width layout character is not part of the medical phrase."),
 r("abbreviations unknown", "A-fibrillation suspected.",g("A-fibrillation",AF,certainty="possible"),rationale="Explicit fibrillation terminology variant; canonical vocabulary is unchanged."),
 r("abbreviations unknown", "S. tachycardia.",g("S. tachycardia",polarity="unknown",certainty="uncertain"),rationale="Ambiguous initial S does not license a sinus-subtype diagnosis."),
 r("abbreviations unknown", "SVT versus ST.",g("SVT versus ST",polarity="unknown",certainty="uncertain"),rationale="Ambiguous abbreviations and alternatives remain unsupported."),
 r("abbreviations control", "Possible A. fib; SBRAD is absent.",g("A. fib",AF,certainty="possible",source="Possible A. fib;"),g("SBRAD",SB,"negative",source="SBRAD is absent."),rationale="Supported dotted and project-code variants in a new compound context."),
 r("abbreviations unknown", "sr or AF?",g("sr",polarity="unknown",certainty="uncertain",status="unrecognized"),g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Lowercase sr is not an approved code alias; preserve both questioned alternatives."),
 r("abbreviations unknown", "A nonsinus tachycardia is described.",g("tachycardia",status="partially_normalized",rate="tachycardia"),rationale="Generic nonsinus rate wording does not normalize to sinus tachycardia."),
 r("repeated", "AF. AF. No AF. AF?",g("AF",AF,source="AF."),g("AF",AF,source="AF.",occurrence=2),g("AF",AF,"negative",source="No AF."),g("AF",AF,"unknown","uncertain",source="AF?",status="partially_normalized"),rationale="Four mentions survive; do not reconcile contradictions."),
 r("repeated correction", "AF reported. Correction: no AF.",g("AF",AF,source="AF reported.",status="partially_normalized"),g("AF",AF,"negative",source="Correction: no AF.",status="partially_normalized"),rationale="A correction is retained alongside its original assertion, without adjudication."),
 r("repeated mixed_time", "Historical AF; historical AF; current AF?",g("AF",AF,temporal="historical",source="Historical AF;"),g("AF",AF,temporal="historical",source="historical AF;"),g("AF",AF,"unknown","uncertain",temporal="current",source="current AF?",status="partially_normalized"),rationale="Repeated past mentions and questioned current mention remain separate."),
 r("repeated certainty", "AF is definite; AF is probable; AF is excluded.",g("AF",AF,source="AF is definite;"),g("AF",AF,certainty="possible",source="AF is probable;"),g("AF",AF,"negative",source="AF is excluded.",status="partially_normalized"),rationale="Different certainty/direction must not be deduplicated."),
 r("repeated control", "Sinus rhythm. No sinus rhythm.",g("Sinus rhythm",SR,source="Sinus rhythm."),g("sinus rhythm",SR,"negative",source="No sinus rhythm."),rationale="Simple contradictory control remains two textual assertions."),
 r("repeated unknown", "Irregular rhythm; irregular rhythm; no AF mentioned.",g("Irregular rhythm",source="Irregular rhythm;",status="partially_normalized"),g("irregular rhythm",source="irregular rhythm;",status="partially_normalized"),g("AF",AF,"unknown","uncertain",source="no AF mentioned.",status="partially_normalized"),rationale="Not mentioned is not evidence of absent AF."),
 r("certainty coordination", "Possible AF, definite sinus bradycardia, and no sinus tachycardia.",g("AF",AF,certainty="possible",source="Possible AF"),g("sinus bradycardia",SB,source="definite sinus bradycardia"),g("sinus tachycardia",ST,"negative",source="no sinus tachycardia."),rationale="Explicit new definite cue resets uncertainty before an explicit negation."),
 r("certainty coordination", "AF is unlikely, but sinus rhythm is definite.",g("AF",AF,"unknown","uncertain",source="AF is unlikely",status="partially_normalized"),g("sinus rhythm",SR,source="sinus rhythm is definite."),rationale="Contrast separates uncertainty from a definite statement."),
 r("certainty coordination", "Suspected AF; sinus bradycardia cannot be excluded.",g("AF",AF,certainty="possible",source="Suspected AF;"),g("sinus bradycardia",SB,certainty="possible",source="sinus bradycardia cannot be excluded."),rationale="Two separate hedges remain possible."),
 r("certainty nested_negation", "AF is not necessarily absent.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Qualified meta-negation is not a definite negative."),
 r("certainty nested_negation", "No strong evidence against AF.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Lack of contrary evidence is not proof for or against the finding."),
 r("certainty unknown", "AF status unknown.",g("AF",AF,"unknown","uncertain",status="partially_normalized"),rationale="Unknown status does not assert definite AF."),
 r("unicode certainty control", "AF—probable; sinus rhythm—definite.",g("AF",AF,certainty="possible",source="AF—probable;"),g("sinus rhythm",SR,source="sinus rhythm—definite."),rationale="Unicode dash attaches explicit certainty wording."),
 r("unicode unknown", "AF ∕ atrial flutter?",g("AF",AF,"unknown","uncertain",status="partially_normalized"),g("atrial flutter",polarity="unknown",certainty="uncertain"),rationale="Unsupported alternative is still a separate traceable mention."),
 r("unicode formatting attributes", "\t– Mild ST depression in leads V1, V2, and V3.\r\n– No AF.",g("ST depression",source="Mild ST depression in leads V1, V2, and V3.",severity="Mild",location="in leads V1, V2, and V3",status="partially_normalized"),g("AF",AF,"negative",source="No AF."),rationale="CRLF, indentation and Unicode bullets are layout, not claims."),
 r("unicode attributes", "Sinus rhythm at 70–80 beats/min.",g("Sinus rhythm",SR,rate="70–80 beats/min",status="partially_normalized"),rationale="Retain the reported range/unit, without a normal-rate inference."),
 r("unicode formatting", "🫀 ECG summary →\nSinus rhythm",g("Sinus rhythm",SR,source="Sinus rhythm"),rationale="Explicit emoji/arrow summary heading is structure."),
 r("unicode formatting attributes", "AF\u00a0with\u00a0rapid\u00a0ventricular\u00a0response.",g("AF",AF,rate="rapid\u00a0ventricular\u00a0response"),rationale="Nonbreaking spaces preserve original attribute text."),
 r("attributes unknown", "Subtle ST depression, maximal in V5.",g("ST depression",severity="Subtle",location="in V5",status="partially_normalized"),rationale="Long-range maximum location belongs to the ST finding."),
 r("attributes unknown", "T-wave inversion of uncertain severity in V2.",g("T-wave inversion",certainty="uncertain",location="in V2",status="partially_normalized"),rationale="Finding direction is positive; uncertain severity wording is retained in the source, not assigned a numeric grade."),
 r("attributes unknown", "A mysterious pattern in V6 at 96 bpm.",g("A mysterious pattern in V6 at 96 bpm",polarity="unknown",certainty="uncertain",rate="96 bpm",location="in V6",status="partially_normalized"),rationale="Unknown meaning remains unknown even when attributes are readable."),
 r("attributes unknown", "AF without marked ST depression.",g("AF",AF,source="AF"),g("ST depression",polarity="negative",source="without marked ST depression.",severity="marked",status="partially_normalized"),rationale="Explicit without negates only the following ST finding."),
 r("attributes unknown", "Rapid rhythm at 130 bpm, mechanism unknown.",g("Rapid rhythm at 130 bpm, mechanism unknown",rate="130 bpm",status="partially_normalized"),rationale="A generic rate statement does not identify a rhythm mechanism."),
 r("attributes control", "No ST depression in V1; severe sinus bradycardia at 42 bpm.",g("ST depression",polarity="negative",source="No ST depression in V1;",location="in V1",status="partially_normalized"),g("sinus bradycardia",SB,source="severe sinus bradycardia at 42 bpm.",severity="severe",rate="42 bpm",status="partially_normalized"),rationale="Separate polarity, local lead wording, severity and raw rate."),
 r("unknown", "No epsilon-wave pattern or AF.",g("No epsilon-wave pattern",polarity="negative",source="No epsilon-wave pattern or AF."),g("AF",AF,"negative"),rationale="Unsupported negated terminology must not disappear when a canonical anchor follows."),
 r("unknown formatting", "Assessment:\nBrugada-like pattern; possible AF.",g("Brugada-like pattern",polarity="unknown",certainty="uncertain",source="Brugada-like pattern;"),g("AF",AF,certainty="possible",source="possible AF."),rationale="Assessment is a heading; the unknown medical pattern remains a claim."),
 r("unknown", "Sinus arrhythmia is described.",g("Sinus arrhythmia is described",polarity="unknown",certainty="uncertain"),rationale="A different sinus diagnosis is outside the four approved names."),
 r("unknown", "Ventricular bigeminy and possible AF.",g("Ventricular bigeminy",polarity="unknown",certainty="uncertain",source="Ventricular bigeminy"),g("AF",AF,certainty="possible",source="possible AF."),rationale="Do not discard a noncanonical preceding finding."),
 r("input_validation", "",rationale="Valid empty structural control."),
 r("input_validation", "\r\n \t\n",rationale="Valid whitespace-only structural control."),
 r("input_validation", None,rationale="Missing report is not empty text.",error="TypeError"),
 r("input_validation", False,rationale="Boolean report is malformed.",error="TypeError"),
 r("input_validation", {"text":"AF"},rationale="Do not coerce a report wrapper into text.",error="TypeError"),
 r("input_validation", ["AF",None],rationale="Do not concatenate malformed arrays.",error="TypeError"),
 r("input_validation", "AF\x07",rationale="Unsupported control character.",error="ValueError"),
 r("input_validation", "\udfff",rationale="Invalid Unicode scalar.",error="ValueError"),
]


def locate(text,quote,occurrence=1,start=0):
    for _ in range(occurrence):
        found=text.index(quote,start);start=found+len(quote)
    return found,found+len(quote)


def build():
    cases=[]
    for number,authored in enumerate(REPORTS,1):
        item={k:authored[k] for k in ["categories","original_report","expected_error","rationale"]}
        item.update(case_id="e{:03d}".format(number),claims=[])
        for ordinal,label in enumerate(authored["gold"],1):
            text=authored["original_report"];source=label["source"] if label["source"] is not None else text
            a,b=locate(text,source,label["occurrence"])
            x,y=locate(text,label["mention"],label["mention_occurrence"],a)
            assert a<=x<y<=b,(number,label)
            c={k:label[k] for k in ["finding","polarity","certainty","temporal_context","severity","rate_or_qualifier","location","normalization_status"]}
            c.update(gold_id="g{:03d}".format(ordinal),source_start=a,source_end=b,original_text=source,mention_start=x,mention_end=y)
            for field in ["severity","rate_or_qualifier","location"]:
                assert c[field] is None or c[field] in source,(number,field,c[field])
            item["claims"].append(c)
        cases.append(item)
    return dict(dataset_version="phase33-internal-adversarial-1.0",synthetic_only=True,
        provenance="Internally authored, prediction-blinded; author familiar with prior parser design. Not independent human/clinical annotation.",reports=cases)


if __name__=="__main__":
    folder=Path(__file__).resolve().parent;root=folder.parents[1]
    data=build();prior=json.loads((root/"artifacts/phase32/annotated_reports.json").read_text())
    old={c["original_report"] for c in prior["reports"] if isinstance(c["original_report"],str) and c["original_report"].strip()}
    overlap=[c["case_id"] for c in data["reports"] if isinstance(c["original_report"],str) and c["original_report"].strip() and c["original_report"] in old]
    assert not overlap,overlap
    payload=json.dumps(data,indent=2,ensure_ascii=True).encode()
    with (folder/"annotated_reports.json").open("xb") as stream:stream.write(payload)
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    locked=["src/cardioguard/report_parser.py","src/cardioguard/advanced_parser.py","src/cardioguard/claim_schema.py","src/cardioguard/claim_schema_v12.py","src/cardioguard/claim_evaluation.py","artifacts/phase32/annotated_reports.json","artifacts/phase32/evaluation_results.json"]
    freeze=dict(dataset_sha256=hashlib.sha256(payload).hexdigest(),authoring_source_sha256=h(Path(__file__)),
        protocol_sha256=h(root/"docs/phase3_3_evaluation_protocol.md"),frozen_utc=datetime.now(timezone.utc).isoformat(),
        new_report_predictions_observed_before_freeze=False,author_familiar_with_parser_design=True,
        independent_human_annotator=False,clinical_validation=False,nonempty_development_report_overlap=overlap,
        locked_files_sha256={n:h(root/n) for n in locked})
    with (folder/"annotation_freeze.json").open("x") as stream:json.dump(freeze,stream,indent=2)
    print(json.dumps(dict(reports=len(data["reports"]),claims=sum(len(c["claims"]) for c in data["reports"]),**freeze),indent=2))
