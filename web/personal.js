const $=id=>document.getElementById(id);
let reference=null, supplements=[], outstanding=[], backupOnly=false;
function resetSearch(){
  supplements=[];outstanding=[];$('extra').value='';$('filterResult').textContent='';
}
const previews=[],downloads=[];
function clearUrls(urls){while(urls.length) URL.revokeObjectURL(urls.pop())}
function invalidate(){
  $('auditReport').hidden=true;
  $('checklist').removeAttribute('href');
  $('auditRows').replaceChildren();
  $('why').hidden=true;
  $('result').hidden=true;
  $('links').replaceChildren();
  clearUrls(downloads);
  $('message').textContent='';
}
function size(files){
  if(files.length>32||files.some(f=>f.size>12*1024**2)||files.reduce((acc,f)=>acc+f.size,0)>32*1024**2)
    throw Error('Choose fewer or smaller images.');
}
async function files(list){
  return Promise.all(list.map(async f=>{
    const a=new Uint8Array(await f.arrayBuffer());
    const chunks=[];
    for(let i=0;i<a.length;i+=16384)chunks.push(String.fromCharCode(...a.subarray(i,i+16384)));
    return {name:f.name,data:btoa(chunks.join(''))};
  }));
}
const decode=b=>new Blob([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],{type:'application/pdf'});
function link(container,name,label,value){
  const a=document.createElement('a');
  a.download=name;
  a.href=URL.createObjectURL(value instanceof Blob?value:new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
  if(container==='links')downloads.push(a.href);
  a.textContent=label;
  $(container).append(a);
}
function forget(){
  const old=$('reference').querySelector('a');
  if(old)URL.revokeObjectURL(old.href);
  $('reference').replaceChildren();
  reference=null;
  $('source').textContent='Select a trusted reference or create one from approved photos.';
}
async function handle(action){
  invalidate();
  const controls=[...document.querySelectorAll('input, button')];
  controls.forEach(c=>c.disabled=true);
  $('message').textContent='Inspecting local copies…';
  try{await action()}
  catch(e){$('message').textContent=e.message}
  finally{controls.forEach(c=>c.disabled=false)}
}
async function post(body){
  const res=await fetch('/api/personal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result=await res.json();
  if(!res.ok && /duplicate filename/i.test(result.error||''))throw Error(result.error);
  if(!res.ok)throw Error('Could not verify. Check the reference, image formats and file limits.');
  return result;
}
function select(rows){
  if(!Array.isArray(rows)||!rows.length||rows.length>12||rows.some(r=>
    typeof r?.file!=='string'||!r.file||r.file.length>150||/[\u0000-\u001f/\\]/.test(r.file)||
    typeof r.sha256!=='string'||!/^[a-f0-9]{64}$/.test(r.sha256)
  )) throw Error('Select a valid reference from Afterlight.');
  reference=rows;
  $('source').textContent=rows.length+' approved frames · '+rows.map(r=>r.file).join(' · ');
}
let pendingNote=null;
function clearReview(){
  pendingNote=null;
  $('reviewed').checked=false;
  $('reviewPanel').hidden=true;
}
document.querySelectorAll('input:not(#extra)').forEach(c=>c.oninput=()=>{
  invalidate();resetSearch();
  if(c.id!=='reviewed')clearReview();
});
$('photos').onchange=()=>{
  $('manifest').value='';forget();clearUrls(previews);$('contact').replaceChildren();
  const list=Array.from($('photos').files);
  if(list.length>12){$('message').textContent='Choose up to 12 photos.';return}
  try{size(list)}catch(e){$('message').textContent=e.message;return}
  for(const file of list.sort((a,b)=>a.name<b.name?-1:1)){
    const img=new Image();img.src=URL.createObjectURL(file);previews.push(img.src);
    img.alt=img.title=file.name;$('contact').append(img);
  }
};
$('pixels').onchange=()=>{forget();$('manifest').value=''};
$('manifest').onchange=()=>handle(async()=>{
  forget();$('photos').value='';clearUrls(previews);$('contact').replaceChildren();
  const f=$('manifest').files[0];
  if(!f||f.size>128000)throw Error('Select a valid JSON reference.');
  try{select(JSON.parse(await f.text()))}
  catch{throw Error('Select a valid reference from Afterlight.')}
  $('message').textContent='Reference loaded.';
});
$('approve').onclick=()=>handle(async()=>{
  forget();$('manifest').value='';
  const input=Array.from($('photos').files);size(input);
  if(!input.length||input.length>12)throw Error('Choose 1 to 12 approved photos.');
  const data=await post({action:'approve',photos:await files(input),pixels:$('pixels').checked});
  select(data.record);link('reference','afterlight-reference.json','Save reference ↓',reference);
  $('message').textContent='Ready to rehearse. Save the reference for later.';
});
$('recover').onclick=()=>{resetSearch();return rehearse(false)};
$('blackout').onclick=()=>{resetSearch();return rehearse(true)};
function rehearse(blackout){return handle(async()=>{
  if(!reference)throw Error('Load a trusted reference first.');
  backupOnly=blackout;
  const w=blackout?[]:Array.from($('working').files),a=[...$('archive').files,...supplements];
  size([...w,...a]);
  const note=$('hold').checked?'Hold delivery. '+$('client').value:$('client').value;
  const reviewedNote=$('reviewed').checked && pendingNote===note ? note : null;
  const result=await post({action:'recover',record:reference,working:await files(w),archive:await files(a),note,reviewedNote});
  const r=result.report;
  $('why').textContent=r.explanation||'';
  $('why').hidden=!r.explanation;
  if(r.notePolicy==='review'){
    pendingNote=note;
    $('reviewPanel').hidden=false;
  }else clearReview();
  outstanding=(r.requests||[]).filter(x=>x.action==='Locate original').map(x=>x.sha256);
  $('finder').hidden=!outstanding.length;
  $('extra').value='';
  $('mode').textContent=blackout?'Laptop loss · Backups only':'Working set + backups';
  $('coverage').replaceChildren();
  r.pages.forEach((p,i)=>{
    const badge=document.createElement('span');
    badge.textContent=(p.verified?'✓ ':'× ')+String(i+1).padStart(2,'0');
    badge.className=p.verified?'safeFrame':'failedFrame';
    badge.title=reference[i].file;
    $('coverage').append(badge);
  });
  const n=r.pages.filter(p=>!p.verified).length;
  $('risk').textContent=blackout?(n?n+' of '+r.pages.length+' pages could not be rebuilt from backup. Save a copy of each missing approved original before clearing your laptop.':'Every page can be rebuilt from the backup set you selected.'):'Run “Simulate laptop loss” to find pages that depend on this device.';

  $('summary').textContent=r.summary;
  if(supplements.length)$('summary').textContent+=' Rechecked with '+supplements.length+' additional original(s).';
  $('path').textContent=r.strategy;
  $('list').replaceChildren();
  r.pages.forEach((p,i)=>{let li=document.createElement('li');li.textContent=reference[i].file+' · '+p.decision+' '+p.nextStep;$('list').append(li)});
  if(result.pdf)link('links','afterlight-recovered.pdf','Recovered album ↓',decode(result.pdf));
  if(r.requests?.length)link('links','needed-files.json','Missing originals ↓',r.requests);
  link('links','afterlight-report.json','Decision log ↓',r);
  $('message').textContent=r.status==='blocked'?'Delivery blocked':'Review the verified album';
  $('result').hidden=false;
  if(r.hold && r.notePolicy==='review'){
    $('message').textContent='Delivery blocked. Review the client note, then repeat your check.';
    $('reviewPanel').scrollIntoView({block:'center'});
  }else $('message').scrollIntoView({block:'center'});
});}


// Keep the coverage check independent of the local server and recovery decisions.
async function indexSelection(files){
  const matches=new Map();
  for(const file of files){
    const bytes=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    const hash=Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
    if(!matches.has(hash))matches.set(hash,[]);
    matches.get(hash).push(file.name.replace(/[\r\n\t]/g,' '));
  }
  return matches;
}

function classify(row,working,backup){
  const local=working.get(row.sha256)||[];
  const stored=backup.get(row.sha256)||[];
  const status=local.length?(stored.length?'both':'only'):(stored.length?'backup':'missing');
  const [label,task]={
    only:['Working only','Copy '+local[0]+' to a separate backup.'],
    missing:['Missing','Locate '+row.file+' in another archive.'],
    backup:['Backup only','Restore '+stored[0]+' to the working set.'],
    both:['Both sets','Confirm these are separate storage locations.']
  }[status];
  return {row,local,stored,status,label,task};
}

function block(tag,content,cls){
  const node=document.createElement(tag);
  if(cls)node.className=cls;
  node.textContent=content;
  return node;
}
function showAudit(rows){
  const backupCount=rows.filter(x=>x.stored.length).length;
  const total=backupCount+' of '+rows.length+' frames in backup';
  $('auditTotal').textContent=total;
  $('auditRows').replaceChildren();
  $('auditBar').replaceChildren();
  const lines=['Afterlight / Backup checklist',total,
    'Exact bytes only. Confirm that the two sets are on independent storage.',
    'Keep your trusted reference separate. Check every copy before clearing a device.',''];
  const done=new Set();
  for(const state of ['only','missing','backup','both']){
    for(const x of rows){
      if(x.status!==state||done.has(x.row.sha256))continue;
      done.add(x.row.sha256);
      const pages=rows.flatMap((y,i)=>x.row.sha256===y.row.sha256?[i+1]:[]);
      lines.push('[ ] '+x.task,'Frame '+pages.join(', ')+' / '+x.row.file+' / '+x.label,
        'Working · '+(x.local.join(', ')||'No exact match'),
        'Backup · '+(x.stored.join(', ')||'No exact match'),
        'SHA-256 · '+x.row.sha256,'');
    }
  }
  lines.push('[ ] Re-run coverage after copying.','[ ] Simulate laptop loss to verify the actual exported pages.');
  const url=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}));
  downloads.push(url);
  $('checklist').href=url;
  const first=rows.find(x=>x.status==='only')||rows.find(x=>x.status==='missing');
  $('priority').textContent=first?'First step · '+first.task:'Next step · Check that the backup lives on separate storage and rehearse recovery.';
  rows.forEach((x,i)=>{
    $('auditBar').append(block('span','',x.status));
    const item=block('li','',x.status);
    const details=block('div','');
    details.append(block('strong',String(i+1).padStart(2,'0')+'  /  '+x.row.file));
    for(const [where,files] of [['Working',x.local],['Backup',x.stored]]){
      if(files.length&&(files.length>1||files[0]!==x.row.file)){
        details.append(block('small',where+' · '+files.join(', ')));
      }
    }
    item.append(details,block('span',x.label),block('p',x.task));
    $('auditRows').append(item);
  });
  $('message').textContent='Exact file check complete';
  $('auditReport').hidden=false;
  $('auditTotal').focus({preventScroll:true});
  $('auditReport').scrollIntoView({block:'start'});
}

$('audit').onclick=()=>handle(async()=>{
  if(!reference)throw Error('Load a trusted reference first.');
  const w=Array.from($('working').files),a=Array.from($('archive').files);
  size([...w,...a]);
  if(!w.length&&!a.length)throw Error('Choose working photos, backup photos or both.');
  const working=await indexSelection(w),backup=await indexSelection(a);
  showAudit(reference.map(row=>classify(row,working,backup)));
});

$('extra').onchange=async()=>{
  const candidates=Array.from($('extra').files);
  if(!candidates.length)return;
  const status=$('filterResult');
  const controls=[...document.querySelectorAll('button,input')];
  controls.forEach(c=>c.disabled=true);
  let found=0;
  try{
    if(candidates.length>256)throw Error('Choose up to 256 candidates per search.');
    const wanted=new Set(outstanding);
    const matches=[];
    for(const f of candidates){
      if(f.size>12*1024**2||!f.size)continue;
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer())),b=>b.toString(16).padStart(2,'0')).join('');
      if(wanted.delete(hash)){
        matches.push(new File([f],hash+'.jpg',{type:f.type}));
      }
      if(!wanted.size)break;
    }
    if(!matches.length){status.textContent='No exact original found. Delivery remains blocked.';return}
    size([...(backupOnly?[]:$('working').files),...$('archive').files,...supplements,...matches]);
    supplements.push(...matches);
    found=matches.length;
    status.textContent='Found '+found+' exact match(es).';
  }catch(e){status.textContent=e.message}
  finally{controls.forEach(c=>c.disabled=false);$('extra').value=''}
  if(found)await rehearse(backupOnly);
};
