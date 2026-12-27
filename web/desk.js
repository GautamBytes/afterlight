const get = id => document.getElementById(id);
const titles = {
  idle: 'Waiting for an album',
  checking: 'Checking the archive',
  blocked: 'Delivery blocked',
  queued: 'Ready for approval',
  saved: 'Saved to Box',
  expired: 'Watch ended',
  error: 'Check interrupted'
};
let state = {phase:'idle',pages:[]};
let record = null, reviewedText = null, selected = 0, busy = false;
let changed = false, connected = false, epoch = 0, lastPages = '', lastEvents = '';

function message(error=''){
  get('error').textContent=error;
  get('error').hidden=!error;
}
function safeURL(path){
  if(typeof path!=='string'||!path) return null;
  try {
    const url = new URL(path,location.href);
    if(url.origin===location.origin && !url.username && !url.password && ['http:','https:'].includes(url.protocol)) return url.href;
  } catch {}
  return null;
}
function clearReview(){
  reviewedText=null;
  get('reviewed').checked=false;
  get('review').hidden=true;
}
function controls(){
  const canSave=connected && !changed && state.phase==='queued' && state.run && state.total>0 && state.matched===state.total && state.pages.length===state.total && state.pages.every(p=>p.verified===true) && state.notePolicy!=='hold';
  get('save').disabled=busy||!canSave;
  get('start').disabled=busy||!connected||!record||(!get('review').hidden&&!get('reviewed').checked);
  get('stop').hidden=!state.active;
  get('stop').disabled=busy;
  for(const id of ['manifest','note','reviewed'])get(id).disabled=busy;
}
function choose(index){
  const pages=state.pages;
  selected=Math.max(0,Math.min(index,pages.length-1));
  const p=pages[selected];
  const src=safeURL(p?.after)||safeURL(p?.before);
  const image=get('image');
  image.hidden=!src;
  get('empty').hidden=!!src;
  if(src){
    image.alt=p.title||'Page '+(selected+1);
    if(image.src!==src)image.src=src;
  }else{
    image.removeAttribute('src');
    get('emptyTitle').textContent=p?'Frame unavailable':state.phase==='idle'?'Waiting for a reference':'Awaiting verified pages';
    get('emptyHint').textContent=p?'Check the archive for the approved original.':'Page previews will appear here.';
  }
  get('title').textContent=p?.title||'Contact sheet';
  get('page').textContent=p?(p.verified?'Verified':'Check')+' · '+(selected+1)+' / '+pages.length:'';
  get('decision').textContent=p?.decision||'No proof yet. You decide when to save.';
  Array.from(get('strip').children).forEach((b,i)=>b.setAttribute('aria-pressed',String(selected===i)));
}
get('image').onerror=()=>{
  get('image').hidden=true;
  get('empty').hidden=false;
  get('emptyTitle').textContent='Preview unavailable';
  get('emptyHint').textContent='Check your connection or open the PDF.';
};
function draw(data){
  if(!Object.hasOwn(titles,data.phase))throw Error('Unrecognized archive state. Reconnect to the Sprite.');
  state={...data,pages:Array.isArray(data.pages)?data.pages:[]};
  connected=true;
  const saved=state.phase==='saved'&&state.receipt?.verified===true;
  document.body.dataset.phase=state.phase;
  document.body.dataset.live=String(Boolean(state.active));
  get('signal').textContent=state.active?'Watching Box':'Watch inactive';
  get('phase').textContent=state.phase==='saved'&&!saved?'Save unconfirmed':titles[state.phase];
  get('message').textContent=state.message||'Choose an approved reference to start.';
  get('matched').textContent=state.total?state.matched+'/'+state.total:'–';
  get('downloaded').textContent=state.downloaded??'–';
  get('checks').textContent=state.checks??'–';
  get('budget').textContent=state.active&&state.remaining!=null?state.remaining+' left':'';
  get('explanation').hidden=!state.explanation;
  get('explanation').textContent=state.explanation||'';
  get('footnote').textContent=saved?'The PDF and report were verified in private Box storage.':changed?'Start a new watch to apply the edited reference or note.':'Your approval saves the verified PDF and report to the private delivery folder.';
  const pdf=safeURL(state.pdf);
  get('pdf').hidden=!pdf||changed||!(state.phase==='queued'||saved);
  if(!get('pdf').hidden)get('pdf').href=pdf;
  else get('pdf').removeAttribute('href');
  const key=JSON.stringify([state.run,state.pages]);
  if(lastPages!==key){
    lastPages=key;
    const strip=get('strip');
    strip.replaceChildren();
    state.pages.forEach((p,i)=>{
      const b=document.createElement('button');
      const label=document.createElement('span');
      b.type='button';
      b.setAttribute('aria-label','Page '+(i+1)+' '+(p.title||'')+(p.verified?' verified':' incomplete'));
      b.classList.toggle('missing',!p.verified);
      const url=safeURL(p.after)||safeURL(p.before);
      if(url){
        const thumb=new Image();
        thumb.alt='';
        thumb.src=url;
        b.append(thumb);
      }
      label.textContent=(p.verified?'':'! ')+String(i+1).padStart(2,'0');
      b.append(label);
      b.onclick=()=>choose(i);
      strip.append(b);
    });
    choose(state.pages.findIndex(p=>!p.verified));
  }
  const events=state.events||[];
  if(lastEvents!==JSON.stringify(events)){
    lastEvents=JSON.stringify(events);
    const list=get('events');
    list.replaceChildren(...events.map(item=>{
      const li=document.createElement('li');
      li.textContent=String(item);
      return li;
    }));
    list.scrollTop=list.scrollHeight;
  }
  controls();
}
async function api(path='',body){
  const opts=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{};
  const response=await fetch('/api/desk'+path,{...opts,cache:'no-store',signal:AbortSignal.timeout(body?115000:30000)});
  if(!response.headers.get('content-type')?.includes('application/json'))throw Error('Cannot reach the Sprite. Check the private tunnel.');
  const data=await response.json();
  if(!response.ok||data.error)throw Error(data.error||'Archive watch unavailable. Open the studio on your private Sprite.');
  return data;
}
let fetching=false;
async function refresh(){
  if(busy||fetching)return;
  const token=epoch;
  fetching=true;
  try{
    const data=await api();
    if(token===epoch){
      if(!connected)message();
      draw(data);
    }
  }catch(e){
    if(token===epoch){
      connected=false;
      get('signal').textContent='Disconnected';
      document.body.dataset.live='false';
      get('phase').textContent='Status unavailable';
      get('message').textContent='Last known results may be out of date.';
      message(e.message);
      controls();
    }
  }finally{fetching=false}
}
async function submit(path,body,button,label){
  if(busy||button.disabled)return;
  ++epoch;
  busy=true;
  controls();
  message();
  const text=button.textContent;
  button.textContent=label;
  try{
    const data=await api(path,body);
    if(path==='/start'){
      changed=false;
      clearReview();
      if(data.notePolicy==='review'&&data.phase==='blocked'){
        reviewedText=body.note;
        get('review').hidden=false;
      }
    }
    draw(data);
    if(innerWidth<681)(get('review').hidden?get('phase'):get('review')).scrollIntoView({block:'center'});
  }catch(e){
    message(e.message);
  }finally{
    busy=false;
    button.textContent=text;
    controls();
  }
}
function edit(){
  changed=true;
  get('pdf').hidden=true;
  get('footnote').textContent='Start a new watch to apply changes.';
  clearReview();
  controls();
}
get('manifest').onchange=async()=>{
  const file=get('manifest').files[0];
  record=null;
  edit();
  message();
  get('file').textContent=file?.name||'Choose approval JSON';
  if(!file)return;
  try{
    if(file.size>256*1024)throw Error();
    const rows=JSON.parse(await file.text());
    if(!Array.isArray(rows)||!rows.length||rows.some(row=>!row||typeof row!=='object'))throw Error();
    if(get('manifest').files[0]!==file)return;
    record=rows;
    get('file').textContent=file.name+' · '+rows.length+' pages';
  }catch{message('Choose a valid Afterlight JSON reference under 256 KiB.')}
  controls();
};
get('note').oninput=edit;
get('reviewed').onchange=controls;
get('setup').onsubmit=e=>{
  e.preventDefault();
  const note=get('note').value;
  const reviewedNote=get('reviewed').checked&&note===reviewedText?note:null;
  submit('/start',{record,note,reviewedNote},get('start'),'Checking Box…');
};
get('save').onclick=()=>submit('/save',{id:state.run},get('save'),'Saving to Box…');
get('stop').onclick=()=>submit('/stop',{},get('stop'),'Stopping…');
refresh();
setInterval(refresh,3000);
