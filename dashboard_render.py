"""Genera el HTML del dashboard cripto.

Reglas de la casa Overmanager:
- sin CDN ni librerias externas: todos los graficos son SVG generado aqui
- los numeros que se muestran son los MEDIDOS: nada se estima en la vista
- el servidor pinta el esqueleto; el navegador pide /api/state y rellena
"""
import json

HTML = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard cripto · Overmanager</title>
<style>
  :root{
    --bg:#0d1117; --panel:#161b22; --panel2:#1c2430; --line:#2a3441;
    --text:#e6edf3; --muted:#9fb0c3; --green:#3fb950; --red:#f85149;
    --amber:#d29922; --blue:#58a6ff; --purple:#bc8cff;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
       font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
  header{padding:22px 26px;border-bottom:1px solid var(--line);
         display:flex;flex-wrap:wrap;gap:18px;align-items:center;justify-content:space-between;
         background:linear-gradient(180deg,#141b24,#0d1117)}
  h1{margin:0;font-size:21px;letter-spacing:.2px}
  .sub{color:var(--muted);font-size:13px;margin-top:3px}
  .pill{display:inline-flex;align-items:center;gap:7px;padding:5px 12px;border-radius:999px;
        background:var(--panel2);border:1px solid var(--line);font-size:12.5px;color:var(--muted)}
  .dot{width:8px;height:8px;border-radius:50%;background:var(--muted)}
  .dot.ok{background:var(--green);box-shadow:0 0 0 3px rgba(63,185,80,.18)}
  .dot.bad{background:var(--red);box-shadow:0 0 0 3px rgba(248,81,73,.18)}
  .dot.warn{background:var(--amber);box-shadow:0 0 0 3px rgba(210,153,34,.18)}
  main{padding:22px 26px 60px;max-width:1500px;margin:0 auto}
  .grid{display:grid;gap:16px}
  .g4{grid-template-columns:repeat(4,1fr)}
  .g3{grid-template-columns:repeat(3,1fr)}
  .g2{grid-template-columns:repeat(2,1fr)}
  @media(max-width:1100px){.g4{grid-template-columns:repeat(2,1fr)}.g3,.g2{grid-template-columns:1fr}}
  @media(max-width:640px){.g4{grid-template-columns:1fr}}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
  .card h2{margin:0 0 4px;font-size:14px;text-transform:uppercase;letter-spacing:.9px;color:var(--muted)}
  .kpi{font-size:30px;font-weight:650;margin:6px 0 2px;letter-spacing:-.5px}
  .kpi small{font-size:14px;color:var(--muted);font-weight:400}
  .note{color:var(--muted);font-size:12.5px}
  .up{color:var(--green)} .down{color:var(--red)} .neutral{color:var(--muted)}
  table{width:100%;border-collapse:collapse;font-size:13.5px;table-layout:auto}
  .card{overflow-x:auto}
  th{text-align:left;color:var(--muted);font-weight:500;font-size:11.5px;text-transform:uppercase;
     letter-spacing:.7px;padding:8px 10px;border-bottom:1px solid var(--line)}
  td{padding:9px 10px;border-bottom:1px solid rgba(42,52,65,.6)}
  tr:last-child td{border-bottom:none}
  .tag{display:inline-block;padding:2px 9px;border-radius:6px;font-size:11.5px;font-weight:600}
  .tag.buy{background:rgba(63,185,80,.16);color:var(--green)}
  .tag.sell{background:rgba(248,81,73,.16);color:var(--red)}
  .tag.pass{background:rgba(63,185,80,.16);color:var(--green)}
  .tag.block{background:rgba(248,81,73,.16);color:var(--red)}
  .tag.paper{background:rgba(88,166,255,.16);color:var(--blue)}
  .tag.setup{background:rgba(188,140,255,.16);color:var(--purple)}
  .tag.amber{background:rgba(210,153,34,.16);color:var(--amber)}
  .steps{display:flex;flex-wrap:wrap;gap:10px;margin-top:4px}
  .step{background:var(--panel2);border:1px solid var(--line);border-radius:9px;padding:8px 13px;font-size:13px}
  .step b{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:var(--muted);font-weight:600}
  .bars{display:flex;flex-direction:column;gap:9px;margin-top:10px}
  .barrow{display:grid;grid-template-columns:120px 1fr 66px;gap:11px;align-items:center;font-size:13px}
  .track{height:9px;background:#222b36;border-radius:999px;overflow:hidden}
  .fill{height:100%;border-radius:999px}
  .verdict{padding:13px 15px;border-radius:9px;background:var(--panel2);border-left:3px solid var(--amber);
           margin-top:12px;font-size:13.5px}
  .verdict.good{border-left-color:var(--green)}
  .verdict.bad{border-left-color:var(--red)}
  ul.reasons{margin:8px 0 0;padding-left:20px;color:var(--muted);font-size:13px}
  ul.reasons li{margin:3px 0}
  .foot{margin-top:26px;color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:14px}
  .warnbar{background:rgba(210,153,34,.12);border:1px solid rgba(210,153,34,.4);
           color:#f0d08a;padding:11px 15px;border-radius:9px;font-size:13px;margin-bottom:16px}
  .legend{display:flex;gap:16px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin-top:8px}
  .legend span{display:inline-flex;align-items:center;gap:6px}
  .sw{width:11px;height:11px;border-radius:3px;display:inline-block}
</style>
</head>
<body>
<header>
  <div>
    <h1>Dashboard del agente cripto</h1>
    <div class="sub" id="hdr-sub">Cargando estado…</div>
  </div>
  <div style="display:flex;gap:9px;flex-wrap:wrap" id="hdr-pills"></div>
</header>

<main>
  <div class="warnbar">
    <b>Modo papel.</b> Las decisiones se calculan con datos reales de Binance y las ordenes se
    simulan contra un presupuesto de <span id="cfg-budget">—</span> USDT.
    Una orden real solo se envia con <code>--live</code> y la API key en el entorno, y siempre
    despues de que el chequeo de riesgo la apruebe.
  </div>

  <div class="grid g4" id="kpis"></div>

  <div class="grid g3" style="margin-top:16px">
    <div class="card">
      <h2>Pipeline del agente</h2>
      <div class="steps" id="steps"></div>
    </div>
    <div class="card">
      <h2>Plan de la operacion</h2>
      <div id="plan"></div>
    </div>
    <div class="card">
      <h2>Time Machine</h2>
      <div id="tm"></div>
    </div>
  </div>

  <div class="grid g2" style="margin-top:16px">
    <div class="card">
      <h2>Distribucion de las simulaciones</h2>
      <div id="odds"></div>
    </div>
    <div class="card">
      <h2>Escaner del universo</h2>
      <div id="scan"></div>
    </div>
  </div>

  <div class="grid g2" style="margin-top:16px">
    <div class="card">
      <h2>Cartera</h2>
      <div id="wallet"></div>
    </div>
    <div class="card">
      <h2>Regla que opera el bot</h2>
      <div id="strategy"></div>
    </div>
  </div>

  <div class="grid g2" style="margin-top:16px">
    <div class="card">
      <h2>Operaciones</h2>
      <div id="trades"></div>
    </div>
    <div class="card">
      <h2>Curva de patrimonio</h2>
      <div id="equity"></div>
    </div>
  </div>

  <div class="card" style="margin-top:16px">
    <h2>Historia real de la regla (backtest sobre dias UTC)</h2>
    <div id="history"></div>
  </div>

  <div class="foot" id="foot"></div>
</main>

<script>
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function num(x,d){return (x===null||x===undefined||isNaN(x))?'—':Number(x).toLocaleString('es-CO',{minimumFractionDigits:d===undefined?2:d,maximumFractionDigits:d===undefined?2:d});}
function pct(x){return (x===null||x===undefined||isNaN(x))?'—':(100*x).toFixed(1)+'%';}

function render(st){
  var pipe = st.pipeline||{}, steps = pipe.steps||{};
  var tick = (steps.mercado||{}).ticker||{};
  var plan = (steps.plan||{}).plan||null;
  var tm = steps.time_machine||{};
  var mc = tm.mc||{};
  var risk = steps.riesgo||{};
  var size = steps.tamano||{};
  var wallet = st.cartera||{};

  document.getElementById('hdr-sub').textContent =
    'Simbolo '+st.symbol+' · datos de Binance · '+st.as_of;

  var pills = [];
  pills.push('<span class="pill"><span class="dot '+(pipe.error?'bad':'ok')+'"></span>'+
    (pipe.error?'Error en la pasada':'Pasada completa')+'</span>');
  pills.push('<span class="pill"><span class="dot '+(tick.change_pct>=0?'ok':'warn')+'"></span>'+
    '24h '+(tick.change_pct>=0?'+':'')+num(tick.change_pct)+'%</span>');
  pills.push('<span class="pill"><span class="dot '+(risk.veredicto==='PASS'?'ok':'warn')+'"></span>'+
    'Riesgo: '+(risk.veredicto||'—')+'</span>');
  pills.push('<span class="pill">Modo '+(pipe.mode==='live'?'REAL':'papel')+'</span>');
  document.getElementById('hdr-pills').innerHTML = pills.join('');
  document.getElementById('cfg-budget').textContent = num((st.config||{}).budget_usdt,0);

  // KPIs
  var kpis = [
    ['Precio', num(tick.last), 'USDT · mercado Binance', 'neutral'],
    ['Setups detectados', ((steps.escaneo||{}).setups||[]).length?((steps.escaneo||{}).setups||[]).join(', '):'ninguno',
      'reglas del escaner sobre cierres diarios','neutral'],
    ['Objetivo en simulacion', pct(mc.p_target), 'de '+num(mc.replays,0)+' replays','neutral'],
    ['Patrimonio', num(wallet.equity_usdt), 'USDT · efectivo '+num(wallet.cash), (wallet.realized_pnl>=0?'up':'down')]
  ];
  document.getElementById('kpis').innerHTML = kpis.map(function(k){
    return '<div class="card"><h2>'+esc(k[0])+'</h2><div class="kpi '+k[3]+'">'+esc(k[1])+
      (k[0]==='Precio'?' <small>USDT</small>':'')+'</div><div class="note">'+esc(k[2])+'</div></div>';
  }).join('');

  // Pipeline
  var scanSetups = (steps.escaneo||{}).setups||[];
  var stepRows = [
    ['Escaner', scanSetups.length?scanSetups.join(', '):'sin setups'],
    ['Plan', plan?('entrada '+num(plan.entry)+' · stop '+num(plan.stop)+' · 2R'):((steps.plan||{}).estado||'—')],
    ['Time Machine', mc.replays?(pct(mc.p_target)+' objetivo / '+pct(mc.p_stop)+' stop'):'—'],
    ['Tamano', size.qty?(num(size.qty,8)+' '+st.symbol+' ('+num(size.notional)+' USDT)'):'—'],
    ['Riesgo', risk.veredicto||'—'],
    ['Ejecucion', (steps.ejecucion||{}).estado||'—']
  ];
  document.getElementById('steps').innerHTML = stepRows.map(function(x){
    return '<div class="step"><b>'+esc(x[0])+'</b>'+esc(x[1])+'</div>';
  }).join('');

  // Plan
  if(plan){
    var loss = plan.entry-plan.stop;
    document.getElementById('plan').innerHTML =
      '<table><tbody>'+
      '<tr><td>Entrada</td><td style="text-align:right">'+num(plan.entry)+'</td></tr>'+
      '<tr><td>Stop</td><td style="text-align:right" class="down">'+num(plan.stop)+' (-'+num(loss)+')</td></tr>'+
      '<tr><td>Objetivo</td><td style="text-align:right" class="up">'+num(plan.target)+' (+'+num(plan.target-plan.entry)+')</td></tr>'+
      '<tr><td>Riesgo/beneficio</td><td style="text-align:right">'+num(plan.reward_risk)+' : 1</td></tr>'+
      '<tr><td>Hora de entrada</td><td style="text-align:right">'+esc(plan.entry_time)+'</td></tr>'+
      '<tr><td>Rango de apertura</td><td style="text-align:right">'+num(plan.opening_range.low)+' – '+num(plan.opening_range.high)+'</td></tr>'+
      '<tr><td>Tamano</td><td style="text-align:right">'+num(size.qty,8)+' '+esc(st.symbol)+' ('+num(size.notional)+' USDT)</td></tr>'+
      '<tr><td>Perdida maxima</td><td style="text-align:right">'+num(size.max_loss_usdt)+' USDT</td></tr>'+
      '</tbody></table>';
  } else {
    document.getElementById('plan').innerHTML = '<div class="note">'+
      esc((steps.plan||{}).estado||'Sin plan todavia: el agente espera un giro de ruptura.')+'</div>';
  }

  // Time machine
  if(mc.replays){
    var v = tm.veredicto||'';
    var vclass = /Strongly toward the target|Leans toward the target/.test(v)?'good':(/stop/.test(v)?'bad':'');
    document.getElementById('tm').innerHTML =
      '<div class="bars">'+
      bar('Objetivo primero', mc.p_target, 'var(--green)')+
      bar('Stop primero', mc.p_stop, 'var(--red)')+
      bar('Ninguno', mc.p_neither, 'var(--amber)')+
      '</div>'+
      '<div class="verdict '+vclass+'">'+esc(veredictoEs(v))+'</div>'+
      (tm.notas&&tm.notas.length?'<ul class="reasons">'+tm.notas.map(function(n){return '<li>'+esc(n)+'</li>';}).join('')+'</ul>':'')+
      '<div class="note" style="margin-top:9px">R medio '+num(mc.avg_R,3)+' · precio al cierre mediano '+num(mc.median_close)+
      ' · ventana '+num(mc.bars_left,0)+' barras</div>';
  } else {
    document.getElementById('tm').innerHTML = '<div class="note">'+esc((tm.error||'Sin simulacion todavia.'))+'</div>';
  }

  // Odds detail
  document.getElementById('odds').innerHTML =
    '<table><tbody>'+
    row('Replays', num(mc.replays,0))+
    row('Semilla', num(mc.seed,0))+
    row('Probabilidad de objetivo', pct(mc.p_target))+
    row('Probabilidad de stop', pct(mc.p_stop))+
    row('Ninguno de los dos', pct(mc.p_neither))+
    row('Cierre en verde', pct(mc.p_green))+
    row('R medio', num(mc.avg_R,3))+
    row('Precio mediano al cierre', num(mc.median_close))+
    row('Percentil 5 / 95', num(mc.p5_close)+' / '+num(mc.p95_close))+
    '</tbody></table>';

  // Scanner
  var un = st.universo||{}, hits = un.hits||[];
  var html = '<table><thead><tr><th>Par</th><th>Setups</th><th>Ultimo</th><th>24h</th></tr></thead><tbody>';
  if(!hits.length){ html += '<tr><td colspan="4" class="note">Ningun par del universo cumple un setup ahora.</td></tr>'; }
  hits.forEach(function(h){
    html += '<tr><td><b>'+esc(h.symbol)+'</b></td><td>'+
      (h.setups||[]).map(function(x){return '<span class="tag setup">'+esc(x)+'</span>';}).join(' ')+
      '</td><td>'+num(h.last)+'</td><td class="'+(h.change_pct>=0?'up':'down')+'">'+
      (h.change_pct>=0?'+':'')+num(h.change_pct)+'%</td></tr>';
  });
  html += '</tbody></table>';
  document.getElementById('scan').innerHTML = html;

  // Strategy view
  var strat = st.estrategia||{};
  if(strat.regla){
    var rg = strat.regla;
    document.getElementById('strategy').innerHTML =
      '<table><tbody>'+
      row('Cruce de medias', 'EMA '+rg.fast+' / '+rg.slow)+
      row('Filtro de tendencia', 'precio sobre la media de '+rg.trend_ma+' dias')+
      row('Objetivo', rg.exit_r+'R')+
      row('Stop', rg.atr_mult+' x ATR diario')+
      row('Maximo en posicion', rg.max_hold+' barras de 5 minutos')+
      row('Operaciones (180 dias)', strat.operaciones)+
      row('Aciertos', strat.win_rate+'%')+
      row('R medio', num(strat.avg_R,4))+
      '</tbody></table>'+
      '<div class="note" style="margin-top:9px">Medido sobre los ultimos 180 dias, antes de comisiones.</div>';
  } else {
    document.getElementById('strategy').innerHTML = '<div class="note">'+
      esc(strat.error||'Sin medicion todavia.')+'</div>';
  }

  // Equity curve
  var curva = st.curva||[];
  if(curva.length>1){
    var vals = curva.map(function(c){return c.equity;});
    var mn = Math.min.apply(null,vals), mx = Math.max.apply(null,vals);
    var W=560,H=150,P=28;
    var pts = vals.map(function(v,i){
      var x = P + (W-2*P) * (vals.length>1 ? i/(vals.length-1) : 0);
      var y = H-P - (H-2*P) * ((mx-mn)>0 ? (v-mn)/(mx-mn) : 0.5);
      return x.toFixed(1)+','+y.toFixed(1);
    }).join(' ');
    document.getElementById('equity').innerHTML =
      '<svg viewBox="0 0 '+W+' '+H+'" width="100%" height="'+(H)+'" role="img">'+
      '<rect x="0" y="0" width="'+W+'" height="'+H+'" fill="#12171f" rx="8"/>'+
      '<polyline points="'+pts+'" fill="none" stroke="'+((vals[vals.length-1]>=vals[0])?'#3fb950':'#f85149')+'" stroke-width="2" stroke-linejoin="round"/>'+
      '<text x="'+P+'" y="16" fill="#9fb0c3" font-size="11">'+num(mx)+' max</text>'+
      '<text x="'+P+'" y="'+(H-8)+'" fill="#9fb0c3" font-size="11">'+num(mn)+' min</text>'+
      '<text x="'+(W-P)+'" y="16" fill="#9fb0c3" font-size="11" text-anchor="end">actual '+num(vals[vals.length-1])+' USDT</text>'+
      '</svg>'+
      '<div class="note" style="margin-top:6px">'+curva.length+' puntos de patrimonio, en USDT</div>';
  } else {
    document.getElementById('equity').innerHTML = '<div class="note">Todavia no hay curva: el bot abre su primera posicion.</div>';
  }

  // Wallet
  var pos = wallet.positions||[];
  var wh = '<table><tbody>'+row('Efectivo', num(wallet.cash)+' USDT')+
    row('Valor de posiciones', num((wallet.equity_usdt||0)-(wallet.cash||0))+' USDT')+
    row('Patrimonio', num(wallet.equity_usdt)+' USDT')+
    row('PnL realizado', num(wallet.realized_pnl)+' USDT')+'</tbody></table>';
  if(pos.length){
    wh += '<table style="margin-top:12px"><thead><tr><th>Par</th><th>Cantidad</th><th>Entrada</th><th>Stop</th><th>Objetivo</th><th>No realizada</th></tr></thead><tbody>';
    pos.forEach(function(p){
      wh += '<tr><td><b>'+esc(p.symbol)+'</b></td><td>'+num(p.qty,8)+'</td><td>'+num(p.entry)+'</td>'+
        '<td class="down">'+num(p.stop)+'</td><td class="up">'+num(p.target)+'</td>'+
        '<td class="'+(p.unrealized_usdt>=0?'up':'down')+'">'+num(p.unrealized_usdt)+'</td></tr>';
    });
    wh += '</tbody></table>';
  }
  document.getElementById('wallet').innerHTML = wh;

  // Trades
  var tr = st.operaciones||[];
  var th = '<table><thead><tr><th>Fecha</th><th>Par</th><th>Lado</th><th>Cantidad</th><th>Entrada</th><th>Stop</th><th>Objetivo</th><th>PnL</th><th>Estado</th></tr></thead><tbody>';
  if(!tr.length){ th += '<tr><td colspan="9" class="note">Todavia no hay operaciones registradas.</td></tr>'; }
  tr.slice().reverse().forEach(function(t){
    th += '<tr><td>'+esc(t.date)+'</td><td>'+esc(t.symbol)+'</td>'+
      '<td><span class="tag '+(t.side==='buy'?'buy':'sell')+'">'+esc(t.side)+'</span></td>'+
      '<td>'+num(t.qty,8)+'</td><td>'+num(t.entry)+'</td><td class="down">'+num(t.stop)+'</td>'+
      '<td class="up">'+num(t.target)+'</td>'+
      '<td class="'+(t.pnl_usdt>=0?'up':'down')+'">'+num(t.pnl_usdt)+'</td>'+
      '<td>'+esc(t.status)+'</td></tr>';
  });
  th += '</tbody></table>';
  document.getElementById('trades').innerHTML = th;

  // History
  var hist = tm.historia||{}, htr = tm.historial||[];
  var hh = '<div class="note" style="margin-bottom:10px">La misma regla (giro de ruptura del rango de apertura, stop en la mitad del rango, objetivo 2R) '+
    'corrida sobre '+(hist.sessions||0)+' dias completos anteriores. Disparo en '+(hist.triggered||0)+' de ellos.</div>';
  if(htr.length){
    hh += '<table><thead><tr><th>Fecha</th><th>Hora</th><th>Entrada</th><th>Stop</th><th>Objetivo</th><th>Resultado</th><th>R</th></tr></thead><tbody>';
    htr.slice().reverse().forEach(function(t){
      var oc = t.outcome==='target'?'<span class="tag pass">objetivo</span>':
               t.outcome==='stop'?'<span class="tag block">stop</span>':'<span class="tag amber">sin cerrar</span>';
      hh += '<tr><td>'+esc(t.date)+'</td><td>'+esc(t.time)+'</td><td>'+num(t.entry)+'</td>'+
        '<td>'+num(t.stop)+'</td><td>'+num(t.target)+'</td><td>'+oc+'</td>'+
        '<td class="'+(t.R>=0?'up':'down')+'">'+num(t.R)+'</td></tr>';
    });
    hh += '</tbody></table>';
  }
  document.getElementById('history').innerHTML = hh;

  var nh = (st.hoy?st.hoy.trades:0);
  document.getElementById('foot').innerHTML =
    'Motor: day-trader-skill de Jakeschincariol (MIT) adaptado a Binance · datos de mercado publicos de Binance · '+
    'la sesion es el dia UTC completo (288 barras de 5 minutos) porque cripto opera 24/7 · '+
    'la simulacion usa las barras propias del par, no es una prediccion · '+
    'hoy: '+nh+(nh===1?' operacion':' operaciones')+'.';

  if(pipe.error){
    document.getElementById('foot').innerHTML = '<span class="down">Error de la pasada: '+esc(pipe.error)+'</span>';
  }
}

function veredictoEs(v){
  if(!v) return '';
  var s = String(v);
  s = s.replace(/Close to a coin flip/gi,'Cerca de una moneda al aire');
  s = s.replace(/Close to break-even/gi,'Cerca del equilibrio');
  s = s.replace(/Strongly toward the target/gi,'Fuertemente a favor del objetivo');
  s = s.replace(/Strongly toward the stop/gi,'Fuertemente a favor del stop');
  s = s.replace(/Leans toward the target/gi,'Se inclina hacia el objetivo');
  s = s.replace(/Leans toward the stop/gi,'Se inclina hacia el stop');
  s = s.replace(/No replay reached the target or the stop/gi,'Ninguna simulacion llego al objetivo ni al stop');
  s = s.replace(/target first/gi,'objetivo primero');
  s = s.replace(/stop first/gi,'stop primero');
  s = s.replace(/at (\d+(?:\.\d+)?)R the target has to come first in (\d+) % of the replays that hit one side; it did in (\d+) %/gi,
    'a $1R el objetivo tiene que llegar primero en el $2 % de las simulaciones que tocaron un lado; llego en el $3 %');
  s = s.replace(/the price at ([\d:]+) decides every one/gi,'el precio al cierre decide cada una');
  return s;
}

function bar(label,v,color){
  var p = Math.max(0,Math.min(1,(v||0)));
  return '<div class="barrow"><span>'+esc(label)+'</span><span class="track"><span class="fill" style="width:'+
    (p*100).toFixed(1)+'%;background:'+color+'"></span></span><span style="text-align:right">'+pct(v)+'</span></div>';
}
function row(k,v){return '<tr><td>'+esc(k)+'</td><td style="text-align:right"><b>'+esc(v)+'</b></td></tr>';}

function load(){
  fetch('https://n8n.207-180-234-18.sslip.io/webhook/estado-slZvFAaR-OCUL15wZxUiHBFF')
    .then(function(r){return r.json();}).then(render).catch(function(e){
    document.getElementById('hdr-sub').textContent = 'No se pudo leer el estado: '+e;
  });
}
load();
setInterval(load, 60000);
</script>
</body>
</html>
"""


def render(symbol="BTCUSDT"):
    return HTML
