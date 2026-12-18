"""Jinja pages for the ClubMind campus activity lab."""

import re
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..services.lab4_events import (
    find_event, list_events, publish_event, register_signup, signup_counts,
)

lab4_events_bp = Blueprint("lab4_events", __name__, url_prefix="/lab4/events")


@lab4_events_bp.get("")
def index():
    query = request.args.get("q", "").strip()[:80]
    events = list_events()
    if query:
        keyword = query.casefold()
        events = [
            event for event in events
            if keyword in event["title"].casefold() or keyword in event["club"].casefold()
        ]
    return render_template("lab4/index.html", events=events, counts=signup_counts(), query=query)


def get_event_or_404(event_id):
    event = find_event(event_id)
    if event is None:
        abort(404)
    return event


def render_detail(event, student_id="", error=None, status=200):
    taken = signup_counts()[event["id"]]
    remaining = max(0, event["capacity"] - taken)
    return render_template(
        "lab4/detail.html", event=event, student_id=student_id,
        error=error, remaining=remaining,
    ), status


@lab4_events_bp.get("/<event_id>")
def detail(event_id):
    return render_detail(get_event_or_404(event_id))


@lab4_events_bp.route("/new", methods=["GET", "POST"])
def publish():
    if request.method == "GET":
        return render_template("lab4/publish.html", values={}, errors={})

    field_limits = {
        "title": ("活动名称", 80),
        "club": ("社团名称", 60),
        "location": ("活动地点", 100),
        "description": ("活动介绍", 1000),
    }
    fields = (*field_limits, "date", "capacity")
    values = {field: request.form.get(field, "").strip() for field in fields}
    errors = {}
    for field, (label, limit) in field_limits.items():
        if not 1 <= len(values[field]) <= limit:
            errors[field] = f"{label}须填写 1–{limit} 个字符。"
    try:
        event_date = datetime.strptime(values["date"], "%Y-%m-%dT%H:%M")
    except ValueError:
        errors["date"] = "请填写有效的活动日期和时间。"
    try:
        capacity = int(values["capacity"])
        if not 1 <= capacity <= 500:
            raise ValueError
    except ValueError:
        errors["capacity"] = "活动人数须为 1–500 之间的整数。"

    if errors:
        return render_template("lab4/publish.html", values=values, errors=errors), 400

    event = publish_event({
        **values,
        "date": event_date.isoformat(timespec="minutes"),
        "capacity": capacity,
    })
    return redirect(url_for("lab4_events.detail", event_id=event["id"]), code=303)


@lab4_events_bp.post("/<event_id>/signup")
def signup(event_id):
    event = get_event_or_404(event_id)
    student_id = request.form.get("student_id", "").strip()
    if not re.fullmatch(r"[0-9]{11}", student_id):
        return render_detail(event, student_id, "请输入 11 位数字的学号。", 400)

    error = register_signup(event, student_id)
    if error:
        return render_detail(event, student_id, error, 409)
    flash("报名成功。")
    return redirect(url_for("lab4_events.detail", event_id=event_id), code=303)
