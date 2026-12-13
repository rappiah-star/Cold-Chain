"""Transient fridge + battery model coupled to the steady-flow cycle."""
import numpy as np, pandas as pd
from scipy.integrate import solve_ivp
from thermo import cycle

C, UA, UA_DOOR, UA_EVAP = 200e3, 4.0, 20.0, 25.0   # J/K, W/K
PANEL, BATT = 300.0, 500.0                          # W, Wh

def ambient(h, peak): return peak - 6*(1-np.cos((h-15)/12*np.pi))
def solar(h, cloud): return PANEL*(1-cloud)*max(0, np.sin(np.pi*(h-6)/12))

def simulate(Te=-10, mdot=2.0, eta=.7, fluid="R134a", peak=36, cloud=0.0,
             doors=4, thermostat=True, on=True, T0=5.0, B0=150.0, dt=60):
    """RK4 for fridge temperature over 24 h from 06:00. mdot in g/s."""
    T, B, call, rows = T0, B0, True, []
    door_times = [8 + i*10/max(doors,1) for i in range(doors)]
    for k in range(int(86400/dt)):
        t = k*dt/3600; h = (6+t) % 24
        Ta, sun = ambient(h, peak), solar(h, cloud)
        ua = UA_DOOR if any(d <= h < d+.1 for d in door_times) else UA
        c = cycle(Te, round(Ta+12, 1), eta, fluid)
        if T > 6: call = True
        if T < 3: call = False
        run = on and (call or not thermostat) and T > Te
        Q = min(mdot*c['qL'], UA_EVAP*(T-Te)) if run else 0.0   # W
        md = Q/c['qL']; W = md*c['w']
        dead = W > sun and B <= 0
        if dead: Q = W = md = 0.0
        f = lambda y: (ua*(Ta-y) - Q)/C
        k1=f(T); k2=f(T+dt*k1/2); k3=f(T+dt*k2/2); k4=f(T+dt*k3)
        Tn = T + dt*(k1+2*k2+2*k3+k4)/6
        S = c['states']
        rows.append(dict(t=t, hour=h, T=T, Tamb=Ta, sun=sun, battery=B, Q=Q, W=W,
            QH=Q+W, leak=ua*(Ta-(T+Tn)/2), mdot=md, x=c['x4'], cop=c['cop'],
            Pe=S[0]['P'], Pc=S[1]['P'], T2=S[1]['T'], dead=dead))
        T = Tn; B = min(BATT, max(0, B+(sun-W)*dt/3600))
    df = pd.DataFrame(rows); df.attrs.update(T_end=T, T0=T0, dt=dt)
    return df

def summary(df):
    dt = df.attrs['dt']
    stored = C*(df.attrs['T_end']-df.attrs['T0'])
    net = ((df.leak-df.Q)*dt).sum()
    return {"Time in 2-8 C (%)": 100*df['T'].between(2,8).mean(),
            "Compressor energy (Wh)": (df.W*dt).sum()/3600,
            "Heat removed (Wh)": (df.Q*dt).sum()/3600,
            "Average COP": (df.Q.sum()/df.W.sum()) if df.W.sum() else 0,
            "Min T (C)": df['T'].min(), "Max T (C)": df['T'].max(),
            "Peak pressure (kPa)": df.Pc.max(), "Refrigerant moved (kg)": (df.mdot*dt).sum()/1000,
            "Battery flat (min)": df.dead.sum()*dt/60,
            "Energy residual (%)": 100*abs(stored-net)/max((df.Q*dt).sum(), 1)}

def validation():
    """Independent checks against an exact solution, SciPy and a finer step."""
    # compressor off, constant ambient has an exact exponential solution
    exact = 30 - 25*np.exp(-UA*86400/C)
    sol = solve_ivp(lambda t,T: UA*(30-T)/C, (0,86400), [5.0], rtol=1e-9)
    a, b = simulate(dt=60), simulate(dt=30)
    c = cycle(-10, 45.0, .7)
    return pd.DataFrame([
        ("SciPy RK45 vs exact solution (K)", abs(sol.y[0,-1]-exact)),
        ("Cycle balance qH - qL - w (kJ/kg)", abs(c['qH']-c['qL']-c['w'])),
        ("Throttle h4 - h3 (kJ/kg)", abs(c['states'][3]['h']-c['states'][2]['h'])),
        ("24 h energy residual (%)", summary(a)["Energy residual (%)"]),
        ("Time-in-range change, 60 s to 30 s step (points)",
         abs(summary(a)["Time in 2-8 C (%)"]-summary(b)["Time in 2-8 C (%)"]))],
        columns=["Check","Error"])
