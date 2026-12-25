MASTER KEY ONE — PRIVATE PRODUCTION STUDIO v1.0

Purpose: generate reusable Meredith/Sage MP3 narration. Separate from LEADZ and WORKERZ. No access to their databases, accounts or campaign settings.

ONE-TIME RENDER SETUP
1. Extract this ZIP. Create a NEW private GitHub repository, e.g. master-key-one-production-studio. Upload all extracted files into the repository root. Do not upload any keys or passwords.
2. On Render, New > Web Service, connect the new repository. Select Python, Free if available (sleeps when idle). Build: pip install -r requirements.txt
   Start: gunicorn --workers 1 --threads 4 --timeout 300 --bind 0.0.0.0:$PORT app:app
   Health check: /healthz
   Alternatively use New > Blueprint with render.yaml and check the plan before deployment.
3. In Environment add STUDIO_ADMIN_PASSWORD (unique random password, at least 16 characters), OPENAI_API_KEY (a key from your own OpenAI API project), and STUDIO_HTTPS=1. Save and deploy. Use a dedicated key with the necessary API permissions and project spending alerts. Do not paste the key into ChatGPT, GitHub, or a public page.
4. Open the Render URL, sign in, and click Generate narration. The revised LEADZ script is preloaded. Listen and download the MP3. Upload the audio to ChatGPT to synchronize the tutorial. The studio does not grant ChatGPT access to the API key or to your private studio.

The key is stored in Render Environment, not in the code or browser. The screen shows whether it is configured, not whether billing or API access works. Login is single-owner, with expiring signed cookies, CSRF checks, throttled login, and request limits. One generation at a time and up to 10 requests/hour per running process (resets on restart, not a billing cap). No audio or script is retained by the studio after the response. Download files you wish to keep. OpenAI API usage charges apply; no HeyGen required. Free Render may sleep; long generation may encounter platform timeouts. No external charges were incurred in local tests.

ENGINES
Realtime (default): gpt-realtime-2.1-mini, Sage, WebSocket PCM audio converted to MP3 on server. Realtime may deviate from the script, so listen and verify. Speech API (temporary): gpt-4o-mini-tts with Sage, direct MP3, scheduled shutdown January 6, 2027. Realtime is the documented migration path. API access and live output need testing with your credentials. Always disclose AI-generated voice in customer-facing videos. Same named voice does not guarantee an identical sound across models.

LOCAL DEVELOPMENT
Python 3.11+; install requirements, set environment variables privately, run python app.py and open http://127.0.0.1:8765. Do not use the local development server for internet hosting. For Render keep the single-worker command to ensure session and rate-limit state is consistent. Restart invalidates sessions. Do not store the key in a .env file committed to Git.

Tests: python -m unittest -v test_studio.py. Mocked provider tests are not live synthesis tests.

POP-OUT STUDIO
After sign-in, choose POP-OUT STUDIO. The local motion-effects mode renders
MP4s using Pillow and FFmpeg, with no AI charges. Use transparent PNGs for a
cutout effect. It does not synthesize independent bodily movement.
Upload a photo, choose your format/effect/duration, enter your branding,
generate, download, and pause the video to export a clean PNG thumbnail.
Brand fields are saved in your browser only.
Optional AI cinematic motion: set RUNWAYML_API_SECRET in the existing Render
Environment (never in source). This enables Runway Seedance 2.5 Flash
image-to-video jobs. Review the provider's credit pricing and permissions.
The provider generates motion from the uploaded image and prompt; brand
overlays are only applied automatically in local mode. Download the provider
result and import it to capture a thumbnail. AI task tracking is in-memory;
keep the session open. Generated files are not retained by the studio.
The AI route is optional; the rest of the studio works without a new API key.
No live AI generation has been tested without a provider key.

AI VIDEO (cloud renderer)
Open AI VIDEO after logging in. Upload your own JPEG/PNG/WebP starting
frame (up to 3 MB), describe movement, choose 3 or 5 seconds, and approve
one paid render. The example button fills only a motion prompt; personal
images are not stored in the public repository. Preview or download results
promptly (provider retains them for 30 minutes).

Required server-side environment variables: MK1_GPU_ENDPOINT_ID,
MK1_GPU_API_KEY, MK1_GPU_HOURLY_USD. Never commit the actual values.
Use one max GPU worker, zero active workers, a 15-minute execution timeout,
and monitor billing. The cost estimate does not include startup/storage.
This is an owner-only pilot. Live GPU generation has not yet been tested.
