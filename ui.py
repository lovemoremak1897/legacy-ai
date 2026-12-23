from fastapi.responses import HTMLResponse

NEXUS_COMMAND_CENTRE = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VELTRIC NEXUS | Command Centre</title>
<style>
:root{--bg:#0b1220;--panel:#121e30;--panel2:#17263b;--line:#263951;--text:#edf4fb;--muted:#9eb0c5;--blue:#3b82f6;--green:#37c78a;--amber:#f4b740}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 Inter,Segoe UI,Arial,sans-serif}
header{padding:24px clamp(18px,4vw,54px);border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;background:#0e1929}
.brand{font-size:21px;font-weight:800;letter-spacing:.08em}.brand span{color:var(--green)}.tag{color:var(--muted);font-size:12px}
main{max-width:1440px;margin:auto;padding:28px clamp(16px,4vw,54px) 60px}
h1{font-size:clamp(26px,3vw,38px);margin:0 0 5px}.sub{color:var(--muted);margin:0 0 24px}
.toolbar,.panel,.metric{background:var(--panel);border:1px solid var(--line);border-radius:14px}
.toolbar{padding:16px;display:flex;gap:10px;align-items:end;flex-wrap:wrap;margin-bottom:20px}
.field{display:flex;flex-direction:column;gap:5px;min-width:180px;flex:1}label{font-size:12px;color:var(--muted)}
input,select,textarea{background:#0b1626;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;width:100%}
button{background:var(--blue);color:white;border:0;border-radius:8px;padding:10px 14px;font-weight:700;cursor:pointer}button.secondary{background:var(--panel2);border:1px solid var(--line)}button.warn{background:#8b5b16}button:disabled{opacity:.5;cursor:not-allowed}
.metrics{display:grid;grid-template-columns:repeat(5,minmax(130px,1fr));gap:12px;margin-bottom:20px}
.metric{padding:16px}.metric strong{display:block;font-size:28px}.metric span{color:var(--muted);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.panel{padding:18px;min-width:0}.panel h2{font-size:17px;margin:0 0 14px}.panel.full{grid-column:1/-1}
.stack{display:grid;gap:10px}.rowitem{padding:12px;border:1px solid var(--line);border-radius:9px;background:#0e1929}.rowitem b{display:block}.muted{color:var(--muted);font-size:12px}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
textarea{min-height:90px;resize:vertical}.formgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.status{padding:8px 10px;border-radius:8px;background:#0b1626;color:var(--muted);font-size:12px;min-height:35px}
#notice{margin:0 0 16px;color:var(--green);min-height:22px}.danger{color:#ffb4a8}.empty{color:var(--muted);padding:12px 0}
@media(max-width:900px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.grid{grid-template-columns:1fr}.panel.full{grid-column:auto}}
@media(max-width:480px){.metrics{grid-template-columns:1fr 1fr}.formgrid{grid-template-columns:1fr}}
</style>
</head>
<body>
<header><div><div class="brand">VELTRIC <span>NEXUS</span></div><div class="tag">COMMERCIAL INTELLIGENCE & SALES COMMAND CENTRE</div></div><div class="tag">Problems happen. Solutions are what we do.</div></header>
<main>
<h1>Command Centre</h1><p class="sub">One operating view for opportunities, content, approvals and market intelligence.</p>
<div class="toolbar">
 <div class="field"><label>NEXUS API KEY</label><input id="apiKey" type="password" autocomplete="off" placeholder="Enter API key"></div>
 <button id="connect">Connect</button><button class="secondary" id="refresh">Refresh data</button>
 <div class="status" id="connection">Not connected</div>
</div>
<div id="notice"></div>
<section class="metrics">
 <div class="metric"><strong id="mLeads">—</strong><span>Prospects</span></div>
 <div class="metric"><strong id="mContent">—</strong><span>Content drafts</span></div>
 <div class="metric"><strong id="mReports">—</strong><span>Intelligence reports</span></div>
 <div class="metric"><strong id="mApprovals">—</strong><span>Pending approvals</span></div>
 <div class="metric"><strong id="mRuns">—</strong><span>Recorded agent runs</span></div>
</section>
<div class="grid">
<section class="panel"><h2>Sales pipeline · Add prospect</h2>
<div class="formgrid">
<div class="field"><label>Company</label><input id="company" placeholder="Company name"></div>
<div class="field"><label>Industry</label><input id="industry" placeholder="Food processing, supermarket…"></div>
<div class="field"><label>Contact person</label><input id="contact" placeholder="Optional"></div>
<div class="field"><label>Contact role</label><input id="role" placeholder="Optional"></div>
<div class="field"><label>Email</label><input id="email" type="email"></div>
<div class="field"><label>Phone</label><input id="phone"></div>
<div class="field"><label>Website</label><input id="website"></div>
<div class="field"><label>Location</label><input id="location" value="Zimbabwe"></div>
</div><div class="field" style="margin-top:10px"><label>Notes / known requirements</label><textarea id="notes" placeholder="Only record information actually known."></textarea></div>
<div class="actions"><button id="addLead">Save prospect</button></div>
</section>
<section class="panel"><h2>Prospects</h2><div id="leads" class="stack"><div class="empty">Connect to load prospects.</div></div></section>
<section class="panel"><h2>Content studio</h2>
<div class="field"><label>Campaign topic</label><input id="topic" placeholder="e.g. Preventive cold-room maintenance"></div>
<div class="formgrid" style="margin-top:10px"><div class="field"><label>Platform</label><select id="platform"><option>Facebook</option><option>Instagram</option><option>LinkedIn</option><option>WhatsApp</option></select></div><div class="field"><label>Audience</label><input id="audience" value="Zimbabwean businesses"></div></div>
<div class="actions"><button id="makeContent">Generate draft</button></div><div id="contentResult" class="stack" style="margin-top:12px"></div>
</section>
<section class="panel"><h2>Approvals · Owner review</h2><div class="field"><label>Owner API key (entered only when reviewing)</label><input id="ownerKey" type="password" autocomplete="off" placeholder="Owner key"></div><div id="approvals" class="stack" style="margin-top:12px"></div></section>
<section class="panel"><h2>Market intelligence</h2>
<div class="formgrid"><div class="field"><label>Industry</label><input id="researchIndustry" value="Commercial refrigeration and HVAC"></div><div class="field"><label>Geography</label><input id="geography" value="Zimbabwe"></div></div>
<div class="field" style="margin-top:10px"><label>Research context</label><textarea id="researchContext" placeholder="Target segment, question or commercial focus"></textarea></div>
<div class="actions"><button id="research">Create intelligence brief</button></div><div id="reports" class="stack" style="margin-top:12px"></div>
</section>
<section class="panel"><h2>Agent activity</h2><p class="muted">Only database-recorded runs appear here. A blank activity list does not mean agents are running.</p><div id="runs" class="stack"></div></section>
<section class="panel full"><h2>Content library</h2><div id="contentList" class="stack"></div></section>
</div>
</main>
<script>
let apiKey='';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function say(s,bad=false){$('notice').textContent=s;$('notice').className=bad?'danger':''}
async function call(path,method='GET',body=null,owner=false){
 if(!apiKey)throw Error('Enter the NEXUS API key and connect first.');
 const headers={'X-NEXUS-API-Key':apiKey};
 if(body!==null)headers['Content-Type']='application/json';
 if(owner){const k=$('ownerKey').value.trim();if(!k)throw Error('Owner key is required for this action.');headers['X-NEXUS-Owner-Key']=k;}
 const r=await fetch('/api/v1/nexus'+path,{method,headers,body:body===null?undefined:JSON.stringify(body)});
 let data;try{data=await r.json()}catch{data={detail:'Unexpected server response'}}
 if(!r.ok)throw Error(data.detail||('Request failed: '+r.status));
 return data;
}
function item(title,meta,body,actions=''){return `<div class="rowitem"><b>${esc(title)}</b><div class="muted">${esc(meta||'')}</div>${body?`<div style="white-space:pre-wrap;margin-top:8px">${esc(body)}</div>`:''}${actions?`<div class="actions">${actions}</div>`:''}</div>`}
async function refresh(){
 try{
 const [d,leads,approvals,content,reports,runs]=await Promise.all(['/dashboard','/leads','/approvals','/content','/intelligence','/agents/runs'].map(p=>call(p)));
 $('mLeads').textContent=d.total_prospects;$('mContent').textContent=d.content_drafts;$('mReports').textContent=d.intelligence_reports;$('mApprovals').textContent=d.pending_approvals;$('mRuns').textContent=d.agent_runs;
 $('leads').innerHTML=leads.length?leads.map(x=>item(x.company_name,`${x.industry||'Industry not set'} · Score ${x.score} · ${x.status}`,`${x.contact_name||''} ${x.phone||x.email||''}`,`<button class="secondary" onclick="scoreLead(${x.id})">Score</button><button onclick="outreach(${x.id})">Draft outreach</button>`)).join(''):'<div class="empty">No prospects yet.</div>';
 $('approvals').innerHTML=approvals.length?approvals.map(x=>item(`Approval #${x.id}`,`${x.item_type} #${x.item_id} · ${x.action} · ${x.status}`,'',x.status==='pending'?`<button onclick="review(${x.id},'approved')">Approve</button><button class="warn" onclick="review(${x.id},'rejected')">Reject</button>`:'')).join(''):'<div class="empty">No approval requests.</div>';
 $('contentList').innerHTML=content.length?content.map(x=>item(x.title,`#${x.id} · ${x.platform} · ${x.status}`,x.content)).join(''):'<div class="empty">No content drafts.</div>';
 $('reports').innerHTML=reports.length?reports.map(x=>item(x.title,`${x.industry} · ${x.geography}`,x.summary)).join(''):'<div class="empty">No intelligence reports.</div>';
 $('runs').innerHTML=runs.length?runs.map(x=>item(x.agent_name,`${x.task_type} · ${x.status}`,x.output_summary||x.error_message||x.input_summary)).join(''):'<div class="empty">No recorded agent runs yet.</div>';
 $('connection').textContent='Connected · API responding';
 }catch(e){$('connection').textContent='Connection failed';say(e.message,true)}
}
async function scoreLead(id){try{let x=await call(`/leads/${id}/score`,'POST',{});say(`Lead scored ${x.score}/100 · ${x.priority}`);refresh()}catch(e){say(e.message,true)}}
async function outreach(id){try{let x=await call(`/leads/${id}/draft-outreach`,'POST',{});say(`Outreach draft #${x.draft_id} created. Nothing was sent.`);refresh()}catch(e){say(e.message,true)}}
async function review(id,decision){if(!confirm(`${decision.toUpperCase()} approval #${id}? This records your decision; it does not publish or send anything.`))return;try{await call(`/approvals/${id}/review`,'POST',{decision},true);say(`Approval #${id} ${decision}. No external message or post was sent.`);refresh()}catch(e){say(e.message,true)}}
$('connect').onclick=()=>{apiKey=$('apiKey').value.trim();refresh()};
$('refresh').onclick=refresh;
$('addLead').onclick=async()=>{try{const body={company_name:$('company').value.trim(),industry:$('industry').value.trim()||null,contact_name:$('contact').value.trim()||null,contact_role:$('role').value.trim()||null,email:$('email').value.trim()||null,phone:$('phone').value.trim()||null,website:$('website').value.trim()||null,location:$('location').value.trim()||'Zimbabwe',notes:$('notes').value.trim()||null};if(!body.company_name)throw Error('Company name is required.');await call('/leads','POST',body);say('Prospect saved.');['company','industry','contact','role','email','phone','website','notes'].forEach(id=>$(id).value='');refresh()}catch(e){say(e.message,true)}};
$('makeContent').onclick=async()=>{try{let x=await call('/content/draft','POST',{topic:$('topic').value.trim(),platform:$('platform').value,audience:$('audience').value.trim()});$('contentResult').innerHTML=item(`Draft #${x.draft_id}`,`${x.platform} · approval #${x.approval_id}`,x.content);say('Content draft created and queued for owner review. Nothing was published.');refresh()}catch(e){say(e.message,true)}};
$('research').onclick=async()=>{try{let x=await call('/intelligence/research','POST',{industry:$('researchIndustry').value.trim(),geography:$('geography').value.trim(),context:$('researchContext').value.trim()});say(`Research report #${x.report_id} saved.`);refresh()}catch(e){say(e.message,true)}};
</script>
</body></html>
"""

def get_command_centre():
    return HTMLResponse(NEXUS_COMMAND_CENTRE)
