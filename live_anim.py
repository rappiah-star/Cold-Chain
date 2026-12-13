"""Live animation: stays on screen and receives new data each tick (no reload)."""
import streamlit as st

HTML = '<canvas width="800" height="680" style="width:100%;max-width:680px;display:block;margin:auto"></canvas>'

# JavaScript: redraws every frame; d holds the latest values sent from Python.
JS = r"""
export default function({data, parentElement}){
 const cv=parentElement.querySelector('canvas'); cv.d=data;
 if(cv.on) return; cv.on=true;
 const g=cv.getContext('2d'), A='#ffb627', B='#4cd6ff', W='#eef6ff';
 let o=0, v=0, spin=0, last=performance.now();
 const at=u=>u<100?[320,145-u]:u<340?[420-u,45]:u<510?[80,u-295]:u<750?[u-430,215]:[320,965-u];
 const dot=(x,y,vap,c)=>{g.beginPath();g.arc(x,y,vap?5.5:4,0,7);g.strokeStyle=g.fillStyle=c;g.lineWidth=2;vap?g.stroke():g.fill()};
 const txt=(t,x,y,c,s)=>{g.fillStyle=c||W;g.font=(s||12)+'px sans-serif';g.textAlign='center';g.fillText(t,x,y)};
 function draw(now){
  const d=cv.d, dt=Math.min(.05,(now-last)/1000); last=now;
  const speed=d.flow*45;                       // particle speed follows refrigerant flow
  o=(o+dt*speed)%820; v=(v+dt*speed*2)%400; spin+=dt*d.flow*4;
  g.setTransform(2,0,0,2,0,0); g.fillStyle='#0b1d33'; g.fillRect(0,0,400,340);
  g.strokeStyle='#294a70'; g.lineWidth=18; g.strokeRect(80,45,240,170);
  g.fillStyle='#132c4a'; g.strokeStyle=W; g.lineWidth=2;
  [[140,25],[140,195]].forEach(a=>{g.fillRect(a[0],a[1],120,40);g.strokeRect(a[0],a[1],120,40)});
  g.beginPath();g.arc(320,145,24,0,7);g.fill();g.stroke();
  g.beginPath();g.moveTo(320-18*Math.cos(spin),145-18*Math.sin(spin));g.lineTo(320+18*Math.cos(spin),145+18*Math.sin(spin));g.stroke();
  g.beginPath();g.moveTo(66,113);g.lineTo(94,113);g.lineTo(66,147);g.lineTo(94,147);g.closePath();g.stroke();
  for(let k=0;k<64;k++){let u=(o+k*820/64)%820,h=(k*.618)%1,p=at(u),
    q=u<160?1:u<280?1-(u-160)/120:u<425?0:u<570?d.x:u<690?d.x+(1-d.x)*(u-570)/120:1;
    dot(p[0],p[1],h<q,u<425?A:B)}
  const col=d.T<2?B:d.T>8?'#ff6b57':'#63e6a8';
  txt(d.T.toFixed(1)+' \u00b0C',200,128,col,26); txt(d.door?'DOOR OPEN':'vaccine fridge',200,146,d.door?'#ff6b57':W);
  txt('Condenser: '+d.QH.toFixed(0)+' W out',200,16,A); txt('Evaporator: '+d.Q.toFixed(0)+' W cooling',200,252,B);
  txt(d.W>0?'Compressor '+d.W.toFixed(0)+' W':'Compressor OFF',325,185); txt('Valve '+d.flow.toFixed(1)+' g/s',52,185);
  txt((d.sun>0?'\u2600\ufe0f ':'\ud83c\udf19 ')+String(Math.floor(d.hour)).padStart(2,'0')+':00  air '+d.Ta.toFixed(0)+' \u00b0C  battery '+d.battery.toFixed(0)+' Wh',200,272);
  for(let k=0;k<50;k++){let x=(v+k*8)%400,h=(k*.618)%1,w=x<150?14:x<190?14-(x-150)*.27:x<210?3:x<250?3+(x-210)*.3:15;
    dot(x,294+(((k*.377)%1)*2-1)*w,x>200&&h<d.x,x<200?A:B)}
  // vaccine vials: green = safe, grey with a cross = spoiled
  for(let k=0;k<10;k++){const x=105+k*20, ok=k<d.vials;
    g.fillStyle=ok?col:'#56657a'; g.fillRect(x,318,11,19); g.fillStyle=W; g.fillRect(x+2,313,7,5);
    if(!ok) txt('\u2715',x+6,332,'#ff6b57',13)}
  if(cv.isConnected) requestAnimationFrame(draw); else cv.on=false;
 }
 requestAnimationFrame(draw);
}
"""
_component = st.components.v2.component("cold_chain_live", html=HTML, js=JS)

def show_live(data):
    _component(data=data, key="live_animation", height=610)
