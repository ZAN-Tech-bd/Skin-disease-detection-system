// Single-page dashboard served by the board at http://192.168.4.1  (no emoji, inline SVG icons)
#pragma once
static const char DASHBOARD_HTML[] PROGMEM = R"HTML(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Skin Scanner</title>
<style>
:root{--bg:#f4f7f8;--card:#fff;--ink:#0f1f24;--mute:#64767d;--line:#e3eaec;--brand:#0f766e;--rose:#e11d48;--blue:#2563eb}
@media(prefers-color-scheme:dark){:root{--bg:#0d1417;--card:#152126;--ink:#e8f1f3;--mute:#8aa0a7;--line:#22333a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1000px;margin:0 auto;padding:18px}
header{display:flex;align-items:center;gap:12px;margin-bottom:16px}
header svg{width:30px;height:30px;color:var(--brand)}h1{font-size:1.35rem;margin:0}header p{margin:0;color:var(--mute);font-size:.85rem}
.pill{margin-left:auto;display:flex;align-items:center;gap:6px;font-size:.8rem;padding:5px 11px;border-radius:99px;background:var(--card);border:1px solid var(--line)}
.dot{width:8px;height:8px;border-radius:50%;background:#9aa9ae}.dot.on{background:#16a34a}
.grid{display:grid;gap:14px;grid-template-columns:1fr 1fr}@media(max-width:700px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:16px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.k{display:flex;align-items:center;gap:8px;color:var(--mute);font-size:.78rem;text-transform:uppercase;letter-spacing:.07em}
.k svg{width:18px;height:18px}.v{font-size:2.5rem;font-weight:700;margin-top:6px}.v small{font-size:1rem;font-weight:500;color:var(--mute)}
.hint{color:var(--mute);font-size:.8rem;min-height:1.1em}
.full{grid-column:1/-1}canvas{width:100%;height:150px;display:block}
img{width:100%;border-radius:12px;display:block;background:#0003;aspect-ratio:4/3;object-fit:cover}
.prog{height:8px;border-radius:8px;background:var(--line);overflow:hidden;margin:10px 0 4px}.prog>div{height:100%;width:0;background:var(--brand);transition:width .4s}
.badge{display:inline-block;font-size:.75rem;font-weight:600;padding:3px 10px;border-radius:99px;background:var(--line);color:var(--mute)}
.badge.done{background:rgba(22,163,74,.15);color:#16a34a}.badge.meas{background:rgba(37,99,235,.15);color:#2563eb}
button{font:inherit;font-weight:600;border:1px solid var(--brand);color:var(--brand);background:transparent;border-radius:12px;padding:8px 14px;cursor:pointer}
button svg{width:16px;height:16px;vertical-align:-3px;margin-right:6px}
.info{display:flex;gap:10px;align-items:flex-start;background:rgba(15,118,110,.1);border:1px solid rgba(15,118,110,.35);border-radius:14px;padding:12px 14px;font-size:.88rem}
.info svg{width:20px;height:20px;flex:none;color:var(--brand);margin-top:1px}
</style></head><body><div class="wrap">
<header><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z"/><path d="M12 8v6M9 11h6"/></svg>
<div><h1>Skin Scanner</h1><p>Live health monitor</p></div><div class="pill"><span class="dot" id="dot"></span><span id="st">Connecting</span></div></header>
<div class="grid">
<div class="card full"><div class="k">Measurement <span class="badge" id="mb">Ready</span><span style="margin-left:auto"><button id="rs" onclick="fetch('/api/reset').then(tick)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>New measurement</button></span></div>
<div class="prog"><div id="pg"></div></div><div class="hint" id="mh">Place a fingertip over the sensor and hold still for about 15 seconds.</div></div>
<div class="card"><div class="k"><svg viewBox="0 0 24 24" fill="none" stroke="#e11d48" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/></svg>Heart rate</div>
<div class="v"><span id="bpm">--</span> <small>bpm</small></div><div class="hint" id="fh"></div></div>
<div class="card"><div class="k"><svg viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.7s7 6.6 7 11.3a7 7 0 0 1-14 0c0-4.7 7-11.3 7-11.3z"/></svg>Oxygen (SpO2)</div>
<div class="v"><span id="spo2">--</span> <small>%</small></div><div class="hint">Approximate value, not a medical measurement</div></div>
<div class="card full"><div class="k"><svg viewBox="0 0 24 24" fill="none" stroke="#f97316" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z"/></svg>Body temperature</div>
<div class="v"><span id="bt">--</span> <small>&deg;C</small></div><div class="hint" id="bth">Touch the sensor with a finger to check</div></div>
<div class="card full"><div class="k"><svg viewBox="0 0 24 24" fill="none" stroke="#0f766e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>ECG</div>
<canvas id="ecg" width="900" height="150"></canvas><div class="hint" id="eh"></div></div>
<div class="card full"><div class="k"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>Camera<span style="margin-left:auto"><button id="cb" onclick="setCam(!camOn)">Start camera</button></span></div>
<div style="height:8px"></div><img id="cam" alt="Live camera" style="display:none"><div class="hint" id="ch">Camera is off. It starts when you press the device button or tap Start camera.</div><div class="hint" id="bh" style="margin-top:8px"></div></div>
<div class="info full"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>
<div><b>Skin analysis needs the PC.</b> Sensors and camera work here on their own. To check a photo with the AI model, connect the board to the PC with the USB cable and open the Skin Check app.</div></div>
</div></div>
<script>
const $=id=>document.getElementById(id);let busy=false;
async function j(u){const r=await fetch(u,{cache:'no-store'});return r.json()}
let snap=null,snapFor='';
async function tick(){if(busy)return;busy=true;try{
 const s=await j('/api/sensors');$('dot').className='dot on';$('st').textContent='Connected';
 const done=s.state==='done',meas=s.state==='measuring';
 $('mb').textContent=done?'Done':meas?'Measuring':'Ready';$('mb').className='badge '+(done?'done':meas?'meas':'');
 $('pg').style.width=s.progress+'%';
 $('mh').textContent=done?'Result is saved. Press New measurement or double-click the device button for the next person.':meas?'Keep your finger still...':(s.max30102_ok?'Place a fingertip over the sensor and hold still for about 15 seconds.':'Heart sensor not detected');
 const bpm=done?s.res_bpm:(s.max_bpm??s.pulse_bpm),sp=done?s.res_spo2:s.spo2;
 $('bpm').textContent=bpm??'--';$('spo2').textContent=sp??'--';
 $('fh').textContent=done?'Final result':'';
 $('bt').textContent=s.temp_c==null?'--':s.temp_c.toFixed(1);
 $('bth').textContent=s.temp_c==null?'Temperature sensor not detected':(s.temp_hot?'Warm: skin contact':'Touch the sensor with a finger and wait a few seconds');
 if(done){if(!snap){snap=(await j('/api/result')).ecg}draw(snap,!snap.length)}else{snap=null;const e=await j('/api/ecg');draw(e.s,s.ecg_leads_off)}
 $('bh').textContent=s.button?'Button pressed':'';if(s.button&&!camOn)setCam(true);
}catch(x){$('dot').className='dot';$('st').textContent='Offline'}busy=false}
function draw(a,off){const c=$('ecg'),g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);
 $('eh').textContent=off?'Attach the ECG electrodes to see the waveform':'';if(off||!a.length)return;
 let lo=Math.min(...a),hi=Math.max(...a);if(hi-lo<50){hi=lo+50}
 g.strokeStyle='#0f766e';g.lineWidth=2;g.beginPath();
 a.forEach((v,i)=>{const x=i/(a.length-1)*c.width,y=c.height-8-(v-lo)/(hi-lo)*(c.height-16);i?g.lineTo(x,y):g.moveTo(x,y)});g.stroke()}
const cam=$('cam');let camOn=false;
function setCam(on){camOn=on;$('cb').textContent=on?'Stop camera':'Start camera';cam.style.display=on?'block':'none';
 $('ch').style.display=on?'none':'';if(on)cam.src='/frame.jpg?'+Date.now();else cam.removeAttribute('src')}
cam.onload=()=>{if(camOn)setTimeout(()=>cam.src='/frame.jpg?'+Date.now(),120)};cam.onerror=()=>{if(camOn)setTimeout(()=>cam.src='/frame.jpg?'+Date.now(),1000)};
setInterval(tick,700);tick();
</script></body></html>)HTML";
