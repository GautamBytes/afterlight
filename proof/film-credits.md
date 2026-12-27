# Afterlight · Competition film

The opening six-page rehearsal and portrait reveal use the local Afterlight browser capture from Afterlight-live.mp4. The three-page test is a separate run on a Fly Sprite connected to Box. The film condenses waits. Two animated cards summarize the [watch events](watch/session/away.json) and [independent readback](watch/session/readback.json).

The first Box save plays continuously at recorded speed, beginning at 00:50.80. The [original browser recording](watch/session/recording.webm) contains the entire session, including the status page while the operator was away. Browser automation clicked approval. A separate test command supplied the final renamed original. The app required approval before it wrote the album and report. The wedding story is fictional and uses [licensed photos](../sample/CREDITS.md) from separate weddings.

The opening puzzle stages the duplicate rings using the sample photos. The narration uses a synthetic young adult voice generated with OpenAI Sound. The [caption track](Afterlight-competition.vtt) uses manually timed phrases and estimated word highlights. There is no background music.

To render on macOS with FFmpeg, Pillow and the supplemental Georgia, Arial and Courier New fonts, run `.venv/bin/python film_competition.py` from the project root. The narration master is in voice/joy/master.wav.
