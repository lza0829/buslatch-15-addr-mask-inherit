"""地址掩码继承 · 证据不可变账本测试册。

账本三规则：
  7. 证据号册内序列，外送整拒；
  8. 证据只许剪不许改（库层触发器 ABORT），父改换发新证号、旧号不复用；
  9. 涂改/越序可核红。
"""
import sqlite3

import pytest

from app.modules import 地址掩码继承 as 臂
from app.modules.地址掩码继承 import 掩码异常, 掩码摘要


def test_证据号册内序列_单调不重号(同票册):
    c = 同票册.连接()
    证号 = [
        r["证据号"]
        for r in c.execute("SELECT 证据号 FROM 继承证 ORDER BY 证据号").fetchall()
    ]
    assert 证号 == ["证据-00000001", "证据-00000002"]
    回 = 臂.入册(c, "子传感丙", "板甲", "板甲:I2C1", "温湿度子丙", "0x43", 父外设号="根传感")
    assert 回["证据号"] == "证据-00000003"
    顶 = c.execute("SELECT 值 FROM 册序 WHERE 名='证据号'").fetchone()[0]
    assert 顶 == 3
    # 全册证号唯一
    n = c.execute("SELECT COUNT(*) FROM 继承证").fetchone()[0]
    nuniq = c.execute("SELECT COUNT(DISTINCT 证据号) FROM 继承证").fetchone()[0]
    assert n == nuniq
    c.close()


def test_外送证据号整拒_不领号不留行(隔离库):
    c = 隔离库.连接()
    臂.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    前排行 = c.execute("SELECT 值 FROM 册序 WHERE 名='证据号'").fetchone()
    前顶 = 前排行[0] if 前排行 else 0
    with pytest.raises(掩码异常) as ei:
        臂.入册(
            c, "子外送", "板甲", "板甲:I2C1", "外送子", "0x41",
            父外设号="根传感", 证据号="证据-00000009",
        )
    assert ei.value.错码 == 臂.错码_证据号外送
    # 未抢锁未领号：册序不前进（外送在抢锁前拒，册序行根本不存在）
    后排行 = c.execute("SELECT 值 FROM 册序 WHERE 名='证据号'").fetchone()
    assert (后排行[0] if 后排行 else 0) == 前顶
    # 三册无残留
    assert c.execute("SELECT COUNT(*) FROM 外设册 WHERE 外设号='子外送'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 掩码册 WHERE 外设号='子外送'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 子外设号='子外送'").fetchone()[0] == 0
    c.close()


def test_继承证只许剪不许改_触发器硬拦(同票册):
    c = 同票册.连接()
    原 = c.execute("SELECT * FROM 继承证 WHERE 子外设号='子传感甲'").fetchone()
    # 任何 UPDATE 都被 BEFORE UPDATE 触发器 ABORT
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE 继承证 SET 核对位=0 WHERE 子外设号='子传感甲'")
    c.rollback()
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE 继承证 SET 子掩码摘要='deadbeef' WHERE 子外设号='子传感甲'")
    c.rollback()
    # 行原样未动
    现 = c.execute("SELECT * FROM 继承证 WHERE 子外设号='子传感甲'").fetchone()
    assert 现["证据号"] == 原["证据号"] and 现["核对位"] == 1 and 现["子掩码摘要"] == 原["子掩码摘要"]
    # DELETE（剪证）允许
    c.execute("DELETE FROM 继承证 WHERE 子外设号='子传感甲'")
    c.commit()
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 子外设号='子传感甲'").fetchone()[0] == 0
    c.close()


def test_父掩码改换发新证号_旧号剪不复用(同票册):
    c = 同票册.连接()
    旧 = c.execute("SELECT 证据号 FROM 继承证 WHERE 子外设号='子传感甲'").fetchone()["证据号"]
    回 = 臂.父掩码改(c, "根传感", "0xF8")
    甲快照 = [s for s in 回["子快照"] if s["外设号"] == "子传感甲"][0]
    新 = 甲快照["证据号"]
    assert 甲快照["旧证据号"] == 旧
    assert 新 != 旧 and 臂._证号序(新) > 臂._证号序(旧)
    # 旧号已剪、全册不复用
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 证据号=?", (旧,)).fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 证据号=?", (新,)).fetchone()[0] == 1
    # 再改一次：继续换发递增新号
    回2 = 臂.父掩码改(c, "根传感", "0xFC")
    新2 = [s for s in 回2["子快照"] if s["外设号"] == "子传感甲"][0]["证据号"]
    assert 臂._证号序(新2) > 臂._证号序(新)
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 证据号 IN (?,?)", (旧, 新)).fetchone()[0] == 0
    # 核证仍全绿
    assert 臂.继承核证(c)["核对位"] is True
    c.close()


def test_越序外送证号_涂改核红_禁开(同票册):
    c = 同票册.连接()
    # 剪真证后插一条外送格式、越序证号的证行（模拟账本外涂改）
    c.execute("DELETE FROM 继承证 WHERE 子外设号='子传感甲'")
    摘 = c.execute("SELECT 掩码摘要 FROM 外设册 WHERE 外设号='子传感甲'").fetchone()[0]
    c.execute(
        "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
        " VALUES('证据-77777777','子传感甲','根传感',?,?,1,?)",
        (摘, 摘, 臂.现在()),
    )
    c.commit()
    面 = 臂.继承核证(c)
    assert 面["核对位"] is False
    assert any("越序" in q for q in 面["问题"])
    # 非册内格式同样核红
    c.execute("DELETE FROM 继承证 WHERE 子外设号='子传感甲'")
    c.execute(
        "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
        " VALUES('外送-证','子传感甲','根传感',?,?,1,?)",
        (摘, 摘, 臂.现在()),
    )
    c.commit()
    面2 = 臂.继承核证(c)
    assert 面2["核对位"] is False and any("非册内序列" in q for q in 面2["问题"])
    # 失钉核对位亦核红且禁开
    c.execute("DELETE FROM 继承证 WHERE 子外设号='子传感甲'")
    c.execute(
        "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
        " VALUES('证据-00000001','子传感甲','根传感',?,'0000000000000000',0,?)",
        (摘, 臂.现在()),
    )
    c.commit()
    面3 = 臂.继承核证(c)
    assert any("证据涂改可核红" in q for q in 面3["问题"])
    from app.modules import 总线外设闩
    with pytest.raises(总线外设闩.闩异常) as ei:
        总线外设闩.开会话(c, "子传感甲")
    assert ei.value.错码 == 臂.错码_掩码未继承
    c.close()


def test_演示复位_证据号同样册内申领(客户端):
    r = 客户端.post("/演示/复位")
    assert r.status_code == 200
    证 = 客户端.get("/继承证").json()
    传感子证 = [x for x in 证 if x["子外设号"] == "外设传感子"][0]
    assert 传感子证["证据号"] == "证据-00000001"
    核 = 客户端.get("/继承核证").json()
    assert 核["核对位"] is True and 核["证据序列顶"] == 1


def test_api_外送证据号409_错码同屏(客户端):
    客户端.post("/演示/复位")
    r = 客户端.post(
        "/外设册/入册",
        json={
            "外设号": "api外送", "板号": "板甲", "总线键": "板甲:I2C1",
            "名": "外送", "地址摘要": "0x4b", "父外设号": "外设传感",
            "证据号": "证据-00000099",
        },
    )
    assert r.status_code == 409
    assert r.json()["detail"]["错码"] == 臂.错码_证据号外送
    # 册序未被外送值污染
    assert 客户端.get("/继承核证").json()["证据序列顶"] == 1
    外设 = 客户端.get("/外设册").json()
    assert all(x["外设号"] != "api外送" for x in 外设)


def test_api_父掩码改_回单带新旧证据号(客户端):
    客户端.post("/演示/复位")
    旧 = [x for x in 客户端.get("/继承证").json() if x["子外设号"] == "外设传感子"][0]["证据号"]
    r = 客户端.post("/父掩码改", json={"父外设号": "外设传感", "新掩码": "0xAA"})
    assert r.status_code == 200
    快照 = [x for x in r.json()["子快照"] if x["外设号"] == "外设传感子"][0]
    assert 快照["旧证据号"] == 旧 and 快照["证据号"] != 旧
    现证 = [x for x in 客户端.get("/继承证").json() if x["子外设号"] == "外设传感子"][0]
    assert 现证["证据号"] == 快照["证据号"]
    assert 客户端.get("/继承核证").json()["核对位"] is True
