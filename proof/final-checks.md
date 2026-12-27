# Afterlight verification · 27 December 2026

The public page runs on the visitor’s device. It uses no cloud credentials. The Fly and Box session and the Deepgram test below were recorded separately.

| Check | Expected result | Reproduce |
| --- | --- | --- |
| Default drive and vault | Reject the one-byte change, recover the renamed portrait, verify the PDF before download | [Run recovery](https://gautambytes.github.io/afterlight/#studio) |
| Missing original or altered PDF | Keep the download locked | [Browser tests](../verify_competition.py) |
| User-selected JPEGs | Generate a new square, portrait or paired proof on-device. Reject edited references and unmatched photos. | [Run on your device](https://gautambytes.github.io/afterlight/#real-album) |
| Voice draft | Send the synthetic clip through Deepgram and hold the ambiguous draft for review | [Recorded request result](voice-result.json) |
| Typed client instruction | Prioritize the rings and withhold export until the instruction changes | [Three local decisions](decision-cases.json) |
| Private Box watch | Stop at two matches, download the third file while the page is closed and queue it for approval | [Recording and receipts](watch/edition8/README.md) |
| Alternate route | Reject a deliberately damaged temporary copy and use a different archive | [Three-folder evidence](multi/README.md) |

## Repeat the local checks

Install the project dependencies as described in the [README](../README.md). The browser checks require Playwright and Chrome. Run these commands from the project root in the virtual environment.

```sh
python -m unittest discover -s tests
python verify_decisions.py
python verify_browser_album.py
python verify_journey.py
python judge_package.py
```

Run the local studio on port 48637 before running `python verify.py` and `python verify_competition.py`. The test suite includes 81 automated cases. Browser coverage includes desktop and mobile, with the evidence explorer also tested at 320 and 768 pixels. These checks use the recorded materials and local fixtures. They do not send new voice requests or write to Box.

The synthetic voice note and the explicit typed hold are different inputs. The approval click in the Box run was automated. The film condenses waits and preserves the first save at recorded speed. Results are project evidence, not independent user ratings.
