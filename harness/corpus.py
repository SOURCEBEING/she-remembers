"""The shared task the three arms are measured on.

Story (themes 2 + 8): a support desk. Agent A worked the winter cases
and stored every fix in the shared datapack. Agent B — who never saw
those cases — must now answer customer questions from shared context
alone. Same questions, same answerer, three ways of carrying the memory:

  RAW          the whole archive stuffed into every call
  MEKO         Meko retrieval: top hits sent as full text, every call
  MEKO+LEDGER  Meko finds the hits; what travels is their ledger
               anchors, and an entry's full text is fetched once, then
               held by anchor — repeats cost the anchor alone

Four of the twelve questions are follow-ups re-using an earlier lesson —
the normal shape of support work, and where carrying-by-anchor counts.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Lesson:
    key: str        # the distinctive term the question turns on
    title: str
    body: str       # includes one "Fix: ..." sentence
    keywords: tuple # words a correct answer must contain


LESSONS: list[Lesson] = [
    Lesson("breaker", "Model K kettle trips the breaker",
           "A customer reports the Model K kettle tripping the breaker on "
           "first boil, batch C bases only. Fix: replace the base fuse with "
           "the 13A ceramic fuse, part F-13C, and log the batch number.",
           ("13a", "ceramic", "f-13c")),
    Lesson("wifi", "Model K kettle drops Wi-Fi after sleep",
           "Firmware 2.3.1 drops the Wi-Fi radio after sleep. Fix: hold the "
           "power button 8 seconds to force a radio reset; permanent fix "
           "ships in firmware 2.3.2.",
           ("8 seconds", "radio reset")),
    Lesson("refund", "Refund window by channel",
           "Refund window by channel. Fix: apply the channel window from "
           "the order date — 45 days for direct orders, 30 days for retail "
           "partners; past-window refunds need a manager trace, no exceptions.",
           ("45 days", "30 days")),
    Lesson("gasket", "Model T toaster leaks crumbs past the gasket",
           "Crumbs escape under the crumb tray on the Model T toaster. "
           "Fix: fit the silicone gasket G-T2 along the tray rail and "
           "reseat the tray until it clicks twice.",
           ("silicone", "g-t2")),
    Lesson("oscillation", "Model F fan stops oscillating",
           "The Model F fan head stops oscillating after a month of use. "
           "Fix: tighten the clutch knob one quarter turn clockwise and "
           "clear dust from the neck gear.",
           ("clutch knob", "quarter turn")),
    Lesson("dimmer", "Model L lamp flickers on the dimmer",
           "The Model L lamp flickers when dimmed below 30 percent. Fix: "
           "use a trailing-edge dimmer rated 60W or above; leading-edge "
           "dimmers cause the flicker.",
           ("trailing-edge", "60w")),
    Lesson("blade", "Model B blender blade wobbles",
           "A wobble in the Model B blender blade after ice crushing. "
           "Fix: replace the drive socket DS-B7 and check the jar base "
           "for hairline cracks before reuse.",
           ("drive socket", "ds-b7")),
    Lesson("thermostat", "Model H heater overshoots the thermostat",
           "The Model H heater overshoots the set temperature by 4 "
           "degrees. Fix: recalibrate the thermostat offset to minus 4 "
           "in the service menu, code 4417.",
           ("4417", "offset")),
    Lesson("pump", "Model P espresso pump loses pressure",
           "Pressure fades mid-shot on the Model P espresso machine. "
           "Fix: descale the pump line with the citric solution, two "
           "cycles, then replace the inlet filter PF-2.",
           ("citric", "pf-2")),
    Lesson("hinge", "Model D door hinge squeaks and sags",
           "The Model D oven door sags and squeaks at the hinge. Fix: "
           "replace both hinge springs HS-D4 as a pair and torque the "
           "hinge bolts to 6 newton metres.",
           ("hs-d4", "pair")),
    Lesson("sensor", "Model S scale drifts between weighings",
           "The Model S kitchen scale drifts by grams between weighings. "
           "Fix: recalibrate with the 500 gram reference weight on a "
           "level surface, feet unobstructed.",
           ("500 gram", "recalibrate")),
    Lesson("battery", "Model V vacuum battery drains in storage",
           "The Model V vacuum loses charge stored over a month. Fix: "
           "store the battery at 60 percent charge and run one full "
           "cycle every 30 days.",
           ("60 percent", "30 days")),
]

# (question, lesson key) — order is the session's order; follow-ups marked.
QUESTIONS: list[tuple[str, str]] = [
    ("A customer's Model K kettle keeps tripping the breaker. What is the fix?", "breaker"),
    ("The kettle drops wifi after sleep — what should the customer do?", "wifi"),
    ("How long is the refund window for a direct order versus retail?", "refund"),
    ("Crumbs leak past the gasket on a Model T toaster. Fix?", "gasket"),
    ("Another Model K kettle is tripping the breaker — same fix as before?", "breaker"),   # follow-up
    ("Model F fan stopped oscillating. What do we tell them?", "oscillation"),
    ("The Model L lamp flickers on its dimmer. What kind of dimmer fixes it?", "dimmer"),
    ("Second customer today with the kettle breaker problem — the fix?", "breaker"),       # follow-up
    ("Model B blender blade wobbles after ice. What part gets replaced?", "blade"),
    ("Model H heater overshoots the thermostat setting. Service code?", "thermostat"),
    ("The refund question again — direct order window, how many days?", "refund"),          # follow-up
    ("Model P espresso pump loses pressure mid-shot. Fix?", "pump"),
]

LESSON_BY_KEY = {lesson.key: lesson for lesson in LESSONS}


def corpus_text() -> str:
    """The whole archive as one blob — what the RAW arm stuffs."""
    return "\n\n".join(f"{l.title}\n{l.body}" for l in LESSONS)


def anchor_line(index: int, title: str, entry_hash: str) -> str:
    """One anchor as it travels: index, title, short hash. Small on purpose."""
    return f"#{index} {title} [{entry_hash[:12]}]"
