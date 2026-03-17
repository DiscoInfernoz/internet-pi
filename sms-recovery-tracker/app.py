import logging
import os
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from flask import Flask, request
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse

import content
import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__)

TWILIO_SID = os.environ["TWILIO_ACCOUNT_SID"]
TWILIO_TOKEN = os.environ["TWILIO_AUTH_TOKEN"]
TWILIO_NUMBER = os.environ["TWILIO_PHONE_NUMBER"]
TIMEZONE = os.environ.get("TIMEZONE", "America/Chicago")
MORNING_HOUR = int(os.environ.get("MORNING_HOUR", 8))
CHECKIN_HOUR = int(os.environ.get("CHECKIN_HOUR", 21))
STREAK_GOAL = int(os.environ.get("STREAK_GOAL", 90))

twilio_client = Client(TWILIO_SID, TWILIO_TOKEN)


def send_sms(to, body):
    try:
        twilio_client.messages.create(to=to, from_=TWILIO_NUMBER, body=body)
        logger.info("Sent SMS to %s***", to[:6])
    except Exception as e:
        logger.error("Failed to send SMS to %s***: %s", to[:6], e)


def twiml_reply(text):
    resp = MessagingResponse()
    resp.message(text)
    return str(resp)


# ---------------------------------------------------------------------------
# Inbound SMS webhook
# ---------------------------------------------------------------------------

@app.route("/sms", methods=["POST"])
def handle_sms():
    from_number = request.form.get("From", "").strip()
    body = request.form.get("Body", "").strip().upper()
    logger.info("Received '%s' from %s***", body, from_number[:6])

    # Allow JOIN before checking registration
    if body == "JOIN":
        is_new = db.register_user(from_number)
        if is_new:
            return twiml_reply(content.welcome_message())
        return twiml_reply(content.rejoin_message())

    user = db.get_user(from_number)
    if not user or not user["is_active"]:
        return twiml_reply(
            "You're not registered. Reply JOIN to start tracking your recovery journey."
        )

    if body == "STATUS":
        streak_days = db.get_current_streak(user["streak_start"])
        longest = max(user["longest_streak"] or 0, streak_days)
        msg = content.status_message(streak_days, user["streak_start"], longest, STREAK_GOAL)
        return twiml_reply(msg)

    if body == "STOP":
        db.deactivate_user(from_number)
        return twiml_reply(
            "You've been unsubscribed from Recovery Tracker. "
            "Reply JOIN anytime to start again. Take care of yourself."
        )

    if body == "HELP":
        return twiml_reply(
            "Recovery Tracker commands:\n"
            "JOIN   - register or reactivate\n"
            "STATUS - view your streak\n"
            "STOP   - unsubscribe\n"
            "HELP   - show this message\n\n"
            "Reply YES or NO to your evening check-in to log each day."
        )

    if body in ("YES", "Y"):
        if db.has_pending_checkin(user["id"]):
            db.log_checkin(user["id"], is_clean=True)
            streak_days = db.get_current_streak(user["streak_start"])
            return twiml_reply(content.yes_response(streak_days))
        streak_days = db.get_current_streak(user["streak_start"])
        return twiml_reply(
            f"No pending check-in for today.\n"
            f"Current streak: {streak_days} day{'s' if streak_days != 1 else ''}.\n"
            f"Your evening check-in will arrive tonight."
        )

    if body in ("NO", "N"):
        if db.has_pending_checkin(user["id"]):
            db.log_checkin(user["id"], is_clean=False)
            db.reset_streak(user["id"])
            return twiml_reply(content.no_response())
        return twiml_reply(
            "No pending check-in for today. "
            "Respond to tonight's check-in to log your day."
        )

    return twiml_reply(
        "Unrecognized command. Reply HELP for a list of commands."
    )


# ---------------------------------------------------------------------------
# Scheduled jobs
# ---------------------------------------------------------------------------

def send_morning_messages():
    logger.info("Sending morning messages...")
    users = db.get_all_active_users()
    msg = content.get_morning_message()
    for user in users:
        send_sms(user["phone"], msg)
    logger.info("Morning messages sent to %d user(s).", len(users))


def send_evening_checkins():
    logger.info("Sending evening check-ins...")
    users = db.get_all_active_users()
    msg = content.checkin_prompt()
    today = date.today().isoformat()
    for user in users:
        send_sms(user["phone"], msg)
        db.mark_checkin_prompted(user["id"], today)
    logger.info("Evening check-ins sent to %d user(s).", len(users))


def setup_scheduler():
    scheduler = BackgroundScheduler(timezone=TIMEZONE)
    scheduler.add_job(
        send_morning_messages,
        CronTrigger(hour=MORNING_HOUR, minute=0, timezone=TIMEZONE),
    )
    scheduler.add_job(
        send_evening_checkins,
        CronTrigger(hour=CHECKIN_HOUR, minute=0, timezone=TIMEZONE),
    )
    scheduler.start()
    logger.info(
        "Scheduler started. Morning: %02d:00, Check-in: %02d:00 (%s)",
        MORNING_HOUR,
        CHECKIN_HOUR,
        TIMEZONE,
    )
    return scheduler


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    db.init_db()
    setup_scheduler()
    app.run(host="0.0.0.0", port=5000, debug=False)
