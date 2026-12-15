# Recording the README demo GIFs

The README has one placeholder, for `demo.gif`. Record it first, then replace the placeholder
quote and TODO comment under the intro with the image line in that comment. The per-mode GIFs are
optional extras. Each GIF should be 5–15 seconds long and under about 5 MB.

Before recording, close or hide anything personal: other Notes, chats, notifications (turn on Do
Not Disturb) and terminal history.

| File | What to show |
|---|---|
| `demo.gif` | The README's main demo. `pesu listen` in tamil mode, dictate one sentence into Notes, then Right Option+M to english and dictate another. |
| `tamil.gif` | `pesu listen` in tamil mode. Hold Right Option, say one Tamil sentence in Notes, release, and the Tamil text appears. |
| `english.gif` | Press Right Option+M (the terminal prints `mode: english`), then dictate one sentence; the English text appears. |
| `tanglish.gif` | Terminal: `uv run pesu format "நாளைக்கு மீட்டிங் இருக்கு" --mode tanglish` and its output. |
| `codemix.gif` | Terminal: `uv run pesu format "எனக்கு ஒரு காபி வேணும், டைம் இல்ல" --mode codemix` and its output. |

Suggested sentences to speak:
- tamil: "நாளைக்கு மீட்டிங் இருக்கு, ஆபீஸ்ல பத்து மணிக்கு வா"
- english: "இந்த வீடு ஐம்பது லட்சம் ரூபாய்"

## Steps

1. Arrange the windows so the terminal and Notes (or Slack) are both visible. Use a large font.
2. Record a region with **Cmd+Shift+5 → Record Selected Portion** (or Kap). For the dictation
   clips, turn on "Show Mouse Clicks" and keep the terminal in view so the printed output shows.
   Screen recordings have no sound; the start and stop sounds won't be heard.
3. Stop the recording from the menu bar. The file lands on the Desktop as a `.mov`.
4. Convert it:
   ```sh
   scripts/make_gif.sh ~/Desktop/Screen\ Recording*.mov docs/demo/tamil.gif
   ```
   If the GIF is too big, lower the width or frame rate: `scripts/make_gif.sh IN.mov OUT.gif 720 10`.
5. Check that the GIF renders and shows nothing private in the README preview, then commit the GIFs.

Kap can export GIFs directly; if you use it, export at about 900 px wide and 12 fps.
