import { test, expect } from '@playwright/test';
const API=process.env.PRANA_API_URL||'http://localhost:8000';
test.use({video:'on'});
test('console crash, Bhadrak ICU skip, ER handover and chaos recovery',async({page,request})=>{
  await page.goto('/');
  await page.getByLabel('Demo PIN',{exact:true}).fill('1080');
  await page.getByRole('button',{name:'Open role workspace'}).click();
  await expect(page.getByRole('heading',{name:'PranaSetu response console'})).toBeVisible();
  const token=await page.evaluate(()=>JSON.parse(sessionStorage.getItem('prana-session')!).access_token);
  const headers={Authorization:`Bearer ${token}`};
  const flags=['kill_4g','kill_ai','kill_edar','close_bhadrak_icu'];
  try {
    for(const flag of flags) expect((await request.post(`${API}/api/v1/chaos/${flag}`,{headers,data:{enabled:true}})).ok()).toBeTruthy();
    await page.reload();
    const intake=page.waitForResponse(r=>r.url().endsWith('/intake/sensor')&&r.request().method()==='POST');
    await page.getByRole('button',{name:'Trigger demo crash',exact:true}).click();
    const result=await(await intake).json();
    await expect(page.getByText(result.case_code,{exact:true})).toBeVisible();
    const inc=await(await request.get(`${API}/api/v1/incidents/${result.incident_id}`,{headers})).json();
    expect(inc.hospital).toBeTruthy();expect(inc.hospital.id).not.toBe('HOSP-BHD-DHH');
    expect(inc.route_source).toMatch(/OFFLINE|CACHE|HAVERSINE|ESTIMATE/i);
    if(inc.route_source.includes('ESTIMATE')) await expect(page.getByText('Estimated travel time',{exact:true})).toBeVisible();
    await page.getByLabel('Receiving ER demo PIN').fill('bad');
    await page.getByRole('button',{name:'Confirm ER handover',exact:true}).click();
    await expect(page.getByRole('status').filter({hasText:'Incorrect demo access PIN'})).toBeVisible();
    await page.getByLabel('Receiving ER demo PIN').fill('1080');
    const handover=page.waitForResponse(r=>r.url().endsWith('/handover')&&r.request().method()==='POST');
    await page.getByRole('button',{name:'Confirm ER handover',exact:true}).click();
    const response=await handover;expect(response.ok()).toBeTruthy();expect((await response.json()).edar_id).toBeTruthy();
    await expect(page.getByRole('button',{name:'Handover recorded'})).toBeDisabled();
    await expect(page.getByText(/Government mock unavailable. Draft queued for retry./)).toBeVisible();
    const rows=async()=> (await(await request.get(`${API}/api/v1/outbox`,{headers})).json()).events;
    expect((await rows()).some((e:{aggregate_id:string;status:string})=>e.aggregate_id===inc.id&&e.status==='RETRYING')).toBeTruthy();
    await request.post(`${API}/api/v1/chaos/kill_edar`,{headers,data:{enabled:false}});
    expect((await rows()).some((e:{aggregate_id:string;status:string})=>e.aggregate_id===inc.id&&e.status==='SANDBOX_SIMULATED')).toBeTruthy();
    await page.screenshot({path:'test-results/console-handover.png',fullPage:true});
  } finally {for(const flag of flags) await request.post(`${API}/api/v1/chaos/${flag}`,{headers,data:{enabled:false}});}
});
