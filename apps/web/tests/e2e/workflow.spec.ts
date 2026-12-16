import { test, expect, type APIRequestContext, type Browser } from "@playwright/test";
const API=process.env.PRANA_API_URL||"http://localhost:8000";
async function session(request:APIRequestContext,role:string,scope:Record<string,string>={}){
  const res=await request.post(`${API}/api/v1/auth/demo-session`,{data:{role,pin:"1080",...scope}});
  expect(res.ok()).toBeTruthy();return res.json();
}
async function rolePage(browser:Browser,session:Record<string,unknown>){
  const context=await browser.newContext({baseURL:process.env.PRANA_WEB_URL||"http://localhost:3000"});
  await context.addInitScript(s=>{sessionStorage.setItem("prana-session",JSON.stringify(s));},session);
  return {context,page:await context.newPage()};
}

test("SOS → offline crew → signed handover → outage → police → recovery",async({page,request,browser})=>{
  const admin=await session(request,"STATE_ADMIN");
  const headers={Authorization:`Bearer ${admin.access_token}`};
  for(const [name,on] of [["kill_4g",true],["close_bhadrak_icu",true],["kill_edar_server",false],["kill_voice_ai",true]] as const){
    expect((await request.post(`${API}/api/v1/chaos`,{headers,data:{switch:name,enabled:on}})).ok()).toBeTruthy();
  }
  await page.goto("/command");
  await page.getByLabel("Demo PIN",{exact:true}).fill("1080");
  await page.getByRole("button",{name:"Open role workspace"}).click();
  await expect(page.getByRole("heading",{name:"Odisha emergency command"})).toBeVisible();
  await page.goto("/sos");
  await page.getByRole("button",{name:"Use Bhadrak demo location"}).click();
  const intake=page.waitForResponse(r=>r.url().endsWith("/intake/web-sos")&&r.request().method()==="POST");
  await page.getByRole("button",{name:"TRIGGER INSTANT GOLDEN-HOUR SOS"}).click();
  const result=await (await intake).json();
  await expect(page.getByText(result.case_code).first()).toBeVisible();
  await page.getByRole("link",{name:"Open your private case tracking link"}).click();
  await expect(page.getByRole("heading",{name:"Your emergency response"})).toBeVisible();
  const inc=await (await request.get(`${API}/api/v1/incidents/${result.incident_id}`,{headers})).json();
  expect(inc.hospital.id).not.toBe("HOSP-BHD-DHH");
  expect(inc.ambulance).toBeTruthy();
  const volunteer=inc.rakshak_pings[0];
  const vol=await browser.newPage({baseURL:process.env.PRANA_WEB_URL||"http://localhost:3000"});
  await vol.goto(volunteer.magic_link);
  await vol.getByRole("button",{name:"Accept assignment"}).click();
  await expect(vol.getByText(/LOCK WON/)).toBeVisible();
  await vol.getByRole("button",{name:"REACHED CRASH SPOT"}).click();
  await vol.getByRole("button",{name:"Show ER handover QR"}).click();
  await expect(vol.getByAltText("Signed responder handover QR")).toBeVisible();
  const handoverText=await vol.getByLabel("Handover text (camera fallback)").inputValue();

  const crew=await rolePage(browser,await session(request,"AMBULANCE_CREW",{unit_id:inc.ambulance.id}));
  await crew.page.goto("/ambulance");
  await expect(crew.page.getByText(result.case_code,{exact:true})).toBeVisible();
  await crew.page.evaluate(()=>navigator.serviceWorker.ready.then(()=>true));
  await crew.page.reload();
  await expect(crew.page.getByText(result.case_code,{exact:true})).toBeVisible();
  await crew.context.setOffline(true);
  await crew.page.reload({waitUntil:"domcontentloaded"});
  await expect(crew.page.getByText("AIRPLANE / DEAD-ZONE MODE — OFFLINE INDEXEDDB ACTIVE")).toBeVisible();
  await expect(crew.page.getByText(result.case_code,{exact:true})).toBeVisible();
  await crew.page.getByRole("button",{name:"QUEUE VITALS OFFLINE (DEXIE.JS)"}).click();
  await expect(crew.page.getByText("Queued Sync: 1")).toBeVisible();
  await crew.page.screenshot({path:"test-results/ambulance-offline.png",fullPage:true});
  await crew.context.setOffline(false);
  await expect(crew.page.getByText("Queued Sync: 0")).toBeVisible({timeout:20000});

  await request.post(`${API}/api/v1/chaos`,{headers,data:{switch:"kill_edar_server",enabled:true}});
  const er=await rolePage(browser,await session(request,"HOSPITAL_ER",{facility_id:inc.hospital.id}));
  await er.page.goto("/hospital");
  await expect(er.page.getByText(result.case_code,{exact:true})).toBeVisible();
  await er.page.getByRole("button",{name:"1-TAP ₹1.5L PM-RAHAT ADMIT"}).click();
  await expect(er.page.getByRole("button",{name:"PM-RAHAT ₹1.5L ADMITTED"})).toBeVisible();
  await er.page.getByRole("button",{name:"ISSUE ₹25K RAH-VEER QR"}).click();
  await er.page.getByLabel("Signed handover text").fill(handoverText);
  await er.page.getByRole("button",{name:"Confirm ER handover"}).click();
  await expect(er.page.getByAltText("Signed Rah-Veer QR")).toBeVisible();
  await er.page.screenshot({path:"test-results/hospital-handover.png",fullPage:true});

  const police=await rolePage(browser,await session(request,"POLICE"));
  await police.page.goto("/police");
  const policeCase=police.page.locator("article").filter({hasText:result.case_code});
  await expect(policeCase).toBeVisible();
  await policeCase.getByRole("button",{name:/Fast-Forward \+12h/}).first().click();
  await expect(policeCase.getByText(/SDPO_12H/).first()).toBeVisible();
  await policeCase.getByRole("button",{name:/\+6h Escalate SP/}).first().click();
  await expect(policeCase.getByText(/SP_18H/).first()).toBeVisible();
  await policeCase.getByRole("button",{name:/1-CLICK VERIFY e-DAR/}).first().click();
  await expect(policeCase.getByText(/TMS mock: QUEUED/).first()).toBeVisible();
  await request.post(`${API}/api/v1/chaos`,{headers,data:{switch:"kill_edar_server",enabled:false}});
  await expect(policeCase.getByText(/TMS mock: LOCKED_10_DAY/).first()).toBeVisible({timeout:25000});
  const latest=await (await request.get(`${API}/api/v1/incidents/${result.incident_id}`,{headers})).json();
  expect(latest.timeline.some((e:{message:string})=>e.message.includes("vitals synced"))).toBeTruthy();
  expect(latest.rah_veer_receipts).toHaveLength(1);
  await page.goto("/command");
  await page.screenshot({path:"test-results/command-desktop.png",fullPage:true});
  await crew.context.close();await er.context.close();await police.context.close();await vol.close();
});

test("public mobile SOS and operational sign-in remain usable",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/sos");
  await expect(page.getByRole("button",{name:"Use my GPS location"})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
  await page.screenshot({path:"test-results/sos-mobile.png",fullPage:true});
  await page.goto("/hospital");
  await expect(page.getByRole("heading",{name:"Operational access"})).toBeVisible();
});

test("MEMS cancellation, offline sensor replay and video frame trigger",async({page,request,context})=>{
  const admin=await session(request,"STATE_ADMIN");const headers={Authorization:`Bearer ${admin.access_token}`};
  await context.addInitScript(s=>sessionStorage.setItem("prana-session",JSON.stringify(s)),admin);
  await page.goto("/ambulance");
  await page.getByRole("button",{name:/SIMULATE 5.4G/}).click();
  await expect(page.getByRole("button",{name:/I AM SAFE/})).toBeVisible();
  await page.getByRole("button",{name:/I AM SAFE/}).click();
  await expect(page.getByRole("button",{name:/SIMULATE 5.4G/})).toBeVisible();
  await context.setOffline(true);
  await page.getByRole("button",{name:/SIMULATE 5.4G/}).click();
  await expect(page.getByText(/Offline crash saved locally/)).toBeVisible({timeout:18000});
  const sensorPost=page.waitForResponse(r=>r.url().endsWith("/intake/sensor")&&r.request().method()==="POST");
  await context.setOffline(false);
  const sensor=await (await sensorPost).json();
  expect(sensor.incident_id).toBeTruthy();
  await page.goto("/command");
  const bytes=await page.evaluate(async()=>{
    const canvas=document.createElement("canvas");canvas.width=320;canvas.height=180;const ctx=canvas.getContext("2d")!;
    const stream=canvas.captureStream(10);const recorder=new MediaRecorder(stream,{mimeType:"video/webm"});const chunks:Blob[]=[];
    recorder.ondataavailable=e=>chunks.push(e.data);
    const done=new Promise<number[]>(resolve=>{recorder.onstop=async()=>resolve(Array.from(new Uint8Array(await new Blob(chunks,{type:"video/webm"}).arrayBuffer())));});
    recorder.start();let i=0;const interval=setInterval(()=>{ctx.fillStyle=(i++%2)?"white":"black";ctx.fillRect(0,0,320,180);},200);
    await new Promise(r=>setTimeout(r,4000));clearInterval(interval);recorder.stop();stream.getTracks().forEach(t=>t.stop());return done;
  });
  await page.getByLabel("CCTV clip").setInputFiles({name:"synthetic-frame-test.webm",mimeType:"video/webm",buffer:Buffer.from(bytes)});
  await page.getByRole("button",{name:"Arm CV video trigger"}).click();
  const cvPost=page.waitForResponse(r=>r.url().endsWith("/intake/sensor")&&r.request().method()==="POST");
  await page.locator("video").evaluate((v:HTMLVideoElement)=>v.play());
  const cv=await (await cvPost).json();
  await expect(page.getByText(new RegExp(`CV candidate ${cv.case_code}`))).toBeVisible();
  for(const id of [sensor.incident_id,cv.incident_id]) expect((await request.post(`${API}/api/v1/incidents/${id}/admit`,{headers})).ok()).toBeTruthy();
});
