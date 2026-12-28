MK1 STUDIOZ — Narration voice update | 2026-12-27-1441 Eastern

Upload the four updated files app.py, studio.js, style.css and test_studio.py
to the root of your existing MK1-Studios GitHub repository, replacing matching
files. Keep all other files. Wait for your regular Render deployment, then
refresh the Narration workspace. No Runpod change or new credentials required.

Choose one of ten voices by perceived female, male or neutral sound. Sage
(Meredith) remains default. Select a voice and narration engine, then use
Listen to sample. The sample uses the same selected engine and voice as full
narration, with a fixed short script. Tone is held constant for comparison.
Actual narration uses your delivery direction and script. Voice grouping
is subjective; try the sample to find your preference.

The first uncached sample uses OpenAI API credits. Results are cached in the
browser page and server process; after restart a new sample may need generation.
No GPU render is submitted. Voice preview does not spend the full narration
request quota; it has a separate limit of 20 uncached attempts per hour.
No API call is made until you press Listen to sample or Generate narration.

37 local tests passed, including authentication, CSRF, voice validation,
engine selection, actual FFmpeg muxing, mock wire voice selection, and cached
samples. No live OpenAI voice generation was performed; confirm samples in
your deployed Studio. Existing video generation is unchanged.
