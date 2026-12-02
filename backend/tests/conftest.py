"""隔离库夹具：每用例独立临时 sqlite，绝不碰 /data 演示库。"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db as db_cfg
from app.modules import 总线外设闩, 地址掩码继承


@pytest.fixture()
def 隔离库(tmp_path, monkeypatch):
    目录 = tmp_path / "隔离数据"
    目录.mkdir()
    monkeypatch.setattr(db_cfg, "数据目录", 目录)
    monkeypatch.setattr(db_cfg, "库路径", 目录 / "总线闩.db")
    c = db_cfg.连接()
    总线外设闩.初始化(c)
    ts = 地址掩码继承.现在()
    for 板号, 名 in (("板甲", "主控板甲"), ("板乙", "扩展板乙")):
        c.execute("INSERT INTO 板卡册(板号,名,入册时) VALUES(?,?,?)", (板号, 名, ts))
    for 键, 板, 名, 协议 in (
        ("板甲:I2C1", "板甲", "I2C1", "I2C"),
        ("板甲:SPI0", "板甲", "SPI0", "SPI"),
        ("板乙:SPI0", "板乙", "SPI0", "SPI"),
    ):
        c.execute(
            "INSERT INTO 总线台(总线键,板号,总线名,协议,占用态,持有租约,冻结,更新时)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (键, 板, 名, 协议, "空闲", "", "否", ts),
        )
    c.commit()
    c.close()
    yield db_cfg


@pytest.fixture()
def 同票册(隔离库):
    """播种继承同票册：两根 + 两个同票继承子，返回句柄。"""
    c = 隔离库.连接()
    地址掩码继承.入册(c, "根传感", "板甲", "板甲:I2C1", "温湿度根", "0x40", 掩码="0xF0")
    地址掩码继承.入册(c, "根闪存", "板乙", "板乙:SPI0", "乙板闪存", "0x00", 掩码="0xFE")
    地址掩码继承.入册(c, "子传感甲", "板甲", "板甲:I2C1", "温湿度子甲", "0x41", 父外设号="根传感")
    地址掩码继承.入册(c, "子传感乙", "板甲", "板甲:I2C1", "温湿度子乙", "0x42", 父外设号="根传感")
    c.close()
    return 隔离库


@pytest.fixture()
def 客户端(隔离库):
    from app.main import app
    with TestClient(app) as client:
        yield client
