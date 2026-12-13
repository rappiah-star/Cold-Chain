"""Free play (live): operate the equipment while the simulation is running."""
import pandas as pd, streamlit as st, plotly.express as px
from thermo import cycle
from sim import ambient, solar, C, UA, UA_DOOR, UA_EVAP, BATT
from anim import show

def reset():
    st.session_state.live = dict(t=0.0, T=5.0, B=150.0, door=0, rows=[],
                                 now=dict(Q=0, W=0, QH=0, x=.37, T=5.0, hour=6, sun=0, battery=150))

def advance(s, on, mdot, Te, eta, peak, cloud, minutes=10):
    """Step the fridge and battery balances forward using 60 s steps."""
    for _ in range(minutes):
        h = (6 + s['t']) % 24
        Ta, sun = ambient(h, peak), solar(h, cloud)
        c = cycle(Te, round(Ta + 12, 1), eta)
        Q = min(mdot*c['qL'], UA_EVAP*(s['T']-Te)) if on and s['T'] > Te else 0.0
        md = Q/c['qL']; W = md*c['w']
        if W > sun and s['B'] <= 0: Q = W = md = 0.0
        ua = UA_DOOR if s['door'] > 0 else UA
        s['T'] += 60*(ua*(Ta - s['T']) - Q)/C                 # fridge energy balance
        s['B'] = min(BATT, max(0, s['B'] + (sun - W)/60))     # battery energy balance
        s['door'] -= 1; s['t'] += 1/60
    s['now'] = dict(Q=Q, W=W, QH=Q+W, x=c['x4'], T=s['T'], hour=h, sun=sun, battery=s['B'])
    s['rows'].append({"Hours": s['t'], "Fridge (C)": s['T'], "Air (C)": Ta, "Battery (Wh)": s['B'],
                      "Condenser (kPa)": c['states'][1]['P'], "Flow (g/s)": md})

def page():
    if "live" not in st.session_state: reset()
    s = st.session_state.live
    a, b, c = st.columns(3)
    running = a.toggle("Start / pause simulation")
    on = b.toggle("Compressor", True)
    if c.button("Reset"): reset(); s = st.session_state.live
    if c.button("Open fridge door (10 min)"): s['door'] = 10
    mdot = a.slider("Valve: refrigerant flow (g/s)", .5, 4.0, 2.0, .1)
    Te = b.slider("Evaporator temperature (C)", -25, 0, -10)
    eta = c.slider("Compressor efficiency", .4, .9, .7)
    peak = a.slider("Heating: peak air temperature (C)", 25, 45, 36)
    cloud = b.slider("Cloud cover", 0.0, 1.0, 0.0)
    show([s['now']])

    @st.fragment(run_every=1 if running else None)
    def monitor():
        # each second of real time advances ten simulated minutes, for up to 24 h
        if running and s['t'] < 23.99: advance(s, on, mdot, Te, eta, peak, cloud)
        n = s['now']
        for col, (k, v) in zip(st.columns(4), [("Fridge (C)", n['T']), ("Battery (Wh)", n['battery']),
                                               ("Cooling (W)", n['Q']), ("Hours run", s['t'])]):
            col.metric(k, f"{v:.1f}")
        if n['T'] > 8: st.error("Too warm: vaccines are at risk.")
        elif n['T'] < 2: st.warning("Freezing risk: vaccines are at risk.")
        else: st.success("Vaccines are safe.")
        if s['rows']:
            df = pd.DataFrame(s['rows'])
            ok = 100*df["Fridge (C)"].between(2, 8).mean()
            st.write(f"Performance: in the safe range {ok:.0f}% of the run.")
            for y in ["Fridge (C)", "Condenser (kPa)", "Flow (g/s)", "Battery (Wh)"]:
                st.plotly_chart(px.line(df, x="Hours", y=y))
    monitor()
