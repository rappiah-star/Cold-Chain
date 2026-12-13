"""Live animation: one canvas that keeps running and receives new data each tick."""
import streamlit as st

HTML = '<canvas width="800" height="740" style="width:100%;max-width:700px;display:block;margin:auto;cursor:pointer"></canvas>'

# JavaScript redraws every frame from the latest data d. Clicking a component opens its panel.
JS = r"""
export default function({data, parentElement}){
 const cv=parentElement.querySelector('canvas'); cv.d=data;
 if(cv.on) return; cv.on=true; cv.sel=null;
 const g=cv.getContext('2d'), A='#ffb627', B='#4cd6ff', W='#eef6ff', R='#ff6b57';
 let o=0, v=0, spin=0, last=performance.now();
 cv.onclick=e=>{const r=cv.getBoundingClientRect(), x=(e.clientX-r.left)*400/r.width, y=(e.clientY-r.top)*370/r.height;
  let s=null;
  if(Math.hypot(x-340,y-140)<30) s='Compressor';
  else if(x>130&&x<270&&y>28&&y<72) s='Condenser';
  else if(x>35&&x<85&&y>115&&y<165) s='Valve';
  else if(x>130&&x<270&&y>208&&y<252) s='Evaporator';
  cv.sel=(s===cv.sel)?null:s;};
 const at=u=>u<90?[340,140-u]:u<370?[340-(u-90),50]:u<550?[60,50+u-370]:u<830?[60+u-550,230]:[340,230-(u-830)];
 const dot=(x,y,vap,c)=>{g.beginPath();g.arc(x,y,vap?4.5:3.2,0,7);g.strokeStyle=g.fillStyle=c;g.lineWidth=1.6;vap?g.stroke():g.fill()};
 const txt=(t,x,y,c,s,a)=>{g.fillStyle=c||W;g.font=(s||11)+'px sans-serif';g.textAlign=a||'center';g.fillText(t,x,y)};
 const arrow=(x,y,dx,dy,c)=>{g.fillStyle=c;g.beginPath();g.moveTo(x+dx*8,y+dy*8);g.lineTo(x-dy*6-dx*5,y+dx*6-dy*5);g.lineTo(x+dy*6-dx*5,y-dx*6-dy*5);g.closePath();g.fill()};
 const gauge=(x,y,T,lo,hi)=>{const f=Math.max(0,Math.min(1,(T-lo)/(hi-lo)));g.fillStyle='#294a70';g.fillRect(x-25,y,50,4);g.fillStyle=f>.5?A:B;g.fillRect(x-25,y,50*f,4)};
 function draw(now){
  const d=cv.d, dt=Math.min(.05,(now-last)/1000); last=now;
  const sp=d.flow*45; o=(o+dt*sp)%920; v=(v+dt*sp*2)%400; spin+=dt*d.flow*4;
  g.setTransform(2,0,0,2,0,0); g.fillStyle='#0b1d33'; g.fillRect(0,0,400,370);
  // hot and cold side bands
  g.fillStyle='rgba(255,182,39,.10)'; g.fillRect(40,6,320,142); g.fillStyle='rgba(76,214,255,.10)'; g.fillRect(40,148,320,128);
  txt('HOT SIDE: heat released to outdoor air',200,17,A,11); txt('COLD SIDE: heat absorbed from the fridge',200,271,B,11);
  g.strokeStyle='#294a70'; g.lineWidth=16; g.strokeRect(60,50,280,180);
  [[100,50,-1,0,A],[300,50,-1,0,A],[100,230,1,0,B],[300,230,1,0,B],[60,90,0,1,A],[60,190,0,1,B],[340,90,0,-1,A],[340,190,0,-1,B]].forEach(a=>arrow(...a.slice(0,4),a[4]));
  // components with name, temperature and a small gauge
  const box=(x,y,name,T,P,c,lo,hi)=>{g.fillStyle='#132c4a';g.strokeStyle=cv.sel===name?'#fff':c;g.lineWidth=cv.sel===name?3:1.5;g.fillRect(x,y,120,40);g.strokeRect(x,y,120,40);
    txt(name,x+60,y+13,W,11); txt(T.toFixed(0)+' °C  '+P.toFixed(0)+' kPa',x+60,y+27,c,10); gauge(x+60,y+32,T,lo,hi)};
  box(140,30,'Condenser',d.T3,d.Ph,A,-20,90); box(140,210,'Evaporator',d.T4,d.Pl,B,-20,90);
  g.fillStyle='#132c4a'; g.strokeStyle=cv.sel==='Compressor'?'#fff':A; g.lineWidth=cv.sel==='Compressor'?3:1.5;
  g.beginPath();g.arc(340,140,26,0,7);g.fill();g.stroke();
  g.strokeStyle=W;g.lineWidth=2;g.beginPath();g.moveTo(340-16*Math.cos(spin),140-16*Math.sin(spin));g.lineTo(340+16*Math.cos(spin),140+16*Math.sin(spin));g.stroke();
  txt('Compr.',398,176,W,9,'right'); txt(d.T2.toFixed(0)+' °C',398,188,A,9,'right'); txt(d.W.toFixed(0)+' W',398,200,A,9,'right');
  g.fillStyle='#132c4a'; g.strokeStyle=cv.sel==='Valve'?'#fff':B; g.lineWidth=cv.sel==='Valve'?3:1.5;
  g.beginPath();g.moveTo(46,122);g.lineTo(74,122);g.lineTo(46,158);g.lineTo(74,158);g.closePath();g.fill();g.stroke();
  txt('Valve',42,138,W,9,'right'); txt(d.flow.toFixed(2),42,150,B,9,'right'); txt('g/s',42,161,B,9,'right');
  // refrigerant particles: filled = liquid, ring = vapor
  for(let k=0;k<72;k++){let u=(o+k*920/72)%920,h=(k*.618)%1,p=at(u),
    q=u<170?1:u<290?1-(u-170)/120:u<460?0:u<630?d.x:u<750?d.x+(1-d.x)*(u-630)/120:1;
    dot(p[0],p[1],h<q,u<460?A:B)}
  // fridge: temperature, status and vials
  const col=d.T<2?B:d.T>8?R:'#63e6a8';
  if(!cv.sel){
   txt(d.T.toFixed(1)+' °C',200,100,col,28); txt(d.door?'DOOR OPEN':'vaccine fridge',200,117,d.door?R:W,11);
   for(let k=0;k<10;k++){const x=100+k*21,ok=k<d.vials;g.fillStyle=ok?col:'#56657a';g.fillRect(x,128,12,20);g.fillStyle=W;g.fillRect(x+2,123,8,5);if(!ok)txt('✕',x+6,143,R,12)}
   txt('Cooling '+d.Q.toFixed(0)+' W   Power '+d.W.toFixed(0)+' W   COP '+d.cop.toFixed(2),200,168,W,11);
   txt((d.sun>0?'☀️ ':'🌙 ')+String(Math.floor(d.hour)).padStart(2,'0')+':00   air '+d.Ta.toFixed(0)+' °C   battery '+d.battery.toFixed(0)+' Wh',200,186,W,11);
   txt(d.running?'Running':'Paused • click a component for details',200,203,d.running?'#63e6a8':A,10);
  } else {
   g.fillStyle='#0f2744';g.strokeStyle='#fff';g.lineWidth=1;g.fillRect(85,78,230,120);g.strokeRect(85,78,230,120);
   txt(cv.sel,200,94,A,13); (d.info[cv.sel]||[]).forEach((l,i)=>txt(l,200,112+i*17,W,9.5)); txt('click again to close',200,192,'#9db3cc',8.5);
  }
  if(d.fault){const pulse=.6+.4*Math.sin(now/180);g.fillStyle='rgba(255,107,87,'+pulse+')';g.fillRect(70,279,260,22);txt('FAULT: '+d.fault,200,294,'#fff',12)}
  // valve close-up: liquid flashing into vapor
  g.strokeStyle=W;g.lineWidth=2;[-1,1].forEach(s=>{g.beginPath();g.moveTo(0,322+s*16);g.lineTo(150,322+s*16);g.lineTo(190,322+s*3);g.lineTo(210,322+s*3);g.lineTo(250,322+s*18);g.lineTo(400,322+s*18);g.stroke()});
  for(let k=0;k<45;k++){let x=(v+k*9)%400,h=(k*.618)%1,w=x<150?14:x<190?14-(x-150)*.27:x<210?3:x<250?3+(x-210)*.37:17;dot(x,322+(((k*.377)%1)*2-1)*w,x>200&&h<d.x,x<200?A:B)}
  txt('Inside the valve: '+(d.x*100).toFixed(0)+'% of the liquid flashes to vapor',200,357,W,10);
  if(cv.isConnected) requestAnimationFrame(draw); else cv.on=false;
 }
 requestAnimationFrame(draw);
}
"""
_component = st.components.v2.component("cold_chain_live2", html=HTML, js=JS)

def show_live(data):
    _component(data=data, key="live_animation", height=660)
