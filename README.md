# Afterlight

A photographer loses her laptop the night before delivery. The album still opens, but a second copy of the rings has replaced the couple’s portrait. **Afterlight finds the exact originals, rebuilds the approved pages and stops if it cannot prove a match.**

[Run the rescue](https://gautambytes.github.io/afterlight/#studio) · [Watch the 79-second film](https://gautambytes.github.io/afterlight/media/story.mp4) · [Explore the recorded decisions](https://gautambytes.github.io/afterlight/#evidence) · [Download the offline demo](https://gautambytes.github.io/afterlight/Afterlight-judge.zip)

## Try it in a minute

1. Click **Run recovery**. The first backup differs by one byte. The browser rejects it, finds a renamed match in the vault and checks the recorded PDF before unlocking it.
2. Choose **Incomplete drive** and run again. Two of three originals match, so delivery stays locked.
3. In **Your photos**, choose a layout and rebuild the sample. This generates a fresh PDF on your device. No signup or upload is needed.

## What ran on Fly

| Test | Decision | Evidence |
| --- | --- | --- |
| [Deepgram voice draft](proof/voice-note.md) | A seven-second synthetic note mentioned duplicate rings. The studio prioritized page two and withheld export pending review. | [Transcript](proof/voice-result.json) · [Review screen](proof/voice-draft.png) |
| [Box archive watch](proof/watch/edition8/README.md) | The Sprite found the missing file while the page was closed. It fetched just that file and waited for approval. | [Uncut run](judge/media/uncut.webm) · [Readback](proof/watch/edition8/readback.json) |
| [Three-folder recovery](proof/multi/README.md) | A deliberately damaged temporary copy triggered a different retrieval route. All six rendered pages matched. | [Recovered album](proof/multi/recovered.pdf) |

The two connectors were tested separately. The public site runs the file checks locally and displays cloud evidence. It cannot access a private account.

## Architecture

```mermaid
flowchart TD
    Voice["Optional voice note"] --> DG["Deepgram via Fly gateway"]
    DG --> Draft["Review and append draft"]
    Draft --> Policy["Client note policy"]
    Typed["Typed instruction"] --> Policy
    Policy -->|Hold or unresolved review| Block["Withhold proof"]
    Policy -->|Permitted| Plan["Prioritize inspection"]
    Ref["Trusted approval reference"] --> Plan
    Plan --> Check["Check file fingerprints and render pages"]
    subgraph Private["Private Fly Sprite"]
        Watch["Bounded archive watch"] --> Fetch["Fetch missing originals"]
        Fetch --> Check
        Check -->|Mismatch| Retry["Try alternate copies"]
        Retry -->|Available| Fetch
        Check -->|Verified| Queue["Queue for approval"]
    end
    Box["Private Box folders via Fly gateway"] --> Watch
    Retry -->|Exhausted| Block
    Queue --> Approve["Photographer confirms"]
    Approve --> Recheck{"Inventory unchanged?"}
    Recheck -->|No| Watch
    Recheck -->|Yes| Save["Save PDF and report to Box"]
```

A Sprite keeps the watch running after the browser closes, for up to 20 checks spaced 15 seconds apart. Box stores source files and private delivery copies. The Fly gateway keeps provider credentials off the Sprite. Deepgram is optional. A transcript cannot grant approval. [Compare the three decisions](proof/decision-cases.json) or [review verification results](proof/final-checks.md).

[![Afterlight wedding album recovery](proof/atelier/cover.jpg)](https://gautambytes.github.io/afterlight/)

## Try the recovery workflow

1. Open **Your photos** and choose a portrait, square or paired layout. Rebuild the sample, or choose up to twelve approved JPEGs and save the reference separately.
2. Open the reference in a fresh tab and select the working copies. If one is missing, choose the backup files too. The browser checks file contents, puts the exact matches in approved order and generates a new screen-resolution PDF on your device. The reference contains fingerprints and layout. Keep it in trusted storage. Its checksum detects accidental edits but cannot prove who approved it.
3. Review the preview and download the proof. A missing or changed original blocks export. The browser cannot regenerate lost pixels or replicate arbitrary print designs.

The [new live run](proof/watch/edition8/README.md) shows the separate private Fly and Box workflow. The [adaptive recovery tests](proof/adaptive.md) cover damaged transfers. [Deepgram voice drafts](proof/voice-note.md) were tested through a second Fly connector on synthetic speech. Voice input is opt-in and private. The [usability test](proof/usability.md) stores no data remotely.

## Sample rehearsal

[Competition film](proof/Afterlight-competition.mp4) · [Captions](proof/Afterlight-competition.vtt) · [Standalone demo](judge/index.html) · [Film credits](proof/film-credits.md)

Open judge/index.html in Chrome without a server. Choose Damaged drive + vault to see a rejected copy followed by an exact match. Choose Incomplete drive to see delivery blocked. This first rehearsal checks real file bytes and unlocks the recorded PDF. The separate Your photos workspace generates a new PDF. Neither connects to a cloud account. The approved samples and recorded PDF are public demonstration materials in the bundle. This is a verification exercise, not access control.

## Reproduce a decision

After launching the local studio, open [Archive planner](http://127.0.0.1:48637/strategy.html). Start with Dessert, then change to Jewelry. With the cached model installed these requests change which source opens first. Try the damaged and missing cases. Each run creates a PDF only if the entire album passes. The decision log includes attempted sources, exact matches and rejects. The fixtures model three separate archives on local disk. The cloud observer uses the same planner, with up to eight configured folders. In the [three-folder cloud run](proof/multi/README.md), the two requests changed the first folder fetched. The watcher recovered a new arrival, rejected a stale save and switched folders after a controlled fault. Run `.venv/bin/python -m proof.multi.verify` to verify the saved results.

## Recorded one-folder workflow

Watch the [50-second demo](proof/Afterlight-watch.mp4) or [uncut first write](proof/watch/session/recording.webm). [Private setup](BOX.md) covers personal albums on Fly. The short film condenses waits and includes a visual summary drawn from logged events. The continuous capture is separate. Use [Archive watch](http://127.0.0.1:48637/watch.html) locally to inspect the proof. MiniLM now explains potential timing or edit requests. It cannot approve delivery.

## Earlier six-page exercise

Watch the [narrated 61-second walkthrough](proof/Afterlight-live.mp4) with [captions](proof/Afterlight-live.vtt) and [voice credits](voice/CREDITS.md). The Fly and Box chapters condense an actual private Sprite session. [Full screen capture](proof/live-studio/recording.webm) · [Initial upload](proof/live-studio/initial.json) · [Repeat save](proof/live-studio/delivery.json) · [Independent read-back](proof/live-studio/readback.json).

The studio on the Sprite builds a damaged working set from fixture copies. The portrait remains available for showing the approved preview. The recovery path retrieves the missing working file through Box. The source data stays private. The on-demand monitor polls every 15 seconds for up to eight repeat checks per session, invalidates stale results and runs a fresh backup-only rehearsal if the inventory changes. The user must separately request saving. A changed folder never triggers an automatic upload. The session is stopped between demonstrations to cap spending. Read [setup and scope](BOX.md).

Start with [the saved Fly run](proof/selected/index.html). Open the two PDFs and try each in the file checker. It compares bytes against a saved digest, with no upload. The live recovery experiment ran separately on Fly. The HTML page displays its evidence and runs the file check in your browser.

## Earlier controlled CLI experiment

In the verified build, the album opened with five correct pages. The agent on Fly listed six Box files, fetched only the missing portrait (149,596 bytes), and rebuilt all six pages. The other five JPEG bodies totaled 1,049,182 bytes. These figures exclude request overhead. A second test withheld a different file with identical visible content when the approved bytes were missing. Read the [transfer record](proof/selected/selective.json) or run `.venv/bin/python verify_live.py` to check the archived source snapshot fingerprints and both rendered PDFs offline. These are application-generated records. They are not third-party attestations.

## Run the studio

Use Python 3.14 on a laptop. From the repository root run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r ai-requirements.txt
.venv/bin/python semantics.py
.venv/bin/python server.py
```

Open [the local studio](http://127.0.0.1:48637). Keep the terminal running. The first scenario puts the rings on the portrait page. Try a second fault on another page, then remove all copies. Every rehearsal creates its own output under runs/. History lists the last twelve results in this browser. Clearing history leaves the files on disk.

The optional download fetches pinned [MiniLM weights](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and a tokenizer once. Only notes and captions enter this local text encoder. The agent prioritizes requested pages, checks the export, triggers an archive search if necessary, rejects unapproved files, rebuilds and checks the result. No cloud inference. For a smaller installation, use requirements.txt and omit semantics.py. Title keywords still work.

## Rehearse your own album

Choose **Bring your own album**. Save a reference from 1 to 12 trusted photos. Keep that JSON separate from your backups. Select working files and backups independently. The server checks the album in a temporary folder on this computer and discards those copies after each request. Each batch can total 32 MiB. References and reports contain filenames. Use them privately.

Choose **Check backup coverage** to compare filenames and exact content locally, even if disconnected after loading the page. Save the prioritized checklist. This check does not prove the drives are independent.

Pick **Simulate laptop loss**. This excludes all working files before the request. A missing-originals list tells you which exact originals need another backup. An explicit hold blocks the final PDF even on an otherwise perfect restore. Explicit stops and revisions block delivery. Only narrowly defined inspection requests can pass automatically. Ambiguous instructions require acknowledgment of the exact text. Changing it invalidates that acknowledgment. The parser cannot guarantee it will catch every instruction.

## Use the command line

1. Put approved JPEG or PNG photos in a flat directory in alphabetical page order, with simple short filenames. Review them first. Save the manifest in a separate trusted location.
2. Rehearse with a separate working folder matching those filenames and an archive of candidates with arbitrary names. A missing file is allowed.
3. Use a new output directory each time. Keep all private inputs, notes and outputs outside any shared source folder.

```sh
.venv/bin/python afterlight.py approve approved approval.json
.venv/bin/python afterlight.py recover approval.json working archive attempt-1 --note 'Check the flowers'
```

Specify --fallback followed by another archive path to search extra sources in order. You can repeat that option. A file in a different working slot is relinked before reading backups. Enable --allow-identical-pixels during approval only when metadata changes are acceptable. The default CLI policy requires the exact file. The sample album allows lossless alternatives. Source verification and the final PDF render check must both pass.

Exit 0 means the album passed. Exit 2 on an otherwise valid rehearsal means a page failed and the final PDF was withheld. Read report.json and before.pdf. Use only trusted local images. The tool accepts up to 64 pages and files up to 12 MiB and 24 megapixels each. Limit the archive to a reasonable size.

## Reproduce the evidence

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python evidence.py
.venv/bin/python -m pip install playwright==1.66.1
.venv/bin/python verify.py
```

The last command needs Chrome and a running studio. The evidence builder rerenders the downloaded PDFs, checks the trial records and rebuilds the offline viewer. See [Box setup](BOX.md) for the separate live experiment. The test fixtures use licensed photographs from different weddings, with a fictional couple and scenarios. [Image credits](sample/CREDITS.md).

## Verification boundary

The Python studio expects a trusted, intact approval manifest. It verifies exact source bytes, a rendered photo panel at 72 dpi, page count and order, and normalized PDF text. It produces a fixed-layout proof with one image per page. It does not audit arbitrary client PDFs, infer consent from an image, reconstruct missing pixels or assess print quality. Changed RGB pixels still fail even if metadata changes are permitted. The optional RGB mode does not certify ICC color profiles or print fidelity. Different rendering libraries can require revalidation. The embedding model only prioritizes inspection. Explicit rule-based holds can stop delivery. Human review is required for instructions that change the approved selection. Evidence files are reproducible records, not independent attestations from Fly or Box.
