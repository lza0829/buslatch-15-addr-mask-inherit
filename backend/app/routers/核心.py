from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 总线外设闩, 地址掩码继承

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


def 闩拒(e: 总线外设闩.闩异常) -> HTTPException:
    # 错码（如 掩码未继承）与消息同屏
    return HTTPException(409, {"错码": getattr(e, "错码", "") or "闩失败", "消息": str(e)})


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "总线闩"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 总线外设闩.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/板卡册")
def 列板卡():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 板卡册 ORDER BY 板号").fetchall()]
    c.close()
    return rows


@api.get("/总线台")
def 列总线():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 总线台 ORDER BY 总线键").fetchall()]
    c.close()
    return rows


@api.get("/外设册")
def 列外设():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 外设册 ORDER BY 外设号").fetchall()]
    c.close()
    return rows


@api.get("/租约簿")
def 列租约():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 租约簿 ORDER BY 开时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/会话廊")
def 列会话():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 会话廊 ORDER BY 开时 DESC, 会话号").fetchall()]
    c.close()
    return rows


@api.get("/冲突账")
def 列冲突():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 冲突账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/掩码册")
def 列掩码():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 掩码册 ORDER BY 外设号").fetchall()]
    c.close()
    return rows


@api.get("/继承证")
def 列证据():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 继承证 ORDER BY 证据号").fetchall()]
    c.close()
    return rows


@api.get("/继承核证")
def 继承核证页():
    c = 连接()
    try:
        return 地址掩码继承.继承核证(c)
    finally:
        c.close()


class 入册入(BaseModel):
    外设号: str
    板号: str
    总线键: str
    名: str
    地址摘要: str
    掩码: str | None = None
    父外设号: str = ""
    证据号: str | None = None  # 账本内部序列，外送即整拒


@api.post("/外设册/入册")
def 入册口(body: 入册入):
    c = 连接()
    try:
        return 地址掩码继承.入册(
            c, body.外设号, body.板号, body.总线键, body.名, body.地址摘要,
            body.掩码, body.父外设号, body.证据号,
        )
    except 地址掩码继承.掩码异常 as e:
        raise HTTPException(409, {"错码": e.错码, "消息": str(e)}) from e
    finally:
        c.close()


class 父掩码改入(BaseModel):
    父外设号: str
    新掩码: str


@api.post("/父掩码改")
def 父掩码改口(body: 父掩码改入):
    c = 连接()
    try:
        return 地址掩码继承.父掩码改(c, body.父外设号, body.新掩码)
    except 地址掩码继承.掩码异常 as e:
        raise HTTPException(409, {"错码": e.错码, "消息": str(e)}) from e
    finally:
        c.close()


class 开会话入(BaseModel):
    外设号: str
    幂等键: str = ""


@api.post("/会话廊/开")
def 开会话(body: 开会话入):
    c = 连接()
    try:
        return 总线外设闩.开会话(c, body.外设号, body.幂等键)
    except 总线外设闩.闩异常 as e:
        raise 闩拒(e) from e
    finally:
        c.close()


class 关会话入(BaseModel):
    会话号: str


@api.post("/会话廊/关")
def 关会话(body: 关会话入):
    c = 连接()
    try:
        return 总线外设闩.关会话(c, body.会话号)
    except 总线外设闩.闩异常 as e:
        raise 闩拒(e) from e
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 总线外设闩.演示复位(c)
    finally:
        c.close()


@api.post("/演示/占线")
def 演示占线():
    c = 连接()
    try:
        return 总线外设闩.演示占线(c)
    except 总线外设闩.闩异常 as e:
        raise 闩拒(e) from e
    finally:
        c.close()


@api.get("/总线验")
def 总线验():
    c = 连接()
    try:
        return 总线外设闩.核证(c)
    finally:
        c.close()
