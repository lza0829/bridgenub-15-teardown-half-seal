"""半截拉起：先红。

半截残态只暂存在拆桥票，权威表（桥封印徽、挂缆卸态、拆缆账行）必须全空；
错码固定 拆桥拆交错；邻桥票禁串；成对半截两端相关名禁止复用；
拆桥成账空、账成桥空两袋都要能复现。
"""
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["数据目录"] = str(Path(__file__).resolve().parent / "_testdata")

from app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    from app import seed
    import app.db as dbmod

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "桥纽.db"
    seed.初始化库()
    return TestClient(app)


def _备料(client) -> tuple[str, str]:
    client.post("/演示清台")
    client.post("/演示成对")
    桥号 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    缆号 = client.post("/挂缆入桥", json={"桥号": 桥号}).json()["缆号"]
    return 桥号, 缆号


def _桥批(client, 桥号):
    return next(b for b in client.get("/桥封印批").json() if b["桥号"] == 桥号)


def test_桥半拉起_封印徽与拆缆账皆空(client):
    桥号, 缆号 = _备料(client)
    r = client.post("/拆桥提交", json={
        "拆桥键": "键-桥半-001", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    }).json()
    # 当场红，错码固定
    assert r["ok"] is False
    assert r["错码"] == "拆桥拆交错"
    assert r["票态"] == "封印待"
    # 权威表全空：桥没封印、缆没卸、拆缆账没行
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "开"
    assert 批["拆账行"] == 0
    assert 批["在挂缆"] == 1 and 批["卸缆"] == 0
    assert client.get("/拆缆账").json() == []
    缆 = next(g for g in client.get("/挂缆单").json() if g["缆号"] == 缆号)
    assert 缆["态"] == "挂"
    # 核证未齐 → 核对位漂移，可断言
    核 = client.get("/桥纽核").json()
    assert 核["核对位"] == "漂移"
    assert any("拆桥拆交错" in x for x in 核["问题"])


def test_账半拉起_封印徽与拆缆账皆空(client):
    桥号, 缆号 = _备料(client)
    r = client.post("/拆桥提交", json={
        "拆桥键": "键-账半-001", "桥号": 桥号, "缆号": 缆号,
        "强拆键": "强-账半-001", "注入": "账半",
    }).json()
    assert r["ok"] is False
    assert r["错码"] == "拆桥拆交错"
    assert r["票态"] == "拆账待"
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "开"
    assert 批["拆账行"] == 0
    assert 批["在挂缆"] == 1 and 批["卸缆"] == 0
    assert client.get("/拆缆账").json() == []
    assert client.get("/桥纽核").json()["核对位"] == "漂移"


def test_同窗强拆只成一侧_账成桥空(client):
    """先桥半再强拆：拆缆侧成一半，桥封印仍空，仍红，账仍不落。"""
    桥号, 缆号 = _备料(client)
    client.post("/拆桥提交", json={
        "拆桥键": "键-对撞-001", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    })
    r = client.post("/同窗强拆", json={
        "强拆键": "强-对撞-001", "拆桥键": "键-对撞-001",
    }).json()
    assert r["ok"] is False
    assert r["票态"] == "拆账待"
    assert r["错码"] == "拆桥拆交错"
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "开" and 批["拆账行"] == 0
    assert client.get("/拆缆账").json() == []
    缆 = next(g for g in client.get("/挂缆单").json() if g["缆号"] == 缆号)
    assert 缆["态"] != "卸"


def test_邻桥半截票禁串(client):
    桥号甲, 缆甲 = _备料(client)
    新对 = client.post("/演示成对").json()  # 第二对端，给乙桥挂缆用
    桥乙 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    缆乙 = client.post("/挂缆入桥", json={
        "桥号": 桥乙, "口名": 新对["甲端"],
    }).json()["缆号"]
    client.post("/拆桥提交", json={
        "拆桥键": "键-邻桥-甲", "桥号": 桥号甲, "缆号": 缆甲, "注入": "桥半",
    })
    # 甲桥票用自己的键收口，乙桥不受影响（邻桥票禁串）
    r = client.post("/同窗收口", json={
        "拆桥键": "键-邻桥-甲", "通道": "桥派生账",
    })
    assert r.status_code == 200 and r.json()["ok"] is True
    assert _桥批(client, 桥号甲)["桥态"] == "封"
    assert _桥批(client, 桥乙)["桥态"] == "开"
    # 乙桥另起一票：成对半截两端相关名禁止复用甲票的拆桥键。
    # 同键提交按幂等返回甲票原票（不新建、不串到乙桥）
    r2 = client.post("/拆桥提交", json={
        "拆桥键": "键-邻桥-甲", "桥号": 桥乙, "缆号": 缆乙, "注入": "桥半",
    })
    assert r2.status_code == 200
    assert r2.json()["桥号"] == 桥号甲
    assert len(client.get("/拆桥票").json()) == 1
    # 用乙自己的键可以独立拉起半截，与甲票互不串
    r3 = client.post("/拆桥提交", json={
        "拆桥键": "键-邻桥-乙", "桥号": 桥乙, "缆号": 缆乙, "注入": "桥半",
    }).json()
    assert r3["ok"] is False and r3["桥号"] == 桥乙
    assert len(client.get("/拆桥票").json()) == 2
    assert _桥批(client, 桥号甲)["桥态"] == "封"


def test_连点拆桥幂等_不冒充同窗强拆(client):
    桥号, 缆号 = _备料(client)
    body = {"拆桥键": "键-幂等-001", "桥号": 桥号, "缆号": 缆号, "注入": "桥半"}
    r1 = client.post("/拆桥提交", json=body).json()
    r2 = client.post("/拆桥提交", json=body).json()
    assert r1["票号"] == r2["票号"]
    assert r2["票态"] == "封印待"
    assert client.get("/拆缆账").json() == []
    assert len(client.get("/拆桥票").json()) == 1


def test_半截路径与正常单封印分键(client):
    桥号, 缆号 = _备料(client)
    # 正常单封印一步绿
    ok = client.post("/拆桥提交", json={
        "拆桥键": "键-正常-001", "桥号": 桥号, "缆号": 缆号,
    }).json()
    assert ok["ok"] is True and ok["票态"] == "已收口"
    assert _桥批(client, 桥号)["桥态"] == "封"
    # 同桥已封，再走半截键也不许假拉起
    r = client.post("/拆桥提交", json={
        "拆桥键": "键-半截-001", "桥号": 桥号, "注入": "桥半",
    })
    assert r.status_code == 400


def test_收口通道错配_两侧各成一半当场红(client):
    桥号, 缆号 = _备料(client)
    # 桥半票走账回写桥 → 通道与暂存侧不符，红且不写权威表
    client.post("/拆桥提交", json={
        "拆桥键": "键-错配-001", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    })
    r = client.post("/同窗收口", json={
        "拆桥键": "键-错配-001", "通道": "账回写桥", "强拆键": "强-错配-001",
    }).json()
    assert r["ok"] is False
    assert r["错码"] == "拆桥拆交错"
    assert _桥批(client, 桥号)["桥态"] == "开"
    assert client.get("/拆缆账").json() == []


def test_回滚_双侧都没动_停在执行前水位(client):
    桥号, 缆号 = _备料(client)
    前 = _桥批(client, 桥号)["水位"]
    client.post("/拆桥提交", json={
        "拆桥键": "键-回滚-001", "桥号": 桥号, "缆号": 缆号, "注入": "账半",
        "强拆键": "强-回滚-001",
    })
    r = client.post("/同窗收口", json={
        "拆桥键": "键-回滚-001", "通道": "回滚",
    }).json()
    assert r["ok"] is True and r["票态"] == "已回滚"
    批 = _桥批(client, 桥号)
    assert 批["水位"] == 前
    assert 批["桥态"] == "开" and 批["拆账行"] == 0
    assert client.get("/桥纽核").json()["核对位"] == "通过"
