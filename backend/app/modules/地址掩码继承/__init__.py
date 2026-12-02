"""地址掩码继承 · 同票继承臂（全局唯一贯彻的架构）。

架构两条可落路，本库只贯彻同票继承臂：
  同票继承臂——入册与继承证据同笔，剪证后再开整拒，掩码不得空漂。
缺口继承臂（允许无证入册、钉缺口、熄灭已继承宣称）不落：无证据即不得维持可开绿。

硬约束（全部在本模块收口）：
  1. 入册与继承证据同票：子外设册行、掩码行、继承证行同一 BEGIN IMMEDIATE 事务，
     任一失败整笔回滚——半截入册无幽灵子、半截继承证无落证未见子。
  2. 父掩码改与子入册交错须失败闭：写口一律 BEGIN IMMEDIATE 抢库级写锁，
     抢不到即抛 SQLITE_BUSY 并映射为失败闭错码，不允许半截交错。
  3. 子掩码字串手改整拒：子入册入参带非空掩码一律拒；外设册掩码列只读，
     全库没有任何写掩码的旁路口。
  4. 子掩码空仍可开直接红：开会话先过本臂闸口，掩码空/剪证/摘要对拍不上，
     一律抛「掩码未继承」错码，会话廊不落开会话行。
  5. 父子对拍：子掩码摘要必须等于父掩码摘要，继承证同钉两份摘要与核对位。
  6. 父改原子快照：父掩码改在同一事务内冻结父与全部子的掩码、摘要、证据，
     提交前后任一瞬间核证都自洽。

证据账本规则（不可变）：
  7. 证据号册内序列：仅由册序表单调申领（证据-00000001 起），外送证据号整拒，
     无任何旁路口接受调用方指定证号。
  8. 证据只许剪不许改：库层 BEFORE UPDATE 触发器 ABORT 一切继承证涂改；
     父掩码改换发新证号（剪旧证→领新号→落新证），旧号不复用。
  9. 涂改可核红：绕过库层的不一致证行，继承核证以核对位/摘要对拍核红，
     错码与核对位同屏。
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone

错码_掩码未继承 = "掩码未继承"
错码_掩码手改拒 = "掩码手改拒"
错码_交错失败闭 = "父改子入交错失败闭"
错码_入册整拒 = "入册整拒"
错码_证据号外送 = "证据号外送整拒"
错码_证据涂改拒 = "证据涂改拒"

_序号宽 = 8
_序列名 = "证据号"

_演示根掩码 = {
    "外设闪存": "0xFE",
    "外设传感": "0xF0",
    "外设串口屏": "tty-mask",
    "外设乙闪": "0xFE",
}


class 掩码异常(Exception):
    """继承臂专用异常，携带可同屏展示的错码。"""

    def __init__(self, 消息: str, 错码: str = 错码_掩码未继承):
        super().__init__(消息)
        self.消息 = 消息
        self.错码 = 错码


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 掩码摘要(掩码: str) -> str:
    """掩码摘要：sha256 截 16 位，父子对拍只认摘要字符串。"""
    return hashlib.sha256(("掩码:" + 掩码).encode("utf-8")).hexdigest()[:16]


def 初始化(c) -> None:
    """建继承臂专属表、册序与禁改触发器，并给外设册补三列（掩码列只读对外）。"""
    既有列 = {r["name"] for r in c.execute("PRAGMA table_info(外设册)").fetchall()}
    补列 = []
    if "父外设号" not in 既有列:
        补列.append("ALTER TABLE 外设册 ADD COLUMN 父外设号 TEXT NOT NULL DEFAULT '';")
    if "地址掩码" not in 既有列:
        补列.append("ALTER TABLE 外设册 ADD COLUMN 地址掩码 TEXT NOT NULL DEFAULT '';")
    if "掩码摘要" not in 既有列:
        补列.append("ALTER TABLE 外设册 ADD COLUMN 掩码摘要 TEXT NOT NULL DEFAULT '';")
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 掩码册 (
  掩码号 TEXT PRIMARY KEY,
  外设号 TEXT NOT NULL UNIQUE,
  掩码 TEXT NOT NULL,
  掩码摘要 TEXT NOT NULL,
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 继承证 (
  证据号 TEXT PRIMARY KEY,
  子外设号 TEXT NOT NULL UNIQUE,
  父外设号 TEXT NOT NULL,
  父掩码摘要 TEXT NOT NULL,
  子掩码摘要 TEXT NOT NULL,
  核对位 INTEGER NOT NULL DEFAULT 0,
  落证时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 册序 (
  名 TEXT PRIMARY KEY,
  值 INTEGER NOT NULL DEFAULT 0
);
DROP TRIGGER IF EXISTS 继承证禁改;
CREATE TRIGGER 继承证禁改 BEFORE UPDATE ON 继承证
BEGIN
  SELECT RAISE(ABORT, '继承证只许剪不许改，涂改整拒');
END;
"""
        + "".join(补列)
    )


def _抢写锁(c) -> None:
    """同票写口统一入口：BEGIN IMMEDIATE 抢库级写锁，抢不到即失败闭。"""
    try:
        c.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as e:
        raise 掩码异常(f"父掩码改与子入册交错，写锁抢不到，失败闭：{e}", 错码_交错失败闭) from e


def _回滚(c) -> None:
    try:
        c.execute("ROLLBACK")
    except sqlite3.Error:
        pass


def _领证据号(c) -> str:
    """册内单调申领：册序表 UPSERT 自增，证据号只此一处出生，调用方不可指定。"""
    c.execute(
        "INSERT INTO 册序(名,值) VALUES(?,1) "
        "ON CONFLICT(名) DO UPDATE SET 值=册序.值+1",
        (_序列名,),
    )
    n = c.execute("SELECT 值 FROM 册序 WHERE 名=?", (_序列名,)).fetchone()[0]
    return f"证据-{n:0{_序号宽}d}"


def _证号序(证据号: str) -> int | None:
    """解析证据号尾部册内序号；非本臂册内号返回 None。"""
    前缀 = "证据-"
    if not 证据号.startswith(前缀):
        return None
    尾 = 证据号[len(前缀):]
    return int(尾) if 尾.isdigit() else None


def 核证回单(c, 外设号: str) -> dict:
    """交回核证：父掩码摘要、子掩码摘要、证据有无、核对位，附册内证据号。"""
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (外设号,)).fetchone()
    if not p:
        raise 掩码异常("外设不存在")
    e = c.execute("SELECT * FROM 继承证 WHERE 子外设号=?", (外设号,)).fetchone()
    子摘要 = p["掩码摘要"]
    if p["父外设号"]:
        父行 = c.execute("SELECT * FROM 掩码册 WHERE 外设号=?", (p["父外设号"],)).fetchone()
        父摘要 = 父行["掩码摘要"] if 父行 else ""
        证据有无 = e is not None
        核对位 = (
            证据有无
            and bool(p["地址掩码"])
            and 父摘要 != ""
            and 父摘要 == 子摘要
            and e["父掩码摘要"] == 父摘要
            and e["子掩码摘要"] == 子摘要
            and e["核对位"] == 1
        )
    else:
        父摘要 = ""
        证据有无 = False
        核对位 = bool(p["地址掩码"]) and 子摘要 == 掩码摘要(p["地址掩码"])
    return {
        "外设号": 外设号,
        "证据号": e["证据号"] if e else "",
        "父掩码摘要": 父摘要,
        "子掩码摘要": 子摘要,
        "证据有无": 证据有无,
        "核对位": bool(核对位),
    }


def 入册(
    c,
    外设号: str,
    板号: str,
    总线键: str,
    名: str,
    地址摘要: str,
    掩码: str | None = None,
    父外设号: str = "",
    证据号: str | None = None,
) -> dict:
    """入册口。根外设须自带非空掩码；子外设禁带掩码，同票继承父掩码并落证。

    证据号为账本内部序列，任何外送值一律整拒（错码 证据号外送整拒）。
    """
    if not 外设号 or not 板号 or not 总线键 or not 名 or not 地址摘要:
        raise 掩码异常("入册字段不全，整拒", 错码_入册整拒)
    if 证据号 is not None and str(证据号).strip() != "":
        # 账本规则 7：外送证据号整拒，不查册、不领号、不留任何行
        raise 掩码异常(
            f"证据号只许册内序列申领，外送值 {证据号!r} 整拒", 错码_证据号外送
        )
    ts = 现在()
    _抢写锁(c)
    try:
        if c.execute("SELECT 1 FROM 外设册 WHERE 外设号=?", (外设号,)).fetchone():
            raise 掩码异常("外设号已入册，同址第二入册与继承无关，整拒", 错码_入册整拒)
        总线 = c.execute("SELECT 1 FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()
        if not 总线:
            raise 掩码异常("总线不存在，整拒", 错码_入册整拒)

        if 父外设号:
            # 硬约束 3：子掩码字串手改整拒（带任何非空掩码都不开）
            if 掩码 is not None and str(掩码).strip() != "":
                raise 掩码异常(
                    "子外设掩码只许同票继承，手改字串整拒", 错码_掩码手改拒
                )
            父 = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (父外设号,)).fetchone()
            if not 父:
                raise 掩码异常("父外设未入册，继承无据，整拒")
            if not 父["地址掩码"]:
                # 硬约束 4：父掩码空不得向子漂
                raise 掩码异常("父掩码空，子入册继承无据，整拒")
            父掩 = c.execute(
                "SELECT * FROM 掩码册 WHERE 外设号=?", (父外设号,)
            ).fetchone()
            if not 父掩:
                raise 掩码异常("父掩码未入掩码册，继承无据，整拒")
            继承掩码 = 父掩["掩码"]
            子摘要 = 掩码摘要(继承掩码)
            父摘要 = 父掩["掩码摘要"]
            if 子摘要 != 父摘要:
                raise 掩码异常("父子掩码摘要对拍不上，整拒")
            c.execute(
                "INSERT INTO 外设册(外设号,板号,总线键,名,地址摘要,入册时,父外设号,地址掩码,掩码摘要)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (外设号, 板号, 总线键, 名, 地址摘要, ts, 父外设号, 继承掩码, 子摘要),
            )
            c.execute(
                "INSERT INTO 掩码册(掩码号,外设号,掩码,掩码摘要,入册时) VALUES(?,?,?,?,?)",
                (f"掩码-{外设号}", 外设号, 继承掩码, 子摘要, ts),
            )
            # 硬约束 1 + 账本规则 7：继承证与入册同笔，证据号册内申领
            新证号 = _领证据号(c)
            c.execute(
                "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
                " VALUES(?,?,?,?,?,?,?)",
                (新证号, 外设号, 父外设号, 父摘要, 子摘要, 1, ts),
            )
        else:
            if 掩码 is None or str(掩码).strip() == "":
                raise 掩码异常("根外设入册须带非空地址掩码，空掩码整拒")
            根掩码 = str(掩码).strip()
            根摘要 = 掩码摘要(根掩码)
            c.execute(
                "INSERT INTO 外设册(外设号,板号,总线键,名,地址摘要,入册时,父外设号,地址掩码,掩码摘要)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (外设号, 板号, 总线键, 名, 地址摘要, ts, "", 根掩码, 根摘要),
            )
            c.execute(
                "INSERT INTO 掩码册(掩码号,外设号,掩码,掩码摘要,入册时) VALUES(?,?,?,?,?)",
                (f"掩码-{外设号}", 外设号, 根掩码, 根摘要, ts),
            )
        c.commit()
    except 掩码异常:
        _回滚(c)
        raise
    except sqlite3.IntegrityError as e:
        _回滚(c)
        # 库层禁改触发器 ABORT 亦落 IntegrityError
        raise 掩码异常(f"继承账本完整性失败，整笔回滚：{e}", 错码_证据涂改拒) from e
    except Exception:
        _回滚(c)
        raise
    return 核证回单(c, 外设号)


def 父掩码改(c, 父外设号: str, 新掩码: str) -> dict:
    """父掩码改：同事务原子冻结父与全部子快照；每个子剪旧证、换发新证号。"""
    if 新掩码 is None or str(新掩码).strip() == "":
        raise 掩码异常("父掩码不得改空，空漂整拒")
    ts = 现在()
    _抢写锁(c)
    try:
        父 = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (父外设号,)).fetchone()
        if not 父:
            raise 掩码异常("父外设不存在，整拒")
        if 父["父外设号"]:
            # 硬约束 3：子掩码手改拒，本口只服务根
            raise 掩码异常("子外设掩码只读，手改整拒", 错码_掩码手改拒)
        新掩码 = str(新掩码).strip()
        新摘要 = 掩码摘要(新掩码)
        c.execute(
            "UPDATE 外设册 SET 地址掩码=?, 掩码摘要=? WHERE 外设号=?",
            (新掩码, 新摘要, 父外设号),
        )
        c.execute(
            "UPDATE 掩码册 SET 掩码=?, 掩码摘要=? WHERE 外设号=?",
            (新掩码, 新摘要, 父外设号),
        )
        子们 = [
            dict(r)
            for r in c.execute(
                "SELECT 外设号 FROM 外设册 WHERE 父外设号=?", (父外设号,)
            ).fetchall()
        ]
        快照 = []
        for 子 in 子们:
            子号 = 子["外设号"]
            c.execute(
                "UPDATE 外设册 SET 地址掩码=?, 掩码摘要=? WHERE 外设号=?",
                (新掩码, 新摘要, 子号),
            )
            c.execute(
                "UPDATE 掩码册 SET 掩码=?, 掩码摘要=? WHERE 外设号=?",
                (新掩码, 新摘要, 子号),
            )
            # 账本规则 8：证据只许剪不许改——剪旧证、领新号、落新证，旧号不复用
            旧证 = c.execute(
                "SELECT 证据号 FROM 继承证 WHERE 子外设号=?", (子号,)
            ).fetchone()
            旧证号 = 旧证["证据号"] if 旧证 else ""
            if 旧证号:
                c.execute("DELETE FROM 继承证 WHERE 证据号=?", (旧证号,))
            新证号 = _领证据号(c)
            c.execute(
                "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
                " VALUES(?,?,?,?,?,?,?)",
                (新证号, 子号, 父外设号, 新摘要, 新摘要, 1, ts),
            )
            回 = 核证回单(c, 子号)
            回["旧证据号"] = 旧证号
            快照.append(回)
        c.commit()
    except 掩码异常:
        _回滚(c)
        raise
    except sqlite3.IntegrityError as e:
        _回滚(c)
        raise 掩码异常(f"继承账本完整性失败，整笔回滚：{e}", 错码_证据涂改拒) from e
    except Exception:
        _回滚(c)
        raise
    return {"父外设号": 父外设号, "父掩码摘要": 新摘要, "子快照": 快照, "时": ts}


def 开会话闸(c, 外设号: str) -> dict:
    """会话廊开闸：继承湾专属，空掩码/剪证/对拍不上直接红，不落会话行。"""
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (外设号,)).fetchone()
    if not p:
        raise 掩码异常("外设不存在")
    if not p["地址掩码"]:
        raise 掩码异常("子掩码空仍可开直接红：掩码未继承，禁开")
    回单 = 核证回单(c, 外设号)
    if p["父外设号"] and not 回单["证据有无"]:
        raise 掩码异常("继承证被剪，无证不得维持可开绿，禁开")
    if not 回单["核对位"]:
        raise 掩码异常("父子掩码摘要对拍不上，掩码未继承，禁开")
    return 回单


def 继承核证(c) -> dict:
    """继承面核证：空漂、剪证、摘要漂移、证据越序全部切开，错码同屏。"""
    问题 = []
    外设 = [dict(r) for r in c.execute("SELECT * FROM 外设册").fetchall()]
    继承子数 = 0
    序列行 = c.execute("SELECT 值 FROM 册序 WHERE 名=?", (_序列名,)).fetchone()
    序列顶 = 序列行["值"] if 序列行 else 0
    已见证号 = set()
    for p in 外设:
        号 = p["外设号"]
        if not p["地址掩码"]:
            问题.append(f"外设{号}掩码空漂：空掩码可开红")
            continue
        if p["掩码摘要"] != 掩码摘要(p["地址掩码"]):
            问题.append(f"外设{号}掩码摘要与字串对拍不上")
        掩 = c.execute("SELECT * FROM 掩码册 WHERE 外设号=?", (号,)).fetchone()
        if not 掩:
            问题.append(f"外设{号}掩码未入掩码册")
        elif 掩["掩码摘要"] != p["掩码摘要"]:
            问题.append(f"外设{号}掩码册摘要漂移")
        if p["父外设号"]:
            继承子数 += 1
            e = c.execute(
                "SELECT * FROM 继承证 WHERE 子外设号=?", (号,)
            ).fetchone()
            if not e:
                问题.append(f"子外设{号}继承证缺口：剪证后禁空掩码可开")
                continue
            序 = _证号序(e["证据号"])
            if 序 is None:
                问题.append(f"子外设{号}证据号{e['证据号']}非册内序列：外送号不可核")
            else:
                if 序 > 序列顶:
                    问题.append(f"子外设{号}证据号{e['证据号']}越序，册顶仅{序列顶}")
                if e["证据号"] in 已见证号:
                    问题.append(f"证据号{e['证据号']}复用：旧证号不得复活")
                已见证号.add(e["证据号"])
            父 = c.execute(
                "SELECT * FROM 掩码册 WHERE 外设号=?", (p["父外设号"],)
            ).fetchone()
            父摘要 = 父["掩码摘要"] if 父 else ""
            if e["核对位"] != 1 or e["父掩码摘要"] != 父摘要 or e["子掩码摘要"] != p["掩码摘要"]:
                问题.append(f"子外设{号}继承证核对位失钉：证据涂改可核红")
            if 父摘要 != p["掩码摘要"]:
                问题.append(f"子外设{号}父子掩码摘要对拍不上")
    核对位 = len(问题) == 0
    return {
        "核对位": 核对位,
        "错码": "" if 核对位 else 错码_掩码未继承,
        "问题": 问题,
        "外设数": len(外设),
        "继承子数": 继承子数,
        "证据序列顶": 序列顶,
        "缺口数": len([q for q in 问题 if "缺口" in q or "空漂" in q]),
    }


def 演示复位(c) -> None:
    """随主链演示复位补根掩码并同票落一个可核继承子；并入调用方事务，不单独提交。"""
    ts = 现在()
    for 号, 掩 in _演示根掩码.items():
        摘 = 掩码摘要(掩)
        c.execute(
            "UPDATE 外设册 SET 地址掩码=?, 掩码摘要=?, 父外设号='' WHERE 外设号=?",
            (掩, 摘, 号),
        )
        c.execute(
            "INSERT OR REPLACE INTO 掩码册(掩码号,外设号,掩码,掩码摘要,入册时)"
            " VALUES(?,?,?,?,?)",
            (f"掩码-{号}", 号, 掩, 摘, ts),
        )
    传感 = c.execute("SELECT * FROM 外设册 WHERE 外设号='外设传感'").fetchone()
    父掩 = _演示根掩码["外设传感"]
    摘 = 掩码摘要(父掩)
    c.execute(
        "INSERT INTO 外设册(外设号,板号,总线键,名,地址摘要,入册时,父外设号,地址掩码,掩码摘要)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        ("外设传感子", 传感["板号"], 传感["总线键"], "温湿度子节点", "0x41", ts, "外设传感", 父掩, 摘),
    )
    c.execute(
        "INSERT OR REPLACE INTO 掩码册(掩码号,外设号,掩码,掩码摘要,入册时)"
        " VALUES(?,?,?,?,?)",
        ("掩码-外设传感子", "外设传感子", 父掩, 摘, ts),
    )
    # 演示证同样走册内申领，不允许硬编码外送号
    证号 = _领证据号(c)
    c.execute(
        "INSERT OR REPLACE INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
        " VALUES(?,?,?,?,?,?,?)",
        (证号, "外设传感子", "外设传感", 摘, 摘, 1, ts),
    )
