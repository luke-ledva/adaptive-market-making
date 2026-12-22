import sys, time
sys.path.insert(0, "src")
import numpy as np
from amm.params import EnvConfig, MarketParams
from amm.scenarios import build
from amm.controllers import make_controller
from amm.engine import simulate
from amm.metrics import risk_adjusted, certainty_equivalent
m = MarketParams(); env = EnvConfig(dt=0.000125, c_liq=0.05)
for scn_name in ["S0", "S2", "S7"]:
    scn = build(scn_name, env, m)
    for name in ["B1", "B2", "B3", "B4", "B5", "B6"]:
        t = time.perf_counter()
        r = simulate(make_controller(name, env, m, 2000), scn, env, 2000, seed=10000)
        print(scn_name, name, f"RA={risk_adjusted(r.pnl,0.1):8.3f} CE={certainty_equivalent(r.pnl,0.1):8.3f} mean={r.pnl.mean():8.3f} fills={np.mean(r.fills_bid+r.fills_ask):7.1f} |q|={r.mean_abs_q.mean():.2f} dd={np.median(r.max_drawdown):.2f} susp={r.suspended_steps.mean():.1f} sec={time.perf_counter()-t:.1f}", flush=True)
        if r.sigma_hist is not None:
            print("    sigma_hat block-mean at start/mid/end:", np.round(r.sigma_hist.mean(axis=1)[[0,len(r.sigma_hist)//2,-1]],3), flush=True)
        if r.p_hist is not None:
            print("    mean p:", np.round(r.p_hist.mean(),3), "strong frac:", np.round(r.strong_hist.mean(),4), flush=True)
