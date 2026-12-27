# Personal archive watch

[Uncut first delivery](proof/watch/session/recording.webm) · [Missing page](proof/watch/session/blocked.json) · [Approval queue](proof/watch/session/away.json) · [First write](proof/watch/session/saved.json) · [Readback](proof/watch/session/readback.json)

1. Use the local personal studio to save a trusted reference for 1–12 approved JPEGs. Prefer short descriptive filenames. Keep the reference independent of the archive. The private cloud desk requires exact original bytes, up to eight flat Box folders with at most 64 JPEGs each, 12 MiB per file and 64 MiB per fetch. The output PDF limit is 16 MiB.
2. Use your own dedicated account with an API allocation and a Box connector restricted to your private Sprite. Copy the Python modules, web/desk.* and cached model to the Sprite with the installed dependencies. No sample album required. Put one to eight distinct whitespace-separated numeric Box source folder IDs in a private file named archive. Put the ID of a different unshared root folder named Afterlight Delivery in destination. Do not commit those files.
3. Run python server.py --desk --port 48662 on the Sprite. Start flyctl sprites proxy -s YOUR_SPRITE 48662 on your own computer. Open http://127.0.0.1:48662/desk.html through that private tunnel. Use one trusted operator. Never expose this service publicly.
4. Load the trusted reference and enter any client note. The private Sprite receives both. MiniLM explains likely intent and suggests a relevant page. The operator must review ambiguous notes. The model cannot clear holds.
5. The server checks immediately, then waits 15 seconds between checks. The observer continues while the browser is away, provided the server is running. A changed inventory invalidates the pending proof and triggers recovery of missing files, followed by a fresh render. Only your approval saves a verified pair. Stop the private session and Sprite when finished. The process caps at 20 polling cycles and six starts. In-memory state ends on restart. Check service costs and allowances separately.
6. In the recorded test we left the studio for a status page. A separate command added the missing approved file with a new name. The agent queued a complete three-page proof before the page reopened. Browser automation clicked approval. Both Box outputs were new. These are application records, not third-party attestations.

## Multi-folder planner

The new code accepts one to eight source IDs in archive. Never include the destination. On each poll it inventories configured folders, computes a minimum set covering available missing originals, and ranks equal-length routes using the client note. It reads candidate files only as needed. Every incoming original must pass the approved SHA-256 check, then the proof must render correctly. If a source rejects a request or returns bad bytes the planner tries remaining alternatives. Any inventory change invalidates the existing queue. Bound total API use when configuring multiple sources. The [newer three-folder results](proof/multi/README.md) include both an initial save and a repeat save.

## Earlier sample studio on Fly

The interactive rehearsal uses an authorized private Sprite and the Box Developer connector. The demo server binds to loopback. No public URL or anonymous upload endpoint is intended. The personal-album API is disabled on Fly.

1. Use only a dedicated Box Developer account with an included API allowance and separate private folders. Box grants broader file permissions than the app uses. No Box Sign calls. Restrict the connector to one unique Sprite prefix. Stop if usage or credit is uncertain.
2. In a fresh private project copy on the Sprite, install the dependencies and provide the cached model files, web assets, approved demo manifest and six licensed sample photos. Put the same six JPEG originals in a private source folder on Box.
3. Create a separate private, unshared root folder named Afterlight Delivery 2026. Keep its numeric ID only in a file named destination beside server.py. Never commit this file. The server rejects a shared destination, a source and destination with equal IDs, and incompatible folder names.
4. Run `python server.py --sprite-archive SOURCE_FOLDER_NUMBER --port 48658` inside the Sprite. From an authenticated computer use `flyctl sprites proxy -s SPRITE_NAME 48658`. Use the private 127.0.0.1 URL. Start with a wrong portrait, inspect the real download count, select Watch Box, then Save privately to Box. Stop the process and Sprite when done.
5. The app checks the release gate, source fingerprints, PDF digest and all six rendered pages. It creates a sanitized report and PDF with stable names, checks file metadata and never replaces an existing different file. A failed second upload may leave a report alone. Retry the unchanged verified pair to reconcile it. No files go to clients. The recording shows an idempotent repeat save.
6. Run `python -m unittest discover -s tests -p test_relay.py` to check the receipts and local change response. The live monitor observed no change. The change branch uses controlled tests. The session caps user rehearsals at 12 and repeat polls at eight. These are session limits, not a spending guarantee.

## Earlier command-line experiments

The historic evidence refers to the read-only import path. The current studio adds explicit delivery. See proof/selected/snapshot for the earlier source.
The [recorded selective recovery](proof/selected/index.html) ran on a Fly Sprite against the dedicated Box Developer folder. To repeat on a separate, authorized Sprite, start with only sample/approval.json and sample/2.jpg through sample/6.jpg, the Python modules in the receipt, the isolated dependencies and cached model files. The five verification modules are selective_check.py, engine.py, afterlight.py, semantics.py and box_source.py. Run `python selective_check.py FOLDER_NUMBER fresh-output` from the project root. Guard your credit and stop the Sprite after downloading evidence. Six JPEGs must be in the Box folder. Leave 1.jpg out of the input directory.

The separate randomized rehearsal starts with no local image files and fetches all six for its baseline. The earlier [full-transfer experiment](proof/fly/index.html) is retained for comparison. The adapter reads only through the connector. The default local mode uses copies.

## Reproduce the recovery without Fly, Box or a billing card

Use the existing environment in the project root. The full rehearsal requires the local MiniLM files. The selective test works without them.

```sh
.venv/bin/python -B -m unittest discover -s tests -p 'test_box*.py' -v
```

For just the two recovery journeys run these separately.

```sh
.venv/bin/python -B -m unittest discover -s tests -p test_box.py -k demo_recovers -v
.venv/bin/python -B -m unittest discover -s tests -p test_box.py -k offline_box_rehearsal -v
```

- **One missing portrait.** The first test gives the application a nonexistent local path for page one. It mocks the Box listing with six real JPEG records and supplies the actual portrait only on download. The app makes one listing request and one download request. The test checks the failed first page, reopens the repaired PDF and verifies all six rendered pages. The five skipped JPEGs total 1,049,182 bytes in this sample. This figure excludes metadata and protocol overhead.
- **Three independent failures.** The second test mocks discovery and HTTP, then runs the same rehearsal code as the Sprite. It selects six originals from seven entries, tries a same-name swap, a stale edit and an unavailable original, and expects two successful repairs and one refusal. It uses the real local text encoder and PDF renderer. An explicit skip means MiniLM is missing. The test labels the temporary receipts “Mock Box” and leaves the original cloud evidence untouched.

The suite also exercises redirects, checksum and length mismatches, rate limits, timeouts, malformed metadata, pagination cycles, path safety, restricted connections and incomplete batches.

## Download policy

The recovery engine inventories the working set first. The optional `wanted_sha1` argument to `fetch_box` is a set of Box transfer checksums for absent source files. Box metadata narrows the download list. The trusted approval record and rendered page checks decide delivery. No Box filename or transfer checksum can approve a replacement.

| Input | Result |
|---|---|
| No filter or an older manifest without transfer checksums | Fetch every permitted JPEG, reject an empty archive |
| Empty set | Create an empty candidate directory without discovery or API use |
| Nonempty set | Download only matching JPEGs. No match returns an empty directory for the engine to review |

Pass an empty dictionary as `evidence` to receive counts after successful import. The fields are listed, selected, skipped, downloaded, bytes, avoidedBytes and retries. Byte counts refer to selected file contents and declared skipped sizes. Retry traffic, listing sizes and redirects are excluded. The counters contain no URLs, credentials or filenames. Ordinary working files and recovery reports may include filenames. Keep personal data out of any shared evidence.

Use a new destination under a private parent with no competing writers. The adapter stages all selected files before publication. It permits up to five listing pages, 64 JPEG entries, 12 MiB per JPEG and 64 MiB of selected files total. Subfolders and other formats are skipped. Invalid names, duplicate names, suspicious redirects, missing checksums or incomplete bodies abort the batch.

A timeout, dropped connection or HTTP 408, 429, 500, 502, 503 or 504 allows one retry per request, up to three retries per batch. Longer or unsupported Retry-After values stop the import. There is a 15-second socket timeout and a 90-second budget checked between requests and reads.

## Future live verification

**Requires authorization and included usage.** [Box policy](https://www.box.com/legal/fairusepolicy) excludes Individual accounts from outside API integrations. Use a dedicated Developer account with an included allocation and only licensed sample files. The Fly connector requires account-wide read/write permission and includes Box Sign access. Limit it to the dedicated Sprite and never invoke Box Sign. A folder ID in application code does not narrow OAuth scope.

1. Copy the six sample JPEGs into a dedicated private flat Box folder. Keep the approval manifest separate. Use separate files for alternate edits.
2. Confirm the remaining no-card credit covers a short run. Use an isolated Sprites 2 workspace. Run `sprite-env connectors find box` privately. Verify one connected Box gateway on sprite.internal. Never publish discovery output, signed download links or tokens.
3. Copy engine.py, box_source.py, cloud_check.py, semantics.py, requirements.txt, ai-requirements.txt and sample/approval.json. Include any additional engine modules imported by the release. Keep sample photos off this Sprite. Install the pinned dependencies and prepare MiniLM using the README instructions.
4. Run `python cloud_check.py FOLDER_NUMBER fresh-output`. This baseline exercise needs all approved files. It verifies the source inventory, makes isolated copies, runs three trials and records transfer counts in receipt.json. A wholly missing baseline fails before the trials start.
5. For the separate one-photo test, also copy afterlight.py and photos 2 through 6. Leave photo 1 off the Sprite. Run `python afterlight.py demo new-proof --box-folder FOLDER_NUMBER`. Verify the transport counts and independently check both exported PDFs.
6. Keep new evidence separate from proof/fly. Stop the Sprite and review usage.

[Fly discovery](https://docs.fly.io/sprites/sprites-2/connectors) · [Box folder API](https://developer.box.com/reference/get-folders-id-items) · [Box downloads](https://developer.box.com/guides/downloads/file)
