import numpy as np, pandas as pd, streamlit as st, plotly.graph_objects as go, plotly.express as px
from CoolProp.CoolProp import PropsSI
from thermo import cycle, FLUIDS
from sim import simulate, summary, validation
from anim import show
import live

# Page setup and main menu.
st.set_page_config("Cold Chain", "❄️", layout="wide")
page = st.sidebar.radio("Main menu", ["Free play (live)","Basic lab","Advanced lab","Missions","Compare","Investigations","Validation","Assumptions"])
st.title("❄️ Cold Chain")
st.caption("Keep a rural clinic's vaccines cold with a solar-powered refrigeration cycle.")

# P-h and T-s diagrams: saturation dome, cycle path and numbered states.
def diagrams(c, fluid):
    S = c['states']; tc = PropsSI('Tcrit', fluid)
    Ts = np.linspace(225, tc-.5, 80)
    for col, xk, yk, X, Y in [(st.columns(2)[0],'H','P','h (kJ/kg)','P (kPa)'), (None,'S','T','s (kJ/kg.K)','T (C)')]:
        fig = go.Figure()
        for q in (0,1):
            fig.add_scatter(x=[PropsSI(xk,'T',T,'Q',q,fluid)/1000 for T in Ts],
                y=[PropsSI('P','T',T,'Q',q,fluid)/1000 if yk=='P' else T-273.15 for T in Ts],
                line_color="#8aa4c4", showlegend=False)
        # follow constant pressure through both heat exchangers
        xs, ys = [], []
        for a,b in [(0,1),(1,2),(2,3),(3,0)]:
            for f in np.linspace(0,1,30):
                p = (S[a]['P']+f*(S[b]['P']-S[a]['P']))*1000
                h = (S[a]['h']+f*(S[b]['h']-S[a]['h']))*1000
                xs.append(h/1000 if xk=='H' else PropsSI('S','P',p,'H',h,fluid)/1000)
                ys.append(p/1000 if yk=='P' else PropsSI('T','P',p,'H',h,fluid)-273.15)
        fig.add_scatter(x=xs, y=ys, line=dict(color="#ffb627",width=3), showlegend=False)
        fig.add_scatter(x=[s['h' if xk=='H' else 's'] for s in S], y=[s[yk] for s in S], mode="markers+text", text=list("1234"), textposition="top center", showlegend=False)
        fig.update_layout(title=f"{'P-h' if yk=='P' else 'T-s'} diagram", xaxis_title=X, yaxis_title=Y, yaxis_type="log" if yk=='P' else "linear")
        st.plotly_chart(fig)

# Operating-condition widgets. The key keeps separate pages and cases independent.
def controls(key, full=True):
    a,b,c = st.columns(3)
    p = dict(Te=a.slider("Evaporator temperature (C)",-25,0,-10,key=key+"e"),
             mdot=b.slider("Refrigerant flow (g/s)",.5,4.0,2.0,.1,key=key+"m"),
             eta=c.slider("Compressor efficiency",.4,.9,.7,key=key+"n"),
             fluid=a.selectbox("Refrigerant",FLUIDS,key=key+"f"),
             peak=b.slider("Peak air temperature (C)",25,45,36,key=key+"p"))
    if full:
        p.update(cloud=c.slider("Cloud cover",0.0,1.0,0.0,key=key+"c"),
                 doors=a.slider("Door openings",0,12,4,key=key+"d"),
                 on=b.toggle("Compressor power",True,key=key+"o"),
                 thermostat=c.toggle("Thermostat",True,key=key+"t"))
    return p

# Performance metrics and operating-limit warnings after a run.
def feedback(df):
    r = summary(df); cols = st.columns(4)
    for col,k in zip(cols, ["Time in 2-8 C (%)","Compressor energy (Wh)","Average COP","Energy residual (%)"]):
        col.metric(k, f"{r[k]:.2f}")
    if r["Min T (C)"] < 2: st.warning("Freezing risk: vaccines dropped below 2 C.")
    if r["Max T (C)"] > 8: st.error("Fridge went above 8 C.")
    if r["Battery flat (min)"]: st.error("Battery ran flat.")
    if df.T2.max() > 80: st.warning("Compressor discharge above 80 C limit.")

# Time histories over the simulated day.
def plots(df):
    for title, cols in [("Temperature (C)",["T","Tamb","T2"]),("Pressure (kPa)",["Pe","Pc"]),
                        ("Refrigerant mass flow (g/s)",["mdot"]),("Energy rates (W)",["Q","W","QH","leak","sun"]),("Battery (Wh)",["battery"])]:
        st.plotly_chart(px.line(df, x="t", y=cols, title=title, labels={"t":"Hours after 06:00"}))

# Basic lab: one steady operating point.
if page == "Free play (live)":
    live.page()
elif page == "Basic lab":
    p = controls("b", False)
    Tc = st.slider("Condenser temperature (C)",30,60,45)
    c = cycle(p['Te'], float(Tc), p['eta'], p['fluid'])
    Q, W = p['mdot']*c['qL'], p['mdot']*c['w']
    for col,(k,v) in zip(st.columns(4), [("Cooling (W)",Q),("Compressor (W)",W),("Heat rejected (W)",Q+W),("COP",c['cop'])]):
        col.metric(k, f"{v:.2f}")
    live.view(live.frame(c, dict(eta=p['eta'], Te=p['Te']), float(Tc), Q, W, 5.0, 27.0, 12.0), "basic_anim")
    st.dataframe(pd.DataFrame(c['states']).round(3), hide_index=True)
    diagrams(c, p['fluid'])
# Advanced lab: transient day with playback (every 10th minute is animated).
elif page == "Advanced lab":
    st.write("Set up a 24-hour day, then play it back.")
    controls_p = controls("a"); df = simulate(**controls_p); feedback(df)
    live.playback(df, controls_p, "adv_anim")
    plots(df); st.download_button("Download data", df.to_csv(index=False), "day.csv")
# Missions: fixed weather, judged on engineering criteria.
elif page == "Missions":
    m = st.selectbox("Mission", ["Sunny day: keep doses safe","Heat wave (44 C)","Cloudy day (70% cloud)","Frugal: safe under 800 Wh"])
    p = controls("g")
    if "Heat" in m: p['peak'] = 44
    if "Cloudy" in m: p['cloud'] = .7
    st.info("Goal: stay at 2-8 C for at least 99% of the day with no flat battery. Mission weather overrides the sliders.")
    if st.button("Run mission", type="primary"):
        df = simulate(**p); r = summary(df)
        ok = r["Time in 2-8 C (%)"]>=99 and not r["Battery flat (min)"] and ("Frugal" not in m or r["Compressor energy (Wh)"]<=800)
        st.session_state.mission = dict(df=df, p=p, ok=ok, name=m)
        st.session_state.pop("mis_anim_i", None); st.session_state["mis_anim_run"] = False
    M = st.session_state.get("mission")
    if M and M["name"] == m:               # keep the result on screen while the animation is played
        feedback(M["df"])
        if M["ok"]:
            st.success("Mission complete.")
            if st.session_state.get("mis_done") != m: st.balloons()
            st.session_state["mis_done"] = m
        else:
            st.error("Mission failed. Check the warnings and try another strategy.")
            st.session_state["mis_done"] = None
        st.subheader("Watch your mission play out")
        live.playback(M["df"], M["p"], "mis_anim")
# Compare: two independent cases and their differences.
elif page == "Compare":
    runs = {}
    for n in "AB":
        with st.expander("Case "+n, True): runs[n] = simulate(**controls(n))
    st.dataframe(pd.DataFrame({n:summary(d) for n,d in runs.items()}).assign(Difference=lambda x:x.B-x.A).round(3))
    for y in ["T","W","battery","Pc"]:
        st.plotly_chart(px.line(pd.DataFrame({n:d[y].values for n,d in runs.items()}, index=runs['A'].t), title=y))
# Investigations: vary one parameter and keep the others at base values.
elif page == "Investigations":
    sweeps = {"Evaporator temperature":("Te",[-25,-20,-15,-10,-5]),"Flow rate":("mdot",[1,1.5,2,3,4]),
              "Compressor efficiency":("eta",[.4,.5,.6,.7,.8,.9]),"Peak air temperature":("peak",[28,32,36,40,44]),"Refrigerant":("fluid",FLUIDS)}
    name = st.selectbox("Investigation", list(sweeps)); k, vals = sweeps[name]
    res = pd.DataFrame([{name:v, **summary(simulate(**{k:v}))} for v in vals])
    st.dataframe(res.round(3), hide_index=True)
    for y in ["Time in 2-8 C (%)","Compressor energy (Wh)","Average COP"]:
        st.plotly_chart(px.line(res, x=name, y=y, markers=True))
    st.download_button("Download results", res.to_csv(index=False), "investigation.csv")
# Validation: numerical and conservation checks.
elif page == "Validation":
    st.dataframe(validation(), hide_index=True)
    st.write("Mass: the loop is sealed and steady, so the same flow enters and leaves each device (imposed by the model, not an independent test). Stored refrigerant mass is constant.")
else:
    # Assumptions page.
    st.markdown("""- Steady flow in compressor, condenser, valve and evaporator at each instant; only the fridge and battery store energy.
- Saturated vapor at state 1, saturated liquid at state 3, throttling with h4 = h3, no pipe pressure drop.
- Condenser runs 12 K above air temperature. Fridge is one uniform thermal mass of 200 kJ/K.
- Heat leak UA = 4 W/K (20 W/K with the door open); evaporator limit 25 W/K. These sizes are assumed.
- CoolProp real-fluid properties; kinetic and potential energy neglected. Battery has no losses.
- Numerical method: fixed-step RK4, 60 s, checked against SciPy and an exact solution.""")
