import requests


def send_welcome_email(email):
    response = requests.post("https://api.example.com/send-email", data={"to": email}, timeout=10)
    return response.status_code == 200
