'use strict';
(async () => {
  const box = document.getElementById('voice-note');
  const note = document.getElementById('note');
  if (!box || !note) return;
  box.innerHTML = `
    <details style="margin:12px 0 0;padding:10px 0;font-size:14px">
      <summary style="cursor:pointer">Voice note · Deepgram</summary>
      <p role="status">Deepgram is off. Type the client note above.</p>
      <div hidden>
        <label>English voice note · Mono 16-bit WAV, up to 20 seconds and 2 MiB
          <input type="file" accept=".wav,audio/wav" style="display:block;max-width:100%;margin:10px 0">
        </label>
        <label><input type="checkbox"> I have permission to send this clip to Deepgram for transcription. Usage may be billed.</label>
        <button type="button" class="outline" disabled style="margin:10px 0">Transcribe once</button>
      </div>
      <section hidden>
        <label>Check every word against the original, especially any hold or change request.
          <textarea rows="3" maxlength="300"></textarea>
        </label>
        <button type="button" class="outline">Append reviewed draft</button>
      </section>
    </details>`;
  const status = box.querySelector('p');
  try {
    const response = await fetch('/api/voice-note');
    if (!response.ok || !(await response.json()).enabled) return;
  } catch { return; }

  const [file, consent] = box.querySelectorAll('input');
  const [send, append] = box.querySelectorAll('button');
  const review = box.querySelector('section');
  const draft = box.querySelector('textarea');
  box.querySelector('div').hidden = false;
  status.textContent = 'Choose an authorized recording. Nothing leaves this computer until you click Transcribe once.';
  file.onchange = () => {
    consent.checked = false;
    send.disabled = true;
    draft.value = '';
    review.hidden = true;
    status.textContent = 'Check the selected clip before sending.';
  };
  consent.onchange = () => { send.disabled = !consent.checked || !file.files.length; };
  send.onclick = async () => {
    const clip = file.files[0];
    if (!clip || !consent.checked) return;
    consent.checked = false;
    send.disabled = true;
    if (!clip.size || clip.size > 2097152) {
      status.textContent = 'Choose a nonempty WAV no larger than 2 MiB.';
      return;
    }
    file.disabled = consent.disabled = true;
    review.hidden = true;
    status.textContent = 'Transcribing…';
    try {
      const response = await fetch('/api/voice-note', {
        method: 'POST', body: clip, redirect: 'error',
        headers: {'Content-Type':'audio/wav', 'X-Afterlight-Consent':'transcribe-once'}
      });
      const data = await response.json();
      if (!response.ok) {
        status.textContent = data.error;
        return;
      }
      draft.value = data.draft;
      review.hidden = false;
      status.textContent = 'Review the draft below. Your client note is unchanged.';
      draft.focus();
    } catch {
      status.textContent = 'Unable to confirm transcription. Your client note is unchanged.';
    } finally {
      file.disabled = consent.disabled = false;
      file.value = '';
    }
  };
  append.onclick = () => {
    const text = draft.value.trim();
    const combined = [note.value.trim(), text].filter(Boolean).join(' ');
    if (!text || combined.length > note.maxLength) {
      status.textContent = 'Use a nonempty draft and keep the combined note within 300 characters.';
      return;
    }
    note.value = combined;
    note.dispatchEvent(new Event('input', {bubbles:true}));
    review.hidden = true;
    draft.value = '';
    status.textContent = 'Draft appended. Check the combined note before running recovery.';
    note.focus();
  };
})();
