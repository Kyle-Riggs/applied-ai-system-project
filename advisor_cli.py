"""Command-line front end for the Care Advisor.

Usage: python advisor_cli.py "I just adopted a 10-week-old puppy"
Optional: --busy HH:MM adds an existing task at that time to show conflict handling.
"""

import argparse

from advisor import advise
from pawpal_system import Owner, Pet, Scheduler, Task


def main() -> None:
    parser = argparse.ArgumentParser(description="PawPal+ Care Advisor")
    parser.add_argument("query", help="describe your pet or what you need")
    parser.add_argument("--busy", metavar="HH:MM", help="pretend a task already exists at this time")
    args = parser.parse_args()

    pet = Pet("Buddy", "pet", [Task("Existing task", args.busy)] if args.busy else [])
    result = advise(args.query, Scheduler(Owner("You", [pet])))

    print(f"Request: {args.query}")
    if result.sources:
        print("Retrieved: " + ", ".join(f"{s.source_id} ({s.score:.0f})" for s in result.sources))
    for s in result.suggestions:
        print(f"  {s.time}  {s.description} ({s.duration_minutes} min, {s.priority}, {s.frequency})"
              f"  source={s.source_id}  confidence={s.confidence:.0%}")
        for w in s.warnings:
            print(f"        WARNING: {w}")
    if result.rejected:
        print(f"Blocked by validation: {result.rejected}")
    if result.message:
        print(f"Message: {result.message}")


if __name__ == "__main__":
    main()
