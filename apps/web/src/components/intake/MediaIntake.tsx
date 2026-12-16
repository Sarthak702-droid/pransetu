"use client";
import { useEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/api";

export function MediaIntake({onRefresh}:{onRefresh:()=>void}) {
  const video = useRef<HTMLVideoElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [url,setUrl]=useState("");
  const [armed,setArmed]=useState(false);
  const [threshold,setThreshold]=useState(25);
  const [energy,setEnergy]=useState(0);
  const [message,setMessage]=useState("");
  const [audio,setAudio]=useState<File|null>(null);
  const [transcript,setTranscript]=useState("");
  const [language,setLanguage]=useState("or-IN");
  const [recording,setRecording]=useState(false);
  const recorder=useRef<MediaRecorder|null>(null);
  const stream=useRef<MediaStream|null>(null);
  const onRefreshRef=useRef(onRefresh); onRefreshRef.current=onRefresh;
  useEffect(()=>()=>{if(url)URL.revokeObjectURL(url);},[url]);
  useEffect(()=>()=>{stream.current?.getTracks().forEach(t=>t.stop());},[]);
  useEffect(()=>{
    if(!armed)return;
    let previous:Uint8ClampedArray|null=null, fired=false, streak=0;
    const timer=setInterval(()=>{
      const v=video.current, ctx=canvas.current?.getContext("2d",{willReadFrequently:true});
      if(!v||!ctx||v.paused||v.ended||v.readyState<2)return;
      ctx.drawImage(v,0,0,96,54);
      const frame=ctx.getImageData(0,0,96,54).data;
      if(previous){
        let delta=0;for(let i=0;i<frame.length;i+=4)delta+=Math.abs(frame[i]-previous[i])+Math.abs(frame[i+1]-previous[i+1])+Math.abs(frame[i+2]-previous[i+2]);
        const motion=delta/(96*54*3);setEnergy(Math.round(motion*10)/10);
        streak=motion>threshold?streak+1:0;
        if(streak>=3&&!fired){
          fired=true;setArmed(false);setMessage("CV motion anomaly detected. Sending demo CCTV intake…");
          apiFetch<{case_code:string}>("/api/v1/intake/sensor",{method:"POST",body:JSON.stringify({source:"CCTV_IEMS",device_id:"CCTV-FRAME-CV-DEMO",lat:21.0574,lng:86.4963,g_force:0,confidence:0.6,trauma_type:"GENERAL",gcs_score:15})}).then(r=>{setMessage(`CV candidate ${r.case_code} sent for dispatcher review.`);onRefreshRef.current();}).catch(e=>setMessage(e.message));
        }
      }
      previous=frame;
    },200);
    return()=>clearInterval(timer);
  },[armed,threshold]);
  const record=async()=>{
    try {
      if(recording){recorder.current?.stop();setRecording(false);return;}
      stream.current=await navigator.mediaDevices.getUserMedia({audio:true});
      const r=new MediaRecorder(stream.current);recorder.current=r;const chunks:Blob[]=[];
      r.ondataavailable=e=>chunks.push(e.data);
      r.onstop=()=>{setAudio(new File(chunks,"emergency-audio.webm",{type:r.mimeType}));stream.current?.getTracks().forEach(t=>t.stop());};
      r.start();setRecording(true);
    }catch(e){setMessage(e instanceof Error?e.message:"Microphone unavailable; upload an audio file.");}
  };
  const sendVoice=async()=>{
    const body=new FormData();body.set("transcript_hint",transcript);body.set("language",language);if(audio)body.set("audio",audio);
    try{const res=await apiFetch<{voice_triage:{provider:string;queue_target:string};incident:{case_code:string}}>("/api/v1/intake/voice",{method:"POST",body});setMessage(`${res.incident.case_code}: ${res.voice_triage.queue_target}, ${res.voice_triage.provider}`);onRefresh();}catch(e){setMessage(e instanceof Error?e.message:"Voice intake failed");}
  };
  return <section className="space-y-4 rounded-xl border border-[#233354] bg-[#111B2E] p-4">
    <h2 className="font-bold text-[#F5A623]">CCTV and voice intake</h2>
    <p className="text-xs text-slate-400">Upload highway video for browser frame-difference CV. Motion anomalies are demo candidates requiring dispatcher review; this is not a trained collision classifier.</p>
    <label className="grid gap-2 text-sm">CCTV clip<input type="file" accept="video/*" onChange={e=>{const f=e.target.files?.[0];if(f){setArmed(false);setUrl(URL.createObjectURL(f));}}}/></label>
    {url&&<video ref={video} src={url} controls playsInline className="w-full rounded-lg"/>}
    <canvas ref={canvas} width={96} height={54} className="hidden"/>
    <label className="grid gap-1 text-xs">Motion threshold: {threshold}<input type="range" min={5} max={80} value={threshold} onChange={e=>setThreshold(Number(e.target.value))}/></label>
    <button disabled={!url} className="min-h-12 w-full rounded-lg border border-[#F5A623] px-3 text-sm disabled:opacity-40" onClick={()=>setArmed(v=>!v)}>{armed?`Monitoring frames · motion ${energy}`:"Arm CV video trigger"}</button>
    <div className="grid gap-3 border-t border-[#233354] pt-4">
      <label className="grid gap-1 text-sm">Call language<select value={language} onChange={e=>setLanguage(e.target.value)} className="rounded bg-[#17233B] p-2"><option value="or-IN">Odia</option><option value="hi-IN">Hindi</option><option value="sat-IN">Santali (human review)</option></select></label>
      <label className="grid gap-1 text-sm">Crash audio<input type="file" accept="audio/*" onChange={e=>setAudio(e.target.files?.[0]||null)}/></label>
      <button className="min-h-12 rounded-lg border border-[#00D4B6]" onClick={record}>{recording?"Stop recording":"Record microphone"}</button>
      {audio&&<p className="text-xs">Selected: {audio.name}</p>}
      <label className="grid gap-1 text-sm">Transcript or dispatcher note<textarea value={transcript} onChange={e=>setTranscript(e.target.value)} className="rounded bg-[#17233B] p-3"/></label>
      <button disabled={!audio&&!transcript} onClick={sendVoice} className="min-h-12 rounded-lg bg-[#00D4B6] text-sm font-bold text-[#0B1221] disabled:opacity-40">Send to human 108 queue</button>
    </div>
    <p role="status" className="text-xs text-[#F5A623]">{message}</p>
  </section>;
}
