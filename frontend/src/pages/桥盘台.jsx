import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";
import Table from "../Table.jsx";

export default function 桥盘台() {
  const [rows, setRows] = useState([]);
  const [错, set错] = useState("");
  const 刷新 = async () => {
    set错("");
    try { setRows(await 取("/桥封印批")); } catch (e) { set错(String(e.message || e)); }
  };
  useEffect(() => { 刷新(); }, []);
  return (
    <div className="卡">
      <h2>桥盘台</h2>
      <p>
        在指定网域建桥；封印后不可再挂缆。桥封印徽与拆缆账行数同源同批
        （桥封印批）：封印与卸态同向，强拆若发生必落账。
      </p>
      <div className="钮行">
        <button className="主" onClick={async () => { try { await 发("/演示建桥", { 域号: "域甲" }); await 刷新(); } catch (e) { set错(String(e.message || e)); } }}>演示建桥</button>
        <button onClick={刷新}>刷新</button>
      </div>
      {错 && <p className="错">{错}</p>}
      {!rows.length ? <p className="空">暂无行</p> : (
        <div className="表壳">
          <table>
            <thead><tr>
              <th>桥封印徽</th><th>桥号</th><th>名</th><th>所属域</th>
              <th>水位</th><th>拆账行</th><th>在挂缆</th><th>卸缆</th><th>半截票</th>
            </tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.桥号}>
                  <td>
                    <span className={r.桥态 === "封" ? "徽 绿" : "徽 灰"}>
                      {r.桥态 === "封" ? "封" : "开"}
                    </span>
                  </td>
                  <td>{r.桥号}</td>
                  <td>{r.名}</td>
                  <td>{r.所属域}</td>
                  <td>{r.水位}</td>
                  <td>{r.拆账行}</td>
                  <td>{r.在挂缆}</td>
                  <td>{r.卸缆}</td>
                  <td>{r.半截票 ? <span className="徽 红">{r.半截票}</span> : 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
