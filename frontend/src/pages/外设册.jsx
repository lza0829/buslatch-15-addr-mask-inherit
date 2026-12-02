import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 外设册() {
  const [rows, setRows] = useState([]);
  useEffect(() => { 取("/外设册").then(setRows); }, []);
  return (
    <div>
      <h1 className="题">外设册</h1>
      <p className="述">
        外设挂接总线键与地址摘要。开会话以此外设号为入口。
        地址掩码/掩码摘要/父外设号三列为同票继承臂独占，只读——子掩码只许继承，手改整拒。
      </p>
      <Table rows={rows} />
    </div>
  );
}
