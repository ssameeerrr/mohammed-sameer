#!/usr/bin/env python3
"""Offline QC; Python 3 + pandas. Flags refer to original logger labels unless noted."""
import argparse, csv, math, re
from pathlib import Path
from datetime import datetime
from collections import Counter
import pandas as pd

COLS='station_id channel start_utc end_utc issue action note'.split()
LIMITS={'temp_c':(-60,60),'rh_pct':(0,100),'pressure_hpa':(250,1100),'wind_kmh':(0,400),'wind_dir_deg':(0,360),'rain_mm':(0,200),'ghi_wm2':(0,1500)}

def main(pack):
    meta=pd.read_csv(pack/'stations.csv').set_index('station_id'); flags=[]; frames={}
    def flag(s,c,a,b,i,act,n):
        fmt=lambda t:pd.Timestamp(t).strftime('%Y-%m-%d %H:%M')
        flags.append([s,c,fmt(a),fmt(b),i,act,n.rstrip('.')+'.'])
    def runs(idx,step):
        idx=sorted(set(idx)); groups=[]
        for t in idx:
            if not groups or t-groups[-1][-1]>step: groups.append([])
            groups[-1].append(t)
        return groups
    def maskflag(s,c,d,mask,i,act,n,step):
        for g in runs(d.index[mask],step):flag(s,c,g[0],g[-1],i,act,n(d.loc[g]))
    for s,m in meta.iterrows():
        step=pd.Timedelta(minutes=int(m.logger_interval_min)); d=pd.read_csv(pack/'data'/f'{s}.csv',parse_dates=['timestamp_utc']).set_index('timestamp_utc'); gps=[]; bad=[]; invalid=[]; locations=[]
        # Trust only checksum-valid RMC fixes; GGA supplies independent fix-quality evidence.
        for line in (pack/'gps'/f'{s}.nmea').read_text().splitlines():
            try:
                t=None; ts,sentence=line.split(',',1); t=pd.Timestamp(ts).floor('min'); body,ck=sentence.split('*'); x=0
                for ch in body[1:]:x^=ord(ch)
                if x!=int(ck,16):bad.append(t);continue
                v=body.split(',')
                if v[0].endswith('GGA'):
                    if int(v[6])==0:invalid.append(t)
                    continue
                if not v[0].endswith('RMC'):continue
                if v[2]!='A':invalid.append(t);continue
                utc=pd.Timestamp(datetime.strptime(v[9]+v[1][:6],'%d%m%y%H%M%S')); off=round((utc-t).total_seconds()/60)
                gps.append((t,utc,off))
                def coord(a,h):
                    z=float(a); deg=int(z//100); return (deg+(z-deg*100)/60)*(-1 if h in ('S','W') else 1)
                lat,lon=coord(v[3],v[4]),coord(v[5],v[6]); dist=111*math.hypot(lat-m.lat,(lon-m.lon)*math.cos(math.radians(m.lat))); locations.append((t,lat,lon,dist))
            except (ValueError,IndexError,TypeError):
                if t is not None:bad.append(t)
        for times,issue,note in [(bad,'NMEA checksum or parse failure','Reject damaged GPS sentence only, not weather readings'),(invalid,'GPS no valid fix','Reject invalid GPS fix only, not weather readings')]:
            for g in runs(times,pd.Timedelta(hours=1)):flag(s,'metadata',g[0],g[-1],issue,'exclude',note+f' ({len(g)} sampled minutes)')
        far=[z for z in locations if z[3]>1]
        if len(far)>=3:
            flag(s,'metadata',far[0][0],far[-1][0],'GPS location mismatch','exclude',f'GPS median coordinates {pd.Series([z[1] for z in far]).median():.5f}, {pd.Series([z[2] for z in far]).median():.5f} differ from install sheet by {pd.Series([z[3] for z in far]).median():.1f} km; verify location before spatial analysis')
        # Require a logger rollback AND a persistent matching GPS offset before shifting rows.
        offsets=Counter(o for _,_,o in gps if abs(o)>=10); times=list(d.index)
        for j in range(1,len(times)):
            delta=times[j]-times[j-1]
            if delta>=pd.Timedelta(0):continue
            shift=int((step-delta).total_seconds()/60)
            evidence=[z for z in gps if z[2]==shift]
            if offsets[shift]>=3 and evidence and abs((evidence[0][0]-times[j]).total_seconds())<=7200:
                flag(s,'all',times[j],times[-1],'logger clock rollback','correct',f'Add {shift} minutes to rows from rollback in file order through end; {len(evidence)} valid RMC fixes confirm offset')
                times[j:]=[t+pd.Timedelta(minutes=shift) for t in times[j:]];break
        d.index=pd.DatetimeIndex(times); dup=d.index.duplicated(keep=False)
        for g in runs(d.index[dup],step):
            z=d.loc[g]; identical=all(len(q.drop_duplicates())==1 for _,q in z.groupby(level=0));flag(s,'all',g[0],g[-1],'duplicate timestamps','correct' if identical else 'exclude', 'Retain one identical record per timestamp' if identical else 'Conflicting records lack a reliable ordering')
        d=d[~d.index.duplicated(keep='first')].sort_index(); frames[s]=d
        for c,(lo,hi) in LIMITS.items():
            d[c]=pd.to_numeric(d[c],errors='coerce'); x=d[c]; badmask=x.isna()|~x.between(lo,hi)
            if c=='rh_pct':
                # Join near-saturation runs only when repeated impossible readings corroborate failure.
                group=(x.lt(98)|x.isna()|d.index.to_series().diff().ne(step)).cumsum()
                for _,z in d.groupby(group):
                    if len(z)>=36 and (z[c]>100).sum()>=6:
                        flag(s,c,z.index[0],z.index[-1],'sustained humidity fault','exclude',f'{len(z)} near-saturation readings with {(z[c]>100).sum()} above 100 percent; maximum {z[c].max():.0f} percent')
                        badmask.loc[z.index]=False
            maskflag(s,c,d,badmask,'missing or outside bounds','exclude',lambda z:f'{len(z)} readings outside [{lo}, {hi}] or missing; observed range {z[c].min()} to {z[c].max()}',step)
            if c=='temp_c':
                spike=(x-x.shift()).abs().gt(20)&(x-x.shift(-1)).abs().gt(20)&(x.shift()-x.shift(-1)).abs().lt(5)&~badmask
                maskflag(s,c,d,spike,'isolated temperature spike','exclude',lambda z:f'Isolated value {z[c].iloc[0]} C differs by over 20 C from both adjacent samples',step)
            if c in ('temp_c','pressure_hpa','rh_pct','wind_kmh','ghi_wm2'):
                groups=(x.ne(x.shift())|d.index.to_series().diff().ne(step)).cumsum()
                for _,z in d.groupby(groups):
                    v=z[c].iloc[0]
                    if len(z)>=max(6,int(360/(step.total_seconds()/60))) and pd.notna(v) and not (c in ('ghi_wm2','wind_kmh') and v==0) and not(c=='rh_pct' and v in (0,100)):
                        flag(s,c,z.index[0],z.index[-1],'constant sensor','exclude',f'{len(z)} consecutive readings equal {v}')
    # Approximate solar elevation, deliberately allowing twilight and interval-end timing.
        t=d.index-pd.Timedelta(minutes=int(m.logger_interval_min)/2); day=t.dayofyear; dec=0.409*pd.Series(day,index=d.index).map(lambda x:math.sin(2*math.pi*(x-81)/365)); hour=pd.Series(t.hour+t.minute/60,index=d.index)+m.lon/15; lat=math.radians(m.lat); elev=dec.map(math.sin)*math.sin(lat)+dec.map(math.cos)*math.cos(lat)*(hour-12).map(lambda h:math.cos(math.pi*h/12)); mask=(elev<math.sin(math.radians(-8)))&(d.ghi_wm2>50)
        maskflag(s,'ghi_wm2',d,mask,'irradiance in deep night','exclude',lambda z:f'{len(z)} readings above 50 W/m2 at approximate solar elevation below -8 degrees',step)
    # Consensus network coverage, not a hardcoded calendar.
    start=pd.Series([d.index.min() for d in frames.values()]).median(); end=pd.Series([d.index.max() for d in frames.values()]).median()
    for s,d in frames.items():
        m=meta.loc[s]; step=pd.Timedelta(minutes=int(m.logger_interval_min)); grid=pd.date_range(start,end,freq=step)
        for g in runs(grid.difference(d.index),step):flag(s,'all',g[0],g[-1],'missing observations','exclude',f'{len(g)} expected records absent; do not treat as zero')
        peers=[q for k,q in frames.items() if k!=s and abs(meta.loc[k,'elevation_m']-m.elevation_m)<600 and math.hypot(meta.loc[k,'lat']-m.lat,meta.loc[k,'lon']-m.lon)<2]
        if len(peers)<2:continue
        def peer(c):return pd.concat([q[c] for q in peers],axis=1).median(axis=1).reindex(d.index)
        # Compare bright and dark peer residuals around logged shield work.
        log=(pack/'maintenance_log.md').read_text()
        for line in log.splitlines():
            match=re.match(r'(\d{4}-\d{2}-\d{2})\s+(\S+)\s+(.*)',line)
            if not match or match[2]!=s or not re.search(r'paint|shield|screen',match[3],re.I):continue
            t=pd.Timestamp(match[1])+pd.Timedelta(days=1); r=d.temp_c-peer('temp_c'); bright=r.where(d.ghi_wm2>500); dark=r.where(d.ghi_wm2<10)
            before=bright.loc[:t-step].median()-dark.loc[:t-step].median(); after=bright.loc[t:].median()-dark.loc[t:].median()
            if after-before>1.5 and bright.loc[t:].count()>100:
                flag(s,'temp_c',t,d.index[-1],'possible solar heating bias','exclude',f'Bright minus dark peer residual increases from {before:.1f} to {after:.1f} C after shield-area work; daytime readings suspect and full interval is conservatively withheld')
        # Pressure board changes: persistent peer-relative step plus abrupt local jump.
        x=d.pressure_hpa; residual=x-peer('pressure_hpa'); n=max(12,int(pd.Timedelta(days=3)/step))
        for t in x.index[x.diff().abs()>4]:
            j=x.index.get_loc(t); a=residual.iloc[max(0,j-n):j]; b=residual.iloc[j:j+n]; shift=b.median()-a.median()
            if len(a)>=n//2 and len(b)>=n//2 and abs(shift)>4 and abs(residual.iloc[j:].median()-a.median())>4:
                flag(s,'pressure_hpa',t,d.index[-1],'persistent pressure step','exclude',f'Peer-relative median shifts {shift:+.1f} hPa around abrupt jump; calibration required');break
        # Detect a lasting wind response change, not a single calm day.
        p=peer('wind_kmh'); ratio=(d.wind_kmh/p.where(p>3)).resample('D').median(); candidates=[]
        for j in range(7,len(ratio)-7):
            a=ratio.iloc[j-7:j].median(); b=ratio.iloc[j:j+7].median()
            if a>.4 and b/a<.45 and ratio.iloc[j:].median()/a<.5:candidates.append((b/a,j,a,b))
        if candidates:
            _,j,a,b=min(candidates); t=ratio.index[j];flag(s,'wind_kmh',t,d.index[-1],'persistent wind response change','exclude',f'Seven-day peer ratios shift from {a:.2f} to {b:.2f}; verify replacement calibration')
        # Rain release: heavy bright, dry-air burst with peer rain absent.
        rain=d.rain_mm; pr=peer('rain_mm'); burst=(rain>=5)&(d.ghi_wm2>300)&(d.rh_pct<65)&(pr<.4)
        maskflag(s,'rain_mm',d,burst,'suspected stored rain release','exclude',lambda z:f'{z.rain_mm.sum():.1f} mm during bright dry conditions; timing unreliable',step)
        if burst.any():
            t=d.index[burst][0]; before=d.loc[:t-step]; wet=pd.concat([q.rain_mm.resample('D').sum(min_count=1) for q in peers],axis=1).median(axis=1); own=before.rain_mm.resample('D').sum(min_count=1); suspect=own[(own==0)&(wet>=3)]
            if len(suspect):
                a=suspect.index[-1]
                while a-pd.Timedelta(days=1) in own.index and own.loc[a-pd.Timedelta(days=1)]==0:a-=pd.Timedelta(days=1)
                flag(s,'rain_mm',a,t-step,'suspected blocked rain gauge','exclude',f'Zero rain before release while peer daily rain reached {wet.loc[a:t].max():.1f} mm; onset uncertain')
        # Real regional wet days: retain only where multiple peers corroborate.
        own=d.rain_mm.resample('D').sum(min_count=1); wet=pd.concat([q.rain_mm.resample('D').sum(min_count=1) for q in peers],axis=1).median(axis=1)
        for t in own.index[(own>=10)&(wet>=8)]:flag(s,'rain_mm',t,t+pd.Timedelta(days=1)-step,'regional wet event','keep',f'Daily rain {own[t]:.1f} mm agrees with peer median {wet[t]:.1f} mm')
    with open('flags.csv','w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(COLS);w.writerows(sorted(flags,key=lambda r:(r[0],r[2],r[1],r[4])))
    print(f'Wrote {len(flags)} flags to {Path.cwd()/"flags.csv"}')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack_dir',type=Path);main(p.parse_args().pack_dir)
