"""An English service contract and two-way tool selector for the fictional kiosk.

No fixture, pair ID or key enters this module. A station name and product have
to fit the two functions before a model can propose an action.
"""
from dataclasses import dataclass
from math import isfinite
import re
import unicodedata

from policy import STATIONS
from scope_gate import EXCLUSIONS, distribution, pocket, vector, words

STOPS = frozenset(s.lower() for s in STATIONS)
# A bare station slot cannot silently consume part of an unfamiliar proper name.
LEFT = frozenset("""
at in by from for of off near about on around outside inside to here leaving the
leave leaves depart departing board boarding reach catch ride is does station via
out passing exiting exit s me check please and
""".split())
RIGHT = frozenset("""
quickly immediately shortly going pull pulls might yet usually can could with ago already
s station stop rail train trains metro fare fares ticket tickets next departure
departures service ride time price cost trip single one way how what when where
which who can could would will do does did should is are i we you my please pls
thanks thank now today right asap soon if in at from to by for with on out going
bound toward towards the and or as until before after has have just got already
waiting again only still leaving leave first any anything another costs expensive
priced go goes run set start starting quote outbound soonest earliest minutes wait
timetable
""".split())

PRODUCT = frozenset("""
express premium sleeper fast limited intercity commuter regional local direct
nonstop nonstopping rapid bullet international special shuttle replacement
surcharge supplement upgrade extra additional add bag bags suitcase suitcases
parcel parcels package packages animal animals cat cats pets baby stroller pram
large oversized skis cargo freight coat pushchair trolley class bundled business
vip deluxe economy reserved seat seats seating berth round roundtrip returns
roundtrips multi multiple unlimited annual daily weekend family families pair
couple party both together friend friends companion companions people persons
passengers riders adults children toddler toddlers teen youth junior concession
concessions reduced discounted half cheaper cheapest saver member membership flex
flexible peak offpeak bundle bulk carnet card pass subscription zone zones day
days week month free insurance booking administrative processing cancellation tax
taxes change refund reimbursement refundable
""".split())
MODE = frozenset("""
scooter scooters moped motorcycle motorbike van vans road automobile rideshare
ridesharing taxi uber lyft minibus tramway coach coaches trolleybus boat boats
waterboat gondola cable funicular plane air aircraft airline airlines helicopter
cruise airport hotel parking park permit valet gasoline fuel rental rent hire
locker lockers storage deposit checked checkin toilets washroom snack snacks
bakery food tea soda bottle water pizza lunch dinner breakfast newspaper magazine
book vending souvenirs gift gifts shop shops kiosk elevator wifi signal facilities
restaurant restroom waitingroom admission entry museum event concert match movie
cinema attraction tour tours exhibition
""".split())
LIMITS = frozenset("""
yesterday tomorrow tonight midnight midday noon dawn morning afternoon evening
night later earlier weekend monday tuesday wednesday thursday friday saturday
sunday second third fourth final last latest prior previous missed arrive arrival
arrivals arrives arriving reach reaches reaching inbound destination destinations
toward towards direction via between route line lines northbound southbound
westbound eastbound uptown downtown bound changing interchange connect connecting
duration length distance far takeoff timetable schedule schedules times list all
every frequency often interval hours hour platform track trackside side bay exit
entrance map directions accessibility elevators stairs step wheelchair disabled
delay delays late delayed cancellation cancelled canceled disruption disruptions
status running availability full space capacity crowd busy crowded packed wifi
book buy buying purchase purchasing sell reserve reservation renew order issue
print validate validation valid use accepts accept exchange expires operate
operation closes open opens shut location located phone lost found walk walks
walking clock fastest shortest credit debit cards account wallet payments payment
method
""".split())
OTHER = frozenset(EXCLUSIONS) | frozenset("also instead versus either vs neither".split())
NUMBER = re.compile(r"\b(?:zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|twice|\d+)\b")
RANGE = re.compile(
    r"\b(?:before|after|between|by|until|at)\s+(?:lunch|dark|sunrise|sunset|dusk|noon|"
    r"midnight|dawn|one|twelve|this|an|a few)\b|"
    r"\b(?:within|after|in|under|past|every|over|per)\s+(?:(?:the|next|a|few|ten)\s+)*"
    r"(?:minute|minutes|hour|hours|week|day)\b|"
    r"\b(?:how much (?:do|did|will) you know|in advance|how long (?:does|will|would) (?:the |a |my )?(?:trip|ride|journey|train) take|"
    r"round trip|round way|returning|a pair|extra charge|there and back|one each|"
    r"one more ticket|for us|us both|each way|non stop|high speed|"
    r"how long (?:is|s) (?:the |a |my )?(?:ride|trip|journey)|first thing|first (?:train|service|departure) of|what (?:time|day) is it|time of day)\b"
)
# 'to' may introduce a verb. The kiosk has no destination, route or line argument.
INFINITIVE = frozenset("""
cost pay spend shell charge run set owe part
board travel get go leave ride depart catch take wait spend pay bring have know
see check look make ask find budget hop jump cover put set give tell afford be buy
hear understand use access allow save reserve expect reach move start head do the
a my next another first one now spare join
""".split())
ASK_START = re.compile(r"^(?:how|who|what|when|where|which|why|can|could|is|are|do|does|tell|give|show|please|find|check)\b")
MONEY = re.compile(
    r"\b(?:cost|costs|costing|price|prices|priced|pricing|fare|fares|fee|fees|charge|charges|"
    r"charged|charging|pay|paying|owe|owes|amount|total|budget|worth|rate|spend|afford|"
    r"expensive|money|cash|cents?|coins?|dollars?|euros?|pounds?|bucks?|tariff|quote|"
    r"set me back|run me|have on me|go for|part with|out of pocket|fork out|hand over|"
    r"damage|shell out|how much(?! (?:time|longer|of a wait|waiting|long|further)))\b"
)
TIME = re.compile(
    r"\b(?:when|time|soon|soonest|until|wait|waiting|eta|how far off|how long|how much longer|next|"
    r"first|earliest|nearest|leave|leaves|leaving|depart|departs|departing|departure|"
    r"departures|outbound|minutes?|mins?|due|take|catch|out of|hop on|anything|"
    r"board|boarding|pull out|pulls out|set off|asap|another|right away|till)\b"
)
MIXED = re.compile(r"\b(?:and|or|plus|also|as well as|along with|including)\b|[&+/?]")
BREAK = re.compile(r"(?:[.!;:]\s+|\s+[—–-]\s+|,\s+(?:but\s+)?(?=(?:how|when|what|which|can|could|is|do|i['’]d|i (?:need|want))\b))", re.I)


@dataclass(frozen=True)
class Admission:
    reason: str
    routes: tuple[str, ...] = ()
    text: float | None = None


def named_station(question):
    tokens = words(question)
    present = STOPS.intersection(tokens)
    if len(present) != 1:
        return None, "several_stations" if present else "no_station"
    stop = next(iter(present))
    # Only join words around a station within a phrase, across hyphens too.
    for phrase in re.split(r"[,.;:?!()\n—–]", question):
        parts = words(phrase)
        for i, w in enumerate(parts):
            if w == stop and ((i and parts[i-1] not in LEFT) or
                              (i+1 < len(parts) and parts[i+1] not in RIGHT)):
                return None, "check_name"
    return stop, ""


def focus(question):
    """A price mentioned as background should not count as a second request."""
    parts = [p.strip() for p in BREAK.split(question) if p.strip()]
    if len(parts) >= 2 and all("?" not in p and not ASK_START.match(p) for p in parts[:-1]):
        if not re.match(r"^(?:and|also|or|plus)\b", parts[-1]) and (TIME.search(parts[-1]) or
                                                                 MONEY.search(parts[-1])):
            return parts[-1]
    return question


# A noun in a product slot has to denote a service that can actually be sold.
# This catches unseen products as well as out-of-domain nouns from development.
HEAD = frozenset("""
a an the my one 1 next train trains rail railway metro ride trip ticket journey
adult passenger person rider way single standard ordinary normal regular basic
fare departure departures service outbound available chance time wait long minute
few moment ticketed earliest soonest first immediate upcoming out passage price
cost amount quote answer figure number rate little bit short while early quick
travel very possible flat at from on off for by here please pls thanks now if
right due to and or so which is would can will go going leaving departing rolling
heading up through arriving into down aboard boarding
""".split()) | STOPS
SLOT = re.compile(r"\b(?:next|for(?: (?:a|an|one|the|my))?|by|a|an)\s+([a-z0-9]+)\b")
UNKNOWN_PLACE = re.compile(r"\bto (?:the|a|my|our)\s+([a-z0-9]+)\b")
NO_TIMETABLE = re.compile(
    r"\b(?:on time|on schedule|in service|how many (?:trains?|tickets?|rides?)|"
    r"arrived|arriving|gets? (?:in|there|to)|due in at|first of the day|"
    r"can i (?:bring|carry|use)|is (?:it|there) possible|does .+ stop at)\b"
)


def unsupported(text):
    tokens = text.split()
    items = set(tokens)
    counts = re.sub(r"\b1\b(?= (?:way|adult|person|rider|ticket|ride|passenger)\b)", "", text)
    if items & PRODUCT or NUMBER.search(counts):
        return "product"
    if "back" in items and not re.search(r"\bset (?:me|us|you) back\b", text):
        return "product"
    if items & MODE:
        return "other_service"
    if items & LIMITS or RANGE.search(text) or NO_TIMETABLE.search(text) or "where" in items:
        return "tool_limit"
    if items & OTHER:
        return "outside_service"
    for i, w in enumerate(tokens):
        if w == "to" and (i + 1 == len(tokens) or tokens[i+1] not in INFINITIVE):
            return "destination"
    if any(place not in HEAD for place in UNKNOWN_PLACE.findall(text)):
        return "destination"
    for noun in SLOT.findall(text):
        if noun not in HEAD and noun not in ("me", "you", "now"):
            return "unknown_product"
    return ""


def evidence(tokens):
    """Use explicit units when possible and the old text model for weak wording."""
    text = " ".join(tokens)
    prior = pocket()
    p, q, _ = distribution(vector(tokens), prior["weights"], prior["bias"])
    weak = p - q
    if MONEY.search(text):
        return round(-.88 + .12 * weak, 6)
    if TIME.search(text):
        return round(.78 + .22 * weak, 6)
    if "ticket" in tokens or "single" in tokens:
        return round(-.42 + .45 * weak, 6)
    return round(weak, 6)


def check(question):
    # Fail closed on scripts the English tokenizer would otherwise silently drop.
    line = unicodedata.normalize("NFKD", question).lower().strip()
    if any(c.isalpha() and not c.isascii() for c in line):
        return Admission("unsupported_script")
    stop, reason = named_station(line)
    if not stop:
        return Admission(reason)
    clause = focus(line)
    task = re.sub(r"\?\s+(?=(?:give|tell|show) me the (?:amount|price|time)\b)", " ", clause)
    if MIXED.search(task.rstrip(" \t?!.,")) or re.search(r"\b(?:or|either|between|as well as)\b", line):
        return Admission("clarify")
    tokens = words(task)
    text = " ".join(tokens)
    reason = unsupported(text)
    if reason:
        return Admission(reason)
    # If a rider specifies a product, destination or a second name in a preamble,
    # keep that restriction even when the direct question is shorter.
    if clause != line:
        prefix = " ".join(words(line[:line.rfind(clause)]))
        blocked = unsupported(re.sub(r"\bon my way to " + stop + r"\b", "", prefix))
        if (blocked in ("product", "other_service", "destination") or RANGE.search(prefix)
                or re.search(r"\b(?:last|inbound|towards?|arriving|tomorrow|later|tonight)\b", prefix)):
            return Admission(blocked or "tool_limit")
    if not (MONEY.search(text) or TIME.search(text) or {"single", "ticket"}.intersection(tokens)):
        return Admission("unclear")
    score = evidence([w for w in tokens if w != stop])
    return Admission("admit", ("NEXT " + stop.upper(), "FARE " + stop.upper()), score)


def choose(offer, raw, model):
    """Combine signed evidence after preserving the unmodified greedy reply."""
    if not offer.routes or raw not in offer.routes or not isfinite(model):
        raise ValueError("No legal proposal")
    margin = round(.52 * max(-1., min(1., model)) + .48 * offer.text, 6)
    if not margin:
        return raw, margin
    return offer.routes[int(margin < 0)], margin
