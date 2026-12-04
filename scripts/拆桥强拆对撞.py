#!/usr/bin/env python3
"""拆桥强拆对撞：拉起半截残态并导出可重放料袋。

两袋分放，可一键重放（--重放 直接吃袋里 JSON 复演同一序列）：
  tear_detach_half/桥成账空.json  桥半暂存（封印待）：权威表桥未封、账为空
  tear_detach_half/账成桥空.json  账半暂存（拆账待）：权威表账未落、桥未封
另出 tear_detach_ok/同窗收口.json：先红后绿的完整收口正例。

用法：
  python scripts/拆桥强拆对撞.py            # 起临时库跑对撞并写袋
  python scripts/拆桥强拆对撞.py --重放 <袋> # 重放指定料袋
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402
import app.db as dbmod  # noqa: E402
from app.main import app  # noqa: E402

料根 = ROOT / "tear_detach_half"
料根_绿 = ROOT / "tear_detach_ok"


def 新客户端(临时目录: Path) -> TestClient:
    dbmod.数据目录 = 临时目录
    dbmod.库路径 = 临时目录 / "桥纽.db"
    seed.初始化库()
    return TestClient(app)


def 备料(client: TestClient, 忙: bool = False) -> tuple[str, str]:
    client.post("/演示清台")
    client.post("/演示成对")
    桥号 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    缆号 = client.post("/挂缆入桥", json={"桥号": 桥号}).json()["缆号"]
    if 忙:
        client.post("/占忙点", json={"缆号": 缆号})
    return 桥号, 缆号


def 桥批取(client: TestClient, 桥号: str) -> dict:
    return next(b for b in client.get("/桥封印批").json() if b["桥号"] == 桥号)


def 演(client: TestClient, 步骤: list[dict]) -> list[dict]:
    """按料袋步骤复演，逐步记录请求与断言。"""
    痕 = []
    for s in 步骤:
        if s["方法"] == "GET":
            r = client.get(s["路径"])
        else:
            r = client.post(s["路径"], json=s.get("体", {}))
        痕.append({"步骤": s["名"], "码": r.status_code, "体": r.json() if r.content else {}})
    return 痕


def 主跑() -> dict:
    袋: dict[str, list] = {}

    # 袋一：拆桥成、账空（桥半 → 封印待，权威表不写）
    with tempfile.TemporaryDirectory() as d:
        client = 新客户端(Path(d))
        桥号, 缆号 = 备料(client)
        步骤 = [
            {"名": "桥半拉起", "方法": "POST", "路径": "/拆桥提交", "体": {
                "拆桥键": "袋-桥成账空", "桥号": 桥号, "缆号": 缆号, "注入": "桥半"}},
            {"名": "桥批核对", "方法": "GET", "路径": "/桥封印批"},
            {"名": "拆缆账核对", "方法": "GET", "路径": "/拆缆账"},
            {"名": "桥纽核", "方法": "GET", "路径": "/桥纽核"},
        ]
        痕 = 演(client, 步骤)
        断言红且双空(痕, 桥号, 缆号, 票态="封印待")
        袋["桥成账空"] = {"前置": {"忙": False}, "步骤": 步骤, "痕": 痕}

    # 袋二：账成、桥空（账半 → 拆账待，权威表不写）
    with tempfile.TemporaryDirectory() as d:
        client = 新客户端(Path(d))
        桥号, 缆号 = 备料(client, 忙=True)
        步骤 = [
            {"名": "账半拉起", "方法": "POST", "路径": "/拆桥提交", "体": {
                "拆桥键": "袋-账成桥空", "桥号": 桥号, "缆号": 缆号,
                "强拆键": "强-账成桥空", "注入": "账半"}},
            {"名": "同窗强拆再切", "方法": "POST", "路径": "/同窗强拆", "体": {
                "强拆键": "强-账成桥空", "拆桥键": "袋-账成桥空"}},
            {"名": "桥批核对", "方法": "GET", "路径": "/桥封印批"},
            {"名": "拆缆账核对", "方法": "GET", "路径": "/拆缆账"},
            {"名": "桥纽核", "方法": "GET", "路径": "/桥纽核"},
        ]
        痕 = 演(client, 步骤)
        断言红且双空(痕, 桥号, 缆号, 票态="拆账待")
        袋["账成桥空"] = {"前置": {"忙": True}, "步骤": 步骤, "痕": 痕}

    # 绿袋：半截先红，账回写桥收口后绿，强拆落账
    with tempfile.TemporaryDirectory() as d:
        client = 新客户端(Path(d))
        桥号, 缆号 = 备料(client, 忙=True)
        步骤 = [
            {"名": "账半拉起(红)", "方法": "POST", "路径": "/拆桥提交", "体": {
                "拆桥键": "袋-收口", "桥号": 桥号, "缆号": 缆号,
                "强拆键": "强-收口", "注入": "账半"}},
            {"名": "账回写桥收口(绿)", "方法": "POST", "路径": "/同窗收口", "体": {
                "拆桥键": "袋-收口", "通道": "账回写桥", "强拆键": "强-收口"}},
            {"名": "桥批核对", "方法": "GET", "路径": "/桥封印批"},
            {"名": "拆缆账核对", "方法": "GET", "路径": "/拆缆账"},
            {"名": "桥纽核", "方法": "GET", "路径": "/桥纽核"},
        ]
        痕 = 演(client, 步骤)
        assert 痕[0]["体"]["ok"] is False and 痕[0]["体"]["错码"] == "拆桥拆交错"
        assert 痕[1]["体"]["ok"] is True and 痕[1]["体"]["票态"] == "已收口"
        批 = next(b for b in 痕[2]["体"] if b["桥号"] == 桥号)
        assert 批["桥态"] == "封" and 批["拆账行"] == 1
        assert 痕[4]["体"]["核对位"] == "通过"
        袋["同窗收口"] = {"前置": {"忙": True}, "步骤": 步骤, "痕": 痕}

    return 袋


def 断言红且双空(痕: list[dict], 桥号: str, 缆号: str, 票态: str) -> None:
    首 = 痕[0]["体"]
    assert 首["ok"] is False, "半截必须当场红"
    assert 首["错码"] == "拆桥拆交错", "错码固定"
    assert 首["票态"] == 票态
    批 = next(b for b in 痕[-3]["体"] if b["桥号"] == 桥号)
    assert 批["桥态"] == "开", "禁假封印：桥封印徽必须空"
    assert 批["拆账行"] == 0, "禁假拆缆账：账行数必须空"
    assert 痕[-2]["体"] == [], "拆缆账表无行"
    assert 痕[-1]["体"]["核对位"] == "漂移", "核证未齐核对位可断言"


def 重放(袋路径: Path) -> None:
    袋 = json.loads(袋路径.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as d:
        client = 新客户端(Path(d))
        备料(client, 忙=袋["前置"]["忙"])
        # 用新库的新桥/缆号替换步骤里的标识，序列结构与原袋一致
        桥号 = client.get("/桥盘台").json()[0]["桥号"]
        缆号 = next(
            g["缆号"] for g in client.get("/挂缆单").json() if g["桥号"] == 桥号
        )
        for s in 袋["步骤"]:
            if "体" in s:
                s["体"] = {
                    k: (桥号 if v == 袋["痕"][0]["体"]["桥号"] else
                        缆号 if v == 袋["痕"][0]["体"].get("缆号") else v)
                    for k, v in s["体"].items()
                }
        痕 = 演(client, 袋["步骤"])
        票态 = 痕[0]["体"]["票态"]
        if 袋["前置"].get("期望收口"):
            assert 痕[1]["体"]["ok"] is True
        else:
            断言红且双空(痕, 桥号, 缆号, 票态=票态)
        print(f"[重放OK] {袋路径.name} 票态={票态} 桥={桥号}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--重放", type=Path, help="重放指定料袋 JSON")
    args = ap.parse_args()
    if args.重放:
        重放(args.重放)
        return
    袋 = 主跑()
    料根.mkdir(exist_ok=True)
    料根_绿.mkdir(exist_ok=True)
    (料根 / "桥成账空.json").write_text(
        json.dumps(袋["桥成账空"], ensure_ascii=False, indent=2), encoding="utf-8")
    (料根 / "账成桥空.json").write_text(
        json.dumps(袋["账成桥空"], ensure_ascii=False, indent=2), encoding="utf-8")
    绿 = 袋["同窗收口"]
    绿["前置"]["期望收口"] = True
    (料根_绿 / "同窗收口.json").write_text(
        json.dumps(绿, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"料袋已写：{料根}/ 与 {料根_绿}/")
    for p in (料根 / "桥成账空.json", 料根 / "账成桥空.json",
              料根_绿 / "同窗收口.json"):
        print(" -", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
