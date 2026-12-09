import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",30)
p=pd.read_csv("backtest/out/train_scoreboard_pooled.csv")
p=p[p.model.isin(["m1_projection","m2_dynamics","m3_market_blend","baseline_rank_rule"])&(p.n_trades>0)]
print("cells with trades",len(p),"with interval",p.pnl_per_dollar_lo.notna().sum())
ex=p[(p.pnl_per_dollar_lo>0)|(p.pnl_per_dollar_hi<0)]
print("per-dollar interval excl zero",len(ex)); print(ex.groupby(["model","feed"]).size())
exd=p[(p.pnl_usd_lo>0)|(p.pnl_usd_hi<0)]; print("dollar interval excl zero",len(exd)); print(exd[["model","feed","timing","rule_name","threshold","n_trades","cost_usd","pnl_usd","pnl_usd_lo","pnl_usd_hi","p_value","p_holm"]].round(3).to_string())
print("min holm", p.p_holm.min()); print(p.nsmallest(5,"p_holm")[["model","feed","timing","rule_name","threshold","n_trades","n_weeks","cost_usd","pnl_usd","p_value","p_holm"]].round(4).to_string())
print("primary cells:"); print(p[p.is_primary & (p.timing=="base")&(p.policy=="keep")&(p.threshold==0.05)&(p.rule_name=="primary")][["model","feed","n_trades","pnl_usd","p_value"]])
print("stake range all base cells", p[(p.timing=="base")].cost_usd.min(), p[(p.timing=="base")].cost_usd.max())
t=pd.read_csv("report/tables/t08_train_positions_primary_rule.csv")
print(t.groupby(["model","feed"]).agg(n=("pnl_usd","size"),stake=("cost_usd","sum"),pnl=("pnl_usd","sum"),med=("cost_usd","median"),top=("pnl_usd","max")).round(2))
e=pd.read_csv("data_ext/pm/event_master.csv"); e=e[(e.family=="spotify_global")&(~e.is_holdout)&(e.status=="resolved")]
print(e[e.other_won==True][["event_id","event_title","other_cause","late_chart_flag","taker_usd"]])
print(e.groupby("fee_flag").agg(n=("event_id","size"),med_contested=("contested_taker_usd","median"),q25=("contested_taker_usd",lambda s:s.quantile(.25)),q75=("contested_taker_usd",lambda s:s.quantile(.75)),taker=("taker_usd","sum")))
print(e[e.event_id==1121443][["event_title","winner_label","taker_usd","contested_taker_usd"]].to_string())
