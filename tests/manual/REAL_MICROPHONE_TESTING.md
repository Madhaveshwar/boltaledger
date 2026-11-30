# Real-microphone testing guide

Automated tests replace the browser's speech recognizer with a script, so they prove the **app logic** (language routing,
confirmation card, double-tap safety, spoken-reply language) but **not** how well a real browser hears real speech.
Run this guide on a real device before any demo. Takes ~20 minutes.

## Setup
- Use **Chrome (Android or desktop) or Edge**. Safari/Firefox lack `SpeechRecognition`; the app then shows a typing fallback (verify that too).
- Mic access needs a **secure origin**: `http://localhost` works on the same computer. For a phone, serve over HTTPS
  (e.g. deploy, or a tunnel such as `cloudflared`/`ngrok` pointed at port 8000).
- Start the app: `./run.sh`, sign in with the demo account (`demo@boltaledger.app` / `Demo@1234`), open **Voice**.
- Quiet room first, then repeat a few lines with background noise (fan, TV, shop sounds).
- Use a **fresh test account** if you don't want to pollute demo data. Nothing is saved until you press **Confirm**.

## A. Permission and indicator checks (do once per browser)
| # | Step | Expected |
|---|---|---|
| A1 | Tap the mic for the first time | Browser asks for microphone permission |
| A2 | Allow | Chip changes to **Listening**; waveform moves when you speak and is flat when silent |
| A3 | Stay silent ~8 s | Stops listening with a "didn't catch that" style message, no crash |
| A4 | Block the mic (site settings) and tap again | Clear "microphone blocked" message with how to fix; typing still works |
| A5 | Tap mic while it is listening | Stops cleanly |
| A6 | Switch language mode while idle | Mode label changes (English / Hindi / Telugu / Hinglish / Tanglish) |
| A7 | Turn on a Bluetooth headset mid-session, tap mic | Uses the new input or fails with a readable message |

## B. Speak each line, then judge three things
For every line record: **(1) Transcript** (does the user bubble show what you said?), **(2) Card** (right customer, amount, credit/payment?),
**(3) Spoken reply** (audible, in the right language?). Always check **nothing is saved before Confirm**, then confirm or cancel.

Choose the matching language mode first. Names used are in the demo data (Ramesh Kumar, Sita Devi, Venkat Rao, Anita Sharma).

### English (mode: English)
1. "Add five hundred rupees credit to Ramesh."
2. "Sita paid two hundred rupees."
3. "How much does Ramesh owe?"
4. "Show today's transactions."
5. "Add a new customer named Ravi." (should ask/confirm, not guess a phone)
6. Ambiguity: "Add 300 rupees credit" (no name) → must **ask who**, not guess.

### Hindi (mode: Hindi) — say in Devanagari-natural Hindi
1. "रमेश की पाँच सौ रुपये उधार लिखो।"
2. "सीता ने दो सौ रुपये दिए।"
3. "रमेश का बाकी कितना है?"
4. "वेंकट को एक हजार उधार।"
Reply should be spoken in Hindi (`hi-IN` voice). If no Hindi voice is installed the browser may read it in a default voice: note this.

### Hinglish (mode: Hinglish) — Hindi in Roman letters mixed with English
1. "Ramesh ko 500 rupaye udhaar do."
2. "Sita ne dedh sau rupaye diye."
3. "Anita ka baaki kitna hai?"
4. "Aaj kitna collect hua?"
Note: recognition runs in English-India, so Hindi words may be transcribed oddly; the parser is tolerant but record misses.

### Telugu (mode: Telugu)
1. "రమేష్ కి ఐదు వందల రూపాయలు అప్పు రాయి."
2. "సీత రెండు వందల రూపాయలు ఇచ్చింది."
3. "వెంకట్ కి వెయ్యి రూపాయలు అప్పు."
4. "రమేష్ బాకీ ఎంత?"
Check "ఐదు వందల యాభై" ("five hundred fifty") gives **₹550**, not ₹50. Reply should be spoken in Telugu (`te-IN`);
Telugu voices are missing on many desktops (common on Android): note it.

### Telugu-English / Tanglish (mode: Tanglish) — the most common shop speech
1. "Ramesh ki 500 rupees udhaar add cheyyi."
2. "Sita 200 rupees ichindi."
3. "Venkat 1500 rupees chellinchadu."
4. "Ramesh total balance entha?"
5. "Ramesh ki 500 appu rayi."
6. Code-switch mid-sentence: "Anita ki ek hazaar udhaar" then "Anita 500 icharu".

## B2. Telugu natural phrases and spoken audio (re-test after the Telugu upgrade)
Mode **తెలుగు**. For each: the reply must be in **Telugu script** (no Tanglish), and the voice must be Telugu (not English).
1. "నేను ఇంకా ఎవరెవరికి పైసలు ఇవ్వాలి" / "ఎవరు ఎంత బాకీ ఉన్నారు" / "మొత్తం బాకీ ఎంత" → pending list in Telugu.
2. "రమేష్ దగ్గర 2500 తీసుకో" / "రమేష్ 2500 ఇచ్చాడు" / "రమేష్ 2500 జమ చేయి" → *payment received* card (Telugu).
3. "రమేష్ కి 500 బాకీ రాయి" / "రమేష్ కి 500 అప్పు ఇవ్వు" / "రమేష్ కి 500 ఉధార్ చేయి" → *credit* card (Telugu).
4. "పూర్తి లిస్ట్ చూపించు" / "ఈరోజు లెక్క చూపించు" → full list / today's summary.
Check the status line under the language buttons: `Telugu voice (te-IN)` (device voice) or `Telugu server voice (te-IN)` (MP3 from the server; needs
`edge-tts` installed and server internet) or `No Telugu voice available…` (text only: then install a Telugu voice in Windows *Settings → Time & language → Speech*,
or use Edge, which includes Telugu "Natural" voices). Confirm you never hear Telugu read in an English accent.
Also run Hindi mode (Devanagari replies, hi-IN voice) and Tanglish/Hinglish (romanized text on screen, Telugu/Hindi voice).

## C. Safety checks while speaking
| # | Do | Expected |
|---|---|---|
| C1 | Speak an entry, **don't** confirm, open Customers | Balance unchanged |
| C2 | Speak an entry, double-tap **Confirm** | Saved exactly once |
| C3 | Speak the identical entry again right after saving | "Possible duplicate" warning; saving again needs an explicit **Save anyway** |
| C4 | Speak an entry then **Cancel** | Nothing saved; card shows cancelled |
| C5 | Say "yes" with *Settings → Voice → confirm by saying yes* **off** | Nothing saved |
| C6 | Turn that setting **on**, speak entry, say "yes" | Saves once; "no"/"cancel" cancels |
| C7 | Mumble / wrong-name input ("Rammesh") | Asks to pick the right customer; never silently picks |
| C8 | Say a huge or odd amount ("ten crore") | Card shows the exact figure for you to catch |

## D. Cloud transcription (only if `OPENAI_API_KEY` is set)
Settings → Voice → enable cloud transcription; speak Telugu and Tanglish lines; compare accuracy with the browser recognizer. Record both.

## Results log (copy per device)
```
Device / browser / OS: ____________   Date: ______   Language voices installed: ______
Line | Transcript OK? | Card OK? | Spoken OK? | Notes
```
Report any line where the transcript is wrong but the card is right (parser tolerance) or the card is wrong (parser bug: add the
phrase to `tests/backend/test_multilingual.py`).
