const el = id => document.getElementById(id);
const paths = {
  shuffle:'M3 6h2c6 0 7 12 13 12h3m-3-3 3 3-3 3M3 18h2q2 0 4-3M15 8q1-2 3-2h3m-3-3 3 3-3 3',
  folder:'M2 7V4h7l2 3h11v13H2ZM2 10h20M12 12v6M9 15h6',
  reencode:'M4 4h16v16H4ZM8 8h8M8 12h6M8 16h4',
  grid:'M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z',
  clock:'M3 10a9 9 0 1 1 1 7M3 4v6h6M12 7v5l4 2',
  info:'M12 21a9 9 0 1 0 0-18 9 9 0 1 0 0 18M12 11v5M12 7v.4',
  reset:'M3 10a9 9 0 1 1 1 7M3 4v6h6',
  aperture:'M12 22a10 10 0 1 0 0-20 10 10 0 1 0 0 20M14 2.5L8 12l6 9.5M10 2.5l6 9.5-6 9.5M3 9h18M3 15h18',
  expand:'M4 9V4h5M15 4h5v5M20 15v5h-5M4 15v5h5',
  left:'M20 12H4l6-6M4 12l6 6',right:'M4 12h16l-6-6M20 12l-6 6',
  play:'M6 3l14 9L6 21Z',shield:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5Z M8 11l3 3 5-5',
  close:'M6 6l12 12M18 6L6 18',download:'M12 3v12l-5-5M12 15l5-5M4 16v5h16v-5',
  ok:'M12 21a9 9 0 1 0 0-18 9 9 0 1 0 0 18M7.5 12l3 3 6-6',
  swap:'M3 8h17l-4-4M21 16H4l4 4',
  missing:'M4 4h5m6 0h5v5m0 6v5h-5M9 20H4v-5m0-6V7M9 12h6',
  corrupt:'M9 3H4v18h5l3-7-4-4 3-7M15 3h5v18h-7l3-8-4-4Z',
  lost:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7'
};
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  const p = document.createElementNS(svg.namespaceURI,'path');
  p.setAttribute('d',paths[name]);
  for (const [k,v] of Object.entries({width:18,height:18,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':1.8,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true})) svg.setAttribute(k,v);
  svg.append(p);
  return svg;
}
document.querySelectorAll('[data-icon]').forEach(i => i.replaceWith(icon(i.dataset.icon)));
const options = {swap:'Wrong photo',stale:'Old edit',missing:'Missing file',corrupt:'Corrupt file',lost:'All copies lost',reencode:'Metadata changed',ok:'No failure'};
const outcomes = {restored:'Album restored',blocked:'Delivery blocked',verified:'Album verified'};
const storageKey = 'afterlight.studio.v1';
const number = n => String(n).padStart(2,'0');
const tips = {
 swap:'The filename stays the same, but another photo takes its place.',
 stale:'An older monochrome edit replaces the approved image.',
 missing:'The working file disappears. A backup may still hold the photo.',
 corrupt:'The working file cannot be opened. Check the archives for a match.',
 lost:'The working photo and every valid backup are missing.',
 reencode:'A JPEG comment changes. Identical pixels, dimensions and page proof can still pass.',
 ok:'This page stays intact. The final proof still needs to match.'
};
let simulated=false;
let album, faults, selected = 0, runs = [];
try {runs = JSON.parse(localStorage.getItem(storageKey)) || [];} catch {}
runs = Array.isArray(runs) ? runs.filter(r=>r?.data && Object.hasOwn(outcomes,r.data.status) &&
  Array.isArray(r.data.pages) && r.data.pages.length && Array.isArray(r.faults) &&
  r.faults.length===r.data.pages.length && r.faults.every(f=>Object.hasOwn(options,f)) &&
  r.data.pages.every(p=>typeof p?.before==='string') && Number.isFinite(r.when)).slice(0,12) : [];

function fail(message){
  el('error').textContent = message;
  el('error').hidden = !message;
  if(message) el('error').scrollIntoView({block:'nearest'});
}
function asset(path){
  const url = new URL(path,location.href);
  if(url.origin !== location.origin || !['http:','https:'].includes(url.protocol)) throw Error('Invalid file address');
  return url.href;
}
async function request(path, init){
  const response = await fetch(path,init);
  const data = await response.json();
  if(!response.ok || data.error) throw Error(data.error || 'Request failed');
  return data;
}
function refreshLab(){
  const photo = album.photos[selected];
  const key=faults[selected];
  const hide=simulated&&['missing','lost','corrupt'].includes(key);
  const other=album.photos.slice(selected+1).concat(album.photos.slice(0,selected)).find(p=>faults[album.photos.indexOf(p)]!=='lost');
  const preview=simulated&&key==='swap'&&other?other:photo;
  el('photo').style.transform=simulated&&key==='swap'&&!other?'scaleX(-1)':'';
  el('photo').hidden=hide;
  el('empty').hidden=!hide;
  el('empty').querySelector('strong').textContent=options[key];
  el('photo').alt = (simulated?'Simulated · ':'Approved · ')+preview.title;
  const url=asset(preview.url);
  if(el('photo').src!==url){
    const changing=!!el('photo').getAttribute('src');
    el('photo').src=url;
    if(changing&&!matchMedia('(prefers-reduced-motion: reduce)').matches)el('photo').animate([{opacity:0.55},{opacity:1}],180);
  }
  el('photo').classList.toggle('bw',simulated&&key==='stale');
  el('zoom').disabled=hide;
  el('approved').setAttribute('aria-pressed',!simulated);
  el('togglePreview').setAttribute('aria-pressed',simulated);
  el('previewState').textContent=simulated?options[key]:'Reference';
  el('hint').textContent=tips[key];
  el('counter').textContent = number(selected+1)+' / '+number(faults.length);
  el('caption').textContent = preview===photo?photo.title:photo.title+' → '+preview.title;
  el('legend').textContent = 'Simulate on page '+number(selected+1);
  const count = faults.filter(v=>v!=='ok').length;
  el('quickRun').querySelector('small').textContent=count===1?options[faults.find(key=>key!=='ok')]:count+' faults';
  el('count').textContent = count+' '+(count===1?'fault':'faults');
  for(const choice of el('faults').querySelectorAll('input')) choice.checked = choice.value === faults[selected];
  Array.from(el('strip').children).forEach((b,i)=>{
    b.setAttribute('aria-pressed',i===selected);
    b.setAttribute('aria-label','Page '+(i+1)+', '+album.photos[i].title+', '+options[faults[i]]);
    b.classList.toggle('flag',faults[i]!=='ok');
  });
}
function select(i){
  selected = (i+faults.length)%faults.length;
  refreshLab();
  const strip = el('strip'), item = strip.children[selected];
  strip.scrollLeft += item.getBoundingClientRect().left-strip.getBoundingClientRect().left+(item.offsetWidth-strip.clientWidth)/2;
}
function edit(){
  el('drillActions').hidden = el('workspace').hidden = false;
  el('result').hidden = true;
  el('story').hidden = false;
  simulated=false;
  refreshLab();
}
function reset(initial=false){
  faults = album.photos.map((_,i)=>initial&&i===0?'swap':'ok');
  if(initial)el('note').value = album.note || '';
  fail('');
  selected=0;
  edit();
  select(0);
}
// Each mix exercises a substituted photo and a second recovery path.
function surprise(){
  if(!album||el('run').disabled)return;
  const draw=items=>items.splice(Math.floor(Math.random()*items.length),1)[0];
  const slots=album.photos.map((_,i)=>i);
  const mix=slots.map(()=>'ok');
  const first=draw(slots);
  mix[first]='swap';
  const alternatives=['corrupt','missing','stale','reencode'];
  mix[draw(slots)]=draw(alternatives);
  mix[draw(slots)]=Math.random()<.5?'lost':draw(alternatives);
  if(mix.join()===faults.join())mix[first]=draw(alternatives);
  faults=mix;
  selected=first;
  edit();
  simulated=true;
  select(first);
  window.scrollTo(0,0);
  el('lab').requestSubmit();
}
el('shuffle').onclick=el('again').onclick=surprise;

function setup(data){
  if(!data.photos || data.photos.length<3) throw Error('No approved photos found.');
  album=data;
  el('runtime').hidden=!data.live;
  if(data.live){el('personal').hidden=true;el('history').hidden=true;document.querySelector('a[href="/live.html"]').hidden=true;}
  const names=album.title.split('&');
  if(names.length===2){
    const amp=document.createElement('em');
    amp.textContent='&';
    el('title').replaceChildren(names[0],amp,names[1]);
  }else el('title').textContent=album.title;
  el('shuffle').disabled=false;
  for(const [key, label] of Object.entries(options)){
    const wrap=document.createElement('label'), radio=document.createElement('input'), span=document.createElement('span');
    radio.type='radio';
    radio.name='fault';
    radio.value=key;
    radio.onchange = ()=>{faults[selected]=key;refreshLab()};
    span.append(icon(key==='stale'?'clock':key),label);
    wrap.append(radio,span);
    el('faults').append(wrap);
  }
  album.photos.forEach((p,i)=>{
    const button=document.createElement('button'), image=new Image(), badge=document.createElement('b');
    button.onclick=()=>select(i);
    image.src=asset(p.url);
    image.alt='';
    badge.textContent=number(i+1);
    button.append(image,badge);
    el('strip').append(button);
  });
  el('approved').onclick=()=>{simulated=false;refreshLab()};
  el('togglePreview').onclick=()=>{simulated=true;refreshLab()};
  el('strip').onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
    e.preventDefault();
    select(({ArrowLeft:selected-1,ArrowRight:selected+1,Home:0,End:faults.length-1})[e.key]);
    el('strip').children[selected].focus();
  };
  el('prev').onclick=()=>select(selected-1);
  el('next').onclick=()=>select(selected+1);
  el('reset').disabled=false;
  el('reset').setAttribute('aria-label','Reset faults');
  el('reset').onclick=()=>reset();
  reset(true);
}

function renderResult(run){
  const {data,when}=run;
  const blocked=data.status==='blocked';
  el('overlay').close();
  fail('');
  el('workspace').hidden=el('drillActions').hidden=true;
  el('result').hidden=false;
  el('story').hidden=true;
  el('result').classList.toggle('blocked',blocked);
  el('outcome').textContent=outcomes[data.status];
  el('stamp').textContent=new Date(when).toLocaleString()+' · '+data.pages.filter(p=>p.verified).length+'/'+data.pages.length+' verified';
  el('stamp').classList.toggle('blocked',blocked);
  selected=Math.max(0,run.faults.findIndex(f=>f!=='ok'));
  el('summary').textContent=data.summary;
  const affected=run.faults.flatMap((f,i)=>f==='ok'?[]:[number(i+1)+' · '+options[f]]);
  el('faultStory').hidden=affected.length<2;
  el('faultStory').replaceChildren(...affected.map(label=>{
    const part=document.createElement('span');
    part.textContent=label;
    return part;
  }));
  el('original').hidden=!data.beforePdf;
  if(data.beforePdf)el('original').href=asset(data.beforePdf);else el('original').removeAttribute('href');
  el('boxPanel').hidden=!(album.live && data.transport && !blocked && run===liveRun);
  if(!el('boxPanel').hidden){
    el('transfer').textContent='Fly Sprite  /  Box  ·  '+data.transport.listed+' checked  ·  '+data.transport.downloaded+' downloaded  ·  '+data.transport.skipped+' skipped';
    el('monitor').textContent='Private delivery · verified sample PDF and report only';
    el('saveBox').disabled=el('watchBox').disabled=false;
    el('saveBox').textContent='Save privately to Box';
    el('watchBox').textContent='Watch Box';
  }
  el('report').href=asset(data.report);
  el('download').hidden=blocked||!data.afterPdf;
  if(!el('download').hidden)el('download').href=asset(data.afterPdf);
  else el('download').removeAttribute('href');
  const tabs=el('pages');
  tabs.replaceChildren();
  el('strategy').textContent=data.strategy||'';
  const action=el('rescue');
  action.hidden=!data.requests?.length;
  action.onclick=()=>{
    const plan=data.requests.map(t=>t.action+' · '+t.reference+' · pages '+t.pages.join(', ')+'\nApproved SHA-256 '+t.sha256).join('\n\n');
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([plan],{type:'text/plain'}));
    link.download='afterlight-recovery-list.txt';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  const attempts=data.attempts||[];
  el('strategies').hidden=!data.strategy&&!attempts.length;
  el('attempts').replaceChildren(...attempts.map(a=>{
    const row=document.createElement('div'),bar=document.createElement('progress'),score=document.createElement('b');
    bar.max=a.total||1;
    bar.value=a.matches;
    bar.setAttribute('aria-label',a.label);
    score.textContent=a.matches+'/'+a.total;
    row.append(a.label,bar,score);
    return row;
  }));
  function inspect(index){
    const page=data.pages[index];
    Array.from(tabs.children).forEach((b,i)=>b.setAttribute('aria-pressed',index===i));
    el('before').src=asset(page.before);
    el('before').alt=page.title+' before recovery';
    el('post-label').textContent=page.verified?'Verified page':'Unverified page';
    el('after').hidden=!page.after;
    el('unavailable').hidden=!!page.after;
    if(page.after)el('after').src=asset(page.after);
    el('after').alt=page.title+' after recovery';
    el('decision').textContent=page.decision;
    el('source').textContent=page.source?'Source · '+page.source:'';
    el('pageTitle').textContent=number(index+1)+'  /  '+page.title;
    el('pageState').textContent=page.verified?(data.hold?'Page verified · Delivery on hold':'Page verified'):'Review required';
    el('pageState').classList.toggle('warning',!page.verified||!!data.hold);
    el('nextStep').textContent=page.nextStep||'';
    el('trace').replaceChildren(...(page.trace||[]).map(line=>{
      const li=document.createElement('li');
      li.textContent=line;
      return li;
    }));
    el('compareMode').hidden=!page.after;
    toggleComparison(!!page.after&&!el('wipe').hidden);
    el('reveal').value=50;
    el('reveal').oninput();
  }
  data.pages.forEach((page,i)=>{
    const b=document.createElement('button');
    b.onclick=()=>inspect(i);
    b.classList.toggle('failed',!page.verified);
    if(album?.photos[i]){
      const thumbnail=new Image();
      thumbnail.alt='';
      thumbnail.src=asset(album.photos[i].url);
      b.append(thumbnail);
    }
    b.title=page.title+' · '+(page.verified?'Verified':'Review required');
    b.append('Page '+number(i+1),icon(page.verified?'ok':'close'));
    tabs.append(b);
  });
  const unresolved=data.pages.findIndex(p=>!p.verified);
  toggleComparison(false);
  selected=unresolved>=0?unresolved:selected;
  inspect(selected);
  for(const name of ['events','notes']){
    el(name).replaceChildren(...(data[name]||[]).map(text=>{
      const li=document.createElement('li');li.textContent=text;return li;
    }));
  }
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
    el('result').animate([{opacity:.6,transform:'translateY(9px)'},{opacity:1,transform:'translateY(0)'}],{duration:280,easing:'ease-out'});
  }
  el('outcome').focus({preventScroll:true});
  window.scrollTo(0,0);
}

let liveRun=null,watchTimer,reviewText=null;
function clearReview(){
  reviewText=null;el('ack').hidden=true;el('reviewed').checked=false;
}
el('note').oninput=clearReview;
async function boxAction(kind){
  const target=liveRun;
  if(!target)return;
  const btn=el(kind==='watch'?'watchBox':'saveBox');
  btn.disabled=true;
  if(kind==='deliver'){clearTimeout(watchTimer);target.saving=true;}
  el('monitor').textContent=kind==='watch'?'Reading Box folder…':'Checking the PDF again and saving to Box…';
  try{
    const res=await request('/api/'+kind,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:target.data.id})});
    if(target!==liveRun)return;
    if(kind==='watch'){
      el('watchBox').textContent='Watching';
      const poll=async status=>{
        if(target!==liveRun||target.saving)return;
        el('monitor').textContent=status.message;
        if(status.active) watchTimer=setTimeout(()=>request('/api/watch').then(poll).catch(()=>{el('monitor').textContent='Check connection before continuing.'}),1800);
        else {el('watchBox').textContent='Watch ended';el('saveBox').disabled=true}
      };
      poll(res);
    }else{
      if(!res.verified)throw Error('Write unconfirmed');
      clearTimeout(watchTimer);
      el('watchBox').textContent='Monitor active';
      el('saveBox').textContent='Saved ✓';
      el('monitor').textContent='PDF and report verified in private Box storage.';
    }
  }catch(e){if(target===liveRun){target.saving=false;btn.disabled=false;el('monitor').textContent=e.message}}
}
el('saveBox').onclick=()=>boxAction('deliver');
el('watchBox').onclick=()=>boxAction('watch');
el('lab').onsubmit = async event=>{
  event.preventDefault();
  if(el('run').disabled)return;
  fail('');
  const input={faults:[...faults],note:el('note').value.trim()};
  if(el('reviewed').checked&&reviewText===input.note)input.reviewedNote=reviewText;
  clearTimeout(watchTimer);liveRun=null;
  const button=el('run').querySelector('span');
  button.textContent=el('status').textContent='Checking the album…';
  el('run').disabled=el('shuffle').disabled=el('reset').disabled=el('history').disabled=true;
  el('workspace').inert=true;
  el('quickRun').querySelector('span').textContent='Checking…';
  el('quickRun').disabled=true;
  el('scan').hidden=false;
  el('studio').disabled=true;
  try {
    const data = await request('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)});
    const run={data,when:Date.now(),faults:input.faults};
    liveRun=run;
    clearReview();
    if(data.notePolicy==='review'&&data.hold){reviewText=input.note;el('ack').hidden=false}
    renderResult(run);
    if(album.live)return;
    runs=[run,...runs].slice(0,12);
    try{localStorage.setItem(storageKey,JSON.stringify(runs))}catch{}
    el('status').textContent=outcomes[data.status];
  } catch(error) {
    fail('Recovery could not finish. '+error.message);
    el('status').textContent='';
  } finally{
    el('run').disabled=el('shuffle').disabled=el('reset').disabled=el('history').disabled=false;
    el('workspace').inert=false;
    el('quickRun').querySelector('span').textContent='Run recovery';
    el('quickRun').disabled=false;
    el('scan').hidden=true;
    el('studio').disabled=false;
    button.textContent='Run recovery';
  }
};
function toggleComparison(on){
  el('wipe').hidden=!on;
  el('comparison').classList.toggle('scrub',on);
  el('compareMode').textContent=on?'Side by side':'Slide to compare';
  el('compareMode').setAttribute('aria-pressed',on);
}
el('reveal').oninput=()=>{
  el('comparison').style.setProperty('--cut',el('reveal').value+'%');
  el('reveal').setAttribute('aria-valuetext',el('reveal').value+'% after recovery');
};
function revealAt(event){
  if(el('wipe').hidden)return;
  const rect=el('comparison').getBoundingClientRect();
  el('reveal').value=100*(event.clientX-rect.left)/rect.width;
  el('reveal').oninput();
}
el('comparison').onpointerdown=event=>{
  if(el('wipe').hidden)return;
  el('comparison').setPointerCapture(event.pointerId);
  revealAt(event);
};
el('comparison').onpointermove=event=>{
  if(el('comparison').hasPointerCapture(event.pointerId))revealAt(event);
};
el('compareMode').onclick=()=>{
  toggleComparison(el('wipe').hidden);
  if(!el('wipe').hidden)el('reveal').focus({preventScroll:true});
};
function modal(title, ...contents){
  el('heading').textContent=title;
  el('content').replaceChildren(...contents.map(item=>{
    if(typeof item!=='string')return item;
    const p=document.createElement('p');p.textContent=item;return p;
  }));
  el('overlay').setAttribute('aria-labelledby','heading');
  el('overlay').showModal();
}
el('history').onclick=()=>{
  const items=runs.map(run=>{
    const b=document.createElement('button');
    b.className='record';
    const text=document.createElement('span'),info=document.createElement('small');
    const faultList=run.faults.flatMap((key,i)=>key==='ok'?[]:[number(i+1)+' '+options[key]]);
    info.textContent=faultList.join(' · ')||'No faults';
    text.append(outcomes[run.data.status]+' · '+new Date(run.when).toLocaleString(),info);
    if(run.data.hold)info.textContent='Client hold · '+info.textContent;
    b.append(text,icon('right'));
    b.onclick=()=>{
      if(album&&album.photos.length===run.faults.length)faults=[...run.faults];
      el('note').value=run.data.hold?'Do not deliver. Review the hold with the client before releasing this album.':'';
      try {renderResult(run)} catch {modal('Report unavailable','This saved run is incomplete. Start another rehearsal.');}
    };
    return b;
  });
  if(!items.length)return modal('Run history','Your first recovery report will appear here.');
  const clear=document.createElement('button');
  clear.className='outline';
  clear.textContent='Clear history';
  clear.onclick=()=>{
    try{localStorage.removeItem(storageKey)}catch{}
    runs=[];
    el('overlay').close();
  fail('');
  };
  modal('Run history','This browser keeps the last 12 reports and fault settings. Original notes stay private. Reopening a held run restores a hold reminder. Files require the original server.',...items,clear);
};
el('guide').onclick=()=>modal('How it works',
 'Surprise me runs three random faults on copies. Your note stays in place. New drill repeats this with a fresh combination.',
 'Choose a page in the approved album. Select a fault, compare it with the approved frame, then change other pages to combine failures. Use the arrow keys on the filmstrip to browse.',
 'Run recovery to create a damaged export and look for matching photos in the sample archives. Client notes can highlight important pages. They cannot overrule the reference.',
 'Inspect the exported pages and the evidence. You can download the recovered PDF only if every page passes. Try “All copies lost” to see what happens when a photo cannot be verified.');
el('zoom').onclick=()=>{
 const img=new Image(), preview=el('photo');
 img.src=preview.src;
 img.alt=preview.alt;
 img.classList.toggle('bw',preview.classList.contains('bw'));
 img.style.transform=preview.style.transform;
 modal(img.alt,img);
};
el('close').onclick=()=>el('overlay').close();
el('retry').onclick=()=>{
  if(!album)return location.reload();
  edit();
  select(selected);
  el('strip').children[selected].focus({preventScroll:true});
  window.scrollTo(0,0);
};
el('studio').onclick=()=>album?edit():location.reload();
request('/api/album').then(setup).catch(error=>{
 el('title').textContent='Album unavailable';
 fail(error.message+' Select Studio to reload.');
});
