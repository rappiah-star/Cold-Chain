"""Live P-h and T-s diagrams: one closed saturation dome and a smooth cycle path with a moving tracer."""
import time
from functools import lru_cache
import numpy as np, plotly.graph_objects as go, streamlit as st
from CoolProp.CoolProp import PropsSI as P

TMIN = 235.0          # lowest saturation temperature drawn (K)

@lru_cache(maxsize=8)
def dome(fluid):
    """Saturated liquid and vapor lines as ONE continuous curve that closes at the critical point."""
    tc = P('Tcrit', fluid)
    u = np.linspace(0, 1, 160)
    T = tc - (tc - TMIN)*(1 - u)**3                  # dense near the critical point
    T = np.minimum(T, tc - 1e-3)
    def col(q, what):
        return np.array([P(what, 'T', t, 'Q', q, fluid) for t in T])
    out = {}
    for what in ('H', 'S', 'P'):
        f, g = col(0, what), col(1, what)
        mid = (f[-1] + g[-1])/2                       # critical point: both branches meet here
        out[what] = np.concatenate([f[:-1], [mid], g[::-1][1:]])
    out['T'] = np.concatenate([T[:-1], [tc], T[::-1][1:]])
    return out

def _safe(what, p, h, fluid, last):
    try: return P(what, 'P', p, 'H', h, fluid)
    except Exception: return last

@lru_cache(maxsize=256)
def path(Te, Tc, eta, fluid):
    """Dense closed path 1-2-3-4-1 plus the index of each numbered state."""
    pe, pc = P('P', 'T', Te+273.15, 'Q', 1, fluid), P('P', 'T', Tc+273.15, 'Q', 0, fluid)
    h1, s1 = P('H', 'P', pe, 'Q', 1, fluid), P('S', 'P', pe, 'Q', 1, fluid)
    h2 = h1 + (P('H', 'P', pc, 'S', s1, fluid) - h1)/eta
    s2 = P('S', 'P', pc, 'H', h2, fluid)
    h3 = P('H', 'P', pc, 'Q', 0, fluid)
    pts = []                                          # (p, h, s, T)
    def add(p, h, s=None):
        s = _safe('S', p, h, fluid, pts[-1][2] if pts else s1) if s is None else s
        pts.append((p, h, s, _safe('T', p, h, fluid, pts[-1][3] if pts else 0)))
    idx = [0]
    for f in np.linspace(0, 1, 40):                   # 1 -> 2 compression, s rises from s1 to s2
        p = pe*(pc/pe)**f; s = s1 + f*(s2 - s1)
        add(p, P('H', 'P', p, 'S', s, fluid), s)
    idx.append(len(pts) - 1)
    hg = P('H', 'P', pc, 'Q', 1, fluid)               # 2 -> 3 condenser, include the dew point exactly
    for h in np.unique(np.concatenate([np.linspace(h2, h3, 160), [hg]]))[::-1]:
        add(pc, h)
    idx.append(len(pts) - 1)
    for f in np.linspace(0, 1, 50):                   # 3 -> 4 throttle, h = const
        add(pc*(pe/pc)**f, h3)
    idx.append(len(pts) - 1)
    for h in np.linspace(h3, h1, 120):                # 4 -> 1 evaporator
        add(pe, h)
    a = np.array(pts)
    return dict(P=a[:, 0]/1000, H=a[:, 1]/1000, S=a[:, 2]/1000, T=a[:, 3]-273.15, idx=idx)

def figures(Te, Tc, eta, fluid, phase=0.0, flow=1.0, tag=""):
    """Return (P-h figure, T-s figure). phase in [0,1) places the tracer along the loop."""
    d = dome(fluid); pa = path(round(float(Te), 1), round(float(Tc), 1), round(float(eta), 2), fluid)
    n = len(pa['P']); i = int(phase*(n - 1)) % n
    figs = []
    for xk, yk, X, Y in (('H', 'P', 'Enthalpy h (kJ/kg)', 'Pressure P (kPa, log)'),
                         ('S', 'T', 'Entropy s (kJ/kg·K)', 'Temperature T (°C)')):
        dx = d[xk]/1000; dy = d['P']/1000 if yk == 'P' else d['T'] - 273.15
        fig = go.Figure()
        fig.add_scatter(x=dx, y=dy, fill='toself', fillcolor='rgba(120,160,210,.13)', mode='lines',
                        line=dict(color='#8aa4c4', width=2), name='Saturation dome', hoverinfo='skip')
        fig.add_scatter(x=pa[xk], y=pa[yk], mode='lines', line=dict(color='#ffb627', width=3), name='Cycle', hoverinfo='skip')
        k = pa['idx']; lab = ["1", "2", "3", "4"]
        pos = [0, k[1], k[2], k[3]]                      # states 1, 2, 3, 4
        fig.add_scatter(x=[pa[xk][j] for j in pos], y=[pa[yk][j] for j in pos], mode='markers+text', text=lab,
                        textposition='top center', marker=dict(size=9, color='#fff', line=dict(color='#ffb627', width=2)),
                        showlegend=False, textfont=dict(color='#fff'))
        fig.add_scatter(x=[pa[xk][i]], y=[pa[yk][i]], mode='markers', name='Refrigerant now',
                        marker=dict(size=15, color='#4cd6ff', line=dict(color='#fff', width=2)))
        xs = np.concatenate([dx, pa[xk]]); pad = (xs.max() - xs.min())*.05
        fig.update_xaxes(title=X, range=[xs.min() - pad, xs.max() + pad], gridcolor='rgba(255,255,255,.08)')
        if yk == 'P': fig.update_yaxes(title=Y, type='log', tickvals=[100,200,500,1000,2000,5000], ticktext=['100','200','500','1000','2000','5000'], range=[np.log10(dy.min()*.8), np.log10(dy.max()*1.3)], gridcolor='rgba(255,255,255,.08)')
        else: fig.update_yaxes(title=Y, range=[dy.min() - 10, max(dy.max(), pa['T'].max()) + 15], gridcolor='rgba(255,255,255,.08)')
        fig.update_layout(title=('P-h diagram' if yk == 'P' else 'T-s diagram'), height=380, margin=dict(l=10, r=10, t=40, b=10),
                          legend=dict(orientation='h', y=-.2), uirevision=tag + xk)
        figs.append(fig)
    return figs

def show(Te, Tc, eta, fluid, key, flow=1.0):
    """Draw both diagrams; the tracer advances with wall-clock time and the refrigerant flow, so reruns animate it."""
    phase = (time.time()*0.12*max(flow, 0.05)) % 1.0
    a, b = figures(Te, Tc, eta, fluid, phase if flow > 0 else 0.0, flow, key)
    c = st.columns(2)
    c[0].plotly_chart(a, key=key + "_ph", width='stretch'); c[1].plotly_chart(b, key=key + "_ts", width='stretch')
