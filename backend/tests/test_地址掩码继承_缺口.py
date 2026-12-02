"""继承缺口册 · 负例断言。

收束乙：子掩码手改拒；剪证后禁空掩码可开；父改与子入同窗失败闭。
同票臂下缺口不维持可开绿：继承核证核对位与「掩码未继承」错码同屏。
剪证再开与子入册正例分册断言（本文件只负例）。
"""
import sqlite3
import threading

from app.modules import 地址掩码继承 as 臂
from app.modules.地址掩码继承 import 掩码异常, 掩码摘要
from app.modules import 总线外设闩


def test_剪证后再开_禁空掩码可开_错码同屏(同票册):
    c = 同票册.连接()
    # 先证明正例可开
    开 = 总线外设闩.开会话(c, "子传感甲")
    assert 开["态"] == "开"
    总线外设闩.关会话(c, 开["会话号"])
    # 剪证：继承面切开
    c.execute("DELETE FROM 继承证 WHERE 子外设号='子传感甲'")
    c.commit()
    面 = 臂.继承核证(c)
    assert 面["核对位"] is False
    assert 面["错码"] == 臂.错码_掩码未继承  # 核对位与错码同屏
    回单 = 臂.核证回单(c, "子传感甲")
    assert 回单["证据有无"] is False and 回单["核对位"] is False
    # 再开整拒，且不落幽灵会话
    前 = c.execute("SELECT COUNT(*) FROM 会话廊").fetchone()[0]
    try:
        总线外设闩.开会话(c, "子传感甲", 幂等键="回放键")
        raise AssertionError("剪证后再开必须红")
    except 总线外设闩.闩异常 as e:
        assert e.错码 == 臂.错码_掩码未继承
    assert c.execute("SELECT COUNT(*) FROM 会话廊").fetchone()[0] == 前
    c.close()


def test_子掩码手改字串_入册整拒(隔离库):
    c = 隔离库.连接()
    臂.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    try:
        臂.入册(c, "子乱", "板甲", "板甲:I2C1", "乱改子", "0x41", 掩码="0x77", 父外设号="根传感")
        raise AssertionError("手改子掩码必须整拒")
    except 掩码异常 as e:
        assert e.错码 == 臂.错码_掩码手改拒
    assert c.execute("SELECT COUNT(*) FROM 外设册 WHERE 外设号='子乱'").fetchone()[0] == 0
    c.close()


def test_摘要漂移_对拍不上即红(同票册):
    c = 同票册.连接()
    c.execute("UPDATE 外设册 SET 掩码摘要=? WHERE 外设号='子传感甲'", ("deadbeefdeadbeef",))
    c.commit()
    面 = 臂.继承核证(c)
    assert 面["核对位"] is False and 面["错码"] == 臂.错码_掩码未继承
    try:
        总线外设闩.开会话(c, "子传感甲")
        raise AssertionError("对拍不上必须禁开")
    except 总线外设闩.闩异常 as e:
        assert e.错码 == 臂.错码_掩码未继承
    c.close()


def test_父改与子入同窗_交错失败闭(隔离库):
    c = 隔离库.连接()
    臂.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    c.close()
    果 = {}

    def 父改持锁():
        cc = 隔离库.连接()
        try:
            cc.execute("BEGIN IMMEDIATE")
            # 在持锁事务内做父改快照更新（经模块同一套写语义），保持写锁到事件放行
            cc.execute(
                "UPDATE 外设册 SET 地址掩码=?, 掩码摘要=? WHERE 外设号='根传感'",
                ("0xF8", 掩码摘要("0xF8")),
            )
            cc.execute(
                "UPDATE 掩码册 SET 掩码=?, 掩码摘要=? WHERE 外设号='根传感'",
                ("0xF8", 掩码摘要("0xF8")),
            )
            事件.wait(timeout=5)
            cc.commit()
            果["父改"] = "提交"
        except Exception as e:  # pragma: no cover - 仅记录
            果["父改"] = f"异常:{e}"
        finally:
            cc.close()

    事件 = threading.Event()
    t = threading.Thread(target=父改持锁)
    t.start()
    import time
    time.sleep(0.3)  # 等父改线程拿住 BEGIN IMMEDIATE 写锁
    c2 = 隔离库.连接()
    c2.execute("PRAGMA busy_timeout = 0")  # 交错不等待，立即失败闭
    try:
        臂.入册(c2, "子争", "板甲", "板甲:I2C1", "争线子", "0x43", 父外设号="根传感")
        raise AssertionError("交错入册必须失败闭")
    except 掩码异常 as e:
        assert e.错码 == 臂.错码_交错失败闭
    c2.close()
    事件.set()
    t.join(timeout=5)
    # 失败闭无幽灵子；父改提交后再入册即成功且继承新掩码
    c3 = 隔离库.连接()
    assert c3.execute("SELECT COUNT(*) FROM 外设册 WHERE 外设号='子争'").fetchone()[0] == 0
    回单 = 臂.入册(c3, "子争", "板甲", "板甲:I2C1", "争线子", "0x43", 父外设号="根传感")
    assert 回单["核对位"] is True and 回单["子掩码摘要"] == 掩码摘要("0xF8")
    c3.close()


def test_父掩码改空_空漂整拒(同票册):
    c = 同票册.连接()
    try:
        臂.父掩码改(c, "根传感", "  ")
        raise AssertionError("父掩码改空必须拒")
    except 掩码异常:
        pass
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号='根传感'").fetchone()
    assert p["地址掩码"] == "0xF0"
    c.close()


def test_同址第二入册_与继承无关_仍整拒(同票册):
    c = 同票册.连接()
    try:
        臂.入册(c, "子传感甲", "板甲", "板甲:I2C1", "重号", "0x44", 父外设号="根传感")
        raise AssertionError("同址第二入册必须拒")
    except 掩码异常:
        pass
    c.close()


def test_缺口册_api_剪证再开409带错码_入册正例200(客户端):
    r = 客户端.post("/演示/复位")
    assert r.status_code == 200
    # 正例：演示复位后同票子（外设传感子）可核可开
    v = 客户端.get("/继承核证").json()
    assert v["核对位"] is True
    ok = 客户端.post("/会话廊/开", json={"外设号": "外设传感子"})
    assert ok.status_code == 200 and ok.json()["态"] == "开"
    # 剪证（直连库制造缺口）
    from app import db as db_cfg
    c = db_cfg.连接()
    c.execute("DELETE FROM 继承证 WHERE 子外设号='外设传感子'")
    c.commit()
    c.close()
    # 再开：409 且错码同屏
    bad = 客户端.post("/会话廊/开", json={"外设号": "外设传感子"})
    assert bad.status_code == 409
    assert bad.json()["detail"]["错码"] == 臂.错码_掩码未继承
    # 总线验同批切开
    验 = 客户端.get("/总线验").json()
    assert 验["核对位"] is False
    assert 验["继承面"]["错码"] == 臂.错码_掩码未继承
    # 手改掩码入册 409 带手改拒错码
    手改 = 客户端.post(
        "/外设册/入册",
        json={
            "外设号": "手改子", "板号": "板甲", "总线键": "板甲:I2C1",
            "名": "手改", "地址摘要": "0x49", "掩码": "0x01", "父外设号": "外设传感",
        },
    )
    assert 手改.status_code == 409
    assert 手改.json()["detail"]["错码"] == 臂.错码_掩码手改拒


def test_api_入册口同票继承_父改原子(客户端):
    客户端.post("/演示/复位")
    r = 客户端.post(
        "/外设册/入册",
        json={
            "外设号": "api子", "板号": "板甲", "总线键": "板甲:I2C1",
            "名": "API子", "地址摘要": "0x4a", "父外设号": "外设传感",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["证据有无"] is True and body["核对位"] is True
    assert body["父掩码摘要"] == body["子掩码摘要"]
    改 = 客户端.post("/父掩码改", json={"父外设号": "外设传感", "新掩码": "0xCC"})
    assert 改.status_code == 200
    回 = 客户端.get("/继承核证").json()
    assert 回["核对位"] is True
    行 = [x for x in 客户端.get("/外设册").json() if x["外设号"] == "api子"][0]
    assert 行["地址掩码"] == "0xCC"  # 掩码列只由同票臂维护
