"""Phase 3.2 rules layered on the existing parser's lexical/attribute helpers."""
import re

from cardioguard import report_parser as base
from cardioguard.claim_schema_v12 import ContextCue, ReportClaim, ReportClaims

rx = base._rx
_EXTRA = [
    ("sinus_rhythm", re.compile(r"\bSR\b")),
    ("sinus_tachycardia", re.compile(r"\bSTACH\b")),
    ("sinus_bradycardia", re.compile(r"\bSBRAD\b")),
    ("sinus_tachycardia", rx(r"\bsinus[\s\-–—‑]+tachy\b")),
    ("sinus_bradycardia", rx(r"\bsinus[\s\-–—‑]+brady\b")),
    ("atrial_fibrillation", rx(r"\ba\.\s*fib\b|\bA[–—‑]fib\b|\batrial\s+fib\b")),
]
_ST_VARIANT = rx(r"\bST[–—‑]T\s+(?:changes?|abnormalities)\b")
_TEMPORAL = [
    ("uncertain", rx(r"\btiming\s+(?:is\s+)?(?:unclear|unknown)\b|\bonset\s+unknown\b|\bprior\s+or\s+current\b")),
    ("historical", rx(r"\b(?:history\s+of|historical(?:ly)?|previously|previous|prior|past|resolved|formerly)\b")),
    ("current", rx(r"\b(?:currently|current|now|today|at\s+present|presently)\b")),
]
_HEADING = rx(r"^(?P<label>past\s+history|history(?:\s+of)?|prior\s+ECG|current(?:\s+ECG)?|possible\s+findings|no\s+evidence\s+of|ECG\s+findings|findings|impression|interpretation|rhythm|ECG)\s*:\s*")
_BULLET = re.compile(r"^(?:[•*+\-–—]|\d{1,2}[.)])\s+")
_BREAK = rx(r",|\b(?:and|or|nor|but|however|yet|with|without)\b")
_TAIL_NEGATIVE = rx(r"^\s*(?:(?:is|are|was|were|has\s+been|have\s+been)\s+)?(?:absent|not\s+(?:seen|present|detected|identified))\b")
_INCOMPLETE = rx(r"(?:\b(?:cannot|can't|not|without|no|exclude)|\brule\s+out)\s*[.!?;]*$")
_NO_ANCHOR_CUE_ONLY = rx(r"^(?:no|not|neither|without|cannot|possible|probable)[.!?;]*$")
_NEW_TIME = rx(r"^(?:currently|current|now|today|previously|prior|history\s+of)\b")


def _anchors(text):
    found = [(m.start(), m.end(), finding) for finding, pattern in base._CANONICAL + _EXTRA for m in pattern.finditer(text)]
    found.sort(key=lambda a: (a[0], -(a[1]-a[0])))
    unique = []
    for anchor in found:
        if not any(a < anchor[1] and anchor[0] < b for a,b,_ in unique): unique.append(anchor)
    for pattern in [base._SURFACE, _ST_VARIANT]:
        for match in pattern.finditer(text):
            if not any(a < match.end() and match.start() < b for a,b,_ in unique):
                unique.append((match.start(),match.end(),None))
    return sorted(unique)


def _times(text):
    matches = []
    for kind, pattern in _TEMPORAL:
        for match in pattern.finditer(text):
            if not any(a < match.end() and match.start() < b for a,b,_ in matches):
                matches.append((match.start(),match.end(),kind))
    return sorted(matches)


def _masked_time(text):
    chars = list(text)
    for start,end,_ in _times(text): chars[start:end] = " "*(end-start)
    return "".join(chars)


def _scope_text(text):
    return rx(r"\bisn't\b").sub("not  ", _masked_time(text).replace("’", "'"))


def _residual(text, anchors):
    chars=list(_scope_text(text))
    for match in rx(r"\b(?:neither|nor|definite|definitely|has|have|had)\b").finditer("".join(chars)):
        chars[match.start():match.end()]=" "*(match.end()-match.start())
    return base._residual("".join(chars),anchors)


def _heading_cue(report, start, label, end):
    lower = label.lower()
    if "history" in lower or lower.startswith("prior"): kind,value = "temporal","historical"
    elif lower.startswith("current"): kind,value = "temporal","current"
    elif lower.startswith("possible"): kind,value = "uncertainty",None
    elif lower.startswith("no "): kind,value = "negation",None
    else: kind,value = "heading",None
    return (ContextCue(kind=kind,original_text=report[start:end],source_start=start,source_end=end),value)


def _blocks(report):
    cursor, heading = 0, []
    for line in report.splitlines(keepends=True):
        start,end = base._trim(report,cursor,cursor+len(line));cursor += len(line)
        if start == end:
            heading=[]
            continue
        bullet = _BULLET.match(report[start:end])
        if bullet: start += bullet.end()
        match = _HEADING.match(report[start:end])
        if match:
            cue_end=start+match.end()
            heading=[_heading_cue(report,start,match.group("label"),cue_end)]
            start=cue_end
        if start>=end: continue
        text=report[start:end];left=0;anchors=_anchors(text)
        for terminal in base._END.finditer(text):
            # An internal A. fib abbreviation dot is not a sentence boundary.
            if any(a <= terminal.start() < b for a,b,_ in anchors): continue
            a,b=base._trim(report,start+left,start+terminal.end())
            if a<b: yield a,b,heading
            left=terminal.end()
        a,b=base._trim(report,start+left,end)
        if a<b: yield a,b,heading


def _clauses(report):
    for begin,end,heading in _blocks(report):
        text=report[begin:end];anchors=_anchors(text)
        prefix=text[:anchors[0][0]] if anchors else text
        temporal_prefix=bool(_times(prefix))
        shared_no=bool(base._NEGATIVE.search(prefix) or rx(r"\bneither\b").search(prefix))
        shared_possible=bool(base._POSSIBLE.search(prefix) or base._NOT_EXCLUDED.search(prefix))
        suffix_neg=bool(anchors and _TAIL_NEGATIVE.search(text[anchors[-1][1]:]))
        has_or=bool(rx(r"\b(?:or|nor)\b").search(text))
        protected=[m.span() for pattern in [base._LEADS,base._RATE] for m in pattern.finditer(text)]
        # A trailing time qualifier belongs to the same finding, not a new claim.
        protected += [m.span() for m in rx(r",\s*timing\s+(?:is\s+)?(?:unclear|unknown)").finditer(text)]
        left=0
        for delimiter in _BREAK.finditer(text):
            if any(a<=delimiter.start()<b for a,b in protected): continue
            word=delimiter.group().lower();right=text[delimiter.end():].lstrip()
            if word in {"or","nor"}: continue
            if word in {"and",",","with"} and base._QUALIFIER_START.search(right): continue
            explicit=bool(base._NEW_CUE.search(right) or _NEW_TIME.search(right))
            if word=="with" and not explicit and (shared_no or shared_possible): continue
            if word in {"and",","} and not explicit:
                completed_or=word=="," and bool(rx(r"\b(?:or|nor)\b").search(text[left:delimiter.start()]))
                if suffix_neg or temporal_prefix or (not completed_or and (shared_possible or (shared_no and (has_or or word=="and")))): continue
            a,b=base._trim(report,begin+left,begin+delimiter.start())
            if a<b: yield a,b,heading
            left=delimiter.start() if word=="without" else delimiter.end()
        a,b=base._trim(report,begin+left,end)
        if a<b: yield a,b,heading


def _window(text,anchor):
    start,end,_=anchor;left,right=0,len(text)
    protected=[m.span() for p in [base._LEADS,base._RATE] for m in p.finditer(text)]
    for delimiter in _BREAK.finditer(text):
        if delimiter.group().lower() not in {",","and","or","nor","with"}: continue
        if any(a<=delimiter.start()<b for a,b in protected): continue
        if base._QUALIFIER_START.search(text[delimiter.end():].lstrip()): continue
        if delimiter.end()<=start:left=delimiter.end()
        elif delimiter.start()>=end:
            right=delimiter.start();break
    return left,right


def _scope(text,anchors,index,known,heading):
    # Curly apostrophe variants are analyzed without changing any source offsets.
    scope=_scope_text(text)
    if _INCOMPLETE.search(scope) or _NO_ANCHOR_CUE_ONLY.fullmatch(scope.strip()):return "unknown","uncertain"
    polarity,certainty=base._scope(scope,anchors,index,known)
    ambiguous=bool(base._UNCERTAIN.search(scope) or "?" in scope or base._AMBIGUOUS.search(base._NOT_EXCLUDED.sub(" ",scope)))
    shared_negative=bool((rx(r"\bneither\b").search(scope) and rx(r"\bnor\b").search(scope)) or (anchors and _TAIL_NEGATIVE.search(scope[anchors[-1][1]:])))
    if shared_negative:
        polarity,certainty=("unknown","uncertain") if ambiguous or base._POSSIBLE.search(scope) else ("negative","definite")
    if any(c.kind=="negation" for c,_ in heading):
        conflict=ambiguous or bool(base._POSSIBLE.search(scope) or base._NOT_EXCLUDED.search(scope) or base._NEGATIVE.search(scope))
        polarity,certainty=("unknown","uncertain") if conflict else ("negative","definite")
    if any(c.kind=="uncertainty" for c,_ in heading):
        conflict=ambiguous or bool(base._NEGATIVE.search(scope))
        polarity,certainty=("unknown","uncertain") if conflict else ("positive","possible")
    return polarity,certainty


def parse_advanced_report(original_report,report_id=None):
    report_id=base._validated_report_id(original_report,report_id)
    claims=[]
    for start,end,heading in _clauses(original_report):
        text=original_report[start:end];anchors=_anchors(text)
        if not anchors:
            # Unknown mention retains its entire phrase, excluding terminal punctuation.
            trailing=len(text.rstrip(".!?;")) or len(text)
            actual=[(0,trailing,None)]
        else:actual=anchors
        for index,anchor in enumerate(actual):
            a,b,finding=anchor
            lo,hi=_window(text,anchor) if len(anchors)>1 else (0,len(text))
            local=text[lo:hi];local_times=_times(local)
            prefix_times=_times(text[:anchors[0][0]]) if anchors else []
            chosen=[(lo+x,lo+y,t) for x,y,t in local_times] or prefix_times
            kinds={t for _,_,t in chosen} or {value for cue,value in heading if cue.kind=="temporal"}
            temporal=next(iter(kinds)) if len(kinds)==1 else "uncertain" if kinds else "unspecified"
            cues=[cue for cue,_ in heading]
            cues += [ContextCue(kind="temporal",original_text=text[x:y],source_start=start+x,source_end=start+y) for x,y,_ in chosen]
            # Temporal words live in their own field; they are not rate qualifiers.
            severity=base._attribute(local,[base._SEVERITY])
            location=base._attribute(local,[base._LEADS,base._ANATOMY])
            matches=[m for p in [base._RATE,base._QUALIFIER] for m in p.finditer(local)
                if not any(x<m.end() and m.start()<y for x,y,_ in local_times)]
            qualifier=local[min(m.start() for m in matches):max(m.end() for m in matches)] if matches else None
            if finding is None and qualifier is None:qualifier=base._attribute(local,[rx(r"\b(?:tachycardia|bradycardia)\b")])
            polarity,certainty=_scope(text,anchors,index,bool(anchors) or bool(base._RATE.search(text)),heading)
            partial=polarity=="unknown" or bool(severity or location or _residual(text,anchors))
            if finding=="sinus_rhythm" and rx(r"\bnormal\b|\bNSR\b").search(local):
                partial=True
                if qualifier is None:qualifier=base._attribute(local,[rx(r"\bNSR\b")])
            status=("partially_normalized" if partial else "normalized") if finding else ("partially_normalized" if anchors or severity or location or qualifier else "unrecognized")
            leads=[m.group() for m in rx(base._LEAD).finditer(location)] if location else []
            claims.append(ReportClaim(claim_id="claim_{:04d}_{}_{}".format(len(claims)+1,start,end),
                original_text=text,finding=finding,polarity=polarity,certainty=certainty,
                severity=severity,location=location,rate_or_qualifier=qualifier,lead_localization=list(dict.fromkeys(leads)) or None,
                source_start=start,source_end=end,normalization_status=status,temporal_context=temporal,
                mention_start=start+a,mention_end=start+b,context_cues=cues))
    return ReportClaims(report_id=report_id,original_report=original_report,claims=claims)
