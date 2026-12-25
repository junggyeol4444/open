"""진짜 서버에 붙여 보는 시험 (리눅스 CI 의 real-servers 작업).

- 메일: Dovecot(IMAP, SSL) + Postfix(SMTP, STARTTLS) — tests/mailserver/setup.sh 로 띄움. 인증서 확인을 켠 채로 붙는다.
- 일정: Radicale(CalDAV)
- 스마트홈: Home Assistant (pip 로 설치, tests/homeassistant 설정의 템플릿 전등·도어락)
- 연결 도구: `jarvis 연결` 을 실제 프로그램으로 실행해 계정을 넣고 '연결 시험'까지
환경 변수가 없으면 건너뛴다.
"""

import json
import os
import subprocess
import sys
import time
import urllib.request

import pytest

from jarvis.app import Jarvis
from jarvis.config import Config

MAIL = os.environ.get("JARVIS_REAL_MAIL") == "1"
HA_URL = os.environ.get("JARVIS_HA_URL", "")
HA_TOKEN = os.environ.get("JARVIS_HA_TOKEN", "")
CERT = "/etc/ssl/certs/jarvis-test.pem"
NOPROXY = {**os.environ, "NO_PROXY": "*", "no_proxy": "*"}


def _home(tmp_path) -> tuple[Config, str]:
    home = tmp_path / "home"
    home.mkdir()
    toml = tmp_path / "jarvis.toml"
    toml.write_text(f'home = "{home.as_posix()}"\n[parts]\nollama_url = "http://127.0.0.1:9"\n', encoding="utf-8")
    c = Config(home=home)
    c.parts.ollama_url = "http://127.0.0.1:9"
    return c, str(toml)


def _wizard(toml: str, answers: list[str]) -> str:
    r = subprocess.run([sys.executable, "-m", "jarvis", "connect", "--config", toml], input="\n".join(answers) + "\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=120, env=NOPROXY)
    return r.stdout + r.stderr


def _chat(toml: str, lines: list[str]) -> str:
    r = subprocess.run([sys.executable, "-m", "jarvis", "--config", toml], input="\n".join(lines + ["/끝"]) + "\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=180, env=NOPROXY)
    return r.stdout + r.stderr


def _maildir(user: str) -> list[str]:
    d = f"/home/{user}/Maildir/new"
    out = []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        with open(os.path.join(d, f), "rb") as fh:
            out.append(fh.read().decode("utf-8", "replace"))
    return out


@pytest.mark.skipif(not MAIL, reason="진짜 메일 서버가 없음 (JARVIS_REAL_MAIL=1)")
def test_real_mail_server_through_wizard_and_chat(tmp_path):
    c, toml = _home(tmp_path)
    out = _wizard(toml, ["1", "6", "jarvistest@jarvis.test", "localhost", "993", "localhost", "587", CERT,
                         "jarvistest", "app-pass-1234", "7", "0"])
    print(out[-600:])
    assert "[O] custom-1: 받은편지함 연결 성공" in out
    before_friend, before_boss = len(_maildir("jarvisfriend")), len(_maildir("boss"))
    chat = _chat(toml, ["새 메일 있어?", "1번 메일 읽어줘",
                        "jarvisfriend@jarvis.test 으로 오늘 회의에 10분 늦는다고 메일 보내줘", "예",
                        "1번 메일에 답장해 자료 보내드릴게요", "예"])
    print(chat[-1500:])
    assert "내일 회의 자료" in chat and "내일 10시까지 자료 부탁해요" in chat
    for _ in range(20):
        if len(_maildir("jarvisfriend")) > before_friend and len(_maildir("boss")) > before_boss:
            break
        time.sleep(0.5)
    sent = _maildir("jarvisfriend")[-1]
    assert "From: jarvistest@jarvis.test" in sent and "10분 늦을 것 같습니다" in sent   # 옮겨 말한 '늦는다고'는 보내기 전에 보여 드리는 대로 바꿔 보냄
    reply = _maildir("boss")[-1]
    assert "In-Reply-To: <first@jarvis.test>" in reply and "자료 보내드릴게요" in reply


@pytest.mark.skipif(not MAIL, reason="진짜 메일 서버가 없음 (JARVIS_REAL_MAIL=1)")
def test_real_mail_rejects_wrong_certificate(tmp_path):
    """직접 만든 인증서를 믿겠다고 하지 않으면 연결을 거부해야 한다 (인증서 확인이 켜져 있음)."""
    c, toml = _home(tmp_path)
    out = _wizard(toml, ["1", "6", "jarvistest@jarvis.test", "localhost", "993", "localhost", "587", "",
                         "jarvistest", "app-pass-1234", "0"])
    assert "CERTIFICATE_VERIFY_FAILED" in out


def test_real_caldav_through_wizard_and_chat(tmp_path):
    pytest.importorskip("radicale")
    pytest.importorskip("caldav")
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    conf = tmp_path / "rad.conf"
    conf.write_text(f"[server]\nhosts = 127.0.0.1:{port}\n[auth]\ntype = none\n[storage]\nfilesystem_folder = {(tmp_path / 'cal').as_posix()}\n",
                    encoding="utf-8")
    p = subprocess.Popen([sys.executable, "-m", "radicale", "--config", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        url = f"http://127.0.0.1:{port}/"
        import caldav

        for _ in range(50):
            try:
                caldav.DAVClient(url=url, username="jg", password="x").principal().make_calendar(name="개인")
                break
            except Exception:
                time.sleep(0.2)
        c, toml = _home(tmp_path)
        out = _wizard(toml, ["2", "3", url, "jg", "x", "7", "0"])
        assert "[O] caldav-1" in out, out[-500:]
        chat = _chat(toml, ["내일 오후 3시 치과 일정 추가해줘", "내일 일정 알려줘", "내일 치과 일정 취소해줘", "예", "내일 일정 알려줘"])
        print(chat[-1200:])
        assert "15:00~16:00 치과" in chat and "'치과' 일정을 지웠어요" in chat and "일정이 없어요" in chat
    finally:
        p.terminate()


@pytest.mark.skipif(not (HA_URL and HA_TOKEN), reason="진짜 Home Assistant 가 없음 (JARVIS_HA_URL, JARVIS_HA_TOKEN)")
def test_real_home_assistant_through_wizard_and_chat(tmp_path):
    def states():
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(HA_URL + "/api/states", headers={"Authorization": f"Bearer {HA_TOKEN}"})
        return {s["entity_id"]: s["state"] for s in json.loads(op.open(req, timeout=10).read())}

    c, toml = _home(tmp_path)
    out = _wizard(toml, ["3", "1", HA_URL, HA_TOKEN, "7", "0"])
    assert "[O] homeassistant-1: 기기" in out, out[-500:]
    chat = _chat(toml, ["집 기기 목록 보여줘", "거실 불 켜줘", "침실 스탠드 켜줘", "현관 도어락 열어줘", "아니오", "거실 불 꺼줘"])
    print(chat[-1500:])
    st = states()
    assert "거실 불" in chat and "현관 도어락" in chat
    lights = {k: v for k, v in st.items() if k.startswith("light.")}
    locks = {k: v for k, v in st.items() if k.startswith("lock.")}
    assert sorted(lights.values()) == ["off", "on"], lights  # 거실 불은 켰다 끔, 침실 스탠드는 켜짐
    assert list(locks.values()) == ["locked"], locks          # 도어락은 '아니오'라서 그대로
    assert "잠금 풀기" in chat
