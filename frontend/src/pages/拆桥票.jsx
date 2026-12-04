import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";
import Table from "../Table.jsx";

const 半态 = new Set(["封印待", "拆账待"]);

export default function 拆桥票() {
  const [票, set票] = useState([]);
  const [桥批, set桥批] = useState([]);
  const [缆行, set缆行] = useState([]);
  const [错, set错] = useState("");
  const [讯, set讯] = useState("");
  const [拆桥键, set拆桥键] = useState("");
  const [强拆键, set强拆键] = useState("");
  const [桥号, set桥号] = useState("");
  const [注入, set注入] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      const [t, b, g] = await Promise.all([
        取("/拆桥票"), 取("/桥封印批"), 取("/挂缆单"),
      ]);
      set票(t); set桥批(b); set缆行(g);
      if (!桥号 && b.length) set桥号(b[0].桥号);
    } catch (e) { set错(String(e.message || e)); }
  };
  useEffect(() => { 刷新(); }, []);

  const 跑 = async (名, fn) => {
    set错(""); set讯("");
    try {
      const r = await fn();
      set讯(`${名}：ok=${r.ok} 票态=${r.票态}${r.错码 ? ` 错码=${r.错码}` : ""}`);
      await 刷新();
    } catch (e) { set错(`${名}被拒：${String(e.message || e)}`); }
  };

  const 候选缆 = 缆行.find((g) => g.桥号 === 桥号 && g.态 !== "卸");
  const 新键 = () => `键-${Date.now().toString(36)}`;

  const 提交 = () => 跑("拆桥提交", () => 发("/拆桥提交", {
    拆桥键: 拆桥键 || 新键(),
    桥号,
    缆号: 候选缆?.缆号 || "",
    强拆键,
    注入,
  }));

  return (
    <div className="卡">
      <h2>拆桥票 · 同窗收口</h2>
      <p>
        拆桥键与强拆键拆开可同窗。正常提交一步绿；注入 桥半/账半 拉起半截当场红
        （错码固定 拆桥拆交错），权威表不写假封印、不落假账。收口只走
        桥派生账 / 账回写桥 两条通道，或回滚停在执行前水位。
      </p>
      <div className="钮行">
        <label>拆桥键 <input value={拆桥键} placeholder="留空自动生成"
          onChange={(e) => set拆桥键(e.target.value)} /></label>
        <label>强拆键 <input value={强拆键} placeholder="可选"
          onChange={(e) => set强拆键(e.target.value)} /></label>
        <label>桥
          <select value={桥号} onChange={(e) => set桥号(e.target.value)}>
            {桥批.map((b) => <option key={b.桥号} value={b.桥号}>
              {b.桥号}（{b.桥态}）</option>)}
          </select>
        </label>
        <label>注入
          <select value={注入} onChange={(e) => set注入(e.target.value)}>
            <option value="">正常单封印</option>
            <option value="桥半">桥半（桥成账空）</option>
            <option value="账半">账半（账成桥空）</option>
          </select>
        </label>
      </div>
      <div className="钮行">
        <button className="次主" onClick={async () => {
          set错(""); set讯("");
          try {
            await 发("/演示清台");
            await 发("/演示成对");
            // 可封印对照：挂态缆 + 开桥
            const b1 = await 发("/演示建桥", { 域号: "域甲" });
            await 发("/挂缆入桥", { 桥号: b1.桥号 });
            // 可强拆对照：再成一对、建桥挂缆并占忙
            await 发("/演示成对");
            const b2 = await 发("/演示建桥", { 域号: "域甲" });
            const g2 = await 发("/挂缆入桥", { 桥号: b2.桥号 });
            await 发("/占忙点", { 缆号: g2.缆号 });
            set讯("已预置：可封印桥（挂态缆）+ 可强拆桥（忙态缆）对照");
            await 刷新();
          } catch (e) { set错(String(e.message || e)); }
        }}>演示备料（封印/强拆对照预置）</button>
        <button className="主" onClick={提交}>拆桥提交</button>
        <button onClick={刷新}>刷新</button>
      </div>
      {讯 && <p className="过">{讯}</p>}
      {错 && <p className="错">{错}</p>}

      <h2 style={{ marginTop: 16 }}>票列（半截票可当场收口）</h2>
      {!票.length ? <p className="空">暂无票</p> : (
        <div className="表壳">
          <table>
            <thead><tr>
              <th>票态</th><th>拆桥键</th><th>强拆键</th><th>桥号</th><th>缆号</th>
              <th>执行前水位</th><th>注入</th><th>同窗操作</th>
            </tr></thead>
            <tbody>
              {票.map((t) => (
                <tr key={t.票号}>
                  <td><span className={半态.has(t.票态) ? "徽 红" : "徽 绿"}>{t.票态}</span></td>
                  <td>{t.拆桥键}</td>
                  <td>{t.强拆键 || "—"}</td>
                  <td>{t.桥号}</td>
                  <td>{t.缆号}</td>
                  <td>{t.执行前水位}</td>
                  <td>{t.注入 || "正常"}</td>
                  <td>
                    {半态.has(t.票态) ? (
                      <div className="钮行" style={{ margin: 0 }}>
                        <button className="次主" onClick={() => 跑("同窗强拆", () =>
                          发("/同窗强拆", {
                            强拆键: t.强拆键 || 强拆键 || `强-${t.拆桥键}`,
                            拆桥键: t.拆桥键,
                          }))}>强拆切入</button>
                        <button className="主" onClick={() => 跑("桥派生账收口", () =>
                          发("/同窗收口", { 拆桥键: t.拆桥键, 通道: "桥派生账" }))}>
                          桥派生账</button>
                        <button className="主" onClick={() => 跑("账回写桥收口", () =>
                          发("/同窗收口", {
                            拆桥键: t.拆桥键, 通道: "账回写桥",
                            强拆键: t.强拆键 || 强拆键 || `强-${t.拆桥键}`,
                          }))}>账回写桥</button>
                        <button onClick={() => 跑("回滚", () =>
                          发("/同窗收口", { 拆桥键: t.拆桥键, 通道: "回滚" }))}>
                          回滚</button>
                      </div>
                    ) : <span className="空">终态</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
