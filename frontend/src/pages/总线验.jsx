import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";

export default function 总线验() {
  const [v, setV] = useState(null);
  const reload = () => 取("/总线验").then(setV);
  useEffect(() => { reload(); }, []);
  return (
    <div>
      <h1 className="题">总线验</h1>
      <p className="述">占用态、开会话、有效租约三方同票。核对位失败则列问题。</p>
      <div className="行"><button className="次" onClick={reload}>重新核证</button></div>
      {v && (
        <>
          <p className={v.核对位 ? "通" : "断"}>{v.核对位 ? "核对位通过" : "核对位失败"}</p>
          <div className="格">
            <div className="格项"><b>{v.占用总线数}</b><span>占用总线数</span></div>
            <div className="格项"><b>{v.开会话数}</b><span>开会话数</span></div>
            <div className="格项"><b>{v.有效租约数}</b><span>有效租约数</span></div>
          </div>
          {v.继承面 && (
            <p className={v.继承面.核对位 ? "通" : "断"}>
              继承面：{v.继承面.核对位 ? "父子掩码对拍通过" : `核对位失败 · 错码 ${v.继承面.错码}`}
              {`（继承子 ${v.继承面.继承子数} / 缺口 ${v.继承面.缺口数}）`}
            </p>
          )}
          {!!v.继承面?.问题?.length && <pre className="码">{v.继承面.问题.join("\n")}</pre>}
          {!!v.问题?.length && <pre className="码">{v.问题.join("\n")}</pre>}
        </>
      )}
    </div>
  );
}
