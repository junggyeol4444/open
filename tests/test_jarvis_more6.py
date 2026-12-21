"""마크 서버 RCON, 방송 요약, 세로 쇼츠, 채팅 질문 답 초안."""

import os
import shutil
import socket
import struct
import subprocess
import threading
import time
from collections import deque
from datetime import datetime, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


class FakeMcServer:
    """wiki.vg RCON 규격대로 답하는 작은 서버."""

    def __init__(self, password="pw", big=False):
        self.password, self.big, self.got = password, big, []
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def send(self, c, rid, kind, body):
        data = body.encode("utf-8")
        rest = struct.pack("<ii", rid, kind) + data + b"\x00\x00"
        c.sendall(struct.pack("<i", len(rest)) + rest)

    def serve(self):
        from jarvis.remote.rcon import read_packet

        c, _ = self.sock.accept()
        try:
            while True:
                rid, kind, body = read_packet(c)
                self.got.append((kind, body))
                if kind == 3:
                    self.send(c, rid if body == self.password else -1, 2, "")
                elif body == "list":
                    self.send(c, rid, 0, "There are 2 of a max of 20 players online: §aSteve, Alex")
                elif body == "big":
                    self.send(c, rid, 0, "a" * 4096)
                    self.send(c, rid, 0, "끝")
                elif body == "tps":
                    self.send(c, rid, 0, "Unknown or incomplete command")
                else:
                    self.send(c, rid, 0, f"done {body}")
        except Exception:
            pass


def test_rcon_protocol():
    from jarvis.remote.rcon import Rcon, RconError, is_read_only, pack, strip_colors

    assert pack(1, 3, "pw") == struct.pack("<iii", 12, 1, 3) + b"pw\x00\x00"
    srv = FakeMcServer()
    r = Rcon("127.0.0.1", srv.port, "pw")
    assert strip_colors(r.command("/list")).endswith("Steve, Alex")
    assert r.command("big") == "a" * 4096 + "끝"     # 4096 바이트로 나뉘어 온 응답 잇기
    r.close()
    bad = FakeMcServer()
    with pytest.raises(RconError):
        Rcon("127.0.0.1", bad.port, "틀림").open()
    assert is_read_only("list") and is_read_only("/gamerule keepInventory")
    assert not is_read_only("gamerule keepInventory true") and not is_read_only("stop") and not is_read_only("op Steve")


def test_minecraft_asks_before_changing(cfg):
    from jarvis.connect.secrets import SecretStore

    srv = FakeMcServer()
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    cfg.connect.mc_port = srv.port
    out = j.handle("마크 서버 접속자 누구야")   # RCON 비밀번호가 없으면 접속 포트로 봄 (시험엔 서버가 없음)
    assert "연결이 안 돼요" in out and "RCON 비밀번호가 없어서" in out
    SecretStore(cfg.data_dir).set("mc:rcon", "pw")
    out = j.handle("마크 서버 상태 어때")
    assert "켜져 있어요" in out and "Steve" in out and "Unknown" not in out
    j.close()
    srv2 = FakeMcServer()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    cfg.connect.mc_port = srv2.port
    out = j.handle("마크 서버에 /stop 보내줘")
    assert "보내지 않았어요" in out and "/stop" in asked[-1]
    assert all(b != "stop" for _, b in srv2.got)
    j.close()


def test_stream_report_numbers(cfg):
    from jarvis.mind.streamreport import report_text, stream_numbers

    j = Jarvis(cfg, register_parts=False)
    now = time.time()
    start = now - 3 * 3600 - 600

    class C:
        recent = deque([{"nick": "a", "text": "방송 몇시까지 해요?", "t": now - 100},
                        {"nick": "b", "text": "몇시까지 방송해요?", "t": now - 50},
                        {"nick": "a", "text": "ㅋㅋ", "t": now - 40},
                        {"nick": "z", "text": "어제 채팅", "t": start - 1000}])
        donations = deque([{"nick": "큰손", "amount": 10000, "t": now - 30}, {"nick": "b", "amount": 1000, "t": now - 20}])

    class Y:
        recent = deque([{"nick": "yt", "text": "hi", "t": now - 10}])
        superchats = deque([{"nick": "yt", "amount": "₩5,000", "t": now - 5}])

    j.chzzk, j.youtube = C(), Y()
    n = stream_numbers(j, start, now)
    assert n["chzzk_chats"] == 3 and n["youtube_chats"] == 1 and n["chatters"] == 3
    assert n["donation_total"] == 11000 and n["superchat_count"] == 1
    t = report_text(n)
    assert "3시간 10분" in t and "11,000원" in t and "큰손님 10,000원" in t and "몇시까지" in t
    assert "아직 요약한 방송이 없어요" in j.handle("방송 요약해줘")
    j.close()


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg 없음")
def test_vertical_shorts_with_real_ffmpeg(tmp_path):
    from jarvis.mind.clips import make_clips

    rec = tmp_path / "rec"
    rec.mkdir()
    src = rec / "녹화.mkv"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10",
                    "-f", "lavfi", "-i", "sine=frequency=440", "-t", "60", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", str(src)], check=True)
    st = src.stat()
    born = datetime.fromtimestamp(getattr(st, "st_birthtime", None) or st.st_ctime)
    at = born + timedelta(seconds=40)
    os.utime(src, (at.timestamp() + 60, at.timestamp() + 60))
    day = tmp_path / f"{at:%Y-%m-%d}.txt"
    day.write_text(f"{at:%H:%M:%S} | 녹화 00:00:40 | 쇼츠\n", encoding="utf-8")
    r = make_clips(day, rec, before=10, after=5, exe="ffmpeg", vertical=True)
    assert len(r["made"]) == 1 and r["made"][0].endswith("쇼츠 세로.mp4"), r
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", r["made"][0]], capture_output=True, text=True)
    assert probe.stdout.strip() == "1080,1920"


class AnswerLang(Part):
    kind = Kind.LANGUAGE
    name = "answers"
    needs = Needs(1, 0)
    seen = {}

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        AnswerLang.seen = {"text": text, "context": context}
        return "1. 오늘은 밤 11시까지 해요"


def test_viewer_question_answers(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(AnswerLang(None))
    j.memory.remember_fact("방송은 보통 밤 11시까지 한다")

    class C:
        recent = deque([{"nick": "a", "text": "방송 몇시까지 해요?", "t": 0}, {"nick": "b", "text": "몇시까지 방송해요?", "t": 0}])
        donations = deque()

    j.chzzk = C()
    out = j.handle("시청자 질문에 답 만들어줘")
    assert "보내지는 않았어요" in out and "밤 11시" in out
    assert "지어내지 말고" in AnswerLang.seen["text"] and "밤 11시까지 한다" in AnswerLang.seen["context"]
    j.close()
