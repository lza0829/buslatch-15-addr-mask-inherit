"""继承同票册 · 正例断言。

收束甲：空掩码可开红；父子掩码对拍；父改原子快照。
入册与继承证据同票：回单交回父掩码摘要、子掩码摘要、证据有无、核对位。
"""
from app.modules import 地址掩码继承 as 臂
from app.modules.地址掩码继承 import 掩码异常, 掩码摘要
from app.modules import 总线外设闩


def test_子入册同票落证_四件回单可核(隔离库):
    c = 隔离库.连接()
    臂.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    回单 = 臂.入册(c, "子传感甲", "板甲", "板甲:I2C1", "温湿度子甲", "0x41", 父外设号="根传感")
    # 核证交回四件：父摘要、子摘要、证据有无、核对位
    assert 回单["证据有无"] is True
    assert 回单["核对位"] is True
    assert 回单["父掩码摘要"] == 回单["子掩码摘要"] == 掩码摘要("0xF0")
    证 = c.execute("SELECT * FROM 继承证 WHERE 子外设号='子传感甲'").fetchone()
    assert 证 is not None and 证["核对位"] == 1
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号='子传感甲'").fetchone()
    assert p["地址掩码"] == "0xF0"  # 子掩码与父对拍
    c.close()


def test_父子掩码摘要对拍可断言(同票册):
    c = 同票册.连接()
    for 子号 in ("子传感甲", "子传感乙"):
        回单 = 臂.核证回单(c, 子号)
        p = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (子号,)).fetchone()
        父 = c.execute("SELECT * FROM 掩码册 WHERE 外设号='根传感'").fetchone()
        assert 回单["核对位"] is True
        assert 回单["子掩码摘要"] == p["掩码摘要"] == 父["掩码摘要"]
    c.close()


def test_空掩码开会话直接红_不落会话行(同票册):
    c = 同票册.连接()
    c.execute("UPDATE 外设册 SET 地址掩码='', 掩码摘要='' WHERE 外设号='子传感甲'")
    c.commit()
    try:
        总线外设闩.开会话(c, "子传感甲")
        raise AssertionError("空掩码应禁开")
    except 总线外设闩.闩异常 as e:
        assert e.错码 == 臂.错码_掩码未继承
    # 无幽灵会话行
    assert c.execute("SELECT COUNT(*) FROM 会话廊 WHERE 外设号='子传感甲'").fetchone()[0] == 0
    面 = 臂.继承核证(c)
    assert 面["核对位"] is False and 面["错码"] == 臂.错码_掩码未继承
    c.close()


def test_父掩码改_子快照原子对拍(同票册):
    c = 同票册.连接()
    旧摘 = 掩码摘要("0xF0")
    回 = 臂.父掩码改(c, "根传感", "0xF8")
    新摘 = 掩码摘要("0xF8")
    assert 新摘 != 旧摘
    assert 回["父掩码摘要"] == 新摘
    for 快照 in 回["子快照"]:
        assert 快照["核对位"] is True and 快照["父掩码摘要"] == 新摘 == 快照["子掩码摘要"]
    for 子号 in ("子传感甲", "子传感乙"):
        p = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (子号,)).fetchone()
        证 = c.execute("SELECT * FROM 继承证 WHERE 子外设号=?", (子号,)).fetchone()
        assert p["地址掩码"] == "0xF8" and p["掩码摘要"] == 新摘
        assert 证["父掩码摘要"] == 新摘 and 证["子掩码摘要"] == 新摘 and 证["核对位"] == 1
    assert 臂.继承核证(c)["核对位"] is True
    c.close()


def test_根外设空掩码入册整拒(隔离库):
    c = 隔离库.连接()
    try:
        臂.入册(c, "根x", "板甲", "板甲:I2C1", "x", "0x40")
        raise AssertionError("根空掩码应整拒")
    except 掩码异常:
        pass
    assert c.execute("SELECT COUNT(*) FROM 外设册 WHERE 外设号='根x'").fetchone()[0] == 0
    c.close()


def test_同票入册后开会话可开_核证全绿(同票册):
    c = 同票册.连接()
    开 = 总线外设闩.开会话(c, "子传感甲")
    assert 开["态"] == "开"
    assert 总线外设闩.核证(c)["核对位"] is True
    assert 臂.继承核证(c)["核对位"] is True
    c.close()


def test_外设册掩码列只读_无旁路写口(同票册):
    # 路由面只暴露 /父掩码改 一个写掩码口，且该口拒子外设；入册口子带掩码整拒
    c = 同票册.连接()
    try:
        臂.父掩码改(c, "子传感甲", "0x01")
        raise AssertionError("子掩码手改必须拒")
    except 掩码异常 as e:
        assert e.错码 == 臂.错码_掩码手改拒
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号='子传感甲'").fetchone()
    assert p["地址掩码"] == "0xF0"  # 未被改
    c.close()


def test_半截入册无幽灵子_证据外设同生共死(隔离库):
    c = 隔离库.连接()
    臂.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    ts = 臂.现在()
    摘 = 掩码摘要("0xF0")
    # 预埋占用同子外设号的证行：入册落继承证时必撞 UNIQUE，模拟落证环节失败
    c.execute(
        "INSERT INTO 继承证(证据号,子外设号,父外设号,父掩码摘要,子掩码摘要,核对位,落证时)"
        " VALUES('证据-99999999','子坏','根传感',?,?,1,?)",
        (摘, 摘, ts),
    )
    c.commit()
    原证数 = c.execute("SELECT COUNT(*) FROM 继承证").fetchone()[0]
    前排行 = c.execute("SELECT 值 FROM 册序 WHERE 名='证据号'").fetchone()
    原序列 = 前排行[0] if 前排行 else 0
    try:
        臂.入册(c, "子坏", "板甲", "板甲:I2C1", "坏子", "0x41", 父外设号="根传感")
        raise AssertionError("落证失败时入册必须整笔回滚")
    except 掩码异常 as e:
        assert e.错码 == 臂.错码_证据涂改拒
    # 无幽灵子：外设、掩码、证据三册都不见子坏
    assert c.execute("SELECT COUNT(*) FROM 外设册 WHERE 外设号='子坏'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 掩码册 WHERE 外设号='子坏'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 继承证 WHERE 子外设号='子坏'").fetchone()[0] == 1  # 仅预埋行
    assert c.execute("SELECT COUNT(*) FROM 继承证").fetchone()[0] == 原证数
    # 同票回滚连序列申领一并回滚：册序不前进
    后排行 = c.execute("SELECT 值 FROM 册序 WHERE 名='证据号'").fetchone()
    assert (后排行[0] if 后排行 else 0) == 原序列
    # 拉起后核证不认幽灵
    assert 臂.继承核证(c)["继承子数"] == 0
    c.close()
