// Static, offline replay. Draw the three actors at the very same recorded server tick.
// The two directions are independent traces. There is deliberately no synthetic waiting interval.
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const control = $("tick"), svg = $("section");
  const arg = new URLSearchParams(location.hash.slice(1));
  let direction = Number(arg.get("from") === "1"), sample, current, frame, lastTime, elapsed = 0;
  const byX = () => sample.walk.reduce((at, row, i) =>
    Math.abs(row[0]-55.5) < Math.abs(sample.walk[at][0]-55.5) ? i : at, 0);
  const first = y => sample.deck.findIndex(h => h === y);
  const N = x => Number(x.toFixed(2));
  function figure(t) {
    const w = Math.max(220, Math.floor(svg.getBoundingClientRect().width));
    const s = Math.min(54, (w-48)/14);
    const x = value => N((w-14*s+24)/2 + (value-48.5)*s);
    const y = value => N(21 + (71.75-value)*s);
    const height = y(63.35)+30;
    svg.setAttribute('viewBox', '0 0 '+w+' '+height);
    svg.setAttribute('height', height);
    const top = sample.deck[t], row = sample.base[t], reserve = sample.reserve[t];
    const gate = sample.cross[t] === 1;
    const out = [];
    function rect(left,bottom,right,upper,color,attrs="") {
      out.push(`<rect x="${x(left)}" y="${y(upper)}" width="${N((right-left)*s)}" height="${N((upper-bottom)*s)}" fill="${color}" ${attrs}/>`);
    }
    function line(a,b,c,d,ink,weight=1,extra="") {
      out.push(`<line x1="${x(a)}" y1="${y(b)}" x2="${x(c)}" y2="${y(d)}" stroke="${ink}" stroke-width="${weight}" ${extra}/>`);
    }
    function label(px,py,text,anchor="middle",color="var(--muted)") {
      out.push(`<text x="${N(px)}" y="${N(py)}" text-anchor="${anchor}" style="fill:${color}">${text}</text>`);
    }
    const ink="var(--ink)", faint="var(--rule)", plate="var(--shelf)", ram="var(--ram)";
    out.push(`<defs><pattern id="stripe" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(32)">
      <path d="M1 0V7" stroke="${ram}" stroke-width="1.7" opacity=".58"/></pattern></defs>`);
    rect(53,64,58,71.65,"var(--panel)");
    for(let i=49;i<=62;i++) line(i,64,i,71.65,faint,.6);
    for(let i=64;i<=71;i++) {
      line(48.5,i,62.5,i,faint,.7);
      if (s >= 23 || i%2===0) label(x(48.5)-6, y(i)+4,i,"end");
    }
    label(x(48.5)-6,14,"Y","end");
    line(48.5,68.5,62.5,68.5,"var(--muted)",1.1,'stroke-dasharray="4 4"');
    label(x(48.7),y(68.5)-6,w<445?"桥 +4.5":"检修桥  +4.50","start");
    rect(48.5,63.4,62.5,64,plate);
    line(48.5,64,62.5,64,ink,1.7);
    label(x(50.75),height-9,"西廊");
    label(x(60.25),height-9,"东廊");
    label(x(55.5),height-9,w<440?"X 54–57":"台面 X 54–57");
    for(const a of [53,57]) {
      rect(a,66,a+1,66.38,ink);
      rect(a+.08,66.08,a+.92,66.3,gate?"var(--open)":"var(--two)",'stroke="var(--paper)" stroke-width=".6"');
      line(a+.5,66.38,a+.5,71.65,plate,Math.max(2,s*.10));
      if(!gate) {
        rect(a,64,a+1,66,plate);
        for(let i=0;i<5;i++) line(a+.1+i*.2,64,a+.1+i*.2,66,"var(--halt)",Math.max(1.3,s*.065));
        line(a,64.12,a+1,65.88,"var(--halt)",1.8);
        line(a,65.88,a+1,64.12,"var(--halt)",1.8);
      }
    }
    if(gate) line(49.5,64.07,61.5,64.07,"var(--open)",1.8,'stroke-dasharray="7 4"');
    // Only the occupied support and its backing are shown. Reserve peek itself is not sampled.
    if(row) {
      rect(54,row,57,top,ram,'opacity=".15"');
      rect(54,row,57,top,"url(#stripe)");
      rect(54,row,57,row+1,ram,'opacity=".28"');
      for(const a of [54,55,56,57]) line(a,row,a,top,ram,.8);
      line(54,row,57,row,ram,1.4);
      if(reserve) rect(54,reserve,57,reserve+1,"none",'stroke="var(--ram)" stroke-width="1.6" stroke-dasharray="5 3"');
    }
    rect(53.8,71.42,57.2,71.69,ink);
    for(const col of [54.1,56.9]) {
      line(col,top,col,71.54,ink,Math.max(1.1,.035*s));
      out.push(`<circle cx="${x(col)}" cy="${y(71.5)}" r="${N(s*.19)}" fill="${plate}" stroke="${ink}" stroke-width="1.5"/>`);
    }
    rect(54,top-.48,57,top,ink);
    for(let i=0;i<9;i++) {
      const col=54.06+i*.32;
      line(col,top-.39,col+.18,top-.10,"var(--paper)",Math.max(1.3,.075*s));
    }
    line(57,top,62.5,top,ink,1.3,'stroke-dasharray="2 3"');
    if(w>=440) {
      out.push(`<rect x="${x(62.45)-48}" y="${y(top)-19}" width="48" height="16" fill="var(--paper)"/>`);
      label(x(62.35),y(top)-6,top.toFixed(3),"end",ink);
    }
    function person(px,feet,c) {
      out.push(`<g transform="translate(${x(px)} ${y(feet)}) scale(${s/100})" fill="var(--${c})">
        <circle cx="0" cy="-153" r="20"/>
        <path d="M-25 -155Q-24 -180 0 -180T25 -155H31V-149H-31V-155Z"/>
        <rect x="-29" y="-127" width="58" height="67" rx="8"/>
        <path d="M-27 -68H-4V0H-27ZM4 -68H27V0H4Z"/>
        <path d="M-28 -99H28V-91H-28Z" fill="var(--paper)"/>
      </g>`);
    }
    for(const [i,p] of sample.riders.entries()) person(p.x,p.y[t],i?"two":"one");
    person(sample.walk[t][0],sample.walk[t][1],"walk");
    svg.innerHTML = out.join("");
  }

  function draw(n) {
    const t = current = Math.max(0, Math.min(sample.deck.length-1, Math.round(n)));
    control.value=t;
    const gate=sample.cross[t], phase=sample.landing[t], base=sample.base[t];
    const [x,y]=sample.walk[t];
    $("deck").textContent=sample.deck[t].toFixed(3);
    $("one").textContent="Y "+sample.riders[0].y[t].toFixed(3);
    $("two").textContent="Y "+sample.riders[1].y[t].toFixed(3);
    $("x").textContent=x.toFixed(3);
    $("y").textContent=y.toFixed(3);
    $("shells").textContent=(sample.reserve[t]?18:base?9:0)+" 只";
    $("signal").textContent=gate?"侧门开放":"侧门关闭";
    $("signal").style.color=gate?"var(--open)":"var(--halt)";
    $("phase").textContent=phase>=0?(phase?"上层":"下层")+"门已开":!base?"平层确认":direction?"下行段 · 层门锁定":"上行段 · 层门锁定";
    $("elapsed").textContent=t+" 刻  ·  "+(t/20).toFixed(2)+" s";
    let hint = "";
    if (!base) hint="已经交给固定踏面承重。动态支撑全部撤走。";
    else if (!direction && !gate) hint="台下净空不足。上行到 Y67，撤去低处的支撑，再打开侧门。";
    else if (!direction && x<54) hint="通道已有两格净高。行人从西廊进入，台面还会继续上升。";
    else if (!direction && x<=57) hint="同一个井位，乘客在上方，行人脚下仍是 Y64 的地坪。";
    else if (!direction) hint="行人正走向东廊。只要平台留在上层，下面就能继续通行。";
    else if (t<24) hint="站在上层的乘客仍由半砖托住。先准备两排支撑，再撤走半砖。";
    else if (sample.reserve[t]) hint="下排在预先张开。两排顶面相接时，撤掉上排和它所在的屏障。";
    else if (t<204) hint="最后一排向地坪回收。下行期间两边的格栅一直关闭。";
    else hint="最后留出六刻让支撑保持在 4% 开度，随后合拢到 Y64。";
    if ($("hint").textContent!==hint) $("hint").textContent=hint;
    for(const button of $("marks").children) button.setAttribute("aria-pressed",String(+button.value===t));
    figure(t);
  }
  function stop() {
    cancelAnimationFrame(frame);
    frame=0;elapsed=0;
    $("play").textContent="播放";
  }
  function seek(t) {
    stop(); draw(t);
    const hash="#from="+direction+"&tick="+current;
    try{ history.replaceState(null,"",hash); }catch(_){ /* Some file viewers do not expose history. */ }
  }
  function choose(i,at) {
    direction=i; sample=crossingData[i];
    $("ascend").setAttribute("aria-pressed",String(i===0));
    $("descend").setAttribute("aria-pressed",String(i===1));
    $("file").textContent=sample.file;
    control.max=sample.deck.length-1;
    const points = i?[["起点",0],["开始下降",25],["交接",first(67)],["末段",204],["开层门",239]]
      :[["起点",0],["首次交接",sample.base.indexOf(64)],["开侧门",sample.cross.indexOf(1)],["行人经过",byX()],["开层门",219]];
    $("marks").replaceChildren(...points.map(([label,t])=>{
      const button=document.createElement("button");
      button.textContent=label;button.value=t;button.onclick=()=>seek(t);
      return button;
    }));
    seek(at??(i?first(67):byX()));
  }
  function advance(now) {
    elapsed+=(now-lastTime)*Number($("rate").value);lastTime=now;
    const ticks=Math.floor(elapsed/50);
    if(ticks>0) {elapsed-=ticks*50;draw(current+ticks);}
    if(current===sample.deck.length-1) seek(current);
    else frame=requestAnimationFrame(advance);
  }
  $("play").onclick=()=>{
    if(frame){seek(current);return;}
    if(current===sample.deck.length-1)draw(0);
    lastTime=performance.now();
    $("play").textContent="暂停";
    frame=requestAnimationFrame(advance);
  };
  $("ascend").onclick=()=>choose(0);
  $("descend").onclick=()=>choose(1);
  control.oninput=()=>seek(+control.value);
  document.addEventListener("visibilitychange",()=>{if(document.hidden&&frame)seek(current);});
  choose(direction,arg.has("tick")&&Number.isFinite(+arg.get("tick"))?+arg.get("tick"):undefined);
  new ResizeObserver(()=>figure(current)).observe(svg.parentNode);
})();
