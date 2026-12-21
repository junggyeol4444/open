"""루틴, 프로젝트 백업, 오늘 활동 요약."""

import time
import zipfile
from datetime import datetime

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


class SceneObs(Part):
    kind = Kind.STREAM
    name = "scene-obs"
    needs = Needs()
    scenes = []

    def _call(self, op="status", name="", **kw):
        if op == "scene":
            SceneObs.scenes.append(name)
            return {"scene": name}
        if op == "status":
            return {"streaming": False, "scene": "대기 화면", "recording": False}
        if op == "mics":
            return {"mics": []}
        return {}


def test_routine_create_run_list_remove(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(SceneObs(None))
    cfg.connect.record_dir = str(cfg.data_dir)
    out = j.handle("방송 시작 루틴 만들어줘: OBS 장면 대기 화면으로 바꾸고, 방송 준비 점검해줘")
    assert "2단계" in out and "OBS 장면 대기 화면으로 바꿔줘" in out
    out = j.handle("방송 시작 루틴 실행해줘")
    assert "루틴 2단계를 차례로" in out and SceneObs.scenes == ["대기 화면"] and "방송 준비 점검이에요" in out
    assert "방송 시작: OBS" in j.handle("루틴 목록 보여줘")
    assert "뺐어요" in j.handle("방송 시작 루틴 지워줘")
    assert "없어요" in j.handle("방송 시작 루틴 실행해줘")
    j.close()


def test_routine_steps_still_ask(cfg):
    """루틴 안의 단계도 원래 확인을 그대로 거침 (다운로드 정리는 묻고, 아니라고 하면 멈춤)."""
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    dl = cfg.data_dir / "dl"
    dl.mkdir(parents=True)
    (dl / "a.png").write_bytes(b"x")
    import os

    os.utime(dl / "a.png", (time.time() - 3600,) * 2)
    j.thinker.downloads_folder = str(dl)
    j.handle("정리 루틴 만들어줘: 다운로드 폴더 정리해줘, 오늘 하루 정리해줘")
    out = j.handle("정리 루틴 실행해줘")
    assert asked and "옮기지 않았어요" in out and "하지 않았어요" in out and (dl / "a.png").exists()
    j.close()


def test_project_backup(cfg, tmp_path):
    proj = tmp_path / "TowerCore"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "Main.java").write_text("class Main {}")
    (proj / "build" / "libs").mkdir(parents=True)
    (proj / "build" / "libs" / "big.jar").write_bytes(b"x" * 1000)
    j = Jarvis(cfg, register_parts=False)
    out = j.handle(f"{proj} 백업해줘")
    assert "백업했어요" in out and "파일 1개" in out
    z = next((cfg.data_dir / "project_backups").glob("TowerCore *.zip"))
    names = zipfile.ZipFile(z).namelist()
    assert "TowerCore/src/Main.java" in names and not any("build" in n for n in names)
    assert (proj / "build" / "libs" / "big.jar").exists()
    j.close()


def test_activity_summary(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert "없어요" in j.handle("오늘 내가 뭐 했어")
    now = time.time()
    day0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if now - day0 < 7200:   # 자정 직후면 시험이 맞지 않으니 건너뜀
        j.close()
        return
    for dt, proc, desc in ((7200, "obs64.exe", ""), (5400, "javaw.exe", "마인크래프트를 하고 있음"), (600, "msedge.exe", "")):
        eid = j.memory.add("activity", f"{proc}: x", meta={"process": proc, "title": "x", "desc": desc})
        j.memory.db.execute("UPDATE episodes SET t=? WHERE id=?", (now - dt, eid))
    j.memory.db.commit()
    out = j.handle("오늘 내가 뭐 했어")
    assert "obs64.exe: 30분" in out and "javaw.exe: 30분" in out and "msedge.exe: 10분" in out and "마인크래프트" in out, out
    j.close()
