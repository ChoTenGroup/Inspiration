"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const el = (name, attrs, value) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const names = ["地坪", "西廊", "检修桥"], tick = $("tick"), call = $("call");
  const seconds = t => (t / 20).toFixed(2) + " 秒";
  const hash = new URLSearchParams(location.hash.slice(1));
  const read = (key, fallback, min, max) => {
    const v = Number(hash.get(key));
    return hash.has(key) && Number.isInteger(v) ? Math.min(max, Math.max(min, v)) : fallback;
  };
  $("from").value = hash.get("from") === "2" ? "2" : "0";
  $("height").value = hash.get("height") === "66" ? "66" : "66.5";
  $("mode").value = hash.get("mode") === "p" ? "p" : "";
  let plan, direct = hash.get("call") === "none", running = false, began, timer, xy;
  const frame = t => {
    const {a, b, depart, dock, next, last} = plan;
    // elapsed counts completed ticks. At 0 and on departure the next row is not active yet.
    if (t === 0) return {leg:a, i:0, wait:false, ready:true, at:-1};
    if (t <= dock) return {leg:a, i:t-1, wait:false, at:t === dock ? next : -1};
    if (t <= depart) return {leg:a, i:dock-1, wait:true, ready:t === depart, at:t-dock < 140 ? next : -1};
    return {leg:b, i:t-depart-1, wait:false, at:t === plan.end ? last : -1};
  };
  function decide(when, initial = false) {
    stop();
    const profile = schedule[$("height").value + $("mode").value];
    const from = +$("from").value, to = 2-from, limit = profile.limit[from/2];
    const route = (u,v) => profile.routes["" + u + v];
    const origin = route(from,to);
    call.max = origin.motion - 1;
    call.value = initial ? read("call", limit, 0, +call.max) : when === null ? limit : when;
    const request = +call.value, early = request <= limit;
    const next = !direct && early ? 1 : to, last = next === 1 ? to : 1;
    const actual = !direct && profile.matched?.[from+"-"+request];
    const [a,b] = actual || [route(from,next), route(next,last)];
    const dock = a.deck.length, depart = dock + 150, end = direct ? dock : depart+b.deck.length;
    plan = {from, to, origin, request, limit, next, last, a, b, dock, depart, end};
    $("time").textContent = direct ? "未呼叫" : "第 " + request + " 刻　" + seconds(request);
    $("direct").setAttribute("aria-pressed", String(direct));
    $("direct").textContent = direct ? "恢复呼叫" : "无人呼梯";
    $("early").textContent = "第 " + limit + " 刻 · 最后能插站";
    $("late").textContent = "第 " + (limit+1) + " 刻 · 再晚一刻";
    $("recorded").textContent = direct ? "实测直达　／　两名原版乘客" : actual
      ? "实测呼叫　／　两名原版乘客和一组木桶"
      : "推算呼叫　／　按调度规则接续两段实测行程";
    $("path").textContent = [from,next,...(direct ? [] : [last])].join("　→　");
    $("path").classList.toggle("late", !direct && !early);
    $("westWait").textContent = direct ? "本趟不停西廊" : "按下后，西廊还要等 " + seconds((early ? dock : end) - request);
    $("desc").textContent = "发车后 " + seconds(dock) + "到" + names[next] + "开门" +
      (direct ? "。" : "，" + seconds(end) + "完成两段行程。");
    tick.max = end;
    tick.value = initial ? read("tick", direct ? 0 : request, 0, end) : direct ? 0 : request;
    draw();
  }
  function draw() {
    const svg = $("chart"), w = svg.clientWidth, h = svg.clientHeight;
    if (!w || !plan) return;
    const {origin,a,b,dock,depart,end,request} = plan;
    const left = w < 470 ? 68 : 98, right = w - 13, base = h - 36, top = 38;
    const x = t => left + t / end * (right - left);
    const y = v => base - (v-64)/4.5 * (base-top);
    const g = el("g", {});
    const add = (...args) => g.append(el(...args));
    const line = (x1,y1,x2,y2,stroke,attrs={}) => add("line",{x1,y1,x2,y2,stroke,...attrs});
    if (!direct) add("rect", {x:x(dock),y:top-10,width:x(depart)-x(dock),height:base-top+20,fill:"var(--faint)"});
    for (const [i,v] of [64, +$("height").value, 68.5].entries()) {
      add("text",{x:left-10,y:y(v)+4,"text-anchor":"end",class:"highlight"}, w < 470 ? i+"  "+names[i] : names[i]+"  "+v);
      line(left,y(v),right,y(v),"var(--rule)");
    }
    const step = w < 470 ? (end>450 ? 200 : 100) : end>540 ? 100 : 60;
    for (let t=0;t<end - step*.35;t+=step) {
      line(x(t),base+6,x(t),base+11,"var(--shadow)");
      add("text",{x:x(t),y:h-5,"text-anchor":"middle"}, t/20+" s");
    }
    const curve = (data,offset) => [data[0],...data].map((v,i)=>[x(i+offset),y(v)].map(n=>n.toFixed(2)).join(",")).join(" ");
    const baseLine = {fill:"none","stroke-width":2,"stroke-dasharray":"5 5",stroke:"var(--shadow)"};
    add("polyline",{points:curve(origin.deck,0),...baseLine});
    const route = curve(a.deck,0) + (direct ? "" : " " + curve(b.deck,depart));
    add("polyline",{points:route,fill:"none",stroke:"var(--lift)","stroke-width":3,"stroke-linejoin":"round"});
    for(const t of direct ? [0,dock] : [0,dock,depart,end]){
      const {leg,i} = frame(t);
      add("circle",{cx:x(t),cy:y(leg.deck[i]),r:4.5,stroke:"var(--lift)",fill:"var(--paper)","stroke-width":2});
    }
    if (!direct) {
      const px=x(request), py=y(origin.deck[Math.max(0,request-1)]);
      line(px,top-12,px,base+10,"var(--late)",{"stroke-dasharray":"4 4"});
      add("rect",{x:px-7,y:py-7,width:14,height:14,transform:"rotate(45 "+px+" "+py+")",fill:"var(--late)"});
      add("text",{x:Math.min(right-60,Math.max(left+24,px)),y:15,"text-anchor":"middle",class:"request"},
          "呼叫  "+(request/20).toFixed(2)+" s");
      if (x(depart)-x(dock)>88)
        add("text",{x:(x(dock)+x(depart))/2,y:y(a.deck[dock-1])+(plan.next===2 ? 28 : -19),"text-anchor":"middle"},"等候 7.5 s");
    }
    add("line",{id:"pin",y1:top-8,y2:base+10,stroke:"var(--ink)","stroke-width":1.2});
    add("circle",{id:"dot",r:5.7,fill:"var(--ink)",stroke:"var(--paper)","stroke-width":2});
    svg.replaceChildren(g);
    xy = {x,y,left,right};
    update();
  }
  function update() {
    if (!xy) return;
    const t = +tick.value;
    const {leg,i,wait,at,ready} = frame(t);
    const d = leg.deck[i];
    $("pin").setAttribute("x1", xy.x(t));
    $("pin").setAttribute("x2", xy.x(t));
    $("dot").setAttribute("cx", xy.x(t));
    $("dot").setAttribute("cy", xy.y(d));
    $("clock").textContent = t + " / " + plan.end + " 刻　" + seconds(t);
    $("deck").textContent = "Y " + d.toFixed(3);
    $("rows").textContent = !ready && leg.active[i] ? "Y"+leg.active[i]+" / "+(leg.standby[i] ? "Y"+leg.standby[i] : "无") : "固定踏面";
    $("gate").textContent = ready ? "发车就绪" : at < 0 ? (wait ? "闭锁复查" : i >= leg.motion ? "平层中" : "全关") : names[at]+"开门";
    $("cross").textContent = (leg.cross !== null && i >= leg.cross && (!wait || at !== -1)) ? "开放" : "关闭";
    $("details").textContent = ready ? "门已锁好。下一刻开始行驶。" : wait ? (at !== -1 ? "停站接人。" : "关门后再检查一次。") +
      "距下一段还有 " + (plan.depart - t) + " 刻。"
      : "脚底高度　直连 " + leg.feet[0][i].toFixed(3) + "　加 250 ms " + leg.feet[1][i].toFixed(3);
    const item = !ready && !wait && leg.cargo?.findLast(([stamp])=>stamp<=i+1);
    if (item) $("details").textContent += "　｜　木桶最近采样　Y " + item[1].toFixed(3) +
      "（本段第 " + item[0] + " 刻）";
    $("source").textContent = ready || wait ? "发车与接续时间按门锁参数计算。" : "本段样本　"+leg.source+"　/　CSV tick = "+i;
    $("step").disabled = t >= plan.end;
    $("dock").textContent = t >= plan.end ? "回起点" : t < plan.dock ? "首次开门" : "最终到站";
  }
  function stop(){
    if (running) cancelAnimationFrame(timer);
    running=false;
    $("play").textContent="播放";
  }
  function play(now){
    if (!running) return;
    tick.value = Math.min(plan.end, Math.floor((now-began)/50));
    update();
    if (+tick.value === plan.end) stop();
    else timer = requestAnimationFrame(play);
  }
  function seek(t){stop();tick.value=t;update();}
  $("play").onclick=()=>{
    if (running) return stop();
    if (+tick.value===plan.end) tick.value=0;
    running=true;
    began=performance.now() - 50*(+tick.value);
    $("play").textContent="暂停";
    timer=requestAnimationFrame(play);
  };
  $("step").onclick=()=>seek(+tick.value+1);
  $("dock").onclick=()=>seek(+tick.value < plan.dock ? plan.dock : +tick.value===plan.end ? 0 : plan.end);
  $("early").onclick=()=>{direct=false;decide(plan.limit);};
  $("late").onclick=()=>{direct=false;decide(plan.limit+1);};
  $("direct").onclick=()=>{direct=!direct;decide(+call.value);};
  $("chart").onclick=e=>{
    const offset=e.clientX-$("chart").getBoundingClientRect().left;
    seek(Math.round((offset-xy.left)/(xy.right-xy.left)*plan.end));
  };
  for (const id of ["height","mode","from"]) $(id).onchange=()=>decide(null);
  tick.oninput=()=>seek(+tick.value);
  call.oninput=()=>{direct=false;decide(+call.value);};
  window.addEventListener("resize",draw);
  decide(null,true);
})();
