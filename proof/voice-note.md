# A voice note is a draft

The local studio has an optional [Deepgram recorded-audio](https://developers.deepgram.com/docs/pre-recorded-audio) input. The public page and the private Box desk do not send recordings. Deepgram has **not** been tested live and is **not** a second verified Fly connector.

## Keep it off at zero cost

Leave `AFTERLIGHT_DEEPGRAM` unset. The ordinary typed client note still works. Opening the voice panel, picking a file and reading the setup instructions do not call the provider. Live transcription may be billed to a Deepgram account.

## If you already have permission and a suitable account

Supply `DEEPGRAM_API_KEY` from your secret manager to the local server process only. Enable `AFTERLIGHT_DEEPGRAM=1` for that process. Run the local studio without the Box or desk flags, then open Voice note below Client note. The browser gets only the enabled flag.

Choose an authorized English mono WAV recording, 16-bit PCM at 8 to 48 kHz, no more than 20 seconds or 2 MiB. Confirm permission for this clip and press **Transcribe once**. The server validates the WAV, repacks only the audio samples and sends the recording over HTTPS to Deepgram Nova-3. Deepgram processes the recording under your account terms. The local adapter writes no audio files.

Check the draft against the recording before appending it. A missing “not” can reverse an instruction. Appending preserves existing text and clears any prior review. Recovery still requires a separate action. The normal note rules apply, including holds, and downstream run history may retain derived decisions. Never treat speech recognition as client approval.

## Verification

Run `.venv/bin/python -m unittest discover -s tests -p 'test_voice_note.py' -v` from the project root. Four loopback HTTP tests use a simulated provider response. They cover missing consent, disabled configuration, invalid or truncated recordings, metadata removal, rejected provider responses and a hold instruction. Local Chrome checks at 390 and 1360 pixels also verified the consent control, separate review and append, preservation of typed instructions and unchecked approval. No audio or credentials were sent to Deepgram during verification.
