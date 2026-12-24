#!/usr/bin/env python3
"""FLASH CPU Engine: capability-aware Intel/AMD/Linux CPU policy manager.
Uses documented Linux sysfs and scheduler APIs; never writes raw MSRs, SMU
mailboxes, PCI config, /dev/mem, voltage controls, or undocumented MMIO.
"""
import argparse, json, os, re, sys, tempfile
from pathlib import Path

VERSION = "1.0.0"
SYSFS = Path(os.environ.get("FLASH_CPU_SYSFS", "/sys"))
PROC = Path(os.environ.get("FLASH_CPU_PROC", "/proc"))
STATE = Path(os.environ.get("FLASH_CPU_STATE", "/var/lib/flash-cpu-engine/original-state.json"))
PROFILES = {
 "performance": (("performance","balance_performance","default"),("performance","schedutil","powersave"),True,"performance"),
 "gaming": (("performance","balance_performance","default"),("performance","schedutil","powersave"),True,"performance"),
 "creator": (("balance_performance","performance","default"),("schedutil","performance","powersave"),True,"all"),
 "balanced": (("balance_performance","balance_power","default"),("schedutil","powersave","performance"),None,"all"),
 "efficiency": (("power","balance_power","default"),("powersave","schedutil","performance"),False,"efficiency"),
 "throughput": (("performance","balance_performance","default"),("performance","schedutil","powersave"),True,"all"),
 "latency": (("performance","balance_performance","default"),("performance","schedutil","powersave"),True,"performance"),
}

def read(p, default=""):
    try: return Path(p).read_text(encoding="utf-8",errors="replace").strip()
    except (OSError,UnicodeError): return default

def write(p,v): Path(p).write_text(str(v)+"\n",encoding="ascii")

def cpulist(s):
    out=set()
    for x in s.split(","):
        x=x.strip()
        if re.fullmatch(r"\d+-\d+",x):
            a,b=map(int,x.split("-"))
            if b>=a and b-a<=8192: out.update(range(a,b+1))
        elif x.isdigit(): out.add(int(x))
    return sorted(out)

def cpuinfo():
    out={}
    for line in read(PROC/"cpuinfo").splitlines():
        if ":" in line:
            k,v=line.split(":",1); out.setdefault(k.strip().lower(),v.strip())
    return out

def cpus():
    return sorted((p for p in (SYSFS/"devices/system/cpu").glob("cpu[0-9]*") if p.name[3:].isdigit()),key=lambda p:int(p.name[3:]))

def policies():
    out=[]
    for p in sorted((SYSFS/"devices/system/cpu/cpufreq").glob("policy[0-9]*")):
        r=lambda n:read(p/n)
        out.append({"name":p.name,"path":p,"cpus":cpulist(r("related_cpus") or r("affected_cpus")),
         "driver":r("scaling_driver"),"governor":r("scaling_governor"),"governors":r("scaling_available_governors").split(),
         "epp":r("energy_performance_preference"),"epps":r("energy_performance_available_preferences").split(),
         "current_khz":r("scaling_cur_freq"),"min_khz":r("scaling_min_freq"),"max_khz":r("scaling_max_freq"),
         "attrs":{n:r(n) for n in ("amd_pstate_highest_perf","amd_pstate_hw_prefcore","amd_pstate_prefcore_ranking","amd_pstate_max_freq","amd_pstate_lowest_nonlinear_freq","hwp_dynamic_boost","energy_perf_bias") if r(n)}})
    return out

def boost_controls():
    root=SYSFS/"devices/system/cpu"
    found=[]
    for p,on,off,label in ((root/"cpufreq/boost","1","0","cpufreq boost"),(root/"intel_pstate/no_turbo","0","1","intel_pstate no_turbo")):
        v=read(p)
        if p.is_file() and v in ("0","1"): found.append({"path":str(p),"value":v,"on":on,"off":off,"control":label})
    if any(x["control"]=="cpufreq boost" for x in found): return [x for x in found if x["control"]=="cpufreq boost"]
    if not found:
        for p in sorted(root.glob("cpu[0-9]*/cpufreq/boost")):
            v=read(p)
            if v in ("0","1"): found.append({"path":str(p),"value":v,"on":"1","off":"0","control":"per-cpu boost"})
    return found

def save(values):
    STATE.parent.mkdir(parents=True,exist_ok=True)
    try: old=json.loads(STATE.read_text()) if STATE.exists() else {}
    except (OSError,json.JSONDecodeError): old={}
    if not isinstance(old,dict): old={}
    for k,v in values.items(): old.setdefault(k,v)
    fd,tmp=tempfile.mkstemp(prefix=".flash-cpu-",dir=str(STATE.parent))
    try:
        with os.fdopen(fd,"w") as f: json.dump(old,f,indent=2,sort_keys=True); f.write("\n")
        os.chmod(tmp,0o600); os.replace(tmp,STATE)
    finally:
        try: os.unlink(tmp)
        except FileNotFoundError: pass

def detect():
    info=cpuinfo(); vendor=info.get("vendor_id","unknown"); model=info.get("model name","unknown")
    flags=set(info.get("flags","").lower().split()); root=SYSFS/"devices/system/cpu"
    online=set(cpulist(read(root/"online"))); nodes={}
    for n in (SYSFS/"devices/system/node").glob("node[0-9]*"):
        m=re.fullmatch(r"node(\d+)",n.name)
        if m:
            for c in cpulist(read(n/"cpulist")): nodes[c]=int(m.group(1))
    records=[]
    for p in cpus():
        c=int(p.name[3:]); typ=read(p/"topology/core_type") or read(p/"core_type"); cap=read(p/"cpu_capacity")
        records.append({"cpu":c,"online":c in online,"package":read(p/"topology/physical_package_id"),"die":read(p/"topology/die_id"),
         "core":read(p/"topology/core_id"),"siblings":cpulist(read(p/"topology/thread_siblings_list")),
         "core_type_raw":typ,"core_class":{"1":"performance","2":"efficiency"}.get(typ,"unknown"),
         "capacity":int(cap) if cap.isdigit() else None,"numa_node":nodes.get(c)})
    vals=[c["capacity"] for c in records if c["capacity"] is not None]; hi=max(vals,default=None); lo=min(vals,default=None)
    for c in records: c["capacity_class"]="higher-capacity" if hi is not None and c["capacity"]==hi else "lower-capacity" if lo is not None and c["capacity"]==lo else "unknown-or-intermediate"
    pol=policies(); preferred=set()
    for p in pol:
        rank=p["attrs"].get("amd_pstate_prefcore_ranking","")
        if rank.isdigit() and int(rank)>0: preferred.update(p["cpus"])
    if not preferred and hi is not None and hi!=lo: preferred.update(c["cpu"] for c in records if c["capacity"]==hi)
    amd_pref=any(p["attrs"].get("amd_pstate_hw_prefcore") == "1" for p in pol)
    intel=vendor=="GenuineIntel"; amd=vendor=="AuthenticAMD"
    thermal=[]
    for z in (SYSFS/"class/thermal").glob("thermal_zone*"):
        t=read(z/"temp")
        if t.lstrip("-").isdigit():
            v=int(t); thermal.append({"zone":z.name,"type":read(z/"type"),"celsius":round(v/1000 if abs(v)>1000 else v,1)})
    powercap=[]
    for z in (SYSFS/"devices/virtual/powercap").glob("**/"):
        name=read(z/"name")
        if name: powercap.append({"name":name,"energy_uj":read(z/"energy_uj"),"power_limit_uw":read(z/"constraint_0_power_limit_uw")})
    return {"version":VERSION,"vendor_id":vendor,"model_name":model,"cpu_family":info.get("cpu family",""),"model":info.get("model",""),
     "stepping":info.get("stepping",""),"microcode":info.get("microcode",""),"logical_cpus":len(cpulist(read(root/"present"))),
     "online_cpus":len(online),"physical_cores":len({(c["package"],c["die"],c["core"]) for c in records if c["core"]}),
     "hybrid":len({c["core_class"] for c in records if c["core_class"]!="unknown"})>1,"cpus":records,"preferred_cpus":sorted(preferred),
     "cpufreq_policies":[{k:v for k,v in p.items() if k!="path"} for p in pol],
     "numa_nodes":[{"node":int(m.group(1)),"cpus":cpulist(read(n/"cpulist"))} for n in (SYSFS/"devices/system/node").glob("node[0-9]*") if (m:=re.fullmatch(r"node(\d+)",n.name))],
     "features":{"intel_hwp":intel and ("hwp" in flags or (root/"intel_pstate/status").exists()),
      "intel_hwp_epp":intel and ("hwp_epp" in flags or any((p/"energy_performance_preference").exists() for p in (root/"cpufreq").glob("policy*"))),
      "intel_hfi_flag":intel and "hfi" in flags,"intel_turbo_boost_2":intel and bool(boost_controls()),
      "intel_turbo_boost_max_3":None,"amd_cppc":amd and ("cppc" in flags or any("amd_pstate_highest_perf" in p["attrs"] for p in pol)),
      "amd_precision_boost_2":amd and bool(boost_controls()),"amd_pbo_control":False,"amd_preferred_core":amd_pref,
      "amd_curve_optimizer_control":False,"smt_control":(root/"smt/control").is_file(),"cpuidle":(root/"cpuidle").is_dir(),"powercap":bool(powercap)},
     "boost_controls":boost_controls(),"smt":{"active":read(root/"smt/active"),"control":read(root/"smt/control")},
     "intel_pstate":{n:read(root/"intel_pstate"/n) for n in ("status","no_turbo","min_perf_pct","max_perf_pct","hwp_dynamic_boost") if read(root/"intel_pstate"/n)},
     "thermal_zones":thermal,"powercap_zones":powercap,
     "limits_note":"Firmware selects actual boost clocks. PBO, Curve Optimizer, voltage and platform limits are not written unless a documented writable kernel ABI is available."}

def set_turbo(enabled):
    controls=boost_controls()
    if not controls: raise RuntimeError("No supported kernel boost switch is exposed")
    target="on" if enabled else "off"; originals={x["path"]:x["value"] for x in controls if x["value"]!=x[target]}
    save(originals); changed=[]
    try:
        for x in controls:
            if x["value"]!=x[target]: write(x["path"],x[target]); changed.append({"path":x["path"],"old":x["value"],"new":x[target]})
    except OSError:
        for p,v in originals.items():
            try: write(p,v)
            except OSError: pass
        raise
    return {"state":"enabled" if enabled else "disabled","changed":changed,"clock_guarantee":False}

def apply_profile(name):
    if name not in PROFILES: raise ValueError("Unknown profile")
    epps,govs,boost,placement=PROFILES[name]; plan=[]; skipped=[]
    for p in policies():
        for attr,choices,key in (("energy_performance_preference",epps,"epps"),("scaling_governor",govs,"governors")):
            path=p["path"]/attr; target=next((x for x in choices if x in p[key]),None); old=read(path)
            if not path.is_file() or not target or not old: skipped.append({"policy":p["name"],"attribute":attr,"reason":"unsupported"})
            elif old!=target: plan.append((path,old,target))
    save({str(p):old for p,old,_ in plan}); changed=[]
    try:
        for p,old,new in plan: write(p,new); changed.append({"path":str(p),"old":old,"new":new})
    except OSError:
        for p,old,_ in plan:
            try: write(p,old)
            except OSError: pass
        raise
    turbo={"status":"preserved"}
    if boost is not None:
        try: turbo=set_turbo(boost)
        except RuntimeError as e: turbo={"status":"unsupported","reason":str(e)}
    return {"profile":name,"changed":len(changed),"changes":changed,"skipped":skipped,"boost":turbo,
     "note":"Profiles are OS policy hints; firmware retains thermal/current/power control."}

def set_smt(mode):
    if mode not in ("on","off"): raise ValueError("SMT mode must be on/off")
    p=SYSFS/"devices/system/cpu/smt/control"; old=read(p)
    if old not in ("on","off"): raise RuntimeError("Kernel does not expose writable SMT control")
    if old!=mode: save({str(p):old}); write(p,mode)
    return {"old":old,"new":mode,"changed":old!=mode}

def placement_cpus(profile):
    if profile not in PROFILES: raise ValueError("Unknown profile")
    data=detect(); online={x["cpu"] for x in data["cpus"] if x["online"]}; selector=PROFILES[profile][3]
    if selector=="all" or not online: return sorted(online)
    records=[x for x in data["cpus"] if x["cpu"] in online]
    if selector=="performance":
        chosen={x["cpu"] for x in records if x["core_class"]=="performance"} or (set(data["preferred_cpus"])&online) or {x["cpu"] for x in records if x["capacity_class"]=="higher-capacity"}
    else:
        chosen={x["cpu"] for x in records if x["core_class"]=="efficiency"}
        if not chosen:
            vals=[x["capacity"] for x in records if x["capacity"] is not None]
            chosen={x["cpu"] for x in records if vals and x["capacity"]==min(vals)}
    return sorted(chosen or online)

def affinity_path(): return STATE.with_name("thread-affinity-state.json")

def starttime(p):
    raw=read(p); close=raw.rfind(")")
    if close<0: return ""
    fields=raw[close+1:].split()
    return fields[19] if len(fields)>19 else ""

def task_profile(pid,profile):
    if pid<=0: raise ValueError("PID must be positive")
    if not hasattr(os,"sched_getaffinity") or not hasattr(os,"sched_setaffinity"): raise RuntimeError("Affinity API unavailable")
    root=PROC/str(pid)/"task"
    if not root.is_dir(): raise RuntimeError("PID does not exist")
    wanted=set(placement_cpus(profile))
    try: state=json.loads(affinity_path().read_text())
    except FileNotFoundError: state={}
    except (OSError,json.JSONDecodeError) as e: raise RuntimeError("Invalid affinity restore state") from e
    changed=[]; skipped=[]
    for t in sorted(root.glob("[0-9]*"),key=lambda x:int(x.name)):
        if not t.name.isdigit(): continue
        tid=int(t.name); ident=starttime(t/"stat")
        if not ident: skipped.append({"tid":tid,"reason":"identity unavailable"}); continue
        try:
            current=set(os.sched_getaffinity(tid)); target=current&wanted
            if not target: skipped.append({"tid":tid,"reason":"outside allowed cpuset"}); continue
            old=state.get(str(tid))
            if old and old.get("starttime")==ident:
                if current!=set(old["applied"]): skipped.append({"tid":tid,"reason":"affinity changed externally"}); continue
                original=old["original"]
            else: original=sorted(current)
            if current==target: continue
            os.sched_setaffinity(tid,target)
            state[str(tid)]={"pid":pid,"starttime":ident,"original":original,"applied":sorted(target),"profile":profile}
            changed.append({"tid":tid,"cpus":sorted(target)})
        except (OSError,ProcessLookupError,PermissionError) as e: skipped.append({"tid":tid,"reason":str(e)})
    if state:
        path=affinity_path(); path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state,indent=2,sort_keys=True)+"\n"); os.chmod(tmp,0o600); os.replace(tmp,path)
    return {"pid":pid,"profile":profile,"changed":len(changed),"threads":changed,"skipped":skipped}

def task_restore():
    path=affinity_path()
    if not path.exists(): return {"restored":0,"skipped":[]}
    state=json.loads(path.read_text()); restored=0; skipped=[]
    for tid_s,item in state.items():
        tid=int(tid_s); stat=PROC/str(item["pid"])/"task"/tid_s/"stat"
        if starttime(stat)!=str(item["starttime"]): skipped.append({"tid":tid,"reason":"thread identity changed"}); continue
        try:
            current=set(os.sched_getaffinity(tid))
            if current!=set(item["applied"]): skipped.append({"tid":tid,"reason":"affinity changed externally"}); continue
            os.sched_setaffinity(tid,set(item["original"])); restored+=1
        except (OSError,ProcessLookupError,PermissionError) as e: skipped.append({"tid":tid,"reason":str(e)})
    if not skipped: path.unlink(missing_ok=True)
    return {"restored":restored,"skipped":skipped}

def restore():
    if not STATE.exists(): return {"restored":0,"skipped":[]}
    values=json.loads(STATE.read_text()); restored=0; skipped=[]
    for p,v in values.items():
        if not Path(p).is_file(): skipped.append({"path":p,"reason":"interface absent"}); continue
        try: write(p,v); restored+=1
        except OSError as e: skipped.append({"path":p,"reason":str(e)})
    if not skipped: STATE.unlink(missing_ok=True)
    return {"restored":restored,"skipped":skipped}

def main(argv=None):
    ap=argparse.ArgumentParser(description="FLASH capability-aware Linux CPU engine"); ap.add_argument("--version",action="version",version=VERSION)
    sub=ap.add_subparsers(dest="cmd",required=True); sub.add_parser("detect")
    t=sub.add_parser("turbo"); t.add_argument("action",choices=("status","enable","disable"))
    p=sub.add_parser("profile"); p.add_argument("name",choices=sorted(PROFILES))
    s=sub.add_parser("smt"); s.add_argument("mode",choices=("on","off"))
    q=sub.add_parser("placement"); q.add_argument("profile",choices=sorted(PROFILES))
    a=sub.add_parser("task-profile"); a.add_argument("pid",type=int); a.add_argument("profile",choices=sorted(PROFILES))
    sub.add_parser("task-restore"); sub.add_parser("restore"); args=ap.parse_args(argv)
    try:
        if args.cmd=="detect": print(json.dumps(detect(),indent=2))
        elif args.cmd=="turbo":
            if args.action=="status": print(json.dumps({"controls":boost_controls(),"features":detect()["features"],"clock_guarantee":False},indent=2))
            else:
                if os.geteuid()!=0: raise PermissionError("Use sudo")
                print(json.dumps(set_turbo(args.action=="enable"),indent=2))
        elif args.cmd=="profile":
            if os.geteuid()!=0: raise PermissionError("Use sudo")
            print(json.dumps(apply_profile(args.name),indent=2))
        elif args.cmd=="smt":
            if os.geteuid()!=0: raise PermissionError("Use sudo")
            print(json.dumps(set_smt(args.mode),indent=2))
        elif args.cmd=="placement": print(json.dumps({"profile":args.profile,"cpus":placement_cpus(args.profile)},indent=2))
        elif args.cmd=="task-profile":
            if os.geteuid()!=0: raise PermissionError("Use sudo")
            print(json.dumps(task_profile(args.pid,args.profile),indent=2))
        elif args.cmd=="task-restore":
            if os.geteuid()!=0: raise PermissionError("Use sudo")
            print(json.dumps(task_restore(),indent=2))
        elif args.cmd=="restore":
            if os.geteuid()!=0: raise PermissionError("Use sudo")
            print(json.dumps(restore(),indent=2))
        return 0
    except (OSError,RuntimeError,ValueError,PermissionError,json.JSONDecodeError) as e:
        print("[FLASH CPU] ERROR: "+str(e),file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
