"""
Smart Timetable & Study Planner with Clash Detection
Course: Computational Thinking and Programming (2026CSAE100)

Run:
    python smart_timetable.py

The program stores activities in schedule.csv in the same folder.
It uses only Python standard-library modules.
"""
import csv
from datetime import datetime
from pathlib import Path

DATA_FILE = Path(__file__).with_name("schedule.csv")
REPORT_FILE = Path(__file__).with_name("weekly_report.txt")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ACTIVITY_TYPES = ["class", "lab", "tutorial", "assignment", "study", "personal"]
DAY_START = "08:00"
DAY_END = "18:00"
WORKLOAD_LIMIT = 6.0
FIELDS = ["day", "start", "end", "title", "type"]


def to_minutes(time_text):
    """Validate HH:MM and convert it to minutes after midnight."""
    try:
        parsed = datetime.strptime(time_text, "%H:%M")
    except (TypeError, ValueError):
        raise ValueError("Time must use the 24-hour HH:MM format.")
    if parsed.strftime("%H:%M") != time_text:
        raise ValueError("Enter time exactly as HH:MM, for example 09:05.")
    return parsed.hour * 60 + parsed.minute


def minutes_to_time(minutes):
    """Convert minutes after midnight back to HH:MM."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Activity:
    """One scheduled item. Its interval is [start, end)."""

    def __init__(self, day, start, end, title, activity_type):
        day_match = next((d for d in DAYS if d.lower() == str(day).strip().lower()), None)
        if day_match is None:
            raise ValueError("Choose a valid weekday.")
        start_min = to_minutes(start)
        end_min = to_minutes(end)
        if end_min <= start_min:
            raise ValueError("End time must be later than start time.")
        title = str(title).strip()
        if not title:
            raise ValueError("Activity title cannot be empty.")
        activity_type = str(activity_type).strip().lower()
        if activity_type not in ACTIVITY_TYPES:
            raise ValueError("Type must be one of: " + ", ".join(ACTIVITY_TYPES))
        self.day = day_match
        self.start = minutes_to_time(start_min)
        self.end = minutes_to_time(end_min)
        self.title = title
        self.activity_type = activity_type

    @property
    def start_min(self):
        return to_minutes(self.start)

    @property
    def end_min(self):
        return to_minutes(self.end)

    @property
    def duration(self):
        return (self.end_min - self.start_min) / 60

    def to_row(self):
        return {
            "day": self.day, "start": self.start, "end": self.end,
            "title": self.title, "type": self.activity_type
        }

    def __str__(self):
        return f"{self.day}: {self.title} ({self.start}-{self.end}, {self.activity_type})"


class ScheduleManager:
    """Handles CSV persistence and schedule operations."""

    def __init__(self, filename=DATA_FILE):
        self.filename = Path(filename)
        self.activities = []
        self.load()

    def load(self):
        self.activities = []
        if not self.filename.exists():
            self.save()
            return
        try:
            with self.filename.open("r", newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                if reader.fieldnames is None or not set(FIELDS).issubset(reader.fieldnames):
                    raise ValueError("CSV must contain: " + ", ".join(FIELDS))
                for line_number, row in enumerate(reader, start=2):
                    try:
                        self.activities.append(Activity(
                            row["day"], row["start"], row["end"],
                            row["title"], row["type"]
                        ))
                    except (ValueError, KeyError) as error:
                        print(f"Skipping invalid CSV row {line_number}: {error}")
        except (OSError, csv.Error, ValueError) as error:
            print(f"Could not read schedule file: {error}")
            self.activities = []

    def save(self):
        try:
            with self.filename.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(item.to_row() for item in self.activities)
        except OSError as error:
            print(f"Could not save schedule: {error}")

    def add(self, activity):
        self.activities.append(activity)
        self.save()

    def delete(self, index):
        if index < 0 or index >= len(self.activities):
            raise IndexError("Activity number does not exist.")
        removed = self.activities.pop(index)
        self.save()
        return removed

    def edit(self, index, updated_activity):
        if index < 0 or index >= len(self.activities):
            raise IndexError("Activity number does not exist.")
        self.activities[index] = updated_activity
        self.save()

    def ordered(self, day=None):
        items = [a for a in self.activities if day is None or a.day == day]
        return sorted(items, key=lambda a: (DAYS.index(a.day), a.start_min, a.end_min))


def find_clashes(activities):
    """Return every overlapping pair on the same day; touching endpoints are not clashes."""
    clashes = []
    ordered = sorted(activities, key=lambda a: (DAYS.index(a.day), a.start_min))
    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            first, second = ordered[i], ordered[j]
            if first.day != second.day:
                if DAYS.index(second.day) > DAYS.index(first.day):
                    break
                continue
            if first.start_min < second.end_min and second.start_min < first.end_min:
                clashes.append((first, second))
    return clashes


def find_free_slots(activities, day, window_start=DAY_START, window_end=DAY_END):
    """Find gaps in the requested daily window after merging occupied intervals."""
    start_bound, end_bound = to_minutes(window_start), to_minutes(window_end)
    if end_bound <= start_bound:
        raise ValueError("The free-slot window end must be after its start.")
    intervals = []
    for item in activities:
        if item.day == day:
            start = max(item.start_min, start_bound)
            end = min(item.end_min, end_bound)
            if start < end:
                intervals.append((start, end))
    intervals.sort()
    merged = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    gaps, cursor = [], start_bound
    for start, end in merged:
        if start > cursor:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < end_bound:
        gaps.append((cursor, end_bound))
    return [(minutes_to_time(s), minutes_to_time(e)) for s, e in gaps if e - s >= 30]


def weekly_summary(activities):
    """Return hours by weekday and activity type."""
    day_hours = {day: 0.0 for day in DAYS}
    type_hours = {kind: 0.0 for kind in ACTIVITY_TYPES}
    for item in activities:
        day_hours[item.day] += item.duration
        type_hours[item.activity_type] += item.duration
    total = sum(day_hours.values())
    busiest = max(day_hours, key=day_hours.get) if activities else "None"
    alerts = [day for day, hours in day_hours.items() if hours > WORKLOAD_LIMIT]
    return day_hours, type_hours, total, busiest, alerts


def generate_text_report(activities, filename=REPORT_FILE):
    day_hours, type_hours, total, busiest, alerts = weekly_summary(activities)
    lines = [
        "SMART TIMETABLE & STUDY PLANNER — WEEKLY REPORT",
        "=" * 52,
        f"Total scheduled hours: {total:.2f}",
        f"Busiest day: {busiest}",
        "",
        "HOURS BY DAY:"
    ]
    lines.extend(f"  {day:<12} {hours:>5.2f} h" for day, hours in day_hours.items())
    lines += ["", "HOURS BY ACTIVITY TYPE:"]
    lines.extend(f"  {kind:<12} {hours:>5.2f} h" for kind, hours in type_hours.items())
    lines += ["", "WORKLOAD ALERTS:"]
    lines.append(", ".join(alerts) if alerts else "No day exceeds the 6-hour workload threshold.")
    try:
        Path(filename).write_text("\n".join(lines), encoding="utf-8")
        return "\n".join(lines)
    except OSError as error:
        return f"Could not write report: {error}"


def read_nonempty(prompt):
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("This field cannot be empty.")


def build_activity_from_input():
    day = read_nonempty("Day: ")
    start = read_nonempty("Start time (HH:MM): ")
    end = read_nonempty("End time (HH:MM): ")
    title = read_nonempty("Activity title: ")
    kind = read_nonempty("Type (class/lab/tutorial/assignment/study/personal): ")
    return Activity(day, start, end, title, kind)


def show_activities(manager):
    items = manager.ordered()
    if not items:
        print("No activities saved.")
        return
    for index, item in enumerate(items, start=1):
        print(f"{index}. {item}")


def menu():
    manager = ScheduleManager()
    while True:
        print("\nSMART TIMETABLE & STUDY PLANNER")
        print("1. Add activity")
        print("2. View timetable")
        print("3. Edit activity")
        print("4. Delete activity")
        print("5. Detect clashes")
        print("6. Find free slots")
        print("7. Weekly summary and save TXT report")
        print("8. Exit")
        choice = input("Choose 1-8: ").strip()
        try:
            if choice == "1":
                manager.add(build_activity_from_input())
                print("Activity saved.")
            elif choice == "2":
                show_activities(manager)
            elif choice in ("3", "4"):
                show_activities(manager)
                number = int(input("Activity number: ")) - 1
                if choice == "4":
                    print("Deleted:", manager.delete(number))
                else:
                    manager.edit(number, build_activity_from_input())
                    print("Activity updated.")
            elif choice == "5":
                clashes = find_clashes(manager.activities)
                if not clashes:
                    print("No clashes found.")
                for first, second in clashes:
                    print(f"CLASH on {first.day}: {first.title} ({first.start}-{first.end}) "
                          f"overlaps {second.title} ({second.start}-{second.end})")
            elif choice == "6":
                day = read_nonempty("Day: ")
                day = next((d for d in DAYS if d.lower() == day.lower()), None)
                if day is None:
                    raise ValueError("Choose a valid weekday.")
                for start, end in find_free_slots(manager.activities, day):
                    print(f"{start}-{end}")
            elif choice == "7":
                print(generate_text_report(manager.activities))
                print(f"Report saved to {REPORT_FILE.name}")
            elif choice == "8":
                print("Goodbye.")
                break
            else:
                print("Choose a number from 1 to 8.")
        except (ValueError, IndexError) as error:
            print("Input error:", error)


if __name__ == "__main__":
    menu()
    
