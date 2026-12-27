'use strict';
const get=id=>document.getElementById(id);
const labels=['Couple','Rings','Bouquet','Vows','Reception','Cake'];
const num=i=>String(i).padStart(2,'0');
const presets={dessert:'Check the dessert first.',jewelry:'Check the jewelry first.'};
const initial=get('detail').textContent;

function node(tag,text,cls){
  const elem=document.createElement(tag);
  if(text!=null)elem.textContent=text;
  if(cls)elem.className=cls;
  return elem;
}
const frames=labels.map((name,i)=>{
  const f=node('figure'), img=node('img');
  img.src='/sample/'+(i+1)+'.jpg';
  img.alt=name;
  f.append(img,node('figcaption',num(i+1)));
  get('frames').append(f);
  return f;
});

function reset(){
  for(const [id,note] of Object.entries(presets))get(id).setAttribute('aria-pressed',get('note').value===note);
  for(const id of ['pdf','report'])get(id).removeAttribute('href');
  for(const id of ['result','files','error'])get(id).hidden=true;
  get('help').hidden=false;
  get('summary').textContent='Ready to rehearse';
  get('progress').textContent='6 originals';
  get('detail').textContent=initial;
  frames.forEach((f,i)=>{f.className='';f.lastChild.textContent=num(i+1)});
}
get('plan').oninput=reset;
for(const [id,note] of Object.entries(presets)){
  get(id).onclick=()=>{get('note').value=note;reset()};
}

function file(id,path){
  const link=get(id);
  link.hidden=true;
  if(!path)return;
  const url=new URL(path,location.href);
  if(url.origin!==location.origin||!['http:','https:'].includes(url.protocol))return;
  link.href=url.href;
  link.hidden=false;
}

function render(data){
  const {status,summary,trace,sources,priority,priorityReason,explanation,pdf,report,matched,total}=data;
  const found=new Set(trace.flatMap(step=>step.accepted));
  get('trace').replaceChildren(...trace.map((step,index)=>{
    const item=node('li'), copy=node('div');
    copy.append(node('strong',step.source),node('p',step.reason));
    if(step.accepted.length)copy.append(node('div','Recovered · '+step.accepted.map(num).join(', '),'accepted'));
    if(step.rejected.length)copy.append(node('div','Rejected · '+step.rejected.map(num).join(', '),'rejected'));
    item.append(node('span',num(index+1)),copy);
    return item;
  }));
  get('inventory').hidden=!sources.length;
  get('sources').replaceChildren(...sources.map(s=>{
    const card=node('article'), list=node('div');
    for(const page of s.pages)list.append(node('b',num(page)));
    const step=trace.findIndex(t=>t.source===s.name);
    card.append(node('strong',s.name),list,node('small',step<0?'Skipped':'Step '+num(step+1)));
    return card;
  }));
  frames.forEach((f,i)=>{
    const hit=found.has(i+1);
    f.className=!trace.length?'':hit?'found':'missing';
    f.classList.toggle('focus',priority===i+1);
    f.lastChild.textContent=num(i+1)+(!trace.length?'':hit?' ✓':' ×');
  });
  get('progress').textContent=!trace.length?'Awaiting review':matched+'/'+total+' verified';
  get('summary').textContent=!trace.length?'Review the client note':status==='blocked'?'Delivery blocked':'Album recovered';
  get('detail').textContent=summary;
  get('priority').textContent=priority?'Priority · '+num(priority)+' '+labels[priority-1]:'No priority';
  get('reason').textContent=trace.length ? priorityReason : explanation || priorityReason;
  file('pdf',status==='blocked'?null:pdf);
  file('report',report);
  get('files').hidden=get('pdf').hidden&&get('report').hidden;
  get('help').hidden=true;
  get('result').hidden=false;
  get('summary').focus({preventScroll:true});
  if(innerWidth<=720)get('frames').scrollIntoView({block:'center'});
}

get('plan').onsubmit=async e=>{
  e.preventDefault();
  if(get('run').disabled)return;
  const request={scenario:new FormData(e.currentTarget).get('scenario'),note:get('note').value.trim()};
  reset();
  const controls=Array.from(get('plan').elements);
  controls.forEach(c=>c.disabled=true);
  get('progress').textContent='Inspecting…';
  get('summary').textContent='Searching the archives…';
  get('detail').textContent='Afterlight checks each candidate against the approved photos before rebuilding the PDF.';
  get('run').firstChild.textContent='Recovering…';
  try {
    const response=await fetch('/api/strategy',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
    const result=await response.json();
    if(!response.ok||result.error)throw Error(result.error||'Recovery unavailable.');
    render(result);
  }catch(error){
    reset();
    get('error').textContent='Recovery incomplete. '+error.message;
    get('error').hidden=false;
  }finally{
    controls.forEach(c=>c.disabled=false);
    get('run').firstChild.textContent='Run recovery ';
  }
};
reset();
