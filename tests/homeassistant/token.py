"""새 Home Assistant 를 처음 설정(사용자 만들기)하고 접근 토큰을 받는다 (시험용)."""
import json, sys, urllib.request, urllib.parse
base = sys.argv[1].rstrip("/")
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
cid = base + "/"
req = urllib.request.Request(base + "/api/onboarding/users", data=json.dumps(
    {"client_id": cid, "name": "test", "username": "test", "password": "test-pass-1234", "language": "ko"}).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
code = json.loads(op.open(req, timeout=30).read())["auth_code"]
req = urllib.request.Request(base + "/auth/token", data=urllib.parse.urlencode(
    {"grant_type": "authorization_code", "code": code, "client_id": cid}).encode(), method="POST")
print(json.loads(op.open(req, timeout=30).read())["access_token"])
