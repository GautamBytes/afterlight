(() => {
  const item = id => document.getElementById('trial-' + id);
  const tasks = [
    ['partial', 'Try the incomplete drive', '#studio'],
    ['retry', 'Restore using the vault', '#studio'],
    ['square', 'Request the square sample PDF', '#real-album']
  ];
  let start, times;
  function clear() {
    start = null;
    times = {};
    if (item('file').href) URL.revokeObjectURL(item('file').href);
    item('file').removeAttribute('href');
    item('panel').hidden = item('file').hidden = true;
    item('start').hidden = false;
    item('answer').value = item('ease').value = item('result').textContent = '';
    item('answer').disabled = item('ease').disabled = item('end').disabled = false;
  }
  function render() {
    item('progress').replaceChildren(...tasks.map(([id,label,href]) => {
      const row = document.createElement('li'), link = document.createElement('a');
      link.href = href;
      link.textContent = label + (id in times ? ' ✓' : ' ↗');
      row.append(link);
      return row;
    }));
  }
  function complete(task) {
    if (start == null || task in times) return;
    times[task] = Math.round(performance.now() - start);
    render();
  }
  item('start').onclick = () => {
    clear();
    item('panel').hidden = false;
    item('start').hidden = true;
    start = performance.now();
    render();
    item('progress').querySelector('a').focus();
  };
  item('cancel').onclick = clear;
  document.addEventListener('afterlight:checked', event => {
    const {mode, matched} = event.detail;
    if (mode === 'partial' && !matched || mode === 'retry' && matched) complete(mode);
  });
  document.getElementById('real-save').addEventListener('click', event => {
    const link = event.currentTarget;
    if (!link.hidden && link.href && document.getElementById('real-layout').value === 'square'
        && !document.getElementById('real-layout').disabled) complete('square');
  });
  item('end').onclick = () => {
    if (!item('answer').value || !item('ease').value) {
      item('result').textContent = 'Choose an answer and a rating. You can finish even if a task was difficult.';
      return;
    }
    const report = {version:1,elapsedMs:Math.round(performance.now()-start),completedAtMs:times,
      decision:item('answer').value,ease:Number(item('ease').value)};
    start = null;
    item('end').disabled = item('answer').disabled = item('ease').disabled = true;
    item('result').textContent = Object.keys(times).length + '/3 actions completed. The incomplete drive has only two originals, so delivery must wait.';
    item('file').href = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
    item('file').hidden = false;
  };
})();
