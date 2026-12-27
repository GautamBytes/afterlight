# A voice note is a draft

The standalone studio has an optional [Deepgram recorded-audio](https://developers.deepgram.com/docs/pre-recorded-audio) input. The public page and the private Box desk do not send recordings. On 27 December 2026, Afterlight used the Fly Sprites Deepgram connector for real transcription in a private test. The Box recovery run was separate.

## Live verification

The test used the [synthetic sample](../voice/cut3/02.wav), resampled to 16 kHz mono PCM with FFmpeg. The browser uploaded the 7.04-second WAV to the private studio after the consent check. The Fly gateway authenticated a Nova-3 prerecorded request. The app received the following draft.

> Luckily, she has a backup. But look at the preview. The rings appear twice. Their portrait is gone.

![Review before appending the Deepgram draft](voice-draft.png)

The words matched the script with a punctuation difference. Browser automation checked that the client note was empty until the explicit append action. It then ran the recovery rehearsal. The note needed review, the approval checkbox remained clear and no download was available. The [test result](voice-result.json) records the input fingerprint and application outcome. This is project evidence, not an independent attestation.

The test used free credit and a short-lived usage-only key stored by Fly. The Sprite was stopped. The public demo has no access to this connector.

## Keep it off at zero cost

Leave `AFTERLIGHT_DEEPGRAM` unset. The ordinary typed client note still works. Opening the voice panel, picking a file and reading the setup instructions do not call the provider. Live transcription may be billed to a Deepgram account.

## If you already have permission and a suitable account

Supply `DEEPGRAM_API_KEY` from your secret manager to the local server process only. Enable `AFTERLIGHT_DEEPGRAM=1` for that process. Run the local studio without the Box or desk flags, then open Voice note below Client note. The browser gets only the enabled flag.

Choose an authorized English mono WAV recording, 16-bit PCM at 8 to 48 kHz, no more than 20 seconds or 2 MiB. Confirm permission for this clip and press **Transcribe once**. The server validates the WAV, repacks only the audio samples and sends the recording over HTTPS to Deepgram Nova-3. Deepgram processes the recording under your account terms. The local adapter writes no audio files.

Check the draft against the recording before appending it. A missing “not” can reverse an instruction. Appending preserves existing text and clears any prior review. Recovery still requires a separate action. The normal note rules apply, including holds, and downstream run history may retain derived decisions. Never treat speech recognition as client approval.

## Verification

Run `.venv/bin/python -m unittest discover -s tests -p 'test_voice_note.py' -v` from the project root. Four loopback HTTP tests use a simulated provider response. They cover missing consent, disabled configuration, invalid or truncated recordings, metadata removal, rejected provider responses and a hold instruction. Local Chrome checks at 390 and 1360 pixels also verified the consent control, separate review and append, preservation of typed instructions and unchecked approval. Those simulated tests sent no audio to Deepgram.

## Private Fly connector mode

The standalone studio also accepts `AFTERLIGHT_DEEPGRAM=sprite` on a private, tunnelled Fly Sprite. This mode discovers Deepgram through the Sprites gateway. It sends no provider key from the app, and does not fall back to a local key when discovery fails. Keep the server bound to loopback and allow the connector only on the intended Sprite. Run without the Box desk or relay flags. Use a short synthetic WAV first, after confirming available credit. Stop the process when the test finishes.

The fifth voice test checks the gateway path and header handling with a simulated connector. The separate live check is documented above.
