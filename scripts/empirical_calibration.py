"""Training-only midpoint calibration from the original replay; aggregates only."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from amm.empirical import forecasts, losses, minute_variance

NS=1_000_000_000
START=int(pd.Timestamp("2026-12-21T04:35:00Z").value)
END=int(pd.Timestamp("2026-12-21T10:35:00Z").value)
MANIFEST="ec6f162a53d269d248a5851d7cd5c658a236e4d4bfe6b8433fd82a06084ba681"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    if sha(a.manifest)!=MANIFEST or a.source.name!="frozen_feed_1":
        raise ValueError("wrong original training source")
    meta=json.loads((a.source/"replay_summary.json").read_text())
    if meta["checksum_verified_books"]!=meta["counts"]["book"] or meta["first_book_rx_ns"]>=START:
        raise ValueError("invalid replay")
    filt=[("rx_ns","<",END)]
    st=pq.read_table(a.source/"book_states.parquet",filters=filt,
                     columns=["symbol","rx_ns","bid1","ask1","resync"]).to_pandas()
    ev=pq.read_table(a.source/"events.parquet",filters=filt,columns=["rx_ns"]).column("rx_ns").to_numpy()
    t=st.rx_ns.to_numpy(np.int64)
    if set(st.symbol)!={"BTC/USD"} or np.any(np.diff(t)<0) or np.any(np.diff(ev)<0):
        raise ValueError("invalid source stream")
    bid,ask=st.bid1.to_numpy(float),st.ask1.to_numpy(float)
    malformed=~(np.isfinite(bid)&np.isfinite(ask)&(bid>0)&(ask>bid))
    invalid=np.union1d(ev,t[malformed])
    rs=t[st.resync.to_numpy(bool)]
    if not len(rs) or rs[0]>=START or t[-1]<END-NS:
        raise ValueError("incomplete training window")
    grid=np.arange(START,END,NS,dtype=np.int64)
    i=np.searchsorted(t,grid,side="right")-1
    j=np.maximum(i,0)
    e=np.searchsorted(invalid,grid,side="right")-1
    r=np.searchsorted(rs,grid,side="right")-1
    last_invalid=np.full(len(grid),np.iinfo(np.int64).min,dtype=np.int64)
    last_invalid[e>=0]=invalid[e[e>=0]]
    good=(i>=0)&(grid-t[j]<=5*NS)&(~malformed[j])&(r>=0)&(rs[np.maximum(r,0)]>last_invalid)
    mid=np.where(good,(bid[j]+ask[j])/2,np.nan)
    gaps=np.concatenate([[0],np.cumsum(np.diff(t)>5*NS)])
    continuity=(np.diff(r)==0)&(np.diff(e)==0)&(np.diff(gaps[j])==0)
    var,n=minute_variance(mid,pair_valid=continuity)
    static,pred,clip=forecasts(var,n)
    actual=var[120:]
    valid=np.isfinite(actual)
    if np.isfinite(var[:120]).sum()<108 or valid.sum()<216:
        raise ValueError("minute coverage below 90%")
    result={"scope":"development only; not a blind test","manifest_sha256":MANIFEST,
            "design_sha256":sha(Path("EMPIRICAL_DESIGN.md")),
            "runner_sha256":sha(Path(__file__)),
            "engine_sha256":sha(Path("src/amm/empirical.py")),
            "training_book_hash":hashlib.sha256(pd.util.hash_pandas_object(st,index=False).to_numpy().tobytes()).hexdigest(),
            "training_events_hash":hashlib.sha256(ev.tobytes()).hexdigest(),
            "book_rows_including_warmup":len(st),"pre_start_book_rows":int((t<START).sum()),
            "discontinuity_pairs":int((~continuity).sum()),"valid_grid_seconds":int(good.sum()),"grid_seconds":len(grid),
            "calibration_minutes":int(np.isfinite(var[:120]).sum()),"evaluation_minutes":int(valid.sum()),
            "static_sigma_bps_sqrt_s":float(np.sqrt(static)),
            "evaluation_sigma_bps_sqrt_s":float(np.sqrt(np.average(actual[valid],weights=n[120:][valid]))),
            "realized_minute_sigma_quantiles":np.quantile(np.sqrt(actual[valid]),[.1,.5,.9]).tolist(),
            "adaptive_predicted_sigma_quantiles":np.quantile(np.sqrt(pred),[.1,.5,.9]).tolist(),
            "clipped_forecasts":clip,"static_losses":losses(actual,np.full(len(actual),static)),
            "adaptive_losses":losses(actual,pred)}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
