import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";

export default function 桥纽核() {
  const [核, set核] = useState(null);
  const [错, set错] = useState("");
  const 刷新 = async () => {
    set错("");
    try { set核(await 取("/桥纽核")); } catch (e) { set错(String(e.message || e)); }
  };
  useEffect(() => { 刷新(); }, []);
  return (
    <div className="卡">
      <h2>桥纽核</h2>
      <p>域 / 对端 / 桥 / 挂缆同票核对。</p>
      <div className="钮行"><button className="主" onClick={刷新}>再核</button></div>
      {错 && <p className="错">{错}</p>}
      {核 && (
        <>
          <p className={核.核对位 === "通过" ? "过" : "漂"}>核对位：{核.核对位}</p>
          {核.问题?.length > 0 && (
            <ul>{核.问题.map((x, i) => <li key={i}>{x}</li>)}</ul>
          )}
          <div className="格" style={{ marginTop: 12 }}>
            {Object.entries(核.总览 || {}).map(([k, v]) => (
              <div className="项" key={k}><span>{k}</span><b>{v}</b></div>
            ))}
          </div>
          {核.桥批?.length > 0 && (
            <>
              <h2 style={{ marginTop: 16 }}>桥封印批（徽与拆缆账行同源）</h2>
              <div className="表壳">
                <table>
                  <thead><tr>
                    <th>桥封印徽</th><th>桥号</th><th>拆账行</th>
                    <th>在挂缆</th><th>卸缆</th><th>半截票</th>
                  </tr></thead>
                  <tbody>
                    {核.桥批.map((b) => (
                      <tr key={b.桥号}>
                        <td>
                          <span className={b.桥态 === "封" ? "徽 绿" : "徽 灰"}>
                            {b.桥态 === "封" ? "封" : "开"}
                          </span>
                        </td>
                        <td>{b.桥号}</td>
                        <td>{b.拆账行}</td>
                        <td>{b.在挂缆}</td>
                        <td>{b.卸缆}</td>
                        <td>{b.半截票 ? <span className="徽 红">{b.半截票}</span> : 0}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
