#!/usr/bin/env python3

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

STATE_PATH = os.path.expanduser("~/.swiftbar/ponto_state.json")
WORK_LIMIT = timedelta(hours=10)
WORK_EXPECTED = timedelta(hours=8)
MAX_IN_DURATION = timedelta(hours=6)
MIN_BREAK = timedelta(hours=1)


def now_local():
    return datetime.now().astimezone()


def today_key():
    return now_local().date().isoformat()


def load_state():
    if not os.path.exists(STATE_PATH):
        return {"days": {}}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {"days": {}}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)


def parse_ts(value):
    return datetime.fromisoformat(value)


def format_time(value):
    return value.strftime("%H:%M")


def format_duration(delta):
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        total_seconds = 0
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    return f"{hours}h {minutes:02d}m"


def format_hhmm(delta):
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        total_seconds = 0
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    return f"{hours:02d}:{minutes:02d}"


def send_notification(title, message):
    subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            f'display notification "{message}" with title "{title}"',
        ],
        check=False,
    )


def day_state(state):
    days = state.setdefault("days", {})
    return days.setdefault(today_key(), {"events": [], "message": ""})


def get_events(day):
    return day.get("events", [])


def get_last_event(events):
    if not events:
        return None
    return events[-1]


def total_worked(events):
    total = timedelta()
    last_in = None
    for event in events:
        if event["type"] == "in":
            last_in = parse_ts(event["timestamp"])
        elif event["type"] == "out" and last_in:
            total += parse_ts(event["timestamp"]) - last_in
            last_in = None
    return total


def current_session_start(events):
    if not events or events[-1]["type"] != "in":
        return None
    idx = len(events) - 1
    session_start = parse_ts(events[idx]["timestamp"])
    current_in = session_start
    while idx >= 2:
        prev_out = events[idx - 1]
        prev_in = events[idx - 2]
        if prev_out["type"] != "out" or prev_in["type"] != "in":
            break
        gap = current_in - parse_ts(prev_out["timestamp"])
        if gap >= MIN_BREAK:
            break
        session_start = parse_ts(prev_in["timestamp"])
        current_in = session_start
        idx -= 2
    return session_start


def register_event(event_type):
    state = load_state()
    day = day_state(state)
    events = get_events(day)
    last_event = get_last_event(events)
    current = now_local()
    total = total_worked(events)

    def fail(message):
        day["message"] = f"Error: {message}"
        save_state(state)
        return

    if event_type == "in":
        if last_event and last_event["type"] == "in":
            return fail("already IN")
        if last_event and last_event["type"] == "out":
            last_out = parse_ts(last_event["timestamp"])
            if current - last_out < MIN_BREAK:
                next_in = last_out + MIN_BREAK
                return fail(f"wait until {format_time(next_in)}")
        if total >= WORK_LIMIT:
            return fail("daily limit reached")
        events.append({"type": "in", "timestamp": current.isoformat()})
        day["message"] = f"IN registered at {format_time(current)}"
        save_state(state)
        return

    if event_type == "out":
        if not last_event or last_event["type"] != "in":
            return fail("no active IN")
        last_in = parse_ts(last_event["timestamp"])
        session_start = current_session_start(events) or last_in
        if current - session_start > MAX_IN_DURATION:
            return fail("OUT is late (over 6h)")
        projected = total + (current - last_in)
        if projected > WORK_LIMIT:
            return fail("would exceed 10h total")
        events.append({"type": "out", "timestamp": current.isoformat()})
        day["message"] = f"OUT registered at {format_time(current)}"
        save_state(state)
        return


def print_menu():
    state = load_state()
    day = day_state(state)
    events = get_events(day)
    last_event = get_last_event(events)
    total = total_worked(events)
    current = now_local()

    status = "Resting"
    in_progress = False
    last_in = None

    if last_event and last_event["type"] == "in":
        last_in = parse_ts(last_event["timestamp"])
        session_start = current_session_start(events) or last_in
        in_progress = True
        worked_now = total + (current - last_in)
        max_in_deadline = session_start + MAX_IN_DURATION
        daily_deadline = last_in + WORK_LIMIT - total
        deadline = min(max_in_deadline, daily_deadline)
        status = (
            f"Working {format_hhmm(worked_now)} deadline {format_time(deadline)}"
        )
    elif last_event and last_event["type"] == "out":
        status = f"Resting {format_hhmm(total)}"

    print(f"{status}")
    print("---")

    script_path = os.path.abspath(__file__)
    print(
        "Register IN | bash=/usr/bin/env param1=python3 "
        f"param2={script_path} param3=--action param4=in "
        "terminal=false refresh=true"
    )
    print(
        "Register OUT | bash=/usr/bin/env param1=python3 "
        f"param2={script_path} param3=--action param4=out "
        "terminal=false refresh=true"
    )
    print("---")

    if events:
        last_label = "IN" if last_event["type"] == "in" else "OUT"
        last_time = format_time(parse_ts(last_event["timestamp"]))
        print(f"Last: {last_label} at {last_time}")
    else:
        print("Last: none")

    print(f"Total today: {format_duration(total)}")

    if in_progress and last_in:
        projected = total + (current - last_in)
        session_start = current_session_start(events) or last_in
        max_in_deadline = session_start + MAX_IN_DURATION
        daily_deadline = last_in + WORK_LIMIT - total
        deadline = min(max_in_deadline, daily_deadline)
        remaining = WORK_EXPECTED - projected
        notify_window = timedelta(minutes=10)
        time_to_deadline = deadline - current
        last_notified = day.get("last_notify_deadline")
        should_notify = (
            time_to_deadline <= notify_window
            and time_to_deadline >= timedelta()
            and last_notified != deadline.isoformat()
        )
        if should_notify:
            send_notification(
                "Ponto",
                f"Mandatory OUT in {format_duration(time_to_deadline)} "
                f"(by {format_time(deadline)})",
            )
            day["last_notify_deadline"] = deadline.isoformat()
            save_state(state)
        print(f"OUT by: {format_time(deadline)}")
        print(f"Projected total if OUT now: {format_duration(projected)}")
        print(f"Remaining until 8h: {format_duration(remaining)}")
    elif last_event and last_event["type"] == "out":
        last_out = parse_ts(last_event["timestamp"])
        next_in = last_out + MIN_BREAK
        remaining = WORK_LIMIT - total
        print(f"Next IN at: {format_time(next_in)}")
        print(f"Remaining until 8h: {format_duration(remaining)}")
    else:
        remaining = WORK_LIMIT - total
        print(f"Remaining until 8h: {format_duration(remaining)}")

    message = day.get("message")
    if message:
        print("---")
        print(message)


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--action":
        register_event(sys.argv[2])
        return
    print_menu()


if __name__ == "__main__":
    main()
