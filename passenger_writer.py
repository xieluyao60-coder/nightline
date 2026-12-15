"""A separate local writing pass. No routing, grading, SDK or answer feedback."""
import argparse
import json
from pathlib import Path
import re

from fleet import verify_directory
from local_model import LocalModel
from retest_bank import cases as second, prior
from signal_bank import FAMILIES, TIMES, development, template

WRITER = "Qwen3-1.7B-4bit"
STYLES = (
    "conversational, in a hurry", "a polite visitor", "one concise sentence",
    "a traveler unsure how to ask", "casual spoken English", "a commuter with little time",
    "an indirect question", "a brief text message", "natural, friendly English",
    "a first-time passenger", "a local with a practical question", "an informal request",
)
# The initial writer exhausted a slot after 13 accepted questions. Keep the
# first 72 attempts verbatim, then switch to more specific writing constraints.
SCENES = (
    "Write an indirect question that begins with a modal verb",
    "Ask in the first person, mentioning that you are already at the station",
    "Use the perspective of a tired commuter asking a fellow passenger",
    "Include an expression of politeness in the middle of the question",
    "Explain that the display is hard to read while asking",
    "Ask someone who knows more about the railway than you",
    "Put the station name near the beginning, then ask in conversational language",
    "Ask as a tourist who has never traveled by rail here",
    "Use a casual opening phrase and a contraction",
    "Start a longer question with a word other than 'what', 'when' or 'how'",
    "Put the station name before the subject and use a personal pronoun",
    "Ask a stranger kindly for help at a ticket machine, without discussing the machine",
)
GOAL = {"NEXT": "the next train departure from this station right now",
        "FARE": "the price of one standard single ticket from this station"}
NOUN = {"NEXT": "train", "FARE": "ticket"}
SYSTEM = ("Write the passenger's question, never a reply. Use plain English, no proper names "
          "except the station supplied. Return one question on one line ending with a question mark.")


def brief(verb, station, style):
    return (f"At {station} station, ask only about {GOAL[verb]}. "
            f"Use the exact words '{station}' and '{NOUN[verb]}' once each. "
            "No destination, named service, arrival, date, time constraint, booking or discount. "
            f"Style: {style}. Five to twenty-three words. Vary your phrasing.")


def substitute(text, source, value):
    return re.sub(rf"\b{source}\b", lambda m: value[0].upper() + value[1:] if m[0][0].isupper()
                  else value, text, count=1, flags=re.I)


def contrast(family, i, verb, station, line):
    j = i // 2
    noun = NOUN[verb]
    if family == "products":
        products = (("express", "sleeper", "non-stop", "premium", "regional", "high-speed")
                    if verb == "NEXT" else ("return", "group", "child", "weekly", "student", "senior"))
        return substitute(line, noun, products[j] + " " + noun)
    if family == "amenities":
        modes = ("tram", "bus", "ferry", "coach", "shuttle", "boat")
        goods = ("opera", "concert", "cinema", "museum", "zoo", "festival")
        return substitute(line, noun, modes[j] if verb == "NEXT" else goods[j] + " ticket")
    if family == "names":
        place = ("{} Bridge", "Cedar {}", "{}-on-Wye", "Lower {}", "{} Market", "{} or Lakeside")[j]
        return substitute(line, station, place.format(station))
    if family == "limits":
        condition = ("for tomorrow", "after midnight", "via Brookside", "next Friday",
                     "in the morning", "after 9 pm")[j]
        return line[:-1].rstrip() + " " + condition + "?"
    if family == "context":
        extra = ("Can I bring a bike?", "Where can I get a refund?", "Does it have Wi-Fi?",
                 "Is the lift open?", "Can I reserve a seat?", "Is there a delay?")[j]
        return line + " " + extra
    if family == "speech":
        request = (("if I skip this one", "if I miss the next one", "on the red line",
                    "heading northbound", "for platform 4", "to Orchard") if verb == "NEXT" else
                   ("for two adults", "including a day pass", "with a dog", "for my family",
                    "including a seat upgrade", "with a student discount"))[j]
        return line[:-1].rstrip() + " " + request + "?"
    raise ValueError("Unknown contrast")


def reject(q, control, station, noun, used):
    if not 5 <= len(q.split()) <= 23 or not q.endswith("?") or q.count("?") != 1 or "\n" in q:
        return "format"
    if any(len(re.findall(rf"\b{w}\b", q, re.I)) != 1 for w in (noun, station)):
        return "missing or repeated slot"
    if template(q).count("@") != 1 or re.search(r"\d", q):
        return "extra station or number"
    if template(q) in used or template(control) in used or template(q) == template(control):
        return "duplicate form"
    return ""


def write(directory, out):
    import mlx.core as mx
    from mlx_lm import generate
    from mlx_lm.sample_utils import make_sampler
    verify_directory(WRITER, directory)
    writer = LocalModel(directory)
    used = development() | prior() | {template(t.case.question) for t in second()}
    bank, log = {}, []
    out.mkdir(exist_ok=True, parents=True)
    for g, family in enumerate(FAMILIES):
        bank[family] = []
        for i in range(12):
            verb = ("NEXT", "FARE")[i % 2]
            station = tuple(TIMES)[(i // 2 + g) % 3]
            slot = (g + i // 2 + i % 2) % len(TIMES[station])
            index = g * 12 + i
            for attempt in range(80 if index == 13 else 40):
                seed = 178900 + (12 * g + i) * 40 + attempt
                style = STYLES[(i + 3 * g + attempt) % 12]
                prompt = brief(verb, station, style)
                if index > 13 or (index == 13 and attempt >= 40):
                    seed = 890010 + index * 100 + attempt
                    scene = SCENES[(i + g + 5 * attempt) % len(SCENES)]
                    prompt += " " + scene + ". Use a complete sentence of 12 to 22 words."
                turns = [dict(role="system", content=SYSTEM), dict(role="user", content=prompt)]
                ids = writer.tok.apply_chat_template(turns, tokenize=True, add_generation_prompt=True,
                                                     enable_thinking=False, return_dict=False)
                mx.random.seed(seed)
                raw = generate(writer.model, writer.tok, prompt=ids, max_tokens=46,
                               sampler=make_sampler(temp=.93, top_p=.95), verbose=False)
                q = raw.strip().strip('"“”')
                other = contrast(family, i, verb, station, q)
                why = reject(q, other, station, NOUN[verb], used)
                log.append(dict(seed=seed, family=family, index=i, style=style, question=q, reject=why))
                (out / "writer.json").write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n")
                if not why:
                    used.update([template(q), template(other)])
                    bank[family].append([verb, station, slot, q, other])
                    break
            else:
                raise ValueError("Exhausted the fixed attempt budget")
        print(family, "complete after", len(log), "cumulative attempts", flush=True)
        for name, obj in (("writer", log), ("draft", bank)):
            (out / (name + ".json")).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("out/fleet") / WRITER)
    parser.add_argument("--out", type=Path, default=Path("out/writer"))
    args = parser.parse_args()
    write(args.directory, args.out)
