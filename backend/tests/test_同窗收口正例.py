"""同窗收口正例：后绿。

合法终态只有两种：双侧都没动（回滚），或桥封印与挂缆卸态同向、
强拆若发生必落拆缆账。收口只走 桥派生账 / 账回写桥 两条权威通道。
页上桥封印徽跟拆缆账行数同源（桥封印批）。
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


def _备料(client, 忙: bool = False):
    client.post("/演示清台")
    client.post("/演示成对")
    桥号 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    缆号 = client.post("/挂缆入桥", json={"桥号": 桥号}).json()["缆号"]
    if 忙:
        client.post("/占忙点", json={"缆号": 缆号})
    return 桥号, 缆号


def _桥批(client, 桥号):
    return next(b for b in client.get("/桥封印批").json() if b["桥号"] == 桥号)


def test_正常单封印_封卸同向无账(client):
    桥号, 缆号 = _备料(client)
    r = client.post("/拆桥提交", json={
        "拆桥键": "键-正-单封", "桥号": 桥号, "缆号": 缆号,
    }).json()
    assert r["ok"] is True and r["票态"] == "已收口"
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "封"
    assert 批["水位"] == 1
    assert 批["在挂缆"] == 0 and 批["卸缆"] == 1
    assert 批["拆账行"] == 0  # 无强拆不落账
    缆 = next(g for g in client.get("/挂缆单").json() if g["缆号"] == 缆号)
    assert 缆["态"] == "卸"
    assert client.get("/桥纽核").json()["核对位"] == "通过"


def test_桥派生账通道_桥半后收口绿(client):
    桥号, 缆号 = _备料(client)
    半 = client.post("/拆桥提交", json={
        "拆桥键": "键-正-桥派生", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    }).json()
    assert 半["ok"] is False
    r = client.post("/同窗收口", json={
        "拆桥键": "键-正-桥派生", "通道": "桥派生账",
    }).json()
    assert r["ok"] is True and r["票态"] == "已收口"
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "封" and 批["卸缆"] == 1 and 批["拆账行"] == 0
    assert client.get("/桥纽核").json()["核对位"] == "通过"


def test_账回写桥通道_强拆必落账_徽与账行同源(client):
    桥号, 缆号 = _备料(client, 忙=True)
    client.post("/拆桥提交", json={
        "拆桥键": "键-正-账回写", "桥号": 桥号, "缆号": 缆号,
        "强拆键": "强-正-账回写", "注入": "账半",
    })
    r = client.post("/同窗收口", json={
        "拆桥键": "键-正-账回写", "通道": "账回写桥",
        "强拆键": "强-正-账回写",
    }).json()
    assert r["ok"] is True and r["票态"] == "已收口"
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "封" and 批["卸缆"] == 1
    # 强拆发生 → 拆缆账必落一行，且与封印徽同源同批
    assert 批["拆账行"] == 1
    账 = client.get("/拆缆账").json()
    assert len(账) == 1 and 账[0]["缆号"] == 缆号
    assert client.get("/桥纽核").json()["核对位"] == "通过"


def test_桥半加强拆同窗_账回写桥收口带账(client):
    """桥半暂存 → 强拆切入（票转拆账待）→ 账回写桥通道收口：强拆已发生，账须落。"""
    桥号, 缆号 = _备料(client, 忙=True)
    client.post("/拆桥提交", json={
        "拆桥键": "键-正-同窗", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    })
    撞 = client.post("/同窗强拆", json={
        "强拆键": "强-正-同窗", "拆桥键": "键-正-同窗",
    }).json()
    assert 撞["ok"] is False and 撞["票态"] == "拆账待"
    # 强拆切入后只能走账侧通道；桥派生账错配当场红且不写表
    错 = client.post("/同窗收口", json={
        "拆桥键": "键-正-同窗", "通道": "桥派生账",
    }).json()
    assert 错["ok"] is False and _桥批(client, 桥号)["桥态"] == "开"
    r = client.post("/同窗收口", json={
        "拆桥键": "键-正-同窗", "通道": "账回写桥",
        "强拆键": "强-正-同窗",
    }).json()
    assert r["ok"] is True
    批 = _桥批(client, 桥号)
    assert 批["桥态"] == "封" and 批["拆账行"] == 1 and 批["卸缆"] == 1


def test_收口幂等_重复提交不重复落账(client):
    桥号, 缆号 = _备料(client, 忙=True)
    client.post("/拆桥提交", json={
        "拆桥键": "键-正-幂等", "桥号": 桥号, "缆号": 缆号,
        "强拆键": "强-正-幂等", "注入": "账半",
    })
    body = {"拆桥键": "键-正-幂等", "通道": "账回写桥", "强拆键": "强-正-幂等"}
    r1 = client.post("/同窗收口", json=body).json()
    r2 = client.post("/同窗收口", json=body).json()
    assert r1["票态"] == r2["票态"] == "已收口"
    assert len(client.get("/拆缆账").json()) == 1


def test_回滚后可重新正常拆桥(client):
    桥号, 缆号 = _备料(client)
    client.post("/拆桥提交", json={
        "拆桥键": "键-正-回滚", "桥号": 桥号, "缆号": 缆号, "注入": "桥半",
    })
    client.post("/同窗收口", json={"拆桥键": "键-正-回滚", "通道": "回滚"})
    r = client.post("/拆桥提交", json={
        "拆桥键": "键-正-重来", "桥号": 桥号, "缆号": 缆号,
    }).json()
    assert r["ok"] is True
    assert _桥批(client, 桥号)["桥态"] == "封"
