# Afterlight · Recovering from a damaged transfer

A failed portrait transfer used to discard the table and flowers from the same folder. The watch now checks each copy against both the Box listing and the approved original. It keeps verified photos and searches only for unresolved pages. A queued album still requires approval.

## Local test results

The test uses the licensed three-photo reference and local HTTP response fixtures. It exercises the watch loop one tick at a time, including inventory selection, transfer validation, file writes, planning, PDF rendering and approval checks. These results cover the new logic locally. The earlier [live Sprite and Box trial](multi/README.md) covers the previous version.

| Condition | Observed decision |
| --- | --- |
| A damaged portrait and two good photos in folder one | Keep pages 1 and 3. Retrieve only page 2 from folder two. All three rendered pages matched. |
| Two additional portrait copies in folder one | Retrieve the next copy. Once it passes, skip the last duplicate. No photo needed from folder two. |
| No alternate portrait anywhere | Block delivery with two verified pages. When the transfer works on the next check, retrieve just the portrait. Reject the old approval. |
| Box returns valid bytes that disagree with the approval record | Keep the proof locked even if the listing matches the transfer. |
| Folder changes after recovery | Invalidate the queued proof before saving. |

Malformed listings, transport errors and unsafe paths still stop the affected import. The ordinary bulk importer remains all-or-nothing. Duplicate detection operates within the existing file, byte and time limits.

## Repeat locally

Run from the repository root with the project dependencies installed.

```sh
python -m unittest tests.test_box tests.test_planner tests.test_albumwatch tests.test_adaptive
```

All 37 checks passed here, including five new watch scenarios. The optional semantic routing test requires model weights.
