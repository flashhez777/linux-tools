// Read-only WinDbg JavaScript: report ntoskrnl symbol RVAs and structure layouts.
"use strict";
const SYMBOLS = [
    "nt!KeQueryInterruptTime","nt!KeQueryInterruptTimePrecise","nt!KeQuerySystemTime",
    "nt!KeQuerySystemTimePrecise","nt!KeQueryPerformanceCounter","nt!KeQueryTimeIncrement",
    "nt!KeQueryTickCount","nt!KeQueryActiveProcessorCountEx","nt!KeGetCurrentProcessorNumberEx",
    "nt!KeSetSystemGroupAffinityThread","nt!KeRevertToUserAffinityThreadEx",
    "nt!KeSetIdealProcessorThread","nt!KeSetPriorityThread","nt!KeQueryPriorityThread",
    "nt!KeInitializeTimerEx","nt!KeSetTimerEx","nt!KeCancelTimer","nt!KeFlushQueuedDpcs",
    "nt!KeSetTargetProcessorDpcEx","nt!NtQuerySystemInformation",
    "nt!KiDispatchInterrupt","nt!KiInterruptDispatch","nt!KiRetireDpcList",
    "nt!KiExecuteAllDpcs","nt!KiTimerExpiration","nt!PspForegroundQuantum",
    "nt!PsPrioritySeparation",
    // Private data symbols are reported only when the loaded PDB exposes them.
    "nt!KeQuantumEndTimerIncrement","nt!KiQuantumEnd","nt!KiCyclesPerClockQuantum",
    "nt!ExpTimerResolutionCount","nt!KeTimerCheckFlags","nt!ExpTimerResolutionListHead",
    "nt!PspVariableQuantums","nt!PspComputeQuantum","nt!HvlEnlightenments"
];
const STRUCTURES = [
    "nt!_KTHREAD","nt!_KPRCB","nt!_KPROCESS","nt!_EPROCESS","nt!_ETHREAD",
    "nt!_KTIMER","nt!_KDPC","nt!_KINTERRUPT","nt!_DISPATCHER_HEADER"
];
function executeReadOnly(command) {
    // All commands here are expression/module/type-layout queries; there are no debugger writes.
    return host.namespace.Debugger.Utility.Control.ExecuteCommand(command);
}
function parseAddress(output) {
    const text=String(output);
    const expression=text.match(/=\s*([0-9a-fA-F\x60]{8,})/);
    if(expression)return expression[1].replace(/\x60/g,"").toUpperCase();
    const matches=text.match(/[0-9a-fA-F\x60]{8,}/g);
    if(matches&&matches.length)return matches[matches.length-1].replace(/\x60/g,"").toUpperCase();
    throw new Error("No address found in debugger expression output.");
}
function pad16(value) {
    return ("0000000000000000"+value.toUpperCase()).slice(-16);
}
function subtractHex(left,right) {
    // 64-bit hexadecimal subtraction using 4-bit digits.
    left=pad16(left);
    right=pad16(right);
    const digits="0123456789ABCDEF";
    let borrow=0,result="";
    for(let i=15;i>=0;i--){
        let value=digits.indexOf(left[i])-digits.indexOf(right[i])-borrow;
        if(value<0){value+=16;borrow=1;}else{borrow=0;}
        result=digits[value]+result;
    }
    if(borrow!==0)return null;
    return "0x"+result.replace(/^0+(?=[0-9A-F])/,"");
}
function inspectSymbols() {
    const target=String(executeReadOnly("vertarget"));
    const module=String(executeReadOnly("lmvm nt"));
    let pdbInfo="";
    try{pdbInfo=String(executeReadOnly("!lmi nt"));}
    catch(e){pdbInfo="!lmi nt unavailable: "+String(e.message||e);}
    let base;
    try{base=parseAddress(executeReadOnly("? nt"));}
    catch(e){
        host.diagnostics.debugLog("[VAIN] Cannot resolve nt base. Load matching Microsoft symbols with .symfix and .reload /f nt.\n");
        host.diagnostics.debugLog(module+"\n");
        host.diagnostics.debugLog(pdbInfo+"\n");
        return {error:"nt module base unresolved",target,module,pdbInfo};
    }
    const resolved=[],missing=[];
    for(const name of SYMBOLS){
        try{
            const address=parseAddress(executeReadOnly("? "+name));
            const rva=subtractHex(address,base);
            if(rva===null){missing.push({symbol:name,reason:"resolved address is below nt image base"});continue;}
            const item={symbol:name,address:"0x"+address,rva:rva};
            resolved.push(item);
            host.diagnostics.debugLog("[VAIN] "+name+"  RVA="+item.rva+"  VA="+item.address+"\n");
        }catch(e){missing.push({symbol:name,reason:String(e.message||e)});}
    }
    const layouts=[];
    for(const structure of STRUCTURES){
        try{
            const layout=String(executeReadOnly("dt "+structure));
            layouts.push({structure,layout});
            host.diagnostics.debugLog("[VAIN] STRUCTURE "+structure+"\n"+layout+"\n");
        }catch(e){
            layouts.push({structure,error:String(e.message||e)});
        }
    }
    host.diagnostics.debugLog("[VAIN] Resolved "+resolved.length+"/"+SYMBOLS.length+" symbols. RVAs and structure layouts apply only to this ntoskrnl image and matching PDB.\n");
    host.diagnostics.debugLog(target+"\n");
    host.diagnostics.debugLog(module+"\n");
    host.diagnostics.debugLog(pdbInfo+"\n");
    return {moduleBase:"0x"+base,resolved,missing,layouts,target,module,pdbInfo};
}
function initializeScript(){
    return [new host.apiVersionSupport(1,3),new host.functionAlias(inspectSymbols,"vainksymbols")];
}
class VainKernelSymbolReport {
    get inspectSymbols(){return inspectSymbols;}
}
function invokeScript(){return new VainKernelSymbolReport();}
