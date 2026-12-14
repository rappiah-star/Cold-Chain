"""Detailed cutaway animation: a vaccine fridge with an openable door, evaporator coil,
compressor, condenser, expansion valve and refrigerant moving through the pipes."""
import streamlit as st

HTML = '<canvas width="800" height="740" style="width:100%;max-width:760px;display:block;margin:auto;cursor:pointer"></canvas>'

JS = r"""
export default function({data, parentElement, setTriggerValue}){
 const cv=parentElement.querySelector('canvas'); cv.d=data; cv.trig=setTriggerValue;
 if(cv.on) return; cv.on=true; cv.sel=null; cv.userOpen=false;
 const g=cv.getContext('2d'), A='#ffb627', B='#4cd6ff', W='#eef6ff', R='#ff6b57', GR='#63e6a8';
 let o=0, v=0, spin=0, last=performance.now(), door=0; const cold=[], warm=[];

 // Refrigerant pipe route: compressor -> condenser -> valve -> evaporator (inside fridge) -> back to compressor
 const P=[[330,180],[330,112],[370,112],[370,94],[250,94],[250,76],[370,76],[370,58],[250,58],[214,58],[190,58],[170,58],
          [40,58],[40,46],[170,46],[170,34],[40,34],[40,24],[392,24],[392,200],[350,200]];
 const SL=[]; let L=0;
 for(let i=0;i<P.length-1;i++){const l=Math.hypot(P[i+1][0]-P[i][0],P[i+1][1]-P[i][1]); SL.push([L,l]); L+=l;}
 const cs=SL[3][0], ce=SL[7][0]+SL[7][1], es=SL[10][0], ee=SL[15][0]+SL[15][1];
 function at(u){u=((u%L)+L)%L; let i=0; while(i<SL.length-1&&u>=SL[i][0]+SL[i][1]) i++;
   const f=(u-SL[i][0])/SL[i][1]; return [P[i][0]+(P[i+1][0]-P[i][0])*f, P[i][1]+(P[i+1][1]-P[i][1])*f, i];}
 // vapor fraction along the loop: hot vapor, condensing, liquid, flashed at the valve, boiling, vapor
 function quality(u,i,x){ if(i<3) return 1; if(i<=7) return 1-(u-cs)/(ce-cs); if(i===8) return 0; if(i===9) return x;
   if(i<=15) return x+(1-x)*(u-es)/(ee-es); return 1;}

 const dot=(x,y,vap,c)=>{g.beginPath();g.arc(x,y,vap?3.6:2.6,0,7);g.strokeStyle=g.fillStyle=c;g.lineWidth=1.5;vap?g.stroke():g.fill()};
 const txt=(t,x,y,c,s,a)=>{g.fillStyle=c||W;g.font=(s||11)+'px sans-serif';g.textAlign=a||'center';g.fillText(t,x,y)};
 function wrap(t,x,y,w,size,lh){const words=t.split(' ');let line='';g.font=size+'px sans-serif';g.textAlign='left';g.fillStyle=W;
   for(const wd of words){const tr=line?line+' '+wd:wd; if(g.measureText(tr).width>w&&line){g.fillText(line,x,y);y+=lh;line=wd}else line=tr}
   g.fillText(line,x,y); return y+lh;}
 const poly=(a,b)=>{g.beginPath();g.moveTo(...P[a]);for(let i=a+1;i<=b;i++)g.lineTo(...P[i]);g.stroke()};

 cv.onclick=e=>{const r=cv.getBoundingClientRect(), x=(e.clientX-r.left)*400/r.width, y=(e.clientY-r.top)*370/r.height; let s=null;
  if(Math.hypot(x-330,y-200)<28) s='Compressor';
  else if(x>240&&x<380&&y>48&&y<102) s='Condenser';
  else if(Math.hypot(x-214,y-58)<16) s='Valve';
  else if(x>30&&x<178&&y>26&&y<64) s='Evaporator';
  else if(x>8&&x<192&&y>14&&y<266){ cv.userOpen=!cv.userOpen; cv.sel=null; if(cv.trig) cv.trig('door', cv.userOpen); return; }
  cv.sel=(s&&s!==cv.sel)?s:null;};

 function draw(now){
  const d=cv.d, dt=Math.min(.05,(now-last)/1000), f=d.fault||''; last=now;
  o=(o+dt*d.flow*60)%L; v=(v+dt*d.flow*120)%400; spin+=dt*d.flow*6;
  const want=(cv.userOpen||d.door)?1:0; door+=(want-door)*Math.min(1,dt*5);
  g.setTransform(2,0,0,2,0,0); g.fillStyle='#0b1d33'; g.fillRect(0,0,400,370);
  const col=d.T<2?B:d.T>8?R:GR;

  // ---- fridge cabinet and interior (tinted by temperature)
  g.fillStyle='#3a4a5e'; g.fillRect(8,14,184,252);
  g.fillStyle=d.T<2?'#0b4a73':d.T>8?'#4d2b2b':'#10304a'; g.fillRect(12,18,176,244);
  txt('COLD SIDE: inside the fridge',100,11,B,9);
  // cold air sinking from the evaporator
  if(d.Q>5) for(let k=0;k<26;k++){const x=40+((k*37)%140), y=66+((now/22*(.6+(k%5)*.12)+k*29)%185);
    g.fillStyle='rgba(150,215,255,.35)'; g.beginPath(); g.arc(x,y,2,0,7); g.fill();}
  // thermometer with the safe 2-8 C band
  g.fillStyle='rgba(99,230,168,.35)'; g.fillRect(17,152.5,12,45); g.fillStyle='#294a70'; g.fillRect(20,100,6,150);
  const hh=(Math.max(-5,Math.min(15,d.T))+5)/20*150; g.fillStyle=col; g.fillRect(20,250-hh,6,hh);
  // shelves and vaccine vials (grey with a cross once spoiled)
  let vi=0;
  [[124,[50,80,110,140]],[178,[60,100,140]],[232,[60,100,140]]].forEach(sh=>{
    g.fillStyle='#7d93ad'; g.fillRect(32,sh[0],154,3);
    sh[1].forEach(x=>{const k=vi++; const ok=k<d.vials; g.fillStyle=ok?col:'#56657a'; g.fillRect(x,sh[0]-24,12,24); g.fillStyle=W; g.fillRect(x+2,sh[0]-28,8,4);
      if(!ok) txt('✕',x+6,sh[0]-8,R,11)})});
  // evaporator coil (frosty) and temperature readout
  g.lineWidth=6; g.strokeStyle='#8fdcf5'; poly(10,15); g.lineWidth=1;
  if(d.Q>0) for(let k=0;k<14;k++){g.fillStyle='rgba(255,255,255,.7)'; g.fillRect(44+k*9,40+(k%3)*9,2,2)}
  txt('Evaporator coil '+d.T4.toFixed(0)+' °C',105,72,B,8.5);
  txt(d.T.toFixed(1)+' °C',110,92,col,17);

  // ---- door (hinged on the left; swings open with the user's click or the Open fridge door button)
  const th=door*75*Math.PI/180, xf=12+176*Math.cos(th), ex=12*Math.sin(th), al=.13+.87*Math.min(1,door*3);
  g.fillStyle='rgba(93,114,136,'+al+')'; g.strokeStyle='#9db3cc'; g.lineWidth=1.5;
  g.beginPath(); g.moveTo(12,18); g.lineTo(xf,18-ex); g.lineTo(xf,262+ex); g.lineTo(12,262); g.closePath(); g.fill(); g.stroke();
  g.fillStyle=W; g.fillRect(xf-(door<.5?8:-2),130,3,40);
  if(door>.25){ for(let n=0;n<2;n++) cold.push({x:40+Math.random()*140,y:250,vx:-25-Math.random()*25,vy:8+Math.random()*14,l:0,m:1.8,r:5});
    if(Math.random()<.5) warm.push({x:14+Math.random()*10,y:90+Math.random()*150,vx:14+Math.random()*10,vy:-6,l:0,m:2.2,r:3}); }
  [[cold,'225,242,255',.28],[warm,'255,190,130',.3]].forEach(s=>{const a=s[0];
    for(let i=a.length-1;i>=0;i--){const p=a[i]; p.l+=dt; p.x+=p.vx*dt; p.y+=p.vy*dt; p.r+=dt*8; if(p.l>p.m||p.y>292||p.x<2){a.splice(i,1);continue}
      g.fillStyle='rgba('+s[1]+','+(s[2]*(1-p.l/p.m))+')'; g.beginPath(); g.arc(p.x,p.y,p.r,0,7); g.fill()}});

  // ---- condenser (fins, heat shimmer, label)
  const hotc=f.includes('Condenser')?R:A;
  g.fillStyle='#2a2230'; g.fillRect(240,48,140,56); g.strokeStyle=cv.sel==='Condenser'?'#fff':hotc; g.lineWidth=cv.sel==='Condenser'?3:1.5; g.strokeRect(240,48,140,56);
  g.strokeStyle='rgba(255,182,39,.2)'; g.lineWidth=1; for(let x=250;x<378;x+=8){g.beginPath();g.moveTo(x,51);g.lineTo(x,101);g.stroke()}
  g.strokeStyle='rgba(255,140,60,'+Math.min(.7,d.QH/350+(f.includes('Condenser')?.3:0))+')'; g.lineWidth=1.5;
  for(let k=0;k<5;k++){g.beginPath();for(let y=0;y<=20;y+=2){const X=262+k*26+Math.sin(now/200+y/3+k)*3; y?g.lineTo(X,46-y):g.moveTo(X,46)}g.stroke()}


  // temperature gauge for each component (-30 to 90 C); needle + coloured arc, red when out of normal range
  const gauge=(cx,cy,val,name,hi)=>{const r=14,a0=Math.PI,a1=2*Math.PI,f=Math.max(0,Math.min(1,(val+30)/120)),ang=a0+f*(a1-a0);
    g.lineWidth=4;g.lineCap='round';g.strokeStyle='#27405f';g.beginPath();g.arc(cx,cy,r,a0,a1);g.stroke();
    g.strokeStyle=val>hi?'#ff6b57':(val<0?B:A);g.beginPath();g.arc(cx,cy,r,a0,ang);g.stroke();
    g.lineWidth=1.5;g.strokeStyle='#fff';g.beginPath();g.moveTo(cx,cy);g.lineTo(cx+Math.cos(ang)*(r-3),cy+Math.sin(ang)*(r-3));g.stroke();
    g.beginPath();g.arc(cx,cy,2,0,7);g.fillStyle='#fff';g.fill();
    txt(val.toFixed(0)+'°C',cx,cy+10,val>hi?'#ff6b57':W,8); txt(name,cx,cy+19,'#9db3cc',7)};
  gauge(220,206,d.T4,'Evaporator',20); gauge(262,206,d.T3,'Condenser',58);
  gauge(220,243,d.T4,'Valve out',20); gauge(262,243,d.T2,'Compressor',85);
  // direction arrows along the pipe (flow direction) + numbered state points
  if(d.running){for(let k=0;k<14;k++){const u=(k*L/14+o*0)%L; const a=at(u), b=at(u+4); const ang=Math.atan2(b[1]-a[1],b[0]-a[0]);
    const hot=a[2]<9; g.save(); g.translate(a[0],a[1]); g.rotate(ang); g.fillStyle=hot?A:B; g.beginPath(); g.moveTo(7,0); g.lineTo(-4,-5.5); g.lineTo(-4,5.5); g.closePath(); g.fill(); g.restore();}}
  const SP=[[392,150,'1','Evap out',d.T4>-99?null:null],[330,150,'2','Comp out',d.T2],[300,112,'3','Cond out',d.T3],[190,58,'4','Valve out',d.T4]];
  const badge=(x,y,n,t,col)=>{g.beginPath();g.arc(x,y,6,0,7);g.fillStyle='#0b1b30';g.fill();g.strokeStyle=col;g.lineWidth=1.5;g.stroke();txt(n,x,y+3,col,8.5)};
  badge(392,130,'1',0,B); badge(330,150,'2',0,A); badge(236,50,'3',0,A); badge(190,68,'4',0,B);
  txt('HOT SIDE: heat released to outdoor air',300,11,A,9);
  txt('Condenser '+d.T3.toFixed(0)+' °C',310,42,A,8.5);

  // ---- pipes (underlay), then refrigerant particles
  g.lineWidth=7; g.lineJoin='round'; g.strokeStyle='rgba(255,182,39,.28)'; poly(0,9); g.strokeStyle='rgba(76,214,255,.28)'; poly(9,20);
  const N=Math.floor(L/11);
  for(let k=0;k<N;k++){const u=(o+k*L/N)%L, p=at(u), q=quality(u,p[2],d.x); dot(p[0],p[1],((k*.618)%1)<q,p[2]<=8?A:B)}
  g.lineWidth=1;

  // ---- expansion valve
  const vc=f.includes('Valve')?R:B;
  g.fillStyle='#132c4a'; g.strokeStyle=cv.sel==='Valve'?'#fff':vc; g.lineWidth=cv.sel==='Valve'?3:1.5;
  g.beginPath(); g.moveTo(205,50); g.lineTo(223,50); g.lineTo(205,66); g.lineTo(223,66); g.closePath(); g.fill(); g.stroke();
  g.fillStyle=W; g.fillRect(208,43,12,3); g.fillRect(213,46,2,4);
  txt('Expansion',214,80,W,8); txt('valve',214,89,W,8);
  if(f.includes('Leak')||f.includes('leak')) for(let k=0;k<3;k++){g.fillStyle=B;g.beginPath();g.arc(236+k*8,84+((now/8+k*20)%22),2,0,7);g.fill()}

  // ---- compressor (housing, spinning crank and piston)
  const cc=f.includes('Compressor')?R:A;
  g.fillStyle='#132c4a'; g.fillRect(305,222,50,5); g.strokeStyle=cv.sel==='Compressor'?'#fff':cc; g.lineWidth=cv.sel==='Compressor'?3:1.5;
  g.beginPath(); g.arc(330,200,20,0,7); g.fill(); g.stroke();
  g.strokeStyle=W; g.lineWidth=2; g.beginPath(); g.moveTo(330,200); g.lineTo(330+11*Math.cos(spin),200+11*Math.sin(spin)); g.stroke();
  g.fillStyle=A; g.fillRect(326,181+4*Math.sin(spin),8,6);
  txt('Compressor',330,239,W,9); txt(d.T2.toFixed(0)+' °C   '+d.W.toFixed(0)+' W',330,250,cc,9);

  // ---- status block, or the clicked component's panel
  if(!cv.sel){
   [['Cooling '+d.Q.toFixed(0)+' W',W],['Power '+d.W.toFixed(0)+' W',W],['COP '+d.cop.toFixed(2),W],
    [String(Math.floor(d.hour)).padStart(2,'0')+':00   air '+d.Ta.toFixed(0)+' °C',W],['Battery '+d.battery.toFixed(0)+' Wh',W],
    [d.running?'Compressor running':'Compressor off',d.running?GR:A]].forEach((r,i)=>txt(r[0],200,120+i*12,r[1],10,'left'));
  } else {
   g.fillStyle='#0f2744'; g.strokeStyle='#fff'; g.lineWidth=1; g.fillRect(196,104,192,118); g.strokeRect(196,104,192,118);
   txt(cv.sel,292,120,A,12); let y=134; (d.info[cv.sel]||[]).forEach(l=>{y=wrap(l,202,y,180,8.5,10.5)}); txt('click again to close',292,216,'#9db3cc',8);
  }
  // ---- fault banner / hint
  if(d.fault){g.fillStyle='rgba(255,107,87,'+(.6+.4*Math.sin(now/180))+')'; g.fillRect(40,268,320,16); txt('FAULT: '+d.fault,200,280,'#fff',11)}
  else txt(door>.5?'DOOR OPEN: warm air in, cold air out':'Click the fridge to open the door. Click any part for details.',200,281,door>.5?R:'#9db3cc',9);

  // ---- valve close-up: liquid flashing into vapor
  g.strokeStyle=W; g.lineWidth=2; [-1,1].forEach(s=>{g.beginPath();g.moveTo(0,322+s*16);g.lineTo(150,322+s*16);g.lineTo(190,322+s*3);g.lineTo(210,322+s*3);g.lineTo(250,322+s*18);g.lineTo(400,322+s*18);g.stroke()});
  for(let k=0;k<45;k++){let x=(v+k*9)%400,h=(k*.618)%1,w=x<150?14:x<190?14-(x-150)*.27:x<210?3:x<250?3+(x-210)*.37:17;
    dot(x,322+(((k*.377)%1)*2-1)*w,x>200&&h<d.x,x<200?A:B)}
  txt('Inside the expansion valve: '+(d.x*100).toFixed(0)+'% of the liquid flashes to vapor',200,357,W,10);
  if(cv.isConnected) requestAnimationFrame(draw); else cv.on=false;
 }
 requestAnimationFrame(draw);
}
"""
_component = st.components.v2.component("cold_chain_live3", html=HTML, js=JS)

def show_live(data, key="live_animation", on_door=None):
    """on_door(is_open) is called when the person clicks the fridge door in the picture."""
    def _cb():
        if on_door:
            r = st.session_state.get(key)
            on_door(bool(getattr(r, "door", None) if not isinstance(r, dict) else r.get("door")))
    _component(data=data, key=key, height=680, on_door_change=_cb)
