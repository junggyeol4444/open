"""스팀 게임, 다운로드 끝 알림, 창 배치, 램·CPU 많이 쓰는 프로그램."""
import os
import time

import pytest

from jarvis.app import Jarvis
from jarvis.mind import steam
from jarvis.mind.understand import rule_understand as r

@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


LIBVDF = r'''"libraryfolders"
{
	"0"
	{
		"path"		"%s"
		"label"		""
		"apps"
		{
			"578080"		"1"
		}
	}
	"1"
	{
		"path"		"%s"
	}
}
'''


def _acf(appid, name):
    return f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"Universe"\t\t"1"\n\t"name"\t\t"{name}"\n\t"StateFlags"\t\t"4"\n}}\n'


def make_steam(tmp_path):
    root, lib2 = tmp_path / "Steam", tmp_path / "드라이브 D" / "SteamLibrary"
    (root / "steamapps").mkdir(parents=True)
    (lib2 / "steamapps").mkdir(parents=True)
    esc = lambda p: str(p).replace("\\", "\\\\")
    (root / "steamapps" / "libraryfolders.vdf").write_text(LIBVDF % (esc(root), esc(lib2)), encoding="utf-8")
    (root / "steamapps" / "appmanifest_578080.acf").write_text(_acf(578080, "PUBG: BATTLEGROUNDS"), encoding="utf-8")
    (root / "steamapps" / "appmanifest_228980.acf").write_text(_acf(228980, "Steamworks Common Redistributables"), encoding="utf-8")
    (lib2 / "steamapps" / "appmanifest_1245620.acf").write_text(_acf(1245620, "ELDEN RING"), encoding="utf-8")
    (lib2 / "steamapps" / "appmanifest_1623730.acf").write_text(_acf(1623730, "Palworld"), encoding="utf-8")
    return root


def test_vdf_parser_handles_escapes_comments_and_nesting():
    d = steam.parse_vdf('// 주석\n"a" { "p" "C:\\\\Program Files (x86)\\\\Steam" "b" { "c" "1" } }')
    assert d == {"a": {"p": r"C:\Program Files (x86)\Steam", "b": {"c": "1"}}}


def test_games_across_libraries_skip_tools(tmp_path):
    gs = steam.games(make_steam(tmp_path))
    assert [g["name"] for g in gs] == ["ELDEN RING", "Palworld", "PUBG: BATTLEGROUNDS"]
    assert steam.find(gs, "배그")[0]["appid"] == "578080"
    assert steam.find(gs, "엘든링")[0]["appid"] == "1245620"
    assert steam.find(gs, "elden ring")[0]["appid"] == "1245620"
    assert steam.find(gs, "팰월드")[0]["name"] == "Palworld"
    assert steam.find(gs, "없는게임") == []


def test_steam_routing():
    assert r("스팀에서 배그 켜줘")["args"] == {"op": "run", "name": "배그"}
    assert r("팰월드 스팀으로 켜줘")["args"] == {"op": "run", "name": "팰월드"}
    assert r("스팀 게임 뭐 깔려 있어")["args"] == {"op": "list"}
    assert r("크롬 켜줘")["intent"] == "act"


def test_steam_run_and_list(j, tmp_path):
    th = j.thinker
    th.steam_root = make_steam(tmp_path)
    opened = []
    th.steam_opener = opened.append
    out = j.handle("스팀에서 배그 켜줘")
    assert opened == ["steam://rungameid/578080"] and "PUBG" in out
    out = j.handle("스팀 게임 목록 보여줘")
    assert "3개" in out and "Steamworks" not in out
    out = j.handle("스팀으로 없는게임 실행해줘")
    assert "맞는 스팀 게임이 없어요" in out and len(opened) == 1


def test_download_watch(tmp_path):
    from jarvis.mind.dlwatch import DownloadWatch

    t = [1000.0]
    w = DownloadWatch(clock=lambda: t[0])
    assert "받는 중인 파일이 없어요" in w.start(tmp_path) and not w.active
    part = tmp_path / "방송 영상.mp4.crdownload"
    part.write_bytes(b"x")
    assert "1개(방송 영상.mp4)" in w.start(tmp_path)
    assert w.check() is None
    part.rename(tmp_path / "방송 영상.mp4")
    assert w.check() == "다운로드가 끝났어요: 방송 영상.mp4"
    assert not w.active and w.check() is None
    # 너무 오래 걸리면 그만 기다림
    (tmp_path / "큰파일.zip.part").write_bytes(b"x")
    w.start(tmp_path)
    t[0] += 7 * 3600
    assert "그만뒀어요" in w.check()


def test_download_routing_and_command(j, tmp_path):
    assert r("다운로드 끝나면 알려줘")["intent"] == "downloads"
    assert r("다운로드 알림 꺼줘")["args"] == {"op": "stop"}
    assert r("다운로드 폴더 정리해줘")["intent"] == "organize"
    j.cfg.connect.downloads_dir = str(tmp_path)
    (tmp_path / "a.zip.crdownload").write_bytes(b"x")
    assert "끝나면 알려 드릴게요" in j.handle("다운로드 끝나면 알려줘")
    assert j.dlwatch is not None and j.dlwatch.active
    assert "껐어요" in j.handle("다운로드 알림 꺼줘")


class FakeWins:
    def __init__(self, wins):
        self.wins = wins
        self.placed = []

    def list(self):
        return [tuple(w) for w in self.wins]

    def place(self, hwnd, p):
        self.placed.append((hwnd, p))
        for w in self.wins:
            if w[0] == hwnd:
                w[3] = list(p)
        return True


def test_window_layout_save_restore(j):
    obs = [1, "obs64.exe", "OBS 30", [0, 1, 0, 0, -1, -1, 0, 0, 960, 1080]]
    chrome = [2, "chrome.exe", "치지직 - 스튜디오", [0, 1, 0, 0, -1, -1, 960, 0, 1920, 1080]]
    be = FakeWins([obs, chrome, [3, "explorer.exe", "작업 표시줄", [0, 1, 0, 0, 0, 0, 0, 0, 10, 10]]])
    j.thinker.win_backend = be
    out = j.handle("방송용 창 배치 저장해줘")
    assert "'방송' 창 배치를 저장했어요 (창 2개" in out
    obs[3] = [0, 3, 0, 0, -1, -1, 100, 100, 500, 500]   # OBS 를 최대화·옮김
    out = j.handle("방송용 창 배치로 돌려줘")
    assert be.placed == [(1, [0, 1, 0, 0, -1, -1, 0, 0, 960, 1080])] and "창 1개" in out
    assert "그대로예요" in j.handle("방송용 창 배치로 돌려줘")
    be.wins.remove(chrome)
    assert "안 켜져 있는 프로그램: chrome" in j.handle("방송용 창 배치로 돌려줘")
    assert "방송" in j.handle("창 배치 목록 보여줘")
    assert "배치가 없어요" in j.handle("게임용 창 배치로 돌려줘")


def test_top_processes_merge_same_name():
    from types import SimpleNamespace as NS

    from jarvis.core.system import top_processes

    def p(name, mb, cpu):
        return NS(info={"name": name, "memory_info": NS(rss=mb * 2**20)}, cpu_percent=lambda _=None, c=cpu: c)

    ps = [p("chrome.exe", 900, 5), p("chrome.exe", 800, 5), p("obs64.exe", 600, 30), p("javaw.exe", 3000, 2)]
    out = top_processes("both", procs=ps)
    assert "javaw 2.9GB" in out and "chrome 1.7GB" in out
    assert out.index("javaw") < out.index("chrome") < out.index("obs64")
    assert "CPU 많이 쓰는 프로그램: obs64" in out
    assert r("램 많이 먹는 거 뭐야")["args"] == {"op": "top", "by": "ram"}
    assert r("뭐가 컴퓨터 느리게 해")["args"] == {"op": "top", "by": "both"}
    assert r("뭐가 인터넷 느려")["args"] == {"op": "net"}
