'use strict';
const el=id=>document.getElementById(id);
const expectedPDF='81dfbdb66cc0d9172ed0e31f2d0c0a649657ddc0f34adf17901d4452262f00cf';
const originals=album.map(row=>Uint8Array.from(atob(row.data),c=>c.charCodeAt(0)));
const source=album.map(row=>'data:image/jpeg;base64,'+row.data);
const faultText={
  missing:['Their portrait ','is missing.','The approved portrait is still in the preview. Switch to Damaged to see what’s missing, then choose a backup to search.'],
  swap:['Right filename. ','Wrong photo.','A copy of the tablescape replaced the portrait. The filenames still look right. Check the actual files.'],
  tamper:['Same portrait. ','One byte off.','A single byte changed in the working JPEG. It can look identical and still fail the exact approval check.']
};
const archiveText={
  retry:'The drive lists the portrait. If its bytes fail, search a second archive.',
  full:'The drive holds all three originals under new names.',
  partial:'Only the table and flowers survived on this drive.',
  none:'Choose files below. Recovery will use only your selections and the working set.'
};
let stage='approved', index=1, revision=0, changedURL, matched=false;
const sha=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
function damage(){
  const copy=originals.slice();
  if(el('fault').value==='missing')copy[1]=null;
  if(el('fault').value==='swap')copy[1]=copy[0];
  if(el('fault').value==='tamper'){
    copy[1]=copy[1].slice();
    copy[1][15]^=1; // JFIF density metadata, leaving compressed pixels intact.
  }
  return copy;
}
function headline(a,b){
  const emphasis=document.createElement('em');
  emphasis.textContent=b;
  el('verdict').replaceChildren(a,document.createElement('br'),emphasis);
}
function show(next=stage,frame=index){
  index=frame;stage=next;
  for(const id of ['approved','before','after'])el(id).setAttribute('aria-pressed',String(id===stage));
  const photos=source.slice();
  if(stage==='before')photos[1]=el('fault').value==='missing'?null:el('fault').value==='swap'?source[0]:changedURL;
  const photo=photos[index];
  el('image').hidden=!photo;
  el('void').hidden=!!photo;
  el('image').src=photo||source[1];
  el('image').alt=stage==='before'&&index===1?'Damaged working portrait':album[index].label;
  el('name').textContent=album[index].label;
  el('number').textContent='0'+(index+1)+' / 03';
  el('front').src=photos[(index+1)%3]||source[0];
  el('back').src=photos[(index+2)%3]||source[2];
  [...el('frames').children].forEach((button,i)=>{
    button.firstChild.hidden=!photos[i];
    button.firstChild.src=photos[i]||source[i];
    button.lastChild.textContent='0'+(i+1)+(stage==='before'&&i===1?' ×':stage==='after'?' ✓':'');
    button.setAttribute('aria-pressed',String(i===index));
  });
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)document.querySelector('figure').animate([{transform:'translateY(6px) rotate(-2deg)'},{transform:'rotate(-3deg)'}],{duration:245});
}
function invalidate(){
  revision++;matched=false;
  if(changedURL)URL.revokeObjectURL(changedURL);
  if(el('fault').value==='tamper')changedURL=URL.createObjectURL(new Blob([damage()[1]],{type:'image/jpeg'}));
  if(el('download').href)URL.revokeObjectURL(el('download').href);
  el('download').removeAttribute('href');
  el('pdf').value='';
  el('download').hidden=el('pickPdf').hidden=el('explain').hidden=el('after').disabled=true;
  el('pdfState').textContent='';
  el('run').disabled=false;
  el('run').firstChild.textContent='Run recovery ';
  const hint=document.createElement('li');hint.textContent='Run recovery to compare the three file fingerprints.';el('trace').replaceChildren(hint);
  const [a,b,lead]=faultText[el('fault').value];
  headline(a,b);
  el('story').textContent=lead;
  el('description').textContent=archiveText[el('archive').value];
  el('fileStatus').textContent='';
}
function reset(){
  el('fault').value='missing';el('archive').value='full';el('files').value='';
  el('log').open=el('add').open=false;
  invalidate();show('approved',1);
}
async function checkProof(blob,rev){
  if(blob.size!==3757912||await sha(await blob.arrayBuffer())!==expectedPDF)throw Error('Unrecognized PDF. Select the exact recorded album.');
  if(rev!==revision||!matched)return;
  el('download').href=URL.createObjectURL(blob);
  el('download').hidden=false;
  el('pickPdf').hidden=true;
  el('pdfState').textContent='Recorded cloud PDF verified against its saved fingerprint.';
}
function unlockError(e,rev){
  if(rev!==revision)return;
  el('pdfState').textContent=e.message+' PDF remains locked.';
  el('pickPdf').hidden=false;
}
async function run(){
  invalidate();
  const rev=revision,mode=el('archive').value,log=[];
  el('run').disabled=true;
  el('run').firstChild.textContent='Checking files… ';
  el('explain').hidden=false;
  el('score').textContent='Comparing files to the signed-off selection…';
  el('reason').textContent='';
  try{
    if(!window.crypto?.subtle)throw Error('Open over HTTPS or localhost to use verification.');
    const work=damage();
    const recovered=await Promise.all(work.map(async(bytes,i)=>{
      const key=bytes?await sha(bytes):'';
      const ok=key===album[i].sha256;
      return {ok,key};
    }));
    recovered.forEach(({ok,key},i)=>log.push(album[i].file+' · '+(ok?'Verified working file':key?'Fingerprint mismatch':'Missing from working set')));
    const files=mode==='none'?Array.from(el('files').files):[];
    if(files.length>32||files.some(f=>f.size>12582912))throw Error('Use up to 32 photos, each under 12 MiB.');
    const candidates=files.map(f=>({name:f.name,load:()=>f.arrayBuffer()}));
    for(const i of mode==='full'?[2,1,0]:mode==='partial'?[2,0]:[])candidates.push({name:'Drive / IMG_47'+i+'.jpg',load:()=>originals[i]});
    if(mode==='retry'){
      const broken=originals[1].slice();broken[15]^=1;
      candidates.push({name:'Drive / portrait.jpg',load:()=>broken},{name:'Vault / IMG_714.jpg',load:()=>originals[1]});
    }
    let visits=0;
    for(const candidate of candidates){
      if(rev!==revision)return;
      if(mode==='retry'&&visits===1)log.push('Drive copy failed verification. Searching the vault for the missing portrait.');
      const key=await sha(await candidate.load());visits++;
      const target=album.findIndex((row,i)=>row.sha256===key&&!recovered[i].ok);
      log.push(candidate.name+' · '+key.slice(0,12)+' · '+(target<0?'No missing frame matches':'Restored '+album[target].label));
      if(target>=0)recovered[target]={ok:true,key};
      if(recovered.every(r=>r.ok))break;
    }
    if(rev!==revision)return;
    matched=recovered.every(r=>r.ok);
    document.dispatchEvent(new CustomEvent('afterlight:checked',{detail:{mode,matched}}));
    const n=recovered.filter(r=>r.ok).length;
    el('score').textContent=n+'/3 verified · '+visits+' of '+candidates.length+' candidates checked';
    el('after').disabled=!matched;
    el('trace').replaceChildren(...log.map(text=>{const row=document.createElement('li');row.textContent=text;return row}));
    if(matched){
      headline('The portrait ','is back.');
      el('story').textContent='All three approved originals are accounted for. Compare the damaged frame with the restored one.';
      el('reason').textContent='Search stopped once all three files matched. The portrait came from '+log.at(-1).split(' · ')[0]+'.';
      if(mode==='retry')el('reason').textContent='The drive copy differed by one byte. The vault contained the exact approved original under another name.';
      show('after',1);
      if(location.protocol==='file:'){
        try{
          if(!window.recordedProof){
            await new Promise((resolve,reject)=>{
              const script=document.createElement('script');
              script.src='offline-proof.js';script.onload=resolve;
              script.onerror=()=>reject(Error('Offline proof unavailable.'));
              document.head.append(script);
            });
          }
          const bytes=Uint8Array.from(atob(window.recordedProof),x=>x.charCodeAt(0));
          await checkProof(new Blob([bytes],{type:'application/pdf'}),rev);
        }catch(e){unlockError(e,rev)}
      }
      else try{
        const res=await fetch('media/album.pdf',{credentials:'omit',redirect:'error',cache:'no-store'});
        if(!res.ok)throw Error('Recorded PDF unavailable.');
        await checkProof(await res.blob(),rev);
      }catch(e){unlockError(e,rev)}
    }else{
      headline('Delivery ','blocked.');
      el('story').textContent='One approved original is still missing. The couple’s album stays locked.';
      el('reason').textContent='Try the backup drive or supply the exact approved portrait below.';
      show('before',1);
    }
  }catch(e){if(rev===revision){el('score').textContent='Verification paused';el('reason').textContent=e.message}}
  finally{if(rev===revision){el('run').disabled=false;el('run').firstChild.textContent='Run again ';if(innerWidth<=760)el('verdict').scrollIntoView({block:'start'})}}
}
album.forEach((row,i)=>{
  const b=document.createElement('button'),im=new Image(),num=document.createElement('span');
  im.alt='';b.setAttribute('aria-label','Page '+(i+1)+' · '+row.label);
  b.append(im,num);b.onclick=()=>show(stage,i);el('frames').append(b);
});
for(const key of ['approved','before','after'])el(key).onclick=()=>show(key);
el('fault').onchange=()=>{invalidate();show('before',1)};
el('archive').onchange=()=>{invalidate();show('before',1);el('add').open=el('archive').value==='none'};
el('files').onchange=()=>{
  el('archive').value='none';
  invalidate();show('before',1);
  el('fileStatus').textContent='Only your selected files will be searched. Run recovery to check.';
};
el('sample').href=source[1];
el('pdf').onchange=()=>{
 const rev=revision,file=el('pdf').files[0];
 if(file&&matched)checkProof(file,rev).catch(e=>unlockError(e,rev));
};
el('run').onclick=run;el('reset').onclick=reset;

document.querySelector('video').poster=source[1];
reset();

const collection = [1, 2, 0];
let position = 0;
function turnPage(step) {
  position = (position + step + collection.length) % collection.length;
  const page = collection[position];
  el('coverPhoto').src = source[page];
  el('coverPhoto').alt = album[page].label;
  el('scene').textContent = '0' + (position + 1) + ' / 03   ·   ' + album[page].label;
  if (step && !matchMedia('(prefers-reduced-motion: reduce)').matches)
    el('coverPhoto').animate([{opacity: .5}, {opacity: 1}], {duration: 380});
}
el('previous').onclick = () => turnPage(-1);
el('next').onclick = () => turnPage(1);
document.querySelectorAll('[data-shot]').forEach(img => img.src = source[img.dataset.shot]);
turnPage(0);

const menu = el('menu');
function setMenu(open) {
  menu.setAttribute('aria-expanded', String(open));
}
menu.onclick = () => setMenu(menu.getAttribute('aria-expanded') !== 'true');
document.addEventListener('click', event => {
  if (!menu.contains(event.target)) setMenu(false);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    setMenu(false);
    menu.focus();
  }
});
document.querySelector('header').addEventListener('focusout', event => {
  if (!event.currentTarget.contains(event.relatedTarget)) setMenu(false);
});
