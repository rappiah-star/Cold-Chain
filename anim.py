"""Animated refrigerant loop, valve close-up and 24 h playback (HTML canvas)."""
import json
import streamlit as st

HTML = r"""<body style="margin:0;background:#0b1d33;color:#eef6ff;font:14px Trebuchet MS,sans-serif">
<button id=p>Pause</button> <button id=r>Restart</button> <button id=s>Slow motion</button> <span id=i></span>
<canvas id=c width=800 height=780 style="width:100%;max-width:640px;display:block;margin:auto"></canvas>
<script>
const F=__DATA__,g=c.getContext('2d');let t=0,o=0,play=!matchMedia('(prefers-reduced-motion:reduce)').matches,sl=1,last=0;
p.textContent=play?'Pause':'Play';p.onclick=()=>{play=!play;p.textContent=play?'Pause':'Play'};r.onclick=()=>{t=0};s.onclick=()=>sl=sl<1?1:.3;
const A='#ffb627',B='#4cd6ff';
function at(u){return u<100?[320,145-u]:u<340?[420-u,45]:u<510?[80,u-295]:u<750?[u-430,215]:[320,965-u]}
function dot(x,y,v,col,z){g.beginPath();g.arc(x,y,v?z*1.5:z,0,7);g.strokeStyle=g.fillStyle=col;g.lineWidth=2;v?g.stroke():g.fill()}
function txt(a,x,y,col){g.fillStyle=col||'#eef6ff';g.textAlign='center';g.fillText(a,x,y)}
function draw(n){let d=Math.min(.05,(n-last)/1000);last=n;if(play){t=(t+d*6*sl)%F.length}
let f=F[Math.floor(t)];if(play&&f.W>0){o+=d*sl*90}
g.setTransform(2,0,0,2,0,0);g.clearRect(0,0,400,390);g.font='12px Trebuchet MS';
g.strokeStyle='#294a70';g.lineWidth=18;g.beginPath();g.moveTo(320,145);[[320,45],[80,45],[80,215],[320,215],[320,145]].forEach(a=>g.lineTo(...a));g.stroke();
g.fillStyle='#132c4a';g.strokeStyle='#eef6ff';g.lineWidth=2;[[140,25],[140,195]].forEach(a=>{g.fillRect(...a,120,40);g.strokeRect(...a,120,40)});
for(const[x,y]of[[320,145]]){g.beginPath();g.arc(x,y,24,0,7);g.stroke();let q=o/15;g.beginPath();g.moveTo(x-18*Math.cos(q),y-18*Math.sin(q));g.lineTo(x+18*Math.cos(q),y+18*Math.sin(q));g.stroke()}
g.beginPath();g.moveTo(66,113);g.lineTo(94,113);g.lineTo(66,147);g.lineTo(94,147);g.closePath();g.stroke();
for(let k=0;k<64;k++){let u=(o+k*820/64)%820,h=(k*.618)%1,q=u<160?1:u<280?1-(u-160)/120:u<425?0:u<570?f.x:u<690?f.x+(1-f.x)*(u-570)/120:1,a=at(u);dot(...a,h<q,u<425?A:B,3.5)}
txt('Condenser',200,18);txt('heat out '+f.QH.toFixed(0)+' W',200,82,A);txt('Evaporator',200,252);txt('cooling '+f.Q.toFixed(0)+' W',200,186,B);txt('Compressor '+f.W.toFixed(0)+' W',320,185);txt('Valve',44,134);
txt('Inside the valve: '+(f.x*100).toFixed(0)+'% flashes to vapor',200,275);
for(const y of[0,1]){let m=v=>y?660-v:v;g.beginPath();g.moveTo(0,m(290));g.lineTo(150,m(290));g.lineTo(190,m(322));g.lineTo(210,m(322));g.lineTo(250,m(285));g.lineTo(400,m(285));g.stroke()}
for(let k=0;k<70;k++){let x=(o*2+k*400/70)%400,h=(k*.618)%1,w=x<150?35:x<190?35-(x-150)*.7:x<210?7:x<250?7+(x-210)*.8:40;dot(x,330+(((k*.377)%1)*2-1)*w,x>200&&h<f.x*Math.min(1,(x-200)/60),x<200?A:B,3.5)}
if(F.length>1){g.fillStyle=f.T<2?B:f.T>8?'#ff6b57':'#63e6a8';g.font='bold 24px Trebuchet MS';txt(f.T.toFixed(1)+' \u00b0C',200,125,g.fillStyle);g.font='12px Trebuchet MS';txt('vaccine fridge',200,143);
i.textContent=String(Math.floor(f.hour)).padStart(2,'0')+':00, '+(f.sun>0?'\u2600\ufe0f '+f.sun.toFixed(0)+' W':'\ud83c\udf19 night')+', battery '+f.battery.toFixed(0)+' Wh'}
requestAnimationFrame(draw)}requestAnimationFrame(draw)</script></body>"""

def show(frames):
    st.iframe(HTML.replace("__DATA__", json.dumps(frames)), height=840)
