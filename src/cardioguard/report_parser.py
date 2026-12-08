"""Deterministic English ECG report parsing, with no ECG/model dependencies."""
import hashlib
import re

from cardioguard.claim_schema import ReportClaim, ReportClaims


def _rx(pattern):
    return re.compile(pattern, re.IGNORECASE)


_CANONICAL = [
    ("sinus_rhythm", _rx(r"\bsinus[\s\-–]+rhythm\b|\bNSR\b")),
    ("atrial_fibrillation", _rx(r"\batrial[\s\-–]+fibrillation\b|\bAF(?:ib)?\b|\bA[- ]fib\b")),
    ("sinus_tachycardia", _rx(r"\bsinus[\s\-–]+tachycardia\b")),
    ("sinus_bradycardia", _rx(r"\bsinus[\s\-–]+bradycardia\b")),
]
_SURFACE = _rx(
    r"\b(?:tachycardia|bradycardia)\b|"
    r"\bST(?:[- /]T)?(?:[- ]segment)?(?:\s+wave)?\s+(?:elevation|depression|changes?|abnormalities)\b|"
    r"\bT[- ]?wave\s+(?:inversions?|flattening|changes?|abnormalit(?:y|ies))\b|"
    r"\b(?:normal\s+(?:ECG|electrocardiogram)|(?:ECG|electrocardiogram)\s+(?:is\s+)?normal)\b|"
    r"\birregular(?:ly\s+irregular)?\s+(?:heart\s+)?rhythm\b")
_LEAD = r"(?:aV[RL F]|III|II|I|V[1-6])\b".replace("RL F", "RLF")
_LEAD_LIST = _LEAD + r"(?:\s*(?:,\s*(?:and\s+)?|\band\s+|&\s*|[-–]\s*|\bto\s+|\bthrough\s+)" + _LEAD + r")*"
_LEADS = _rx(r"\b(?:(?:in|across|at)\s+)?leads?\s+" + _LEAD_LIST + r"|\bV[1-6]\b" + _LEAD_LIST[len(_LEAD):])
_ANATOMY = _rx(r"\b(?:in\s+)?(?:anteroseptal|anterolateral|inferolateral|anterior|inferior|lateral|septal|posterior|apical)(?:\s+leads?)?\b")
_SEVERITY = _rx(r"\b(?:mild(?:ly)?|moderate(?:ly)?|severe(?:ly)?|marked(?:ly)?|slight(?:ly)?|significant|pronounced|minimal|borderline)(?:\s*(?:to|[-–])\s*(?:moderate|severe|marked))?\b")
_RATE = _rx(r"\b(?:(?:heart\s+rate|ventricular\s+rate|rate|HR)\s*(?:(?:of|is|at)\s*|[:=]\s*)?)?\d{1,3}(?:\.\d+)?(?:\s*[-–]\s*\d{1,3}(?:\.\d+)?)?\s*(?:bpm|beats\s+(?:per\s+minute|/\s*min)|/min)\b|\b(?:heart\s+rate|ventricular\s+rate|rate|HR)\s*[:=]?\s*\d{1,3}(?:\.\d+)?\b")
_QUALIFIER = _rx(r"\b(?:rapid|slow|controlled|uncontrolled|variable|fast)\s+ventricular\s+response\b|\b(?:RVR|normal|intermittent|paroxysmal|persistent|chronic|acute|new[- ]onset)\b|\b(?:history\s+of|prior|previous|resolved)\b")
_POSSIBLE = _rx(r"\b(?:possible|possibly|possibility|probable|probably|likely|suspected|suspect|suspicion|concern\s+for|suggestive\s+of|suspicious\s+for|may|might|could|potential(?:ly)?)\b")
_NOT_EXCLUDED = _rx(r"\b(?:cannot|can't|can\s+not)\s+(?:be\s+)?(?:exclude[ds]?|rule[ds]?\s+out|ruled\s+out)\b|\bnot\s+(?:been\s+)?(?:(?:yet|entirely|fully|completely|definitively)\s+)?(?:excluded|ruled\s+out)\b")
_UNCERTAIN = _rx(r"\b(?:uncertain|unclear|uncertainty|equivocal|questionable|indeterminate|unlikely|doubtful|whether)\b")
_AMBIGUOUS = _rx(r"\bno\s+(?:definite|confirmed|proven|clear|convincing|conclusive|obvious|significant|change|resolution|improvement|worsening)\b|\bnot\s+(?:unlikely|impossible|absent|without|definite|certain|clear|confirmed|established|proven|ruled\s+in)\b|\b(?:cannot|can't|can\s+not)\s+(?:be\s+)?(?:confirmed|established|proven)\b|\b(?:history\s+of|prior|previous|resolved|rule\s+out|monitor\s+for|if|consider|versus|vs|artifact|artefact|mimics?)\b|[- ]like\b|^\s*(?:exclude|evaluate|assess|screen)\b")
_NEGATIVE = _rx(r"\b(?:no|without|absent|absence\s+of|negative\s+for|free\s+of|denies|denied|ruled\s+out)\b|\bnot(?!\s+only\b)\b")
_NEW_CUE = _rx(r"^(?:no|not|without|possible|probable|suspected|uncertain|cannot|negative|unlikely)\b")
_QUALIFIER_START = _rx(r"^(?:(?:heart\s+rate|rate|HR)\b|\d+(?:\.\d+)?\s*bpm\b|(?:rapid|slow|controlled|uncontrolled)\s+ventricular\s+response\b|RVR\b)")
_BREAK = _rx(r",|\b(?:and|or|but|however|yet|with|without)\b")
_END = re.compile(r"\.(?!\d)[.!?;]*|[;!?]+|\r?\n")
_GRAMMAR = _rx(r"\b(?:a|an|the|is|are|was|were|of|in|at|on|to|for|from|with|and|or|but|there|evidence|seen|noted|present|detected|observed|shows|showing|demonstrates|ECG|EKG|interpretation|only)\b")


def _trim(text, start, end):
    while start < end and text[start].isspace(): start += 1
    while end > start and text[end-1].isspace(): end -= 1
    return start, end


def _anchors(text):
    found = [(m.start(), m.end(), finding) for finding, pattern in _CANONICAL for m in pattern.finditer(text)]
    for match in _SURFACE.finditer(text):
        if not any(start < match.end() and match.start() < end for start, end, _ in found):
            found.append((match.start(), match.end(), None))
    return sorted(found, key=lambda value: (value[0], value[1]))


def _clauses(report):
    start = 0
    sentences = []
    for match in _END.finditer(report):
        sentences.append((start, match.end()))
        start = match.end()
    sentences.append((start, len(report)))
    for begin, end in sentences:
        begin, end = _trim(report, begin, end)
        if begin == end: continue
        text = report[begin:end]
        anchors = _anchors(text)
        prefix = text[:anchors[0][0]] if anchors else text
        shared_no = bool(_NEGATIVE.search(prefix))
        shared_possible = bool(_POSSIBLE.search(prefix) or _NOT_EXCLUDED.search(prefix))
        has_or = bool(_rx(r"\bor\b").search(text))
        protected = [m.span() for pattern in [_LEADS, _RATE] for m in pattern.finditer(text)]
        left = 0
        for delimiter in _BREAK.finditer(text):
            if any(a <= delimiter.start() < b for a, b in protected): continue
            word = delimiter.group().lower()
            right = text[delimiter.end():].lstrip()
            if word == "or": continue
            if word in {"and", ",", "with"} and _QUALIFIER_START.search(right): continue
            if word == "with" and not _NEW_CUE.search(right) and (shared_no or shared_possible): continue
            if word in {"and", ","} and not _NEW_CUE.search(right):
                completed_or_list = word == "," and bool(_rx(r"\bor\b").search(text[left:delimiter.start()]))
                if not completed_or_list and (shared_possible or (shared_no and (has_or or word == "and"))): continue
            a, b = _trim(report, begin + left, begin + delimiter.start())
            if a < b: yield a, b
            left = delimiter.start() if word == "without" else delimiter.end()
        a, b = _trim(report, begin + left, end)
        if a < b: yield a, b


def _attribute(text, patterns):
    matches = [match for pattern in patterns for match in pattern.finditer(text)]
    return text[min(m.start() for m in matches):max(m.end() for m in matches)] if matches else None


def _attribute_window(text, anchor):
    """Keep nearby attributes within one coordination item; do not propagate."""
    start, end, _ = anchor
    protected = [m.span() for pattern in [_LEADS, _RATE] for m in pattern.finditer(text)]
    left, right = 0, len(text)
    for delimiter in _BREAK.finditer(text):
        if delimiter.group().lower() not in {",", "and", "or", "with"}: continue
        if any(a <= delimiter.start() < b for a, b in protected): continue
        if _QUALIFIER_START.search(text[delimiter.end():].lstrip()): continue
        if delimiter.end() <= start: left = delimiter.end()
        elif delimiter.start() >= end:
            right = delimiter.start()
            break
    return text[left:right]


def _scope(text, anchors, index, known):
    not_excluded = bool(_NOT_EXCLUDED.search(text))
    uncertain = bool("?" in text or _UNCERTAIN.search(text) or _AMBIGUOUS.search(_NOT_EXCLUDED.sub(" ", text)))
    possible = bool(_POSSIBLE.search(text))
    prefixed_non = any(_rx(r"\bnon[- ]$").search(text[:start]) for start, _, _ in anchors)
    negative = bool(_NEGATIVE.search(text) or prefixed_non) and not not_excluded
    if uncertain or (negative and possible):
        return "unknown", "uncertain"
    if not_excluded or possible:
        return "positive", "possible"
    if len(anchors) > 1:
        has_or, has_and = bool(_rx(r"\bor\b").search(text)), bool(_rx(r"\band\b").search(text))
        if not has_or and not has_and:
            return "unknown", "uncertain"
        if negative and has_and and index > 0 and _rx(r"\band\b").search(text[anchors[0][1]:anchors[index][0]]):
            return "unknown", "uncertain"
    if negative:
        return "negative", "definite"
    if _rx(r"\bor\b").search(text):
        return "positive", "possible"
    return ("positive", "definite") if known else ("unknown", "uncertain")


def _residual(text, anchors):
    masked = list(text)
    spans = [(a, b) for a, b, _ in anchors]
    spans += [m.span() for pattern in [_SEVERITY, _LEADS, _ANATOMY, _RATE, _QUALIFIER, _POSSIBLE,
        _NOT_EXCLUDED, _UNCERTAIN, _NEGATIVE, _GRAMMAR] for m in pattern.finditer(text)]
    for start, end in spans:
        masked[start:end] = " " * (end-start)
    return bool(re.search(r"[^\W\d_]{2,}", "".join(masked)))


def _validated_report_id(original_report, report_id):
    if not isinstance(original_report, str):
        raise TypeError("original_report must be a string; no coercion is performed")
    try:
        encoded = original_report.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("original_report must contain valid Unicode") from exc
    if any(ord(character) < 32 and character not in "\t\r\n" for character in original_report):
        raise ValueError("original_report contains an unsupported control character")
    if report_id is not None and not isinstance(report_id, str):
        raise TypeError("report_id must be a string or None")
    if report_id is not None and not report_id.strip():
        raise ValueError("report_id must be nonempty")
    if report_id is None:
        report_id = "report_" + hashlib.sha256(encoded).hexdigest()
    return report_id


def parse_report(original_report: str, report_id: str | None = None, *, schema_version="1.1") -> ReportClaims:
    """Extract text claims. v1.1 remains default; opt into temporal v1.2 explicitly.

    Offsets count Unicode code points, end-exclusive. Shared-scope lists can
    retain overlapping whole-clause spans. No ECG evidence is consulted.
    """
    if schema_version == "1.2":
        from cardioguard.advanced_parser import parse_advanced_report
        return parse_advanced_report(original_report, report_id)
    if schema_version != "1.1":
        raise ValueError("Supported schema versions are 1.1 and 1.2")
    report_id = _validated_report_id(original_report, report_id)
    claims = []
    for start, end in _clauses(original_report):
        text = original_report[start:end]
        anchors = _anchors(text)
        actual_anchors = anchors or [(0, len(text), None)]
        for index, anchor in enumerate(actual_anchors):
            _, _, finding = anchor
            local = _attribute_window(text, anchor) if len(anchors) > 1 else text
            severity = _attribute(local, [_SEVERITY])
            location = _attribute(local, [_LEADS, _ANATOMY])
            qualifier = _attribute(local, [_RATE, _QUALIFIER])
            if finding is None and qualifier is None:
                qualifier = _attribute(local, [_rx(r"\b(?:tachycardia|bradycardia)\b")])
            polarity, certainty = _scope(text, anchors, index, bool(anchors) or bool(_RATE.search(text)))
            partial = polarity == "unknown" or bool(severity or location or _residual(text, anchors))
            if finding == "sinus_rhythm" and (_rx(r"\bnormal\b|\bNSR\b").search(local)):
                partial = True
                if qualifier is None: qualifier = _attribute(local, [_rx(r"\bNSR\b")])
            if finding is not None:
                status = "partially_normalized" if partial else "normalized"
            else:
                status = "partially_normalized" if anchors or severity or location or qualifier else "unrecognized"
            leads = [m.group() for m in _rx(_LEAD).finditer(location)] if location else []
            claims.append(ReportClaim(claim_id="claim_{:04d}_{}_{}".format(len(claims)+1, start, end),
                original_text=text, finding=finding, polarity=polarity, certainty=certainty,
                severity=severity, location=location, lead_localization=list(dict.fromkeys(leads)) or None,
                rate_or_qualifier=qualifier, source_start=start, source_end=end, normalization_status=status))
    return ReportClaims(report_id=report_id, original_report=original_report, claims=claims)
