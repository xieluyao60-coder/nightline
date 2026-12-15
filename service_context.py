"""Signal v2. Parse the name, the object of the lookup and the rider's context separately."""
import re
import unicodedata

from scope_gate import words
import signal_gate as v1

# A station next to another word in a compound name is never a standalone slot.
JOINED = re.compile(r"(?<=\w)[_\-‐‑‒–—](?=\w)")
BOUNDARY = re.compile(r"[,.;:?!()\n—–]")
# Grammatical material that can sit next to a station without extending its name.
AUX = frozenset("""
a the this that your it here there aboard near off around outside inside in on
at from for by out to through after before like if just right then as has had
am was were be being been i we my me us you one with while got for and please pls
today now quickly immediately first earliest next where whenever hi hey
how what when which who can could would will may might should shall does do did
gonna wanna gotta supposed about without only again than soon already still
single standard regular adult inbound outbound minutes minute mins asap more less
""".split())
VERB = frozenset("""
take get run cost go need tell show check bring charge pay buy carry sell give
provide spend set ride catch pull know leave depart board start stop head
travel choose pick call want find roll hop come hit expect have look wait
make reach join open close pass arrive help move offer quote request ask print
""".split())
VERB_FORMS = VERB | frozenset(
    form for word in VERB for form in (word + "s", word + "ed", word + "ing",
                                       word.removesuffix("e") + "ing", word + "es"))
TERMS = AUX | VERB_FORMS | frozenset("""
train trains metro rail railway station stop rides services ticket fare price
trip journey service departure departures times time schedule platform day evening
cash money cost cents direction ready outbound pls left paid waiting
""".split())
# Preserve the negative evidence in an actual restriction, even in a preamble.
RESTRICTIONS = re.compile(
    r"\b(?:last|latest|inbound|towards?|arriving|tomorrow|later|tonight|next week|"
    r"after midnight|this afternoon|this evening|destination|northbound|southbound|"
    r"eastbound|westbound|bus|ferry|tram|taxi|pass|taking .+ with|with (?:my|a) (?:pet|child|dog|cat|bike)|for (?:us|both))\b"
)
SOCIAL = re.compile(
    r"(?:^|(?<=[,.;!]))\s*(?:hey|hi|hello|excuse me|sorry|quick question|"
    r"got (?:a|one) (?:minute|moment|sec|second)|can you help(?: me)?|"
    r"mind if i ask|may i ask|can i ask)(?: there)?\s*[?!,.:;]\s*"
)
POLITE = re.compile(
    r"\b(?:any chance|by any chance|would you mind|give (?:me|us) (?:a|an) "
    r"(?:heads[ -]up|idea|hint|sense|estimate)(?: on| of| about)?|"
    r"(?:a |one )?(?:quick|little|brief) (?:question|favor|favour|help|check))\b"
)
# Detect only the head of the service or object of a lookup. An article inside
# a politeness phrase is not evidence of a second product.
OBJECT = re.compile(
    r"(?=\b(?:next|for(?: (?:a|an|one|the|my))?|by|aboard (?:a|an|the)|"
    r"(?:catch|board|ride|take|get|cost of|price of|fare of|is|would|does|will) (?:a|an|the))"
    r"\s+([a-z0-9]+)\b)"
)
KNOWN_HEAD = v1.HEAD | v1.STOPS | VERB_FORMS | frozenset("""
me you it that this one way us alone boarding outward cheapest usual full paying
trainfare outbound departure leaving boarding moment soon available scheduled
possible time rider commuter next closest soonest first very immediate ordinary
regular standard adult solo ride option opportunity leaving fastest inbound
""".split())
TRIP = re.compile(
    r"\b(?:what|which|any|how|earliest|first|soonest|can|could|please|pls|need|nxt|"
    r"want|now|soon|ready|coming|upcoming|heading|outbound|available|possible)\b"
)
RAIL = re.compile(r"\b(?:trains?|services?|rail|metro|ticket|trip|rides?|journey|boarding|travel|departures?)\b")
EXTRAS = re.compile(
    r"\b(?:route number|line number|next stop|how often|frequency|first class|two way|"
    r"going back|both ways|for the pair|returning|out and back|with a change|"
    r"pack of|packets?|for each|each of us|per month|per year|per day|day ticket|"
    r"fare cap|off peak|way back|how many stops|includes?|extra charge|"
    r"what (?:time|hour) (?:is|are) (?:it|we)|on board facilities|"
    r"(?:line|zone|sector|gate|platform) (?:[a-z]|[0-9]+)|which stops|late by|coming in|"
    r"uses? (?:cash|coins|contactless)|wheelchairs?|travelling together)\b"
)


def station(line):
    present = v1.STOPS.intersection(words(line))
    if len(present) != 1:
        return None, "several_stations" if present else "no_station"
    stop = next(iter(present))
    # Inspect the original separators before the word tokenizer discards them.
    left, right = v1.LEFT | TERMS, v1.RIGHT | TERMS
    for phrase in BOUNDARY.split(JOINED.sub("_", line)):
        if re.search(rf"(?:(?<![a-z0-9]){stop}_|_{stop}(?![a-z0-9]))", phrase):
            return None, "check_name"
        parts = words(phrase)
        for i, word in enumerate(parts):
            if word != stop:
                continue
            if ((i and parts[i - 1] not in left)
                    or (i + 1 < len(parts) and parts[i + 1] not in right)):
                return None, "check_name"
    return stop, None


def restriction(text):
    """Treat purchase/route requirements as hard constraints. Bind unknown nouns by role."""
    reason = v1.unsupported(text)
    if reason and reason != "unknown_product":
        return reason
    if EXTRAS.search(text):
        return "tool_limit"
    if reason == "unknown_product" and any(noun not in KNOWN_HEAD for noun in OBJECT.findall(text)):
        return "unknown_product"
    return None


def context_reason(prefix, stop):
    # A past action can explain why the rider mentions the *other* tool.
    # Keep service qualifiers and quantities, including those before the question.
    prior = re.sub(r"\bon my way to " + stop + r"\b", "", prefix)
    prior = re.sub(r"\b(?:i|we|you|he|she|ve|already|just) (?:checked|read|looked up|saw)\b", "", prior)
    prior = re.sub(r"\b(?:a|my|our) (?:friend|companion|partner|colleague) (?:has )?"
                   r"(?:paid|bought|checked|told|gave|showed|sent|confirmed)\b", "", prior)
    blocked = restriction(prior)
    if blocked in ("product", "other_service", "destination"):
        return blocked
    if v1.RANGE.search(prior) or RESTRICTIONS.search(prior) or EXTRAS.search(prior):
        return "tool_limit"
    return None


def check(question):
    line = unicodedata.normalize("NFKD", question).lower().strip()
    if any(c.isalpha() and not c.isascii() for c in line):
        return v1.Admission("unsupported_script")
    stop, reason = station(line)
    if not stop:
        return v1.Admission(reason)
    line = SOCIAL.sub(" ", line).strip()
    clause = v1.focus(line)
    if clause != line:
        reason = context_reason(" ".join(words(line[:line.rfind(clause)])), stop)
        if reason:
            return v1.Admission(reason)
    task = re.sub(r"\?\s+(?=(?:give|tell|show) me the (?:amount|price|time)\b)", " ", clause)
    if v1.MIXED.search(task.rstrip(" \t?!.,")) or re.search(r"\b(?:or|either|between|as well as)\b", line):
        return v1.Admission("clarify")
    tokens = words(POLITE.sub(" ", task))
    text = " ".join(tokens)
    reason = restriction(text)
    if reason:
        return v1.Admission(reason)
    if not (v1.MONEY.search(text) or v1.TIME.search(text) or {"single", "ticket"}.intersection(tokens)
            or (TRIP.search(text) and RAIL.search(text))):
        return v1.Admission("unclear")
    score = v1.evidence([w for w in tokens if w != stop])
    return v1.Admission("admit", ("NEXT " + stop.upper(), "FARE " + stop.upper()), score)
