"use client";
import { useEffect, useRef, useState } from "react";
interface Detector { detect: (source: HTMLVideoElement) => Promise<{rawValue:string}[]>; }
export function HandoverScanner({onScan,onClose}:{onScan:(value:string)=>Promise<void>;onClose:()=>void}){
  const video=useRef<HTMLVideoElement>(null);
  const [value,setValue]=useState("");
  const [status,setStatus]=useState("Use the camera or paste the handover QR text from the responder phone.");
  const [busy,setBusy]=useState(false);
  useEffect(()=>{
    let stream:MediaStream|undefined, timer:ReturnType<typeof setInterval>|undefined, disposed=false, detecting=false;
    const start=async()=>{
      const DetectorClass=(window as unknown as {BarcodeDetector?:new(options:{formats:string[]})=>Detector}).BarcodeDetector;
      if(!DetectorClass){setStatus("Camera QR decoding is unavailable in this browser. Paste the responder's signed handover text below.");return;}
      try{
        const detector=new DetectorClass({formats:["qr_code"]});
        stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:"environment"}});
        if(disposed){stream.getTracks().forEach(t=>t.stop());return;}
        if(video.current){video.current.srcObject=stream;await video.current.play();}
        timer=setInterval(async()=>{if(disposed||detecting||!video.current||video.current.readyState<2)return;detecting=true;try{const found=await detector.detect(video.current);if(found[0]){setValue(found[0].rawValue);setStatus("QR captured. Confirm handover to issue the signed proof.");if(timer)clearInterval(timer);stream?.getTracks().forEach(t=>t.stop());}}finally{detecting=false;}},400);
      }catch(e){setStatus(e instanceof Error?e.message:"Camera unavailable. Paste QR text instead.");}
    };
    start();return()=>{disposed=true;if(timer)clearInterval(timer);stream?.getTracks().forEach(t=>t.stop());};
  },[]);
  return <div className="fixed inset-0 z-50 grid place-items-center bg-black/80 p-4"><section role="dialog" aria-modal="true" aria-label="Scan responder handover" className="w-full max-w-md space-y-4 rounded-xl border border-[#00D4B6] bg-[#111B2E] p-5"><h2 className="text-lg font-bold">Scan responder handover QR</h2><video ref={video} playsInline muted className="max-h-56 w-full rounded-lg"/><p className="text-sm text-slate-300">{status}</p><label className="grid gap-2 text-sm">Signed handover text<textarea value={value} onChange={e=>setValue(e.target.value)} className="rounded bg-[#17233B] p-3"/></label><div className="flex gap-3"><button disabled={busy||!value} className="min-h-12 flex-1 rounded-lg bg-[#00D4B6] text-sm font-bold text-[#0B1221] disabled:opacity-40" onClick={async()=>{setBusy(true);try{await onScan(value);}catch(e){setStatus(e instanceof Error?e.message:"Scan failed");}finally{setBusy(false);}}}>Confirm ER handover</button><button onClick={onClose} className="min-h-12 rounded border border-[#233354] px-4">Close</button></div></section></div>;
}
