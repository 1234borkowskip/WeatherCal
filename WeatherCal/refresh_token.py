import requests

APP_KEY = "app-key"
APP_SECRET = "app-secret"
AUTH_CODE = "auth-code"

response = requests.post(
    "https://api.dropbox.com/oauth2/token",
    data={
        "code": AUTH_CODE,
        "grant_type": "authorization_code",
    },
    auth=(APP_KEY, APP_SECRET)
)

print(response.json())

