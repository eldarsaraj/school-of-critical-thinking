from django.core.mail import EmailMessage
from django.template.loader import render_to_string

from .ics import generate_ics


def send_confirmation_email(registration):
    """Send confirmation email with .ics attachment after registration."""
    session = registration.session
    subject = f"You're registered: Hunter Test Briefing — {session.date_time.strftime('%b %d')}"
    html = render_to_string("events/email_confirmation.html", {
        "registration": registration,
        "session": session,
    })
    email = EmailMessage(
        subject=subject,
        body=html,
        to=[registration.email],
    )
    email.content_subtype = "html"

    ics_content = generate_ics(session)
    email.attach("briefing.ics", ics_content, "text/calendar")

    email.send(fail_silently=True)


def send_followup_email(registration, attachment_path=None, base_url="https://schoolofcriticalthinking.org"):
    """Send post-briefing follow-up email with pilot offer."""
    session = registration.session
    subject = f"Slides + a pilot offer — {session.title}"
    has_attachment = attachment_path is not None
    html = render_to_string("events/email_followup.html", {
        "registration": registration,
        "session": session,
        "base_url": base_url.rstrip("/"),
        "has_attachment": has_attachment,
    })
    email = EmailMessage(
        subject=subject,
        body=html,
        to=[registration.email],
    )
    email.content_subtype = "html"
    if attachment_path:
        email.attach_file(attachment_path)
    email.send(fail_silently=False)


def send_reminder_email(registration, hours_label):
    """Send a reminder email with the Zoom link."""
    import zoneinfo
    session = registration.session
    et = session.date_time.astimezone(zoneinfo.ZoneInfo("America/New_York"))
    date_str = et.strftime("%b %d")
    if hours_label == "30min":
        subject = "Starting soon: Hunter Test Briefing in 30 minutes"
    elif hours_label == "today":
        subject = f"Tonight: Hunter Test Briefing — {date_str}"
    elif hours_label == "early":
        subject = f"This Wednesday: Hunter Test Briefing — {date_str}"
    elif hours_label == "24h":
        subject = f"Tomorrow: Hunter Test Briefing — {date_str}"
    else:
        subject = "Starting soon: Hunter Test Briefing in 1 hour"

    html = render_to_string("events/email_reminder.html", {
        "registration": registration,
        "session": session,
        "hours_label": hours_label,
    })
    email = EmailMessage(
        subject=subject,
        body=html,
        to=[registration.email],
    )
    email.content_subtype = "html"
    email.send(fail_silently=True)
