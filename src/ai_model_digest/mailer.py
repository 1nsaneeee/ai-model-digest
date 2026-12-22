from email.message import EmailMessage
import os
import smtplib
import ssl


def send(subject, plain, html):
    message = EmailMessage()
    message["From"] = os.environ["GMAIL_ADDRESS"]
    message["To"] = os.environ["RECIPIENT_EMAIL"]
    password = os.environ["GMAIL_APP_PASSWORD"]
    message["Subject"] = subject
    message.set_content(plain)
    message.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["GMAIL_ADDRESS"], password)
        if smtp.send_message(message):
            raise smtplib.SMTPException("recipient refused")
