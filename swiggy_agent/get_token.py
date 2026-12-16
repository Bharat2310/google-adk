import base64, hashlib, secrets, webbrowser, requests
from urllib.parse import urlparse, parse_qs, urlencode

BASE = "https://mcp.swiggy.com/auth"
REDIRECT = "http://localhost/callback"

# 1. Register a client
reg = requests.post(f"{BASE}/register", json={
    "client_name": "food-for-thought-agent",
    "redirect_uris": [REDIRECT],
    "grant_types": ["authorization_code", "refresh_token"],
    "response_types": ["code"],
    "token_endpoint_auth_method": "none",
})
print("Register:", reg.status_code, reg.text)
client_id = reg.json()["client_id"]

# 2. Build the login link (PKCE)
verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(
    hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(16)
url = f"{BASE}/authorize?" + urlencode({
    "response_type": "code", "client_id": client_id,
    "redirect_uri": REDIRECT, "scope": "mcp:tools mcp:resources mcp:prompts",
    "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
})
webbrowser.open(url)
print("\nLog in with your phone number and OTP in the browser.")
print("The page will fail to load at the end. That's expected.")
cb = input("Copy the full URL from the address bar and paste it here:\n> ")

# 3. Swap the code for a token
code = parse_qs(urlparse(cb).query)["code"][0]
tok = requests.post(f"{BASE}/token", data={
    "grant_type": "authorization_code", "code": code,
    "redirect_uri": REDIRECT, "client_id": client_id, "code_verifier": verifier,
})
print("\nToken response:", tok.text)