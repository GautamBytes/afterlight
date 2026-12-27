(() => {
  const field = id => document.getElementById('real-' + id);
  const layouts = {portrait:[960,1240,1], square:[1080,1080,1], pair:[1536,960,2]};
  const placeholder = field('preview').firstElementChild;
  const encoder = new TextEncoder();
  let generation = 0, reference = null, sample = false;

  function announce(title, detail) {
    field('status').textContent = title;
    field('detail').textContent = detail;
  }

  function unlink(link) {
    if (link.href) URL.revokeObjectURL(link.href);
    link.removeAttribute('href');
    link.hidden = true;
  }

  function reset(all = false) {
    generation++;
    unlink(field('save'));
    field('preview').replaceChildren(...(all ? [placeholder] : []));
    field('trail').replaceChildren();
    field('log').hidden = true;
    if (!all) return;
    unlink(field('reference'));
    reference = null;
    sample = false;
    field('work').value = field('backup').value = '';
    field('layout').disabled = false;
    field('sources').hidden = true;
  }

  async function perform(action, all = false) {
    reset(all);
    const token = generation;
    try {
      if (!window.crypto?.subtle) throw Error('Use HTTPS or localhost for fingerprint checks.');
      await action(token);
    } catch (error) {
      if (token !== generation) return;
      reset(all);
      announce('Proof locked', error.message);
    }
  }

  function checked(file) {
    if (!file.size || file.size > 12*1024*1024) throw Error('Choose nonempty photos up to 12 MiB each.');
    return file;
  }

  async function decode(file) {
    const head = new Uint8Array(await file.slice(0,3).arrayBuffer());
    if (head[0] !== 255 || head[1] !== 216 || head[2] !== 255) throw Error('Only JPEG photos are supported.');
    const image = await createImageBitmap(file);
    if (image.width * image.height > 24000000) {
      image.close();
      throw Error('This photograph exceeds 24 megapixels.');
    }
    return image;
  }

  async function seal(layout, hashes) {
    const data = {format:'afterlight-browser-v1',layout,hashes};
    return {...data, checksum:await sha(encoder.encode(JSON.stringify(data)))};
  }

  async function approve(files, layout) {
    if (!files.length || files.length > 12) throw Error('Select 1 to 12 JPEGs.');
    const hashes = [];
    for (const file of files) {
      (await decode(checked(file))).close();
      hashes.push(await sha(await file.arrayBuffer()));
    }
    return seal(layout, hashes);
  }

  function openReference(data, demo = false) {
    field('preview').replaceChildren();
    reference = data;
    sample = demo;
    field('layout').value = data.layout;
    field('layout').disabled = !demo;
    field('sources').hidden = demo;
    field('originals').value = field('open').value = '';
    field('own').open = false;
    const link = field('reference');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));
    link.hidden = false;
    announce(data.hashes.length + ' photos approved', 'Select your working files or backups. Clear the workspace to approve a different layout.');
  }

  // Each PDF page embeds exactly the raster shown in the corresponding preview.
  function pdf(pages) {
    const parts = [], offsets = [0];
    let size = 0;
    function write(value) {
      const bytes = typeof value === 'string' ? encoder.encode(value) : value;
      parts.push(bytes);
      size += bytes.length;
    }
    function object(body, stream) {
      offsets.push(size);
      write(offsets.length-1 + ' 0 obj\n<< ' + body);
      if (stream) {
        write(' /Length ' + stream.length + ' >>\nstream\n');
        write(stream);
        write('\nendstream');
      } else write(' >>');
      write('\nendobj\n');
    }
    write('%PDF-1.4\n%\xFF\xFF\xFF\xFF\n');
    object('/Type /Catalog /Pages 2 0 R');
    object('/Type /Pages /Count ' + pages.length + ' /Kids [' + pages.map((_,i)=>(3+3*i)+' 0 R').join(' ') + ']');
    for (const {width,height,bytes} of pages) {
      const id = offsets.length, w = width/2, h = height/2;
      object(`/Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Resources << /XObject << /Frame ${id+1} 0 R >> >> /Contents ${id+2} 0 R`);
      object(`/Type /XObject /Subtype /Image /Width ${width} /Height ${height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode`,bytes);
      object('',encoder.encode(`q ${w} 0 0 ${h} 0 0 cm /Frame Do Q`));
    }
    const xref = size;
    write(`xref\n0 ${offsets.length}\n0000000000 65535 f \n`);
    for (const off of offsets.slice(1)) write(String(off).padStart(10,'0') + ' 00000 n \n');
    write(`trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
    return new Blob(parts,{type:'application/pdf'});
  }

  async function compose(files, layout, number) {
    const [width,height] = layouts[layout];
    const page = document.createElement('canvas');
    page.width = width;
    page.height = height;
    page.setAttribute('aria-label','Proof page ' + number);
    const c = page.getContext('2d');
    c.fillStyle = '#fffaf1';
    c.fillRect(0,0,width,height);
    const slot = (width-72)/files.length;
    for (const [i,file] of files.entries()) {
      const im = await decode(file);
      const scale = Math.min((slot-16)/im.width,(height-148)/im.height);
      const w = im.width*scale, h = im.height*scale;
      c.drawImage(im,36+slot*i+(slot-w)/2,(height-h)/2,w,h);
      im.close();
    }
    c.fillStyle = '#482134';
    c.font = 'italic 34px Georgia, serif';
    c.fillText('Afterlight',44,49);
    c.font = '20px sans-serif';
    c.fillText('ALBUM PROOF   /   ' + String(number).padStart(2,'0'),44,height-31);
    // Chrome may defer toBlob for seconds while scrolling. These proofs are bounded to 1.5 MP per page.
    const prefix = 'data:image/jpeg;base64,';
    const image = page.toDataURL('image/jpeg',.93);
    if (!image.startsWith(prefix)) throw Error('This browser could not encode a proof page.');
    const encoded = image.slice(prefix.length);
    const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(encoded)
      : Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
    return {width,height,bytes,page};
  }

  async function recover(token, work, backups) {
    const {hashes,layout} = reference;
    const wanted = new Set(hashes), found = new Map();
    if (work.length + backups.length > 48) throw Error('Select up to 48 working and backup files combined.');
    let count = 0;
    announce('Matching originals…','Checking working files first, then backups.');
    for (const [source,files] of [['Working',work],['Backup',backups]]) {
      for (const file of files) {
        if (token !== generation || !wanted.size) break;
        const key = await sha(await checked(file).arrayBuffer());
        count++;
        if (wanted.delete(key)) found.set(key,{file,source});
      }
    }
    if (token !== generation) return;
    const missing = [];
    const rows = hashes.map((key,i)=>{
      const row = document.createElement('li'), match = found.get(key);
      if (!match) missing.push(i+1);
      row.textContent = match ? match.source + ' · ' + match.file.name : 'Missing original';
      return row;
    });
    field('trail').replaceChildren(...rows);
    field('log').hidden = false;
    if (missing.length) {
      field('preview').replaceChildren();
      announce('Proof locked','Missing photo positions ' + missing.join(', ') + '. Choose another backup to continue.');
      return;
    }
    const pages = [], perPage = layouts[layout][2];
    for (let i=0; i<hashes.length; i+=perPage) {
      const files = hashes.slice(i,i+perPage).map(key=>found.get(key).file);
      pages.push(await compose(files,layout,pages.length+1));
      if (token !== generation) return;
    }
    const link = field('save');
    link.href = URL.createObjectURL(pdf(pages));
    link.hidden = false;
    field('preview').replaceChildren(...pages.map(item=>item.page));
    announce(hashes.length+'/'+hashes.length+' originals matched',count+' files checked · '+pages.length+' PDF '+(pages.length===1?'page':'pages')+'. Review before downloading.');
  }

  function demo() {
    const layout = field('layout').value;
    perform(async token=>{
      sample = true;
      announce("Building sample…","You can change the layout while the photos load.");
      const files = originals.map((bytes,i)=>new File([bytes],['table.jpg','renamed-714.jpg','flowers.jpg'][i],{type:'image/jpeg'}));
      const data = await approve(files,layout);
      if (token !== generation) return;
      openReference(data,true);
      await recover(token,[files[2],files[0]],[files[1]]);
    },true);
  }
  field('demo').onclick = demo;
  function previewOrder() {
    const files = sortedFiles();
    if (!files.length) return;
    const order = document.createElement('ol');
    for (const file of files.slice(0,12)) {
      const row = document.createElement('li');
      row.textContent = file.name;
      order.append(row);
    }
    field('preview').replaceChildren(order);
    announce('Review the selection', files.length > 12 ? 'Choose at most 12 photos.' : 'Choose a layout, then approve these photos in filename order.');
  }
  function sortedFiles() {
    return Array.from(field('originals').files).sort((a,b)=>a.name.localeCompare(b.name,'en',{numeric:true}));
  }
  field('layout').onchange = () => {
    if (sample) return demo();
    reset(true);
    previewOrder();
  };
  field('originals').onchange = () => {
    reset(true);
    field('open').value = '';
    announce('Choose your photos','Select the approved originals or open a saved reference.');
    previewOrder();
  };
  field('create').onclick = () => perform(async token=>{
    const files = sortedFiles();
    const data = await approve(files,field('layout').value);
    if (token === generation) openReference(data);
  },true);
  field('open').onchange = () => perform(async token=>{
    const file = field('open').files[0];
    if (!file || file.size > 8192) throw Error('Choose an Afterlight browser reference.');
    const input = JSON.parse(await file.text());
    const {layout,hashes} = input;
    if (input.format!=='afterlight-browser-v1' || typeof layout!=='string' || !Object.hasOwn(layouts,layout)
        || !Array.isArray(hashes) || !hashes.length || hashes.length>12
        || !hashes.every(h=>typeof h==='string' && /^[a-f0-9]{64}$/.test(h)))
      throw Error('Invalid browser reference.');
    const data = await seal(layout,hashes);
    if (input.checksum !== data.checksum) throw Error('The reference changed. Choose the trusted original.');
    if (token === generation) openReference(data);
  },true);
  field('work').onchange = field('backup').onchange = () => perform(token=>
    recover(token,Array.from(field('work').files),Array.from(field('backup').files)));
  field('clear').onclick = () => {
    reset(true);
    field('originals').value = field('open').value = '';
    announce('Workspace cleared','Choose an album or open a trusted reference.');
  };
})();
