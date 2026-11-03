import requests


def send_welcome_email(email):
    response = requests.post(
        "https://api.mailgun.net/v3/send/",
        data={"to": email, "subject": "Welcome!", "text": "Welcome back!"},
    )
    return response.status_code == 200
