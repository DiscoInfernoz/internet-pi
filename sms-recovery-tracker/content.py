import random

SCRIPTURE = [
    (
        "Flee from sexual immorality. All other sins a person commits are outside the body, "
        "but whoever sins sexually, sins against their own body.",
        "1 Corinthians 6:18",
    ),
    ("I can do all this through him who gives me strength.", "Philippians 4:13"),
    (
        "Create in me a pure heart, O God, and renew a steadfast spirit within me.",
        "Psalm 51:10",
    ),
    (
        "No temptation has overtaken you except what is common to mankind. And God is faithful; "
        "he will not let you be tempted beyond what you can bear.",
        "1 Corinthians 10:13",
    ),
    (
        "The Lord is my strength and my shield; my heart trusts in him, and he helps me.",
        "Psalm 28:7",
    ),
    (
        "Submit yourselves, then, to God. Resist the devil, and he will flee from you.",
        "James 4:7",
    ),
    (
        "Therefore, if anyone is in Christ, the new creation has come: "
        "The old has gone, the new is here!",
        "2 Corinthians 5:17",
    ),
    (
        "Put on the full armor of God, so that you can take your stand "
        "against the devil's schemes.",
        "Ephesians 6:11",
    ),
    (
        "For God has not given us a spirit of fear, but of power and of love and of a sound mind.",
        "2 Timothy 1:7",
    ),
    ("Blessed are the pure in heart, for they will see God.", "Matthew 5:8"),
    (
        "Whatever is true, whatever is noble, whatever is right, whatever is pure, "
        "whatever is lovely — think about such things.",
        "Philippians 4:8",
    ),
    (
        "Do you not know that your bodies are temples of the Holy Spirit, "
        "who is in you, whom you have received from God?",
        "1 Corinthians 6:19",
    ),
    (
        "How can a young person stay on the path of purity? "
        "By living according to your word.",
        "Psalm 119:9",
    ),
    (
        "Be strong and courageous. Do not be afraid; do not be discouraged, "
        "for the Lord your God will be with you wherever you go.",
        "Joshua 1:9",
    ),
    (
        "Watch and pray so that you will not fall into temptation. "
        "The spirit is willing, but the flesh is weak.",
        "Matthew 26:41",
    ),
    (
        "As far as the east is from the west, so far has he removed our transgressions from us.",
        "Psalm 103:12",
    ),
    (
        "Though he fall, he shall not be cast headlong, "
        "for the Lord upholds his hand.",
        "Psalm 37:24",
    ),
    (
        "For I know the plans I have for you, declares the Lord, plans to prosper you "
        "and not to harm you, plans to give you hope and a future.",
        "Jeremiah 29:11",
    ),
]

QUOTES = [
    ("Every day is a new beginning. Take a deep breath and start again.", None),
    (
        "Strength does not come from winning. Your struggles develop your strength.",
        "Arnold Schwarzenegger",
    ),
    (
        "The chains of habit are too light to be felt until they are too heavy to be broken.",
        "Warren Buffett",
    ),
    (
        "What you do every day matters more than what you do once in a while.",
        "Gretchen Rubin",
    ),
    (
        "Discipline is choosing between what you want now and what you want most.",
        "Abraham Lincoln",
    ),
    ("Character is doing the right thing when nobody's looking.", "J.C. Watts"),
    (
        "You have power over your mind, not outside events. "
        "Realize this, and you will find strength.",
        "Marcus Aurelius",
    ),
    (
        "Hardships often prepare ordinary people for an extraordinary destiny.",
        "C.S. Lewis",
    ),
    (
        "We are what we repeatedly do. Excellence, then, is not an act, but a habit.",
        "Aristotle",
    ),
    ("The secret of getting ahead is getting started.", "Mark Twain"),
    (
        "It does not matter how slowly you go as long as you do not stop.",
        "Confucius",
    ),
    ("Fall seven times, stand up eight.", "Japanese Proverb"),
    (
        "The greatest glory in living lies not in never falling, "
        "but in rising every time we fall.",
        "Nelson Mandela",
    ),
    ("One day at a time. That's all you have to do.", None),
    ("Your future self is counting on the choices you make today.", None),
    ("Every moment of resistance to temptation is a victory.", "Frederick William Faber"),
    (
        "You don't have to be perfect to start again. You just have to start.",
        None,
    ),
]


def get_daily_content():
    pool = SCRIPTURE + QUOTES
    text, source = random.choice(pool)
    if source:
        return f'"{text}"\n— {source}'
    return f'"{text}"'


def get_morning_message():
    return f"Good morning! Here's a word for today:\n\n{get_daily_content()}"


def streak_bar(days, goal=90):
    filled = min(int(days / goal * 12), 12)
    empty = max(0, 12 - filled - 1)
    arrow = ">" if filled < 12 else "="
    return "[" + "=" * filled + arrow + " " * empty + "]"


def status_message(streak_days, streak_start, longest_streak, goal=90):
    pct = min(int(streak_days / goal * 100), 100)
    bar = streak_bar(streak_days, goal)
    lines = [
        "=== RECOVERY TRACKER ===",
        f"Streak: {streak_days} day{'s' if streak_days != 1 else ''} clean",
        f"Started: {streak_start or 'Not started'}",
        f"Goal: {goal} days",
        f"{bar} {pct}%",
        f"Best: {longest_streak} days",
    ]
    if streak_days >= goal:
        lines.append("You reached your goal! Keep going!")
    elif streak_days >= goal * 0.75:
        lines.append("Almost there — don't stop now!")
    elif streak_days >= goal * 0.5:
        lines.append("Halfway there! You're doing great.")
    elif streak_days >= 30:
        lines.append("One month strong! Keep pressing on.")
    elif streak_days >= 7:
        lines.append("One week down. Stay the course.")
    else:
        lines.append("Every day matters. Keep going!")
    return "\n".join(lines)


def checkin_prompt():
    return (
        "Evening check-in: Did you stay clean today?\n"
        "Reply YES to log a clean day, or NO if you struggled.\n"
        "Either way, tomorrow is a new chance."
    )


def yes_response(streak_days):
    options = [
        f"Day {streak_days} complete! You're building something real.",
        f"Clean day logged. That's {streak_days} day{'s' if streak_days != 1 else ''} strong!",
        f"Marked. {streak_days} day{'s' if streak_days != 1 else ''} and counting.",
        f"Day {streak_days} in the books. Every day of freedom matters.",
    ]
    return random.choice(options)


def no_response():
    options = [
        (
            "Thank you for being honest. Your streak has been reset.\n\n"
            "Grace is real. Tomorrow you start again — not from zero, "
            "but with experience. You know you can do this."
        ),
        (
            "It takes courage to be honest. Streak reset.\n\n"
            "A setback is not the end of the story. Rest tonight "
            "and begin again tomorrow. You are worth fighting for."
        ),
        (
            "Honesty takes strength. Streak reset.\n\n"
            '"Though he fall, he shall not be cast headlong, '
            'for the Lord upholds his hand." — Psalm 37:24\n\n'
            "Tomorrow is day 1. Get back up."
        ),
    ]
    return random.choice(options)


def welcome_message():
    return (
        "Welcome to Recovery Tracker!\n\n"
        "Your journey starts today. You'll receive a morning "
        "encouragement and an evening check-in each day.\n\n"
        "Commands: STATUS | HELP | STOP\n\n"
        "You've got this. One day at a time."
    )


def rejoin_message():
    return (
        "Welcome back! Your account has been reactivated.\n"
        "Your streak begins fresh today.\n"
        "Type STATUS to see your progress."
    )
