"""虚接口 / 桥接挂口主链。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone


class 桥纽异常(Exception):
    pass


# 拆桥提交与强拆交错失败闭：错码固定，全栈只许用这一个
错码_拆桥拆交错 = "拆桥拆交错"
# 同窗强拆落拆缆账的账行错码：成功落账不算错，留空串
错码_同窗强拆落账 = ""

# 拆桥票（同窗暂存票；半截态只活在这张票里，权威表不沾半截）
票态_封印待 = "封印待"        # 桥盘侧成一半：只暂存封印
票态_拆账待 = "拆账待"        # 拆缆账侧成一半：只暂存卸态
票态_已收口 = "已收口"        # 同窗合法终态：封印与卸态同向
票态_已回滚 = "已回滚"        # 同窗合法终态：双侧都没动，停在执行前水位


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 网域袋 (
  域号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 对端口 (
  对号 TEXT PRIMARY KEY,
  甲端 TEXT NOT NULL,
  乙端 TEXT NOT NULL,
  甲域 TEXT NOT NULL,
  乙域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  成对时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 桥盘台 (
  桥号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  所属域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '开',
  建时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 挂缆单 (
  缆号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  桥号 TEXT NOT NULL,
  域号 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '挂',
  挂时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 通断试 (
  试号 TEXT PRIMARY KEY,
  源口 TEXT NOT NULL,
  目标口 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 拆缆账 (
  账号 TEXT PRIMARY KEY,
  缆号 TEXT NOT NULL,
  仍忙因 TEXT NOT NULL DEFAULT '',
  错码 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  说明 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '空'
);
CREATE TABLE IF NOT EXISTS 拆桥票 (
  票号 TEXT PRIMARY KEY,
  拆桥键 TEXT NOT NULL UNIQUE,
  强拆键 TEXT NOT NULL DEFAULT '',
  桥号 TEXT NOT NULL,
  缆号 TEXT NOT NULL DEFAULT '',
  执行前水位 INTEGER NOT NULL DEFAULT 0,
  票态 TEXT NOT NULL DEFAULT '封印待',
  注入 TEXT NOT NULL DEFAULT '',
  建票时 TEXT NOT NULL,
  收口时 TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_拆桥票_桥号 ON 拆桥票(桥号);
"""
    )
    # 旧库轻迁移：桥盘台加水位列（封印写一次涨一档，回写同源）
    列 = {r[1] for r in c.execute("PRAGMA table_info(桥盘台)").fetchall()}
    if "水位" not in 列:
        c.execute("ALTER TABLE 桥盘台 ADD COLUMN 水位 INTEGER NOT NULL DEFAULT 0")


def 演示清台(c) -> dict:
    初始化(c)
    for t in ("拆桥票", "拆缆账", "通断试", "挂缆单", "桥盘台", "对端口", "网域袋"):
        c.execute(f"DELETE FROM {t}")
    ts = 现在()
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域甲", "业务域甲", "活", ts),
    )
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域乙", "旁路域乙", "活", ts),
    )
    c.commit()
    return 总览(c)


def 总览(c) -> dict:
    return {
        "域数": c.execute("SELECT COUNT(*) FROM 网域袋").fetchone()[0],
        "对数": c.execute("SELECT COUNT(*) FROM 对端口").fetchone()[0],
        "活对": c.execute("SELECT COUNT(*) FROM 对端口 WHERE 态='活'").fetchone()[0],
        "桥数": c.execute("SELECT COUNT(*) FROM 桥盘台").fetchone()[0],
        "挂缆数": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态!='卸'").fetchone()[0],
        "忙缆": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态='忙'").fetchone()[0],
        "试次": c.execute("SELECT COUNT(*) FROM 通断试").fetchone()[0],
        "拆账行": c.execute("SELECT COUNT(*) FROM 拆缆账").fetchone()[0],
        "半截票": c.execute(
            "SELECT COUNT(*) FROM 拆桥票 WHERE 票态 IN ('封印待','拆账待')"
        ).fetchone()[0],
    }


def 演示成对(c) -> dict:
    甲 = c.execute("SELECT * FROM 网域袋 WHERE 域号='域甲'").fetchone()
    乙 = c.execute("SELECT * FROM 网域袋 WHERE 域号='域乙'").fetchone()
    if not 甲 or not 乙:
        raise 桥纽异常("请先演示清台")
    if 甲["态"] != "活" or 乙["态"] != "活":
        raise 桥纽异常("网域非活不可成对")
    ts = 现在()
    对号 = 新号("对")
    甲端 = f"veth-{对号[-6:]}-a"
    乙端 = f"veth-{对号[-6:]}-b"
    c.execute(
        "INSERT INTO 对端口(对号,甲端,乙端,甲域,乙域,态,成对时) VALUES(?,?,?,?,?,?,?)",
        (对号, 甲端, 乙端, "域甲", "域乙", "活", ts),
    )
    c.commit()
    return {"对号": 对号, "甲端": 甲端, "乙端": 乙端, "总览": 总览(c)}


def 演示建桥(c, 域号: str = "域甲") -> dict:
    域 = c.execute("SELECT * FROM 网域袋 WHERE 域号=?", (域号,)).fetchone()
    if not 域:
        raise 桥纽异常("网域不存在")
    if 域["态"] != "活":
        raise 桥纽异常("冻域不可建桥")
    ts = 现在()
    桥号 = 新号("桥")
    c.execute(
        "INSERT INTO 桥盘台(桥号,名,所属域,态,建时) VALUES(?,?,?,?,?)",
        (桥号, f"桥-{域号}", 域号, "开", ts),
    )
    c.commit()
    return {"桥号": 桥号, "总览": 总览(c)}


def 挂缆入桥(c, 桥号: str = "", 口名: str = "") -> dict:
    if not 桥号:
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 态='开' ORDER BY 建时 DESC LIMIT 1").fetchone()
    else:
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (桥号,)).fetchone()
    if not 桥:
        raise 桥纽异常("无可用桥盘")
    if 桥["态"] != "开":
        raise 桥纽异常("封印桥不可挂缆")
    if not 口名:
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE 甲域=? AND 态='活' ORDER BY 成对时 DESC LIMIT 1",
            (桥["所属域"],),
        ).fetchone()
        if not 对:
            raise 桥纽异常("无对端可挂")
        口名 = 对["甲端"]
        域号 = 对["甲域"]
    else:
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE (甲端=? OR 乙端=?) AND 态='活'",
            (口名, 口名),
        ).fetchone()
        if not 对:
            raise 桥纽异常("口名不在活对端上")
        域号 = 对["甲域"] if 对["甲端"] == 口名 else 对["乙域"]
        if 域号 != 桥["所属域"]:
            raise 桥纽异常("跨域串挂禁")
    已 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸'",
        (口名,),
    ).fetchone()
    if 已:
        raise 桥纽异常("口已挂缆")
    ts = 现在()
    缆号 = 新号("缆")
    c.execute(
        "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
        (缆号, 口名, 桥["桥号"], 域号, "挂", ts),
    )
    c.commit()
    return {"缆号": 缆号, "口名": 口名, "桥号": 桥["桥号"], "总览": 总览(c)}


def 占忙点(c, 缆号: str = "") -> dict:
    if not 缆号:
        缆 = c.execute(
            "SELECT * FROM 挂缆单 WHERE 态='挂' ORDER BY 挂时 DESC LIMIT 1"
        ).fetchone()
    else:
        缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("无挂态缆")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸不可占忙")
    c.execute("UPDATE 挂缆单 SET 态='忙' WHERE 缆号=?", (缆["缆号"],))
    c.commit()
    return {"缆号": 缆["缆号"], "态": "忙", "总览": 总览(c)}


def 强拆挂缆(c, 缆号: str) -> dict:
    缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("缆不存在")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸")
    if 缆["态"] == "忙":
        账号 = 新号("拆")
        c.execute(
            "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
            (账号, 缆号, "口仍忙点", "忙点拆缆拒", 现在()),
        )
        c.commit()
        return {"ok": False, "账号": 账号, "错码": "忙点拆缆拒", "总览": 总览(c)}
    c.execute("UPDATE 挂缆单 SET 态='卸' WHERE 缆号=?", (缆号,))
    c.commit()
    return {"ok": True, "缆号": 缆号, "总览": 总览(c)}


# ---------------------------------------------------------------------------
# 拆桥 / 强拆同窗收口
#
# 不变量：桥盘台.态 与 挂缆单.态 只允许出现合法终态。半截（只成一侧）只暂存
# 在 拆桥票 里，权威表绝不出现假封印、假卸态、假拆缆账。
# 同窗只许两种合法终态：
#   1) 双侧都没动 —— 回滚，桥停在执行前水位；
#   2) 桥封印(封) 与 挂缆卸态(卸) 同向，且强拆若发生必须落拆缆账。
# 只成一侧即错，错码固定 拆桥拆交错，当场红。
# ---------------------------------------------------------------------------


def _取桥(c, 桥号: str):
    桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (桥号,)).fetchone()
    if not 桥:
        raise 桥纽异常("桥不存在")
    return 桥


def _取票(c, 拆桥键: str):
    return c.execute(
        "SELECT * FROM 拆桥票 WHERE 拆桥键=?", (拆桥键,)
    ).fetchone()


def _桥候选缆(c, 桥号: str, 缆号: str = ""):
    """拆桥目标缆：显式指定优先，否则取该桥最新一条非卸缆。"""
    if 缆号:
        缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
        if not 缆:
            raise 桥纽异常("缆不存在")
        if 缆["桥号"] != 桥号:
            raise 桥纽异常("缆不在该桥上")
        if 缆["态"] == "卸":
            raise 桥纽异常("已卸")
        return 缆
    缆 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 桥号=? AND 态!='卸' ORDER BY 挂时 DESC LIMIT 1",
        (桥号,),
    ).fetchone()
    if not 缆:
        raise 桥纽异常("桥上无可拆缆")
    return 缆


def 拆桥提交(
    c,
    拆桥键: str,
    桥号: str,
    缆号: str = "",
    强拆键: str = "",
    注入: str = "",
) -> dict:
    """拆桥提交（拆桥键与强拆键拆开，可同窗）。

    注入:
      ''            正常单封印路径，一步到合法终态（封+卸，强拆则落账）；
      '桥半'        只暂存封印侧 → 票态 封印待，权威表不动，当场红；
      '账半'        只暂存拆缆侧 → 票态 拆账待，权威表不动，当场红。
    """
    if not 拆桥键:
        raise 桥纽异常("拆桥键不可空")
    # 幂等：连点拆桥返回原票，不冒充同窗强拆、不重复落账
    旧票 = _取票(c, 拆桥键)
    if 旧票:
        return _票结果(c, 旧票)
    if 注入 not in ("", "桥半", "账半"):
        raise 桥纽异常("未知注入位")
    桥 = _取桥(c, 桥号)
    if 桥["态"] == "封":
        raise 桥纽异常("桥已封印")
    缆 = _桥候选缆(c, 桥号, 缆号)
    if 注入 == "" and not 强拆键 and 缆["态"] == "忙":
        # 忙缆必须走强拆键；不允许普通拆桥绕过去（半截注入除外，强拆随后同窗切入）
        raise 桥纽异常("忙缆须强拆键同窗")

    ts = 现在()
    票号 = 新号("票")
    前水位 = 桥["水位"]

    if 注入 in ("桥半", "账半"):
        # 半截路径与正常单封印分键：只落暂存票，权威表一行不改
        c.execute(
            "INSERT INTO 拆桥票"
            "(票号,拆桥键,强拆键,桥号,缆号,执行前水位,票态,注入,建票时,收口时)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                票号, 拆桥键, 强拆键, 桥号, 缆["缆号"], 前水位,
                票态_封印待 if 注入 == "桥半" else 票态_拆账待,
                注入, ts, "",
            ),
        )
        c.commit()
        票 = _取票(c, 拆桥键)
        return _票结果(c, 票, 红=True)

    # 正常单封印：一步到合法终态（封+卸同向；带强拆键则必落拆缆账）
    _权威收口写入(c, 桥, 缆, 强拆键, ts)
    c.execute(
        "INSERT INTO 拆桥票"
        "(票号,拆桥键,强拆键,桥号,缆号,执行前水位,票态,注入,建票时,收口时)"
        " VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            票号, 拆桥键, 强拆键, 桥号, 缆["缆号"], 前水位,
            票态_已收口, "", ts, ts,
        ),
    )
    c.commit()
    票 = _取票(c, 拆桥键)
    return _票结果(c, 票)


def 同窗强拆(c, 强拆键: str, 拆桥键: str) -> dict:
    """强拆挂缆从拆缆账侧切入同窗。

    只许落在一张已暂存的拆桥票上，且只成拆缆侧 → 票态 拆账待，当场红。
    拆缆账在收口前一行不写：禁假拆缆账。
    """
    if not 强拆键 or not 拆桥键:
        raise 桥纽异常("强拆键与拆桥键均不可空")
    票 = _取票(c, 拆桥键)
    if not 票:
        raise 桥纽异常("无同窗拆桥票")
    if 票["票态"] in (票态_已收口, 票态_已回滚):
        return _票结果(c, 票)
    # 同窗强拆键唯一（成对半截两端相关名禁止复用）
    if 票["强拆键"] and 票["强拆键"] != 强拆键:
        raise 桥纽异常("强拆键与同窗票不符")
    缆 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 缆号=?", (票["缆号"],)
    ).fetchone()
    if not 缆 or 缆["态"] == "卸":
        raise 桥纽异常("缆已卸或不存在")
    ts = 现在()
    c.execute(
        "UPDATE 拆桥票 SET 强拆键=?, 票态=?, 建票时=? WHERE 票号=?",
        (强拆键, 票态_拆账待, ts, 票["票号"]),
    )
    c.commit()
    return _票结果(c, _取票(c, 拆桥键), 红=True)


def 同窗收口(c, 拆桥键: str, 通道: str, 强拆键: str = "") -> dict:
    """同窗收口的唯一权威通道，二选一：

    桥派生账 —— 跟桥盘侧派生拆缆账旁听（票须为 封印待）；
    账回写桥 —— 跟拆缆账侧回写桥水位（票须为 拆账待，强拆落账）。
    通道与票暂存侧不符，当场红，不写权威表。
    另有 回滚 通道：双侧都没动，桥停在执行前水位。
    """
    票 = _取票(c, 拆桥键)
    if not 票:
        raise 桥纽异常("无同窗拆桥票")
    if 票["票态"] in (票态_已收口, 票态_已回滚):
        # 收口幂等
        return _票结果(c, 票)

    if 通道 == "回滚":
        # 双侧都没动：暂存票作废，权威表本就未写，桥水位保持执行前
        c.execute(
            "UPDATE 拆桥票 SET 票态=?, 收口时=? WHERE 票号=?",
            (票态_已回滚, 现在(), 票["票号"]),
        )
        c.commit()
        return _票结果(c, _取票(c, 拆桥键))

    桥 = _取桥(c, 票["桥号"])
    缆 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 缆号=?", (票["缆号"],)
    ).fetchone()

    if 通道 == "桥派生账":
        # 桥盘侧主导：必须先有封印侧暂存；拆缆账由桥侧派生旁听
        if 票["票态"] != 票态_封印待:
            return _票结果(c, 票, 红=True)
        用强拆键 = 强拆键 or 票["强拆键"]
        if 缆 and 缆["态"] != "卸":
            _权威收口写入(c, 桥, 缆, 用强拆键, 现在())
    elif 通道 == "账回写桥":
        # 拆缆账侧主导：必须先有拆缆侧暂存；强拆若发生必落账，再回写桥水位
        if 票["票态"] != 票态_拆账待:
            return _票结果(c, 票, 红=True)
        用强拆键 = 强拆键 or 票["强拆键"]
        if not 用强拆键:
            raise 桥纽异常("账侧回写须带强拆键")
        if 缆 and 缆["态"] != "卸":
            _权威收口写入(c, 桥, 缆, 用强拆键, 现在())
    else:
        raise 桥纽异常("收口通道只许 桥派生账/账回写桥/回滚")

    c.execute(
        "UPDATE 拆桥票 SET 强拆键=?, 票态=?, 收口时=? WHERE 票号=?",
        (用强拆键 if 通道 != "回滚" else 票["强拆键"],
         票态_已收口, 现在(), 票["票号"]),
    )
    c.commit()
    return _票结果(c, _取票(c, 拆桥键))


def _权威收口写入(c, 桥, 缆, 强拆键: str, ts: str) -> None:
    """唯一允许把同窗终态写进权威表的地方（单事务）。

    封印与卸态同向同批；强拆若发生必须落拆缆账，账与封印同批提交。
    """
    c.execute(
        "UPDATE 桥盘台 SET 态='封', 水位=? WHERE 桥号=?",
        (桥["水位"] + 1, 桥["桥号"]),
    )
    c.execute("UPDATE 挂缆单 SET 态='卸' WHERE 缆号=?", (缆["缆号"],))
    if 强拆键:
        c.execute(
            "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
            (新号("拆"), 缆["缆号"], "同窗强拆", 错码_同窗强拆落账, ts),
        )


def _票结果(c, 票, 红: bool = False) -> dict:
    红 = 红 or 票["票态"] in (票态_封印待, 票态_拆账待)
    return {
        "ok": not 红,
        "票号": 票["票号"],
        "拆桥键": 票["拆桥键"],
        "强拆键": 票["强拆键"],
        "桥号": 票["桥号"],
        "缆号": 票["缆号"],
        "执行前水位": 票["执行前水位"],
        "票态": 票["票态"],
        "错码": 错码_拆桥拆交错 if 红 else "",
        "总览": 总览(c),
    }


def 桥封印批(c) -> list[dict]:
    """桥纽核交：桥号 / 桥封印 / 拆缆账有无 / 挂缆态，同批同源。

    页上桥封印徽跟拆缆账行数同源 —— 都从这一条聚合查询派生。
    """
    rows = c.execute(
        """
        SELECT b.桥号, b.名, b.所属域, b.态 AS 桥态, b.水位,
               (SELECT COUNT(*) FROM 拆缆账 z
                  JOIN 挂缆单 g ON g.缆号 = z.缆号
                 WHERE g.桥号 = b.桥号) AS 拆账行,
               (SELECT COUNT(*) FROM 挂缆单 g
                 WHERE g.桥号 = b.桥号 AND g.态!='卸') AS 在挂缆,
               (SELECT COUNT(*) FROM 挂缆单 g
                 WHERE g.桥号 = b.桥号 AND g.态='卸') AS 卸缆,
               (SELECT COUNT(*) FROM 拆桥票 t
                 WHERE t.桥号 = b.桥号 AND t.票态 IN ('封印待','拆账待'))
                 AS 半截票
          FROM 桥盘台 b
         ORDER BY b.建时 DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def 列拆桥票(c) -> list[dict]:
    return [
        dict(r)
        for r in c.execute(
            "SELECT * FROM 拆桥票 ORDER BY 建票时 DESC"
        ).fetchall()
    ]


def 通断一试(c, 源口: str = "", 目标口: str = "") -> dict:
    if not 源口 or not 目标口:
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE 态='活' ORDER BY 成对时 DESC LIMIT 1"
        ).fetchone()
        if not 对:
            raise 桥纽异常("无活对端")
        源口, 目标口 = 对["甲端"], 对["乙端"]
    源挂 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸'", (源口,)
    ).fetchone()
    结果 = "通" if 源挂 else "断"
    试号 = 新号("试")
    c.execute(
        "INSERT INTO 通断试(试号,源口,目标口,结果,记时) VALUES(?,?,?,?,?)",
        (试号, 源口, 目标口, 结果, 现在()),
    )
    c.commit()
    return {"试号": 试号, "结果": 结果, "总览": 总览(c)}


def 桥纽核(c) -> dict:
    问题 = []
    for 对 in c.execute("SELECT * FROM 对端口 WHERE 态='活'").fetchall():
        for 域 in (对["甲域"], 对["乙域"]):
            if not c.execute("SELECT 1 FROM 网域袋 WHERE 域号=?", (域,)).fetchone():
                问题.append(f"对{对['对号']}缺域{域}")
    for 缆 in c.execute("SELECT * FROM 挂缆单 WHERE 态!='卸'").fetchall():
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (缆["桥号"],)).fetchone()
        if not 桥:
            问题.append(f"缆{缆['缆号']}缺桥")
        elif 桥["所属域"] != 缆["域号"]:
            问题.append(f"缆{缆['缆号']}域桥不一致")
        对 = c.execute(
            "SELECT 1 FROM 对端口 WHERE (甲端=? OR 乙端=?) AND 态='活'",
            (缆["口名"], 缆["口名"]),
        ).fetchone()
        if not 对:
            问题.append(f"缆{缆['缆号']}口不在活对")
    # 同窗收口核对：只成一侧（半截票）即漂移；封印徽与拆缆账行数同源核对
    for 票 in c.execute(
        "SELECT * FROM 拆桥票 WHERE 票态 IN ('封印待','拆账待')"
    ).fetchall():
        问题.append(f"桥{票['桥号']}半截票{票['票态']}：拆桥拆交错")
    for 桥 in 桥封印批(c):
        if 桥["桥态"] == "封" and 桥["在挂缆"] != 0:
            问题.append(f"桥{桥['桥号']}已封印但仍有在挂缆")
        if 桥["桥态"] != "封" and 桥["卸缆"] != 0:
            问题.append(f"桥{桥['桥号']}未封印却有卸缆，挂缆态不同向")
    return {
        "核对位": "通过" if not 问题 else "漂移",
        "问题": 问题,
        "桥批": 桥封印批(c),
        "总览": 总览(c),
    }
