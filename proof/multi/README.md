# Three-folder live verification · December 27, 2026

The release code ran on the existing private Fly Sprite using the dedicated Box Developer connector. We created a separate source set and a new private delivery folder with only licensed sample files. Fly reported warm stopped, free welcome credit, no card and $0 due at shutdown.

1. Archives 1, 2, 3 held pages 1234, 345 and 125. The album was blocked at 5/6 and the server rejected a save with HTTP 409.
2. Adding page 6 to Archive 2 triggered the observer. It fetched only page 6 and queued 6/6. Adding page 6 to Archive 3 then invalidated that approval, with another HTTP 409.
3. Fresh dessert and jewelry prompts selected 2 → 1 and 1 → 2 respectively. The delivery went to a new private folder. Both files downloaded independently from Box matched the recorded digests. PDFium confirmed every rendered page again locally.
4. In a separate controlled fault test, after real Box transport we corrupted the temporary page 2 download on the Sprite. No Box original was changed. The planner rejected that copy and used Archive 3 instead of Archive 2, with seven total JPEG downloads. It recovered all six pages. This was a test injection, not a Box service failure.
5. A separate Chrome run over a private tunnel exercised the dessert route again and repeated the save. Both existing files were reused. The recording shows this repeat save.

Run .venv/bin/python -m proof.multi.verify from the project root to check the local records. These are application receipts, not provider attestations. [Watch the browser retry](browser/recording.webm) · [Recovered PDF](recovered.pdf) · [Read-back verification](readback.json)
