import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 空入册 = {
  外设号: "", 板号: "板甲", 总线键: "板甲:I2C1", 名: "", 地址摘要: "",
  掩码: "", 父外设号: "", 证据号: "",
};

export default function 继承湾() {
  const [证, set证] = useState([]);
  const [掩, set掩] = useState([]);
  const [v, setV] = useState(null);
  const [表单, set表单] = useState(空入册);
  const [改口, set改口] = useState({ 父外设号: "根传感", 新掩码: "" });
  const [回单, set回单] = useState(null);
  const [err, setErr] = useState("");

  const reload = () => {
    取("/继承证").then(set证);
    取("/掩码册").then(set掩);
    取("/继承核证").then(setV);
  };
  useEffect(() => { reload(); }, []);

  const 显错 = (e) => {
    try {
      const d = JSON.parse(String(e.message || e).replace(/^Error: /, ""));
      setErr(d.detail ? `${d.detail.错码}：${d.detail.消息}` : String(e));
    } catch {
      setErr(String(e.message || e));
    }
  };

  const 入册 = () => {
    setErr(""); set回单(null);
    const body = { ...表单 };
    if (!body.父外设号) body.父外设号 = "";
    if (body.父外设号) body.掩码 = null; // 子带掩码必被手改拒，前端先掐
    body.证据号 = body.证据号 ? body.证据号 : null; // 留空走册内序列；填任何值即外送整拒
    递("/外设册/入册", body)
      .then((r) => { set回单(r); set表单(空入册); reload(); })
      .catch(显错);
  };

  const 父改 = () => {
    setErr("");
    递("/父掩码改", 改口).then(reload).catch(显错);
  };

  const 格 = (k, val, 键名) => (
    <label className="格项" key={k} style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
      <span>{k}</span>
      <input
        value={val ?? ""}
        onChange={(e) => set表单((s) => ({ ...s, [键名]: e.target.value }))}
        style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.4rem 0.55rem" }}
      />
    </label>
  );

  return (
    <div>
      <h1 className="题">继承湾 · 地址掩码继承</h1>
      <p className="述">
        同票继承臂：入册与继承证据同笔，剪证后再开整拒，掩码不得空漂。
        子掩码只许继承——手改字串整拒；外设册掩码列只读。
        证据号册内序列申领、只许剪不许改；外送证据号整拒，父掩码改换发新证号。
      </p>
      {err && <pre className="码">{err}</pre>}
      {v && (
        <p className={v.核对位 ? "通" : "断"}>
          {v.核对位 ? "继承核对位通过" : `继承核对位失败 · 错码同屏：${v.错码}`}
          {`（外设 ${v.外设数} / 继承子 ${v.继承子数} / 缺口 ${v.缺口数} / 证据序列顶 ${v.证据序列顶 ?? 0}）`}
        </p>
      )}
      {!!v?.问题?.length && <pre className="码">{v.问题.join("\n")}</pre>}

      <h2 className="题">入册口（同票）</h2>
      <div className="格">
        {["外设号", "板号", "总线键", "名", "地址摘要", "父外设号"].map((k) => 格(k, 表单[k], k))}
        {!表单.父外设号 && 格("掩码（根必填/子禁填）", 表单.掩码, "掩码")}
        {格("证据号（留空册内申领/外送整拒）", 表单.证据号, "证据号")}
      </div>
      <div className="行">
        <button className="主钮" onClick={入册}>同票入册</button>
        <button className="次" onClick={reload}>刷新</button>
      </div>
      {回单 && (
        <pre className="码">
          {`核证回单：证据号=${回单.证据号 || "（根无证）"}\n父掩码摘要=${回单.父掩码摘要 || "（根）"}\n子掩码摘要=${回单.子掩码摘要}\n证据有无=${回单.证据有无}　核对位=${回单.核对位}`}
        </pre>
      )}

      <h2 className="题">父掩码改（原子快照，子随父同笔冻结）</h2>
      <div className="行">
        <input
          value={改口.父外设号}
          onChange={(e) => set改口((s) => ({ ...s, 父外设号: e.target.value }))}
          style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.4rem 0.55rem" }}
        />
        <input
          placeholder="新掩码（不得改空）"
          value={改口.新掩码}
          onChange={(e) => set改口((s) => ({ ...s, 新掩码: e.target.value }))}
          style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.4rem 0.55rem" }}
        />
        <button className="主钮" onClick={父改}>父掩码改</button>
      </div>

      <h2 className="题">继承证（不可变账本：只许剪不许改，库层触发器禁 UPDATE）</h2>
      <Table rows={证} />
      <h2 className="题">掩码册（外设册掩码列的只读同票源）</h2>
      <Table rows={掩} />
    </div>
  );
}
