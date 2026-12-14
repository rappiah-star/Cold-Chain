"""Free play (live): operate the system, handle faults and complete challenges."""
import random, pandas as pd, streamlit as st, plotly.express as px
from thermo import cycle
from sim import ambient, solar, C, UA, UA_DOOR, UA_EVAP, BATT
from live_anim import show_live
import diag, plotly.graph_objects as pgo

FAULTS = {"Compressor failure": "compressor", "Condenser overheating": "condenser",
          "Refrigerant leak": "leak", "Valve blockage": "valve"}
CHALLENGES = ["Free play", "Keep 2-8 C all day (save every vial)", "Cool the fridge to 5 C and hold it for 1 hour",
              "Efficiency: save 9+ vials using under 800 Wh"]

CSS = """<style>
.tiles{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 10px}
.tile{flex:1;min-width:120px;background:#132c4a;border:1px solid #2f5d8a;border-radius:6px;padding:8px 10px}
.tile b{display:block;font-size:17px;color:#4cd6ff;white-space:nowrap}.tile span{font-size:12px;color:#9db3cc}
.panel{color:#eef6ff;background:#0f2744;border:1px solid #2f5d8a;border-radius:6px;padding:10px}
.cnt{display:flex;justify-content:space-around;text-align:center;margin-bottom:8px}
.cnt b{display:block;font-size:26px}.cnt span{font-size:11px;color:#9db3cc}
.ev{font-size:12px;border-top:1px solid #2f5d8a;padding:5px 0}
</style>"""

def reset():
    st.session_state.live = dict(t=0.0, T=5.0, B=150.0, door=0, rows=[], bad=0, E=0.0, Qs=0.0,
                                 inr=0, n=0, hold=0, fault=None, charge=1.0, prev=None, note="", run=False)

def instant(s, p):
    """Operating point right now for the fridge state, controls and any active fault."""
    h = (6 + s['t']) % 24
    Ta, sun = ambient(h, p['peak']), solar(h, p['cloud'])
    Tc = round(Ta + 12 + (18 if s['fault'] == 'condenser' else 0), 1)
    c = cycle(p['Te'], Tc, p['eta'])
    # compressor speed sets the flow; the valve opening can limit it; faults reduce it further
    mdot = min(4*p['speed']/100, 4*p['valve']/100)
    if s['fault'] == 'valve': mdot *= .25
    mdot *= s['charge']
    # thermostat with hysteresis: on above 6 C, off below 3 C (manual mode ignores it)
    on = p['on'] and s['fault'] != 'compressor' and (s.get('call', True) or not p['thermo'])
    Q = min(mdot*c['qL'], UA_EVAP*(s['T']-p['Te'])) if on and s['T'] > p['Te'] else 0.0
    md = Q/c['qL']; W = md*c['w']
    if W > sun and s['B'] <= 0: Q = W = md = 0.0
    S = c['states']
    return dict(Q=Q, W=W, QH=Q+W, x=c['x4'], T=s['T'], Ta=Ta, hour=h, sun=sun, battery=s['B'], flow=md,
                door=s['door'] > 0, cop=c['cop'], carnot=c['carnot'], qL=c['qL'], w=c['w'], qH=c['qH'], Tc=Tc,
                T1=S[0]['T'], T2=S[1]['T'], T3=S[2]['T'], T4=S[3]['T'], Pl=S[0]['P'], Ph=S[1]['P'],
                h=[x['h'] for x in S], running=s['run'], fault=None)

def advance(s, p, minutes=10):
    """Step the fridge and battery balances forward in 60 s steps; faults may start at random."""
    for _ in range(minutes):
        if p['auto'] and not s['fault'] and random.random() < 1/600:
            s['fault'] = random.choice(list(FAULTS.values()))
        if s['fault'] == 'leak': s['charge'] = max(0.0, s['charge'] - .004)
        if s['T'] > 6: s['call'] = True
        elif s['T'] < 3: s['call'] = False
        n = instant(s, p)
        ua = UA_DOOR if s['door'] > 0 else UA
        s['T'] += 60*(ua*(n['Ta'] - s['T']) - n['Q'])/C                 # fridge energy balance
        s['B'] = min(BATT, max(0, s['B'] + (n['sun'] - n['W'])/60))     # battery energy balance
        s['t'] += 1/60; s['door'] -= 1; s['E'] += n['W']/60; s['Qs'] += n['Q']/60; s['n'] += 1
        ok = 2 <= s['T'] <= 8; s['inr'] += ok; s['bad'] += (not ok)
        s['hold'] = s['hold'] + 1 if abs(s['T']-5) <= .5 else 0
    s['rows'].append({"Hours": s['t'], "Fridge (C)": s['T'], "Air (C)": n['Ta'], "Battery (Wh)": s['B'],
                      "Condenser (kPa)": n['Ph'], "Flow (g/s)": n['flow'], "Power (W)": n['W']})

def info(n, s, p):
    leak = UA*(n['Ta'] - n['T'])
    return {"Compressor": ["Raises the vapor pressure so heat can be rejected.",
              f"In {n['T1']:.0f} C, {n['Pl']:.0f} kPa  |  Out {n['T2']:.0f} C, {n['Ph']:.0f} kPa",
              f"Power {n['W']:.0f} W  (w = h2 - h1 = {n['w']:.1f} kJ/kg)", f"Isentropic efficiency {p['eta']:.2f}"],
            "Condenser": ["Rejects heat to the outdoor air; vapor becomes liquid.",
              f"Heat out {n['QH']:.0f} W  (= cooling + power)", f"Exit {n['T3']:.0f} C at {n['Ph']:.0f} kPa",
              f"Air {n['Ta']:.0f} C, condenser {n['Tc']:.0f} C"],
            "Valve": ["Throttles the liquid, dropping pressure and temperature.",
              f"{n['Ph']:.0f} to {n['Pl']:.0f} kPa, h stays {n['h'][2]:.0f} kJ/kg",
              f"{n['x']*100:.0f}% flashes to vapor", f"Flow {n['flow']:.2f} g/s"],
            "Evaporator": ["Boils the refrigerant, absorbing heat from the fridge.",
              f"Cooling {n['Q']:.0f} W at {p['Te']} C", f"Fridge {n['T']:.1f} C, heat leak {leak:.0f} W",
              f"qL = h1 - h4 = {n['qL']:.1f} kJ/kg"]}

def page():
    if "live" not in st.session_state: reset()
    s = st.session_state.live
    st.markdown(CSS, unsafe_allow_html=True)
    b = st.columns(5)
    if b[0].button("▶ Start", type="primary"): s['run'] = True
    if b[1].button("⏸ Pause"): s['run'] = False
    if b[2].button("↺ Reset"): reset(); s = st.session_state.live
    if b[3].button("Open fridge door"): s['door'] = 10
    if b[4].button("🔧 Repair fault"): s['fault'] = None; s['charge'] = 1.0
    a, bb, c = st.columns(3)
    p = dict(on=a.toggle("Compressor power", True),
             speed=a.slider("Compressor speed (%)", 10, 100, 50),
             valve=bb.slider("Valve opening (%)", 10, 100, 100),
             Te=bb.slider("Evaporator temperature (°C)", -25, 0, -10),
             eta=c.slider("Compressor efficiency (0 to 1)", .4, .9, .7),
             peak=a.slider("Outdoor peak temperature (°C)", 25, 45, 36),
             cloud=bb.slider("Cloud cover (0 to 1)", 0.0, 1.0, 0.0),
             auto=c.toggle("Random faults", False),
             thermo=a.toggle("Auto thermostat (2.5 to 6 °C)", True))
    ch = c.selectbox("Challenge", CHALLENGES)
    fa = a.selectbox("Inject a fault", list(FAULTS))
    if bb.button("⚠ Inject fault"): s['fault'] = FAULTS[fa]

    @st.fragment(run_every=1 if s['run'] else None)
    def monitor():
        if s['run'] and s['t'] < 23.99: advance(s, p)
        n = instant(s, p)
        vials = max(0, 10 - s['bad']//30)      # game rule: one vial spoils per 30 min out of range
        n.update(vials=vials, info=info(n, s, p), running=s['run'] and n['Q'] > 0,
                 fault=next((k for k, v in FAULTS.items() if v == s['fault']), None))
        s.setdefault('log', []); s.setdefault('alarms', set())
        clock = f"{int((6 + s['t']) % 24):02d}:{int(((6 + s['t']) % 1) * 60):02d}"
        flt = next((k for k, v in FAULTS.items() if v == s['fault']), None)
        faults = ({f"Fault: {flt}"} if flt else set()) | ({"Fridge out of 2-8 C"} if not 2 <= n['T'] <= 8 else set())
        warns = set()
        if n['T2'] > 85: warns.add("Discharge above 85 C")
        if n['battery'] < 50: warns.add("Battery low")
        if n['door']: warns.add("Fridge door open")
        now_set = faults | warns
        for a_ in sorted(now_set - s['alarms']): s['log'].append(("ALARM", clock, a_))
        for a_ in sorted(s['alarms'] - now_set): s['log'].append(("CLEARED", clock, a_))
        s['alarms'] = now_set
        tiles = [("Fridge temperature", f"{n['T']:.1f} °C"), ("Evaporator", f"{p['Te']} °C / {n['Pl']:.0f} kPa"),
                 ("Condenser", f"{n['T3']:.0f} °C / {n['Ph']:.0f} kPa"), ("Refrigerant flow", f"{n['flow']:.2f} g/s"),
                 ("Cooling power", f"{n['Q']:.0f} W"), ("COP", f"{n['cop']:.2f}")]
        st.markdown('<div class="tiles">' + ''.join(f'<div class="tile"><b>{v}</b><span>{k}</span></div>' for k, v in tiles) + '</div>', unsafe_allow_html=True)
        left, right = st.columns([3, 1.4])
        with left: show_live(n, 'live_animation', lambda o: s.__setitem__('door', 10 if o else 0))
        with right:
            norm = 0 if now_set else 1
            ev = ''.join(f'<div class="ev"><b style="color:{"#ff6b57" if k == "ALARM" else "#63e6a8"}">{k}</b> {t} {m}</div>'
                         for k, t, m in reversed(s['log'][-7:])) or '<div class="ev">No events yet</div>'
            st.markdown(f'<div class="panel"><b>Alarm status</b><div class="cnt"><div><b style="color:#63e6a8">{norm}</b><span>Normal</span></div>'
                        f'<div><b style="color:#ffb627">{len(warns)}</b><span>Warnings</span></div>'
                        f'<div><b style="color:#ff6b57">{len(faults)}</b><span>Faults</span></div></div>{ev}</div>', unsafe_allow_html=True)
        st.subheader("Cycle diagrams (live)")
        diag.show(p['Te'], n['Tc'], p['eta'], 'R134a', "free_dg", n['flow'])
        settings = tuple(p.values())
        if s['prev'] and s['prev'][0] != settings:
            o = s['prev'][1]
            s['note'] = (f"Your change: cooling {o['Q']:.0f} to {n['Q']:.0f} W, power {o['W']:.0f} to {n['W']:.0f} W, "
                         f"heat rejected {o['QH']:.0f} to {n['QH']:.0f} W, COP {o['cop']:.2f} to {n['cop']:.2f}.")
        s['prev'] = (settings, n)
        if s['note']: st.info(s['note'])
        if s['fault']: st.error(f"Fault: {n['fault']}. Diagnose it from the readings, then press Repair fault.")
        if n['T2'] > 85: st.warning("Compressor discharge above 85 C: overheating risk.")
        st.write("**The fridge is cooling.**" if n['Q'] > UA*(n['Ta']-n['T']) else "**The fridge is warming.**")
        hrs = s['n']/60; inr = 100*s['inr']/s['n'] if s['n'] else 100; cop = s['Qs']/s['E'] if s['E'] else 0
        m = st.columns(4)
        m[0].metric("Vaccines saved", f"{vials} / 10"); m[1].metric("In 2-8 C", f"{inr:.0f}%")
        m[2].metric("Energy used (Wh)", f"{s['E']:.0f}"); m[3].metric("Average COP", f"{cop:.2f}")
        goal = {CHALLENGES[1]: f"Goal: stay in range all day. Now {inr:.0f}% of {hrs:.1f} h, {vials} vials left.",
                CHALLENGES[2]: f"Goal: hold 5 ± 0.5 C for 60 min (switch the thermostat off and tune compressor speed). Held {s['hold']} min.",
                CHALLENGES[3]: f"Goal: 9+ vials and under 800 Wh. Now {vials} vials, {s['E']:.0f} Wh."}.get(ch)
        if goal: st.info(goal)
        if ch == CHALLENGES[2] and s['hold'] >= 60: st.success("Challenge complete: 5 C held for an hour.")
        if vials == 0: st.error("All doses lost. Reset and try a new strategy.")
        elif s['t'] >= 23.99:
            win = {CHALLENGES[1]: vials == 10, CHALLENGES[3]: vials >= 9 and s['E'] < 800}.get(ch, True)
            st.success(f"Day complete: {vials}/10 vials, {s['E']:.0f} Wh, average COP {cop:.2f}." + (" Challenge won!" if win else " Challenge not met."))
        st.subheader("Sensor readings")
        st.dataframe(pd.DataFrame({"Point": ["1 Compressor inlet", "2 Compressor outlet", "3 Condenser outlet", "4 Evaporator inlet"],
                     "Temp (°C)": [round(n[k], 1) for k in ('T1', 'T2', 'T3', 'T4')],
                     "Pressure (kPa)": [round(x) for x in (n['Pl'], n['Ph'], n['Ph'], n['Pl'])],
                     "Enthalpy (kJ/kg)": [round(x, 1) for x in n['h']]}), hide_index=True)
        with st.expander("How these numbers are calculated"):
            h = n['h']; md = n['flow']
            st.markdown(f"""
**Cycle states** (CoolProp R134a): h1 = {h[0]:.1f}, h2 = {h[1]:.1f}, h3 = h4 = {h[2]:.1f} kJ/kg.

- Refrigeration effect: qL = h1 − h4 = {h[0]:.1f} − {h[3]:.1f} = **{n['qL']:.1f} kJ/kg**
- Compressor work: w = h2 − h1 = {h[1]:.1f} − {h[0]:.1f} = **{n['w']:.1f} kJ/kg**, using h2 = h1 + (h2s − h1)/η
- Heat rejected: qH = h2 − h3 = **{n['qH']:.1f} kJ/kg**, which equals qL + w ({n['qL']+n['w']:.1f})
- Mass flow: ṁ = {md:.2f} g/s, so cooling Q = ṁ·qL = **{n['Q']:.0f} W** and power W = ṁ·w = **{n['W']:.0f} W**
- COP = qL / w = **{n['cop']:.2f}**; Carnot limit = Te/(Tc − Te) = {n['carnot']:.2f}; second-law efficiency = {100*n['cop']/n['carnot']:.0f}%
- Fridge energy balance: C·dT/dt = UA(Tair − T) − Q, so dT/dt = ({UA*(n['Ta']-n['T']):.0f} − {n['Q']:.0f}) W / 200 kJ/K = **{3600*(UA*(n['Ta']-n['T'])-n['Q'])/C/1000*1000:.2f} K/h**
- Battery: dE/dt = solar − compressor power = {n['sun']:.0f} − {n['W']:.0f} W
- Faults: a leak lowers the charge and so the flow; a blocked valve cuts flow to 25%; a condenser fault raises Tc by 18 K, so pressure, discharge temperature and work all rise.
""")
        if s['rows']:
            df = pd.DataFrame(s['rows']); k = st.columns(2)
            for i, y in enumerate(["Fridge (C)", "Condenser (kPa)", "Power (W)", "Battery (Wh)"]):
                k[i % 2].plotly_chart(px.line(df, x="Hours", y=y), key=f"p{i}")
    monitor()


# ---- Shared helpers so the Basic and Advanced labs use the same detailed animation ----
def frame(c, p, Tc, Q, W, T, Ta, hour, sun=0.0, battery=0.0, vials=10, door=False, running=True, fault=None):
    """Build the data dict the cutaway animation expects from a solved cycle c (see thermo.cycle)."""
    S = c['states']; qL = c['qL']
    n = dict(Q=Q, W=W, QH=Q+W, x=c['x4'], T=T, Ta=Ta, hour=hour, sun=sun, battery=battery,
             flow=Q/qL if qL else 0.0, door=door, cop=c['cop'], carnot=c['carnot'], qL=qL, w=c['w'], qH=c['qH'], Tc=Tc,
             T1=S[0]['T'], T2=S[1]['T'], T3=S[2]['T'], T4=S[3]['T'], Pl=S[0]['P'], Ph=S[1]['P'],
             h=[x['h'] for x in S], running=running and Q > 0, fault=fault, vials=vials)
    n['info'] = info(n, None, p)
    return n


def view(n, key):
    """KPI tiles + the cutaway animation (used by Basic and Advanced labs)."""
    st.markdown(CSS, unsafe_allow_html=True)
    tiles = [("Fridge temperature", f"{n['T']:.1f} °C"), ("Evaporator", f"{n['T4']:.0f} °C / {n['Pl']:.0f} kPa"),
             ("Condenser", f"{n['T3']:.0f} °C / {n['Ph']:.0f} kPa"), ("Refrigerant flow", f"{n['flow']:.2f} g/s"),
             ("Cooling power", f"{n['Q']:.0f} W"), ("COP", f"{n['cop']:.2f}")]
    st.markdown('<div class="tiles">' + ''.join(f'<div class="tile"><b>{v}</b><span>{k}</span></div>' for k, v in tiles) + '</div>',
                unsafe_allow_html=True)
    show_live(n, key)


def playback(df, p, key):
    """Play back the simulated 24 h day: the same detailed fridge, driven by the results table."""
    fr = df.iloc[::10].reset_index(drop=True)
    ss = st.session_state
    ss.setdefault(key + "_i", 0); ss.setdefault(key + "_run", False)
    b = st.columns([1, 1, 1, 5])
    if b[0].button("▶ Play", key=key + "p"): ss[key + "_run"] = True
    if b[1].button("⏸ Pause", key=key + "s"): ss[key + "_run"] = False
    if b[2].button("⟲ Reset", key=key + "r"): ss[key + "_run"] = False; ss[key + "_i"] = 0
    @st.fragment(run_every=1 if ss[key + "_run"] else None)
    def go():
        if ss[key + "_run"] and ss[key + "_i"] < len(fr) - 1: ss[key + "_i"] += 1
        i = min(ss[key + "_i"], len(fr) - 1)
        i = st.slider("Time of day (drag to scrub)", 0, len(fr) - 1, i, format="step %d", key=key + "_sl") if not ss[key + "_run"] else i
        ss[key + "_i"] = i
        r = fr.iloc[i]
        fname = next((k for k, v in FAULTS.items() if v == r.fault), None)
        Tc = round(float(r.Tamb) + 12 + (18 if r.fault == 'condenser' else 0), 1)
        c = cycle(p['Te'], Tc, p['eta'], p['fluid'])
        bad = int(((fr['T'][:i+1] < 2) | (fr['T'][:i+1] > 8)).sum()) * 10
        n = frame(c, p, Tc, float(r.Q), float(r.W), float(r['T']), float(r.Tamb), float(r.hour), float(r.sun),
                  float(r.battery), max(0, 10 - bad // 30), door=bool(r.leak > 150), fault=fname)
        view(n, key + "_cv")
        diag.show(p['Te'], Tc, p['eta'], p['fluid'], key + "_dg", n['flow'])
        h = fr.iloc[:i+1]
        fg = pgo.Figure()
        fg.add_hrect(y0=2, y1=8, fillcolor="rgba(99,230,168,.12)", line_width=0)
        fg.add_scatter(x=h.t, y=h['T'], name="Fridge (°C)", line=dict(color="#4cd6ff", width=3))
        fg.add_scatter(x=h.t, y=h.Tamb, name="Outdoor (°C)", line=dict(color="#ffb627"))
        fg.add_scatter(x=[r.t], y=[r['T']], mode="markers", showlegend=False, marker=dict(size=12, color="#fff"))
        fg.update_xaxes(range=[0, 24], title="Hours after 06:00"); fg.update_yaxes(range=[0, 45], title="°C")
        fg.update_layout(title="Temperature history (builds up as the day plays)", height=300, margin=dict(l=10, r=10, t=40, b=10), uirevision=key)
        st.plotly_chart(fg, key=key + "_hist", width='stretch')
        out = ((fr['T'][:i+1] < 2) | (fr['T'][:i+1] > 8)).to_numpy()
        log = []
        for j in range(1, len(out)):
            if out[j] != out[j-1]:
                hh = 6 + fr.t.iloc[j]
                log.append(("ALARM" if out[j] else "CLEARED", f"{int(hh % 24):02d}:{int((hh % 1)*60):02d}", "Fridge out of 2-8 C"))
        fl = fr['fault'][:i+1].tolist()
        for j in range(1, len(fl)):
            if fl[j] != fl[j-1]:
                hh = 6 + fr.t.iloc[j]; nm = next((k for k, v in FAULTS.items() if v == (fl[j] or fl[j-1])), "")
                log.append(("ALARM" if fl[j] else "CLEARED", f"{int(hh % 24):02d}:{int((hh % 1)*60):02d}", "Fault: " + nm))
        log.sort(key=lambda e: e[1])
        scada(n, log)
        with st.expander("How these numbers are calculated"): explain(n, p['eta'])
        st.caption(f"{int(r.hour):02d}:00 · vials saved {n['vials']}/10 · battery {r.battery:.0f} Wh · sun {r.sun:.0f} W")
    go()


def scada(n, log=None):
    """SCADA-style alarm panel (counts + event log) and sensor table for one frame."""
    faults = ({"Fridge out of 2-8 C"} if not 2 <= n['T'] <= 8 else set()) | ({f"Fault: {n['fault']}"} if n.get('fault') else set())
    warns = {w for w, on in (("Discharge above 85 C", n['T2'] > 85), ("Battery low", n['battery'] < 50 and n['battery'] > -1 and n.get('hour') is not None and n['battery'] < 50),
                             ("Fridge door open", bool(n['door']))) if on}
    norm = 0 if faults | warns else 1
    ev = ''.join(f'<div class="ev"><b style="color:{"#ff6b57" if k == "ALARM" else "#63e6a8"}">{k}</b> {t} {m}</div>'
                 for k, t, m in reversed((log or [])[-7:])) or '<div class="ev">No events yet</div>'
    left, right = st.columns([1.4, 1])
    with left:
        st.dataframe(pd.DataFrame({"Point": ["1 Compressor inlet", "2 Compressor outlet", "3 Condenser outlet", "4 Evaporator inlet"],
                     "Temp (°C)": [round(n[k], 1) for k in ('T1', 'T2', 'T3', 'T4')],
                     "Pressure (kPa)": [round(x) for x in (n['Pl'], n['Ph'], n['Ph'], n['Pl'])],
                     "Enthalpy (kJ/kg)": [round(x, 1) for x in n['h']]}), hide_index=True)
    with right:
        st.markdown(f'<div class="panel"><b>Alarm status</b><div class="cnt"><div><b style="color:#63e6a8">{norm}</b><span>Normal</span></div>'
                    f'<div><b style="color:#ffb627">{len(warns)}</b><span>Warnings</span></div>'
                    f'<div><b style="color:#ff6b57">{len(faults)}</b><span>Faults</span></div></div>{ev}</div>', unsafe_allow_html=True)


def explain(n, eta):
    """Worked calculation for the current frame (same equations as the Free play page)."""
    h = n['h']
    st.markdown(f"""
- States (CoolProp): h1 = {h[0]:.1f}, h2 = {h[1]:.1f}, h3 = h4 = {h[2]:.1f} kJ/kg; h2 = h1 + (h2s − h1)/η with η = {eta:.2f}.
- Refrigeration effect qL = h1 − h4 = **{n['qL']:.1f} kJ/kg**; work w = h2 − h1 = **{n['w']:.1f} kJ/kg**; heat rejected qH = h2 − h3 = **{n['qH']:.1f} kJ/kg** = qL + w.
- Cooling Q = ṁ·qL = {n['flow']:.2f} g/s × {n['qL']:.1f} = **{n['Q']:.0f} W**; compressor power W = ṁ·w = **{n['W']:.0f} W**; heat rejected = **{n['QH']:.0f} W**.
- COP = qL / w = **{n['cop']:.2f}**; Carnot limit = Te/(Tc − Te) = {n['carnot']:.2f}.
- Fridge: C·dT/dt = UA(Tair − T) − Q, with C = 200 kJ/K and UA = 4 W/K (20 W/K with the door open).
- Battery: dE/dt = solar − compressor power = {n['sun']:.0f} − {n['W']:.0f} W.
""")
