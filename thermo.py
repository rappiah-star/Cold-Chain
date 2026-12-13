"""Fluid properties and steady-flow (SSSF) vapor-compression cycle."""
from functools import lru_cache
from CoolProp.CoolProp import PropsSI as P

FLUIDS = ["R134a", "R600a", "R290", "R1234yf"]

@lru_cache(maxsize=4000)
def cycle(Te, Tc, eta, fluid="R134a"):
    """States 1-4 (T in C, P in kPa, h in kJ/kg, s in kJ/kg.K).
    1 sat. vapor, 2 compressor exit, 3 sat. liquid, 4 after throttling (h4=h3)."""
    pe, pc = P('P','T',Te+273.15,'Q',1,fluid), P('P','T',Tc+273.15,'Q',0,fluid)
    h1, s1 = P('H','P',pe,'Q',1,fluid), P('S','P',pe,'Q',1,fluid)
    h2 = h1 + (P('H','P',pc,'S',s1,fluid) - h1)/eta
    h3 = P('H','P',pc,'Q',0,fluid)
    pts = [(pe,h1),(pc,h2),(pc,h3),(pe,h3)]
    states = [dict(state=i+1, T=P('T','P',p,'H',h,fluid)-273.15, P=p/1000,
                   h=h/1000, s=P('S','P',p,'H',h,fluid)/1000) for i,(p,h) in enumerate(pts)]
    hf = P('H','P',pe,'Q',0,fluid)
    return dict(states=states, qL=(h1-h3)/1000, w=(h2-h1)/1000, qH=(h2-h3)/1000,
                cop=(h1-h3)/(h2-h1), x4=(h3-hf)/(h1-hf),
                carnot=(Te+273.15)/(Tc-Te))
