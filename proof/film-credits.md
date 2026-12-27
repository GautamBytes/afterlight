# Afterlight · Competition film

The opening puzzle leads into stills captured from the redesigned homepage, six-page local rehearsal and three-page browser simulation. Camera moves and cuts are editorial. The film shows the updated live cloud desk. The final shot shows the on-device PDF workspace, separate from cloud delivery. The three-page test is a separate run on a Fly Sprite connected to Box. The film condenses waits. Two animated cards summarize the [watch events](watch/edition8/away.json) and [independent readback](watch/edition8/readback.json).

The first Box save plays continuously at recorded speed, beginning at 00:56.80. The [original browser recording](watch/edition8/recording.webm) contains the entire session, including the status page while the operator was away. Browser automation clicked approval. A separate test command supplied the final renamed original. The app required approval before it wrote the album and report. The wedding story is fictional and uses [licensed photos](../sample/CREDITS.md) from separate weddings.

At 00:05.28 the film plays the [actual synthetic input](../judge/media/note.wav) used for the [Deepgram test](voice-note.md), with the verified draft and a waveform drawn from that input. At 00:12.56 a separate typed instruction triggers a hold. The [decision results](decision-cases.json) record both tests and the inspection-only control. The typed instruction was never sent to Deepgram. The original narration line about stopping delivery is also used over the hold.

The opening puzzle stages the duplicate rings using the sample photos. The narration uses a synthetic young adult voice generated with OpenAI Sound. The [caption track](Afterlight-competition.vtt) uses manually timed phrases and estimated word highlights. There is no background music.

To render on macOS with FFmpeg, Pillow and the supplemental Georgia, Arial and Courier New fonts, run `.venv/bin/python film_competition.py` from the project root. The narration master is in voice/joy/master.wav.
