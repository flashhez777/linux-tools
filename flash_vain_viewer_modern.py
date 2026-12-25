#!/usr/bin/env python3
"""Modern searchable FLASH VAIN Viewer frontend."""
from __future__ import annotations
import sys
from datetime import datetime, timezone
from typing import Any
import math
import os
import re

import flash_vain_viewer as core
from flash_vain_viewer_advanced import collect_hwmon_tree
from flash_vain_viewer_kernel import collect_power_supplies, collect_thermal
from flash_vain_driver_inventory import collect_driver_inventory

tk = core.tk
ttk = None
if tk is not None:
    try:
        from tkinter import ttk
    except ImportError:
        tk = None

PAGE_ROOTS = {
    "Overview": ("host","cpu.identity","cpu.topology","memory.meminfo","gpu","network","sensors","live","platform.dmi_records"),
    "CPU": ("cpu","hardware.cpu_topology","hardware.interrupts","hardware.pressure","hardware.pmus","safe_controls.cpufreq","advanced.cpu","processes"),
    "GPU": ("gpu","advanced.gpus","advanced.nvidia_smi","hardware.display_connectors","profiles.graphics_apis"),
    "Memory": ("memory","hardware.numa","hardware.iommu_groups","advanced.memory_timing"),
    "Sensors": ("sensors","live","advanced.hwmon","hardware.thermal","hardware.powercap","hardware.iio","hardware.power_supplies"),
    "Network": ("network",),
    "Storage": ("hardware.storage","hardware.nvme","advanced.storage_health"),
    "Drivers": ("drivers","profiles.optional_tools","kernel.telemetry_modules","advanced.kernel_access"),
    "USB / HID": ("hardware.usb_devices","hardware.hid_input","hardware.buses","profiles.audio"),
    "PCI / Buses": ("profiles.pci_devices","advanced.pci_usb","hardware.buses","hardware.iommu_groups"),
    "Platform": ("platform","hardware.power_supplies","hardware.display_connectors","profiles.audio","hardware.kernel_environment"),
    "Kernel": ("kernel","hardware.kernel_environment","hardware.pmus","hardware.interrupts","advanced.kernel_access","hardware.iommu_groups"),
    "Safe Controls": ("safe_controls",),
    "Governor": ("processes",),
    "MSR": ("msr","flash_vain_ro_driver","kernel.telemetry_modules"),
    "All Details": ("*",),
}
PAGE_DESCRIPTIONS = {
    "Overview":"System summary and current hardware state",
    "CPU":"Processor identity, topology, cache, policy and kernel counters",
    "GPU":"Graphics adapters, VBIOS, PCIe link, VRAM and telemetry",
    "Memory":"DIMMs, SPD, EDAC, NUMA and timing availability",
    "Sensors":"Live hwmon, thermal zones, fans, voltage, power and IIO sensors",
    "Network":"Interfaces, drivers, queues, offloads, rings, EEE and coalescing",
    "Storage":"Block devices, NVMe controllers and read-only SMART health",
    "Drivers":"Loaded and available kernel drivers, device bindings and gated sensor modules",
    "USB / HID":"USB descriptors, interface drivers, HID and Linux input capabilities",
    "PCI / Buses":"PCI devices, bus topology, IOMMU groups and drivers",
    "Platform":"SMBIOS, ACPI, audio, power supplies and display connectors",
    "Kernel":"Kernel configuration, modules, interrupts and access limits",
    "Safe Controls":"Kernel-validated CPUFreq and PCI runtime-PM controls",
    "Governor":"Current process and thread policy assignments",
    "MSR":"Only compiled-in, vendor-gated read-only CPU telemetry",
    "All Details":"Search every collected field in the current snapshot",
}

def _lookup(snapshot: dict[str, Any], dotted: str) -> Any:
    value: Any = snapshot
    for part in dotted.split("."):
        if not isinstance(value,dict) or part not in value:
            return None
        value=value[part]
    return value

def _preview(value: Any, limit: int = 1800) -> str:
    if value is None: return "Not exposed"
    if isinstance(value,bool): return "Yes" if value else "No"
    if isinstance(value,(dict,list)):
        return f"{len(value)} {'fields' if isinstance(value,dict) else 'entries'}"
    text=str(value).strip()
    if not text: return "Empty / unavailable"
    return text if len(text)<=limit else text[:limit]+" … [truncated in explorer]"

def _item_label(value: Any,index: int) -> str:
    if isinstance(value,dict):
        for key in ("name","device","card","chip","zone","node","bdf","interface","controller","supply","pmu","driver","cpu","connector","sysfs","group"):
            item=value.get(key)
            if item not in (None,""): return str(item)[:120]
    return f"[{index}]"

def flatten_snapshot_rows(snapshot: dict[str,Any],page: str="All Details",
                          search: str="",max_rows: int=3000) -> list[tuple[str,str,str]]:
    """Flatten selected snapshot sections for the searchable tree, with strict bounds."""
    roots=PAGE_ROOTS.get(page,("*",))
    selected=list(snapshot.items()) if "*" in roots else [
        (path,value) for path in roots if (value:=_lookup(snapshot,path)) is not None
    ]
    needle=search.casefold().strip()
    output: list[tuple[str,str,str]]=[]
    maximum=max(1,min(int(max_rows),10000))
    def visit(path: str,value: Any,depth: int) -> None:
        if len(output)>=maximum: return
        if depth>=12:
            shown=_preview(value)
            if not needle or needle in path.casefold() or needle in shown.casefold():
                output.append((path,shown,str(value)[:4000]))
            return
        if isinstance(value,dict):
            if not value:
                if not needle or needle in path.casefold(): output.append((path,"No data exposed","Empty mapping"))
                return
            for key,child in value.items():
                if len(output)>=maximum: break
                visit(f"{path}.{key}",child,depth+1)
        elif isinstance(value,list):
            if not value:
                if not needle or needle in path.casefold(): output.append((path,"No entries exposed","Empty list"))
                return
            for index,child in enumerate(value):
                if len(output)>=maximum: break
                visit(f"{path}[{_item_label(child,index)}]",child,depth+1)
        else:
            shown=_preview(value)
            if not needle or needle in path.casefold() or needle in shown.casefold():
                output.append((path,shown,str(value) if value is not None else ""))
    for path,value in selected:
        visit(path,value,0)
        if len(output)>=maximum: break
    return output



def update_sensor_history(
    hwmon: list[dict[str, Any]],
    history: dict[str, list[float]] | None = None,
    max_samples: int = 120,
) -> dict[str, list[float]]:
    """Append one sensor snapshot to bounded min/avg/max-ready history series."""
    target = history if history is not None else {}
    maximum = max(1, min(int(max_samples), 2000))
    for chip in hwmon if isinstance(hwmon, list) else []:
        if not isinstance(chip, dict):
            continue
        chip_name = str(chip.get("chip", "hwmon"))
        for channel in chip.get("channels", []):
            if not isinstance(channel, dict):
                continue
            formatted = channel.get("formatted", {})
            attributes = channel.get("attributes", {})
            displayed = formatted.get("input") or attributes.get("input")
            if displayed in (None, ""):
                continue
            try:
                number = float(str(displayed).split()[0].replace(",", ""))
            except (TypeError, ValueError, IndexError):
                continue
            if not math.isfinite(number):
                continue
            label = str(channel.get("label") or (
                f"{channel.get('type', 'sensor')}{channel.get('index', '')}"
            ))
            key = f"{chip_name} / {label}"
            values = target.setdefault(key, [])
            values.append(number)
            if len(values) > maximum:
                del values[:-maximum]
    return target


def clear_tree_items(tree: Any) -> None:
    """Clear a ttk tree safely, including its initial empty state."""
    items = tree.get_children()
    if items:
        tree.delete(*items)


def collect_live_telemetry() -> dict[str,Any]:
    """Fast sysfs-only sample; deliberately avoids privileged full scans."""
    return {"live":{
        "sampled_at":datetime.now(timezone.utc).isoformat(),
        "hwmon":collect_hwmon_tree(),
        "thermal":collect_thermal(),
        "power_supplies":collect_power_supplies(),
        "cpu_frequency":core.collect_cpufreq(),
        "read_only":True,
    }}

if tk is not None and ttk is not None and hasattr(core,"VainViewerApp"):
    class ModernVainViewerApp(core.VainViewerApp):
        """Modern tree GUI preserving the existing probe and control workflows."""
        def __init__(self):
            super().__init__()
            self.live_enabled=True
            self.after(3200,self._live_tick)
            self.protocol("WM_DELETE_WINDOW",self._close_modern)

        def _build_ui(self):
            self.title(f"{core.APP_NAME} {core.APP_VERSION} | Hardware Explorer")
            self.geometry("1480x940")
            self.minsize(1080,720)
            self.configure(bg=core.BG)
            style=ttk.Style(self)
            try: style.theme_use("clam")
            except tk.TclError: pass
            style.configure("Treeview",background=core.PANEL,fieldbackground=core.PANEL,
                foreground=core.TEXT,rowheight=27,borderwidth=0,font=("DejaVu Sans Mono",9))
            style.configure("Treeview.Heading",background=core.PANEL_2,foreground=core.ACCENT,
                relief="flat",borderwidth=0,font=("DejaVu Sans",8,"bold"),padding=(8,9))
            style.map("Treeview",background=[("selected","#23494c")],
                foreground=[("selected","#ffffff")])
            self.grid_columnconfigure(1,weight=1)
            self.grid_rowconfigure(0,weight=1)
            sidebar=tk.Frame(self,bg=core.SIDEBAR,width=232,
                highlightthickness=1,highlightbackground=core.BORDER)
            sidebar.grid(row=0,column=0,sticky="ns")
            sidebar.grid_propagate(False)
            logo=tk.Frame(sidebar,bg=core.SIDEBAR)
            logo.pack(fill="x",padx=20,pady=(22,18))
            tk.Label(logo,text="FLASH / LABS",bg=core.SIDEBAR,fg=core.ACCENT,
                font=("DejaVu Sans",9,"bold")).pack(anchor="w")
            tk.Label(logo,text="VAIN",bg=core.SIDEBAR,fg=core.TEXT,
                font=("DejaVu Sans",29,"bold")).pack(anchor="w",pady=(1,0))
            tk.Label(logo,text="HARDWARE EXPLORER",bg=core.SIDEBAR,fg=core.MUTED,
                font=("DejaVu Sans",8,"bold")).pack(anchor="w",pady=(2,0))
            tk.Frame(sidebar,bg=core.BORDER,height=1).pack(fill="x",padx=16,pady=(0,12))
            self.nav_buttons={}
            pages=("Overview","CPU","GPU","Memory","Sensors","Network","Storage",
                "Drivers","USB / HID","PCI / Buses","Platform","Kernel","Safe Controls",
                "Governor","MSR","All Details")
            for page in pages:
                button=tk.Button(sidebar,text=page.upper(),anchor="w",
                    command=lambda selected=page:self.show_page(selected),
                    relief="flat",borderwidth=0,padx=16,pady=10,
                    bg=core.SIDEBAR,fg=core.MUTED,activebackground=core.PANEL_2,
                    activeforeground=core.TEXT,font=("DejaVu Sans",8,"bold"),cursor="hand2")
                button.pack(fill="x",padx=10,pady=1)
                self.nav_buttons[page]=button
            spacer=tk.Frame(sidebar,bg=core.SIDEBAR)
            spacer.pack(fill="both",expand=True)
            tk.Frame(sidebar,bg=core.BORDER,height=1).pack(fill="x",padx=16,pady=(8,10))
            tk.Label(sidebar,text="KERNEL-EXPORTED DATA",bg=core.SIDEBAR,fg=core.GREEN,
                font=("DejaVu Sans",8,"bold")).pack(anchor="w",padx=18)
            tk.Label(sidebar,text="Read-only discovery · PolicyKit controls",
                bg=core.SIDEBAR,fg=core.MUTED,font=("DejaVu Sans",7)).pack(
                anchor="w",padx=18,pady=(5,16))

            main=tk.Frame(self,bg=core.BG)
            main.grid(row=0,column=1,sticky="nsew")
            main.grid_columnconfigure(0,weight=1)
            main.grid_rowconfigure(4,weight=1)
            header=tk.Frame(main,bg=core.BG)
            header.grid(row=0,column=0,sticky="ew",padx=24,pady=(18,12))
            header.grid_columnconfigure(0,weight=1)
            heading=tk.Frame(header,bg=core.BG)
            heading.grid(row=0,column=0,sticky="w")
            self.page_title=tk.Label(heading,text="OVERVIEW",bg=core.BG,fg=core.TEXT,
                font=("DejaVu Sans",20,"bold"))
            self.page_title.pack(anchor="w")
            self.page_subtitle=tk.Label(heading,text=PAGE_DESCRIPTIONS["Overview"],
                bg=core.BG,fg=core.MUTED,font=("DejaVu Sans",9))
            self.page_subtitle.pack(anchor="w",pady=(4,0))
            actions=tk.Frame(header,bg=core.BG)
            actions.grid(row=0,column=1,sticky="e")
            self._button(actions,"REFRESH",self.start_scan,core.ACCENT,core.BG).pack(side="left",padx=3)
            self.hardware_action_buttons=[
                self._button(actions,"DEEP PROBE",self.deep_probe,core.PANEL_2,core.TEXT),
                self._button(actions,"READ SPD",self.read_spd,core.PANEL_2,core.TEXT),
                self._button(actions,"LOAD MSR",self.load_msr,core.PANEL_2,core.AMBER)]
            for button in self.hardware_action_buttons: button.pack(side="left",padx=3)
            self.governor_action_buttons=[
                self._button(actions,"ADD RULE",self.add_process_rule,core.PANEL_2,core.TEXT),
                self._button(actions,"REMOVE RULE",self.remove_process_rule,core.PANEL_2,core.TEXT),
                self._button(actions,"APPLY RULES",self.apply_process_rules,core.AMBER,core.BG)]
            self.safe_control_action_buttons=[
                self._button(actions,"SET CPU POLICY",self.set_cpu_policy,core.PANEL_2,core.TEXT),
                self._button(actions,"SET PCI RUNTIME PM",self.set_pci_runtime_power,core.AMBER,core.BG)]
            self.driver_action_buttons=[
                self._button(actions,"LOAD TELEMETRY DRIVER",self.load_telemetry_driver,core.AMBER,core.BG)]
            self._button(actions,"EXPORT",self.export_report,core.PANEL_2,core.TEXT).pack(side="left",padx=3)

            metrics=tk.Frame(main,bg=core.BG)
            metrics.grid(row=1,column=0,sticky="ew",padx=24,pady=(0,12))
            for col in range(4): metrics.grid_columnconfigure(col,weight=1)
            self.metric_values={}
            for col,(key,label) in enumerate((("cpu","PROCESSOR"),("gpu","GRAPHICS"),
                ("memory","SYSTEM MEMORY"),("sensors","SENSORS"))):
                card=tk.Frame(metrics,bg=core.PANEL,highlightthickness=1,
                    highlightbackground=core.BORDER)
                card.grid(row=0,column=col,sticky="ew",padx=(0 if col==0 else 8,0),ipady=7)
                tk.Label(card,text=label,bg=core.PANEL,fg=core.MUTED,
                    font=("DejaVu Sans",8,"bold")).pack(anchor="w",padx=14,pady=(9,3))
                value=tk.Label(card,text="SCANNING",bg=core.PANEL,fg=core.TEXT,
                    font=("DejaVu Sans",12,"bold"),anchor="w")
                value.pack(fill="x",padx=14,pady=(0,9))
                self.metric_values[key]=value

            toolbar=tk.Frame(main,bg=core.PANEL,highlightthickness=1,
                highlightbackground=core.BORDER)
            toolbar.grid(row=2,column=0,sticky="ew",padx=24,pady=(0,10))
            tk.Label(toolbar,text="FIND HARDWARE",bg=core.PANEL,fg=core.MUTED,
                font=("DejaVu Sans",8,"bold")).pack(side="left",padx=(12,8),pady=9)
            self.search_var=tk.StringVar(value="")
            search=tk.Entry(toolbar,textvariable=self.search_var,bg=core.PANEL_2,
                fg=core.TEXT,insertbackground=core.TEXT,relief="flat",
                font=("DejaVu Sans",9),width=34)
            search.pack(side="left",fill="x",expand=True,padx=(0,8),pady=6,ipady=5)
            search.bind("<Return>",lambda _event:self.render())
            self._button(toolbar,"SEARCH",self.render,core.PANEL_2,core.ACCENT).pack(side="left",padx=4)
            self.live_button=self._button(toolbar,"LIVE: ON",self._toggle_live,core.PANEL_2,core.GREEN)
            self.live_button.pack(side="left",padx=(4,10))

            self.status_bar=tk.Frame(main,bg=core.PANEL,highlightthickness=1,
                highlightbackground=core.BORDER)
            self.status_bar.grid(row=3,column=0,sticky="ew",padx=24,pady=(0,10))
            tk.Label(self.status_bar,textvariable=self.status_var,bg=core.PANEL,
                fg=core.GREEN,font=("DejaVu Sans",8,"bold")).pack(side="left",padx=12,pady=8)
            self.row_count_var=tk.StringVar(value="0 RECORDS")
            tk.Label(self.status_bar,textvariable=self.row_count_var,bg=core.PANEL,
                fg=core.MUTED,font=("DejaVu Sans",8,"bold")).pack(side="right",padx=12,pady=8)
            tk.Label(self.status_bar,text="READ-ONLY INVENTORY · POLICYKIT CONTROLS · NO RAW REGISTER WRITES",
                bg=core.PANEL,fg=core.MUTED,font=("DejaVu Sans",7)).pack(side="right",padx=12,pady=8)

            explorer=ttk.Panedwindow(main,orient="horizontal")
            explorer.grid(row=4,column=0,sticky="nsew",padx=24,pady=(0,20))
            tree_frame=tk.Frame(explorer,bg=core.PANEL)
            inspector=tk.Frame(explorer,bg=core.PANEL,width=330)
            explorer.add(tree_frame,weight=4)
            explorer.add(inspector,weight=2)
            tree_frame.grid_rowconfigure(0,weight=1)
            tree_frame.grid_columnconfigure(0,weight=1)
            self.output=ttk.Treeview(tree_frame,columns=("value",),show="tree headings",selectmode="browse")
            self.output.heading("#0",text="COMPONENT / ATTRIBUTE",anchor="w")
            self.output.heading("value",text="VALUE / STATUS",anchor="w")
            self.output.column("#0",minwidth=200,width=340,stretch=True)
            self.output.column("value",minwidth=180,width=520,stretch=True)
            self.output.tag_configure("branch",foreground=core.ACCENT)
            self.output.tag_configure("warning",foreground=core.AMBER)
            self.output.tag_configure("good",foreground=core.GREEN)
            self.output.grid(row=0,column=0,sticky="nsew")
            vertical=ttk.Scrollbar(tree_frame,orient="vertical",command=self.output.yview)
            horizontal=ttk.Scrollbar(tree_frame,orient="horizontal",command=self.output.xview)
            self.output.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
            vertical.grid(row=0,column=1,sticky="ns")
            horizontal.grid(row=1,column=0,sticky="ew")
            self.output.bind("<<TreeviewSelect>>",self._show_inspector)
            tk.Label(inspector,text="LIVE SENSOR HISTORY",bg=core.PANEL,fg=core.ACCENT,
                font=("DejaVu Sans",9,"bold")).pack(anchor="w",padx=14,pady=(14,6))
            self.sensor_chart=tk.Canvas(inspector,height=170,bg=core.PANEL_2,
                highlightthickness=0,bd=0)
            self.sensor_chart.pack(fill="x",padx=12,pady=(0,5))
            self.sensor_stats_var=tk.StringVar(value="Waiting for live sensor samples")
            tk.Label(inspector,textvariable=self.sensor_stats_var,bg=core.PANEL,
                fg=core.MUTED,justify="left",anchor="w",wraplength=300,
                font=("DejaVu Sans",7)).pack(fill="x",padx=14,pady=(0,8))
            self.sensor_chart.bind("<Configure>",lambda _event:self._draw_sensor_chart())
            tk.Label(inspector,text="DETAIL INSPECTOR",bg=core.PANEL,fg=core.ACCENT,
                font=("DejaVu Sans",9,"bold")).pack(anchor="w",padx=14,pady=(5,8))
            self.inspector_title=tk.Label(inspector,text="Select a hardware field",
                bg=core.PANEL,fg=core.TEXT,justify="left",wraplength=310,anchor="w",
                font=("DejaVu Sans",10,"bold"))
            self.inspector_title.pack(fill="x",padx=14,pady=(0,8))
            self.inspector_text=tk.Text(inspector,bg=core.PANEL_2,fg=core.TEXT,
                insertbackground=core.TEXT,relief="flat",wrap="word",
                font=("DejaVu Sans Mono",8),padx=10,pady=10)
            self.inspector_text.pack(fill="both",expand=True,padx=12,pady=(0,12))
            self.inspector_text.configure(state="disabled")
            self.row_values={}
            self.sensor_history: dict[str, list[float]] = {}
            self.show_page("Overview")

        def show_page(self,page):
            super().show_page(page)
            for button in self.driver_action_buttons:
                button.pack_forget()
            if page == "Drivers":
                for button in self.hardware_action_buttons + self.governor_action_buttons + self.safe_control_action_buttons:
                    button.pack_forget()
                for button in self.driver_action_buttons:
                    button.pack(side="left",padx=3)
            if hasattr(self,"page_subtitle"):
                self.page_subtitle.configure(text=PAGE_DESCRIPTIONS.get(page,"Hardware inventory"))
            self._update_metrics()

        def render(self):
            if not hasattr(self,"output"): return
            clear_tree_items(self.output)
            self.row_values={}
            query=self.search_var.get() if hasattr(self,"search_var") else ""
            rows=flatten_snapshot_rows(self.snapshot,self.current_page,query)
            branches={"":""}
            for path,shown,raw in rows:
                pieces=path.split(".")
                parent=""
                prefix=""
                for piece in pieces[:-1]:
                    prefix=piece if not prefix else prefix+"."+piece
                    if prefix not in branches:
                        iid=self.output.insert(parent,"end",text=piece,values=("",),open=True,tags=("branch",))
                        branches[prefix]=iid
                    parent=branches[prefix]
                leaf=pieces[-1] if pieces else path
                lowered=shown.casefold()
                tag="warning" if any(word in lowered for word in
                    ("unavailable","not exposed","error","unsupported","failed")) else (
                    "good" if any(word in lowered for word in
                    ("passed","active","online","enabled"," ok")) else "")
                iid=self.output.insert(parent,"end",text=leaf,values=(shown,),tags=(tag,) if tag else ())
                self.row_values[iid]=(path,raw)
            self.row_count_var.set(f"{len(rows):,} RECORDS")
            self._update_metrics()

        def _update_metrics(self):
            if not hasattr(self,"metric_values"): return
            cpu=self.snapshot.get("cpu",{})
            identity=cpu.get("identity",{}) if isinstance(cpu,dict) else {}
            fields=cpu.get("lscpu_fields",{}) if isinstance(cpu,dict) else {}
            model=identity.get("model_name") or identity.get("model") or fields.get("Model name") or "CPU identity unavailable"
            topology=self.snapshot.get("hardware",{}).get("cpu_topology",[])
            logical=len(topology) if isinstance(topology,list) and topology else 0
            self.metric_values["cpu"].configure(text=f"{str(model)[:34]} · {logical or '?'} threads")
            gpus=self.snapshot.get("advanced",{}).get("gpus",[]) or self.snapshot.get("gpu",{}).get("drm_devices",[])
            nvidia=self.snapshot.get("advanced",{}).get("nvidia_smi",{}).get("gpus",[])
            count=max(len(gpus) if isinstance(gpus,list) else 0,len(nvidia) if isinstance(nvidia,list) else 0)
            self.metric_values["gpu"].configure(text=f"{count} adapter(s) detected")
            mem=self.snapshot.get("memory",{}).get("meminfo",{})
            total=mem.get("MemTotal","") if isinstance(mem,dict) else ""
            try: memory_text=f"{int(str(total).split()[0])/1048576:.1f} GiB"
            except (ValueError,IndexError): memory_text=total or "Not exposed"
            self.metric_values["memory"].configure(text=str(memory_text))
            hwmon=self.snapshot.get("live",{}).get("hwmon") or self.snapshot.get("advanced",{}).get("hwmon",[])
            count=sum(len(chip.get("channels",[])) for chip in hwmon if isinstance(chip,dict)) if isinstance(hwmon,list) else 0
            self.metric_values["sensors"].configure(text=f"{count} channel(s)")
            self.sensor_history = update_sensor_history(hwmon, self.sensor_history)
            self._draw_sensor_chart()


        def _draw_sensor_chart(self):
            if not hasattr(self,"sensor_chart"):
                return
            canvas=self.sensor_chart
            canvas.delete("all")
            width=max(220,canvas.winfo_width())
            height=max(130,canvas.winfo_height())
            left,right,top,bottom=34,width-10,10,height-30
            for index in range(4):
                y=top+(bottom-top)*index/3
                canvas.create_line(left,y,right,y,fill=core.BORDER,width=1)
            series=[(name,values) for name,values in self.sensor_history.items() if values]
            series=series[-4:]
            if not series:
                canvas.create_text(width/2,height/2,text="Waiting for live samples",
                    fill=core.MUTED,font=("DejaVu Sans",8))
                self.sensor_stats_var.set("Live sensors are sampled every 3.2 seconds.")
                return
            all_values=[number for _name,values in series for number in values]
            low=min(all_values); high=max(all_values)
            if math.isclose(low,high):
                low-=1.0; high+=1.0
            palette=(core.ACCENT,core.GREEN,core.AMBER,"#93a9ff")
            summaries=[]
            for index,(name,values) in enumerate(series):
                usable=values[-120:]
                points=[]
                for sample_index,number in enumerate(usable):
                    x=left+(right-left)*(sample_index/max(1,len(usable)-1))
                    y=bottom-(number-low)/(high-low)*(bottom-top)
                    points.extend((x,y))
                if len(points)>=4:
                    canvas.create_line(*points,fill=palette[index%len(palette)],width=2,smooth=True)
                latest=usable[-1]
                average=sum(usable)/len(usable)
                summaries.append(f"{name[-22:]}  {latest:.1f}  (min {min(usable):.1f} / avg {average:.1f} / max {max(usable):.1f})")
                canvas.create_text(left+4,top+12*index,text=name[-24:],
                    fill=palette[index%len(palette)],anchor="w",
                    font=("DejaVu Sans",7,"bold"))
            canvas.create_text(left,bottom+16,text=f"{low:.1f}",fill=core.MUTED,
                anchor="w",font=("DejaVu Sans",7))
            canvas.create_text(right,bottom+16,text=f"{high:.1f}",fill=core.MUTED,
                anchor="e",font=("DejaVu Sans",7))
            self.sensor_stats_var.set("\n".join(summaries[:4]))

        def load_telemetry_driver(self):
            catalog=self.snapshot.get("drivers",{}).get("telemetry_modules",{})
            available=[
                name for name,item in catalog.items()
                if item.get("available") and item.get("loadable")
            ]
            if not available:
                core.messagebox.showinfo(
                    core.APP_NAME,
                    "No additional allow-listed telemetry drivers are available for this kernel and CPU. "
                    "Hardware-specific drivers remain visible in the inventory but are not loaded automatically.",
                    parent=self,
                )
                return
            selected=core.simpledialog.askstring(
                core.APP_NAME,
                "Select a supported telemetry driver to load for this boot session:\n"
                + "\n".join(available),
                initialvalue=available[0],
                parent=self,
            )
            if selected is None:
                return
            selected=selected.strip()
            if selected not in available:
                core.messagebox.showerror(core.APP_NAME,"That module is not an available, allow-listed telemetry driver.",parent=self)
                return
            if not core.messagebox.askyesno(
                core.APP_NAME,
                f"Load the standard {selected} kernel telemetry driver?\n\n"
                "This is an explicit, one-session operation. It uses the kernel's own driver "
                "and sensor ABI; it does not write device registers or install a custom kernel module.",
                parent=self,
            ):
                return

            def work():
                result=core.run_privileged_action("load-telemetry-driver",selected,timeout=25)
                if not result.get("success"):
                    raise RuntimeError(result.get("error","Could not load the requested telemetry driver."))
                return {"drivers":collect_driver_inventory()}
            self._start_worker(f"Loading allow-listed driver {selected} through PolicyKit…",work)

        def _show_inspector(self,_event=None):
            selected=self.output.selection()
            if not selected or selected[0] not in self.row_values: return
            path,raw=self.row_values[selected[0]]
            self.inspector_title.configure(text=path)
            self.inspector_text.configure(state="normal")
            self.inspector_text.delete("1.0","end")
            self.inspector_text.insert("1.0",raw or "No additional detail exposed.")
            self.inspector_text.configure(state="disabled")

        def _toggle_live(self):
            self.live_enabled=not self.live_enabled
            self.live_button.configure(text="LIVE: ON" if self.live_enabled else "LIVE: PAUSED",
                fg=core.GREEN if self.live_enabled else core.AMBER)
            if self.live_enabled: self.after(100,self._live_tick)

        def _live_tick(self):
            if self.live_enabled and not self.busy:
                self._start_worker("Sampling read-only live telemetry…",collect_live_telemetry)
            self.after(3200,self._live_tick)

        def _close_modern(self):
            self.live_enabled=False
            self.destroy()

def main():
    if tk is None or ttk is None or not hasattr(core,"VainViewerApp"):
        print("Tkinter is missing. On Kali/Debian install it with: sudo apt install python3-tk",
              file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        print("FLASH VAIN Viewer must run as the desktop user, not as root. Start it normally; hardware probes request PolicyKit only after an explicit action.",
              file=sys.stderr)
        return 4
    try:
        app=ModernVainViewerApp()
        app.mainloop()
    except Exception as exc:
        print(f"FLASH VAIN Viewer could not initialize its desktop window: {exc}. Check DISPLAY/XWayland, Xauthority and python3-tk.",
              file=sys.stderr)
        return 3
    return 0

if __name__=="__main__":
    raise SystemExit(main())
