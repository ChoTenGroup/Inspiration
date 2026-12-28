'use strict'
const byId = id => document.getElementById(id)
const note = {
  A: '关门后在第 36 刻把人整体移到另一间轿厢。目标线也在此刻跳变。',
  B: '每位乘客都有自己的隐形座位。服务器里乘客与座位同步移动，到站后解除骑乘并校位一次。',
  C: '每级升降半格。上行先给一次向上速度，放砖时脚底还不够高就纠偏。切到 250 ms 上行可看到纠偏的代价。',
  D: '先同步临时重力，再给一次初速度。中段没有可站立的实体台面，目标线表示计划高度。',
  E: '两段潜影贝碰撞箱依次顶起乘客和铁锭。下降靠重力。点「底座」可查看下方实心方块何时跟上或撤回，切到「高度差」可比较乘客与目标。'
}
let bay = 'E', trip, lines, timer, chartWidth, chartHeight, X, Y, exposed, visible
const tick = byId('tick')
if (!records.stock.E0pulse) byId('speed').querySelector('[value=pulse]').remove()
for (const option of Array.from(byId('scenario').options)) {
  if (!Object.hasOwn(records, option.value)) option.remove()
}
const fmt = n => n.toFixed(3)
const signed = n => (n > .0005 ? '+' : '') + (Math.abs(n) < .0005 ? '0.000' : fmt(n))
const active = () => Number(tick.value)
const target = () => byId('view').value === 'height'
const attr = (node, value) => node.setAttribute('aria-pressed', String(value))
const through = (events, n) => events.filter(i => i <= n).length
const count = () => trip.deck.length - 1
const travel = () => count() - 12
const side = () => Boolean(trip.clock)
const time = i => side() ? trip.clock[i] : i
const ns = 'http://www.w3.org/2000/svg'
function add(parent, name, attrs, text) {
  const node = document.createElementNS(ns, name)
  for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val)
  if (text != null) node.textContent = text
  parent.append(node)
  return node
}
function series(label, key, data, dash, width) {
  return { label, key, data, props: {stroke:'var(--' + key + ')', 'stroke-width':width, 'stroke-dasharray':dash,
    fill:'none','stroke-linejoin':'round','stroke-linecap':'round'} }
}
function legend() {
  byId('legend').replaceChildren()
  for (const s of lines) {
    const b = document.createElement('button')
    const icon = add(b, 'svg', {width:25,height:14,'aria-hidden':true})
    add(icon, 'path', {d:'M2 7 H23', ...s.props})
    b.append(s.label)
    attr(b, visible.has(s.key))
    b.onclick = () => {
      if (visible.has(s.key)) {
        if (visible.size === 1) return
        visible.delete(s.key)
      } else visible.add(s.key)
      attr(b, visible.has(s.key))
      draw()
    }
    byId('legend').append(b)
  }
}
function choose() {
  pause()
  for (const button of byId('bays').children) attr(button, button.dataset.bay === bay)
  const scenario = byId('scenario')
  byId('gear').hidden = byId('side-options').hidden = bay !== 'E'
  if (bay !== 'E' && scenario.value.startsWith('side'))
    scenario.value = scenario.value === 'side0' ? 'stock' : 'stock-250ms'
  const speed = bay === 'E' ? byId('speed').value : ''
  trip = records[scenario.value][bay + byId('from').value + speed]
  document.body.classList.toggle('side', side())
  tick.max = count()
  tick.value = side() ? Math.round(count() * .47) : speed ? 60 : bay === 'E' && byId('from').value === '1' ? 66 : bay === 'A' ? 36 : 24
  byId('source').textContent = trip.file
  byId('note').textContent = side()
    ? '第三个客户端站在台边，记录两名原版乘客和显示台面的高度。高度差为远处乘客的脚底减去台面高度。最大差取自台面离开停层的区间。时间包含关门与开门，按客户端刻记录，画面还会插值。'
    : note[bay]
  if (speed === 'pulse') byId('note').textContent += ' 间歇档上行每推一次停三刻，给玩家重新落地的机会。下行与慢档相同。'
  lines = [series(side() ? '显示台面' : '目标', 'deck', trip.deck, 'none', 5)]
  if (trip.ram) {
    lines.push(series('碰撞面', 'ram', trip.ram, '2 4', 3))
    lines.push(series('铁锭', 'cargo', trip.cargo, '7 4', 2.4))
  }
  lines.push(series('乘客 1', 'p1', trip.people[0].y, 'none', 2.4))
  lines.push(series('乘客 2', 'p2', trip.people[1].y, '6 5', 2.6))
  visible = new Set(lines.map(s => s.key))
  // The floor of whole blocks trails by up to a metre or more. Opt in to its larger vertical range.
  if (trip.backing) lines.push(series('底座', 'backing', trip.backing, '6 3 2 3', 2))
  legend()
  draw()
}
function value(s,i) { return s.data[i] - (target() ? 0 : trip.deck[i]) }
function peak() {
  let best = 0, position, label
  const events = new Set()
  for (const s of exposed) {
    if (s.key !== 'p1' && s.key !== 'p2') continue
    const person = trip.people[s.key === 'p1' ? 0 : 1]
    for (const t of person.tp || []) events.add(t)
    s.data.forEach((v,i) => {
      const deck = trip.deck[i]
      if (side() && !(64.005 < deck && deck < 68.495)) return
      if (Math.abs(v - deck) > Math.abs(best)) {
        best = v - deck
        position = i
        label = s.label
      }
    })
  }
  const next = byId('transfer')
  next.hidden = !events.size
  if (events.size) {
    const ticks = [...events].sort((a,b) => a - b)
    next.textContent = bay === 'A' ? '定位轿厢转移' :
      (ticks.length > 1 ? '下一次校位　共 ' + ticks.length + ' 刻' : '定位到站校位')
    next.onclick = () => {
      pause()
      tick.value = ticks.find(t => t > active()) ?? ticks[0]
      show()
    }
  }
  const jump = byId('peak')
  jump.hidden = Math.abs(best) < .0005
  if (jump.hidden) return
  jump.textContent = '跳到最大差值　' + label + '  ' + signed(best) + ' 格'
  jump.onclick = () => {
    pause()
    tick.value = position
    show()
  }
}
function draw() {
  const container = byId('chart')
  const w = chartWidth = Math.floor(container.clientWidth)
  const h = chartHeight = w > 600 ? 306 : 246
  const end = time(count())
  const svg = document.createElementNS(ns, 'svg')
  svg.setAttribute('width',w)
  svg.setAttribute('height',h)
  svg.setAttribute('role','img')
  svg.setAttribute('aria-label', (side() ? '旁观者' : '服务器') + '记录的 ' + bay + ' 台' + (target() ? '高度' : '高度差') + '曲线')
  container.replaceChildren(svg)
  exposed = lines.filter(s => visible.has(s.key))
  const max = Math.max(...exposed.flatMap(s => s.data.map((v,i) => Math.abs(v - trip.deck[i]))))
  const extent = Math.max(.1, Math.ceil(max * 5) / 5)
  const lo = target() ? 63.85 : -extent * 1.05
  const high = Math.max(...lines.flatMap(s => s.data)) > 68.70
  const hi = target() ? (high ? 69.17 : 68.77) : extent * 1.05
  X = i => 42 + (w - 62) * i / end
  Y = v => h - 30 - (v - lo) / (hi - lo) * (h - 44)
  const yt = target() ? [64,65,66,67,68,high ? 69 : 68.5] :
                        [-extent,-extent/2,0,extent/2,extent]
  const step = (w < 500 ? 30 : 15) * (end > 130 ? 2 : 1)
  if (!side()) add(svg,'rect',{x:X(travel()),width:X(end)-X(travel()),y:10,height:h-40,fill:'var(--plate)'})
  for (const v of yt) {
    const accent = v === 0 && !target()
    add(svg,'line',{x1:X(0),x2:X(end),y1:Y(v),y2:Y(v),stroke:accent?'var(--sub)':'var(--line)'})
    add(svg,'text',{x:34,y:Y(v)+4,'text-anchor':'end'}, +v.toFixed(2))
  }
  for (let i=0; i < end - step/2; i+=step) {
    add(svg,'text',{x:X(i),y:h-7,'text-anchor':'middle'},i)
  }
  add(svg,'text',{x:X(end),y:h-7,'text-anchor':'middle'},end)
  peak()
  for (const s of exposed) {
    let d = ''
    for (let i=0;i<=count();i++) {
      if (i && (bay==='A' || s.key==='backing' || (bay==='C' && s.key==='deck')) && target())
        d += ' L' + X(i) + ',' + Y(value(s,i-1))
      d += (i ? ' L' : 'M') + X(time(i)) + ',' + Y(value(s,i))
    }
    add(svg,'path',{d,...s.props,opacity:s.key === 'deck' ? .55 : 1})
  }
  add(svg,'g',{id:'cursor'})
  show()
}
function show() {
  const i = active()
  const g = byId('cursor')
  g.replaceChildren()
  add(g,'line',{x1:X(time(i)),x2:X(time(i)),y1:8,y2:chartHeight-29,stroke:'var(--sub)','stroke-dasharray':'2 3'})
  for (const s of exposed) {
    add(g,'circle',{cx:X(time(i)),cy:Y(value(s,i)),r:s.key==='p1'?5:3.6,fill:'var(--'+s.key+')'})
  }
  const reference = side() ? '台面' : '目标'
  byId('heading').textContent = bay + ' 台 · 脚底与' + reference + (target() ? '高度' : '的高度差') + '（格）'
  byId('elapsed').textContent = time(i) + ' / ' + time(count()) + ' 刻'
  byId('phase').textContent = (side() ? '旁观' : i === count() ? '开始开门' : i < travel() ? '行程中' : '平层') + '   ' + (time(i) / 20).toFixed(2) + ' s'
  let text = reference + ' Y ' + fmt(trip.deck[i])
  if (side()) text += '　两人脚底相差 ' + fmt(Math.abs(trip.people[1].y[i] - trip.people[0].y[i]))
  if (!side() && i === count()) {
    const landings = [...new Set(trip.people.map(p => p.landed ?? trip.deck[i]))]
    text += '　16 刻后门完全打开，两人到站 Y ' + landings.map(fmt).join(' / ')
  }
  if (trip.ram) text += '　碰撞面 ' + fmt(trip.ram[i]) + '　铁锭 ' + fmt(trip.cargo[i])
  if (trip.backing) text += '　底座 ' + trip.backing[i]
  byId('detail').textContent = text
  const body = byId('readings')
  body.replaceChildren()
  trip.people.forEach((p,index) => {
    const r = body.insertRow()
    const data = ['乘客 ' + (index+1), fmt(p.y[i]), signed(p.y[i]-trip.deck[i])]
    if (!side()) data.push(through(p.tp,i), through(p.push,i), p.seated, p.ping + ' ms')
    data.forEach((v,k) => {
      const cell = r.insertCell()
      cell.textContent = v
      if (k >= 5) cell.className = 'optional'
      if (!k) cell.style.color = index ? 'var(--p2)' : 'var(--p1)'
    })
  })
}
function pause() {
  clearTimeout(timer)
  timer = 0
  byId('play').textContent = '播放'
  byId('detail').setAttribute('aria-live', 'polite')
}
byId('play').onclick = () => {
  if (timer) return pause()
  if (active() === count()) tick.value = 0
  byId('detail').setAttribute('aria-live', 'off')
  byId('play').textContent = '暂停'
  const step = () => {
    tick.value = active() + 1
    show()
    if (active() === count()) pause()
    else timer = setTimeout(step, (time(active()+1) - time(active())) * 50)
  }
  timer = setTimeout(step, (time(active()+1) - time(active())) * 50)
}
function scrub(event) {
  pause()
  const x = event.clientX - byId('chart').getBoundingClientRect().left
  const n = Math.round((x - 42) * time(count()) / (chartWidth - 62))
  tick.value = side() ? trip.clock.reduce((best,v,i) => Math.abs(v-n) < Math.abs(time(best)-n) ? i : best,0) : n
  show()
}
byId('chart').onpointerdown = event => {
  byId('chart').setPointerCapture(event.pointerId)
  scrub(event)
}
byId('chart').onpointermove = e => { if (byId('chart').hasPointerCapture(e.pointerId)) scrub(e) }
tick.oninput = () => {pause(); show()}
for (const button of byId('bays').children) button.onclick = () => { bay = button.dataset.bay; choose() }
byId('from').onchange = byId('scenario').onchange = byId('speed').onchange = choose
byId('view').onchange = draw
function openRecord() {
  const options = new URLSearchParams(location.hash.slice(1))
  const id = options.get('bay')
  if (/^[A-E]$/.test(id)) bay = id
  for (const key of ['scenario', 'from', 'speed', 'view']) {
    const select = byId(key)
    if (Array.from(select.options).some(o => o.value === options.get(key))) select.value = options.get(key)
  }
  choose()
  if (options.has('tick') && /^\d+$/.test(options.get('tick'))) {
    tick.value = options.get('tick')
    show()
  }
}
window.addEventListener('hashchange', openRecord)
openRecord()
new ResizeObserver(draw).observe(byId('chart'))
