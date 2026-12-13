"""Free play (live): operate the equipment while the simulation is running."""
import pandas as pd, streamlit as st, plotly.express as px
from thermo import cycle
from sim import ambient, solar, C, UA, UA_DOOR, UA_EVAP, BATT
from live_anim import show_live

def reset():
    st.session_state.live = dict(t=0.0, T=5.0, B=150.0, door=0, rows=[], bad=0, prev=None, note='',
                                 now=dict(Q=0, W=0, QH=0, x=.37, T=5.0, hour=6, sun=0, battery=150))

def instant(s, on, mdot, Te, eta, peak, cloud):
    """Operating point right now for the current fridge state and control settings."""
    h = (6 + s['t']) % 24
    Ta, sun = ambient(h, peak), solar(h, cloud)
    c = cycle(Te, round(Ta + 12, 1), eta)
    Q = min(mdot*c['qL'], UA_EVAP*(s['T']-Te)) if on and s['T'] > Te else 0.0
    md = Q/c['qL']; W = md*c['w']
    if W > sun and s['B'] <= 0: Q = W = md = 0.0
    return dict(Q=Q, W=W, QH=Q+W, x=c['x4'], T=s['T'], Ta=Ta, hour=h, sun=sun,
                battery=s['B'], flow=md, door=s['door'] > 0)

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
        if not 2 <= s['T'] <= 8: s['bad'] += 1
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

    @st.fragment(run_every=1 if running else None)
    def monitor():
        # each second of real time advances ten simulated minutes, for up to 24 h
        if running and s['t'] < 23.99: advance(s, on, mdot, Te, eta, peak, cloud)
        n = instant(s, on, mdot, Te, eta, peak, cloud)
        # game rule (not vaccine science): one vial spoils per 30 minutes out of range
        vials = max(0, 10 - s['bad']//30)
        n['vials'] = vials
        show_live(n)
        # explain what the last control change did to the system
        settings = (on, mdot, Te, eta, peak, cloud)
        if s['prev'] and s['prev'][0] != settings:
            old = s['prev'][1]
            s['note'] = (f"Your change: cooling {old['Q']:.0f} to {n['Q']:.0f} W, compressor power "
                         f"{old['W']:.0f} to {n['W']:.0f} W, condenser heat {old['QH']:.0f} to {n['QH']:.0f} W.")
        s['prev'] = (settings, n)
        if s['note']: st.info(s['note'])
        leak = UA*(n['Ta'] - n['T'])
        st.write("**The fridge is cooling down.**" if n['Q'] > leak else "**The fridge is warming up.**")
        st.subheader(f"Vaccines saved: {vials} of 10")
        if vials == 0: st.error("Game over: all doses lost. Press Reset and try a new strategy.")
        elif s['t'] >= 23.99: st.success(f"You made it through the day with {vials} of 10 vials.")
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
