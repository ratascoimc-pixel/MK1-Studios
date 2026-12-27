MK1 STUDIOZ — Production workflow update
Updated: 2026-12-27 13:56 EST

INSTALL IN EXISTING MK1-STUDIOS REPOSITORY
1. Extract the ZIP. Upload all files in the ZIP to the ROOT of
   ratascoimc-pixel/MK1-Studios, replacing files with matching names.
   Keep all other existing repository files, icons, dependencies and settings.
   Do NOT upload to mk1-video-engine. The Runpod worker is unchanged.
2. Commit to main, wait for Render to finish the new deployment, then reload
   https://mk1-studios.onrender.com/ and sign in. Existing passwords, API keys,
   GPU endpoint ID and rate remain unchanged. Prompt building uses the existing
   OPENAI_API_KEY. Optional STUDIO_PROMPT_MODEL overrides gpt-4.1-mini.
3. Test without paid GPU use first: open AI VIDEO, type an action, choose mode,
   build prompt (uses OpenAI API), then review the editable prompt. Speak
   records up to 60 seconds; stop to transcribe and build a prompt. Browser
   microphone permission is required. Actual GPU render still requires
   checkbox and per-render approval dialog.
4. Select AI pop-out for a screen-crossing interaction. Use a complete starting
   scene, with person on a screen and all physical props visible. The mode
   improves prompt construction; it does not guarantee generated anatomy,
   object interaction, or screen-crossing precision. The model is unchanged.
5. Save completed clips with Save to STUDIOZ or Send to video editor. Generate
   narration on the Narration screen, which now starts blank. To import a script
   use the text file picker, paste a script, or open a prepared draft link
   /#draft=URL-encoded-script (limit 3500 characters; only imported as text;
   no automatic API calls). This is not silent remote upload.
6. Video + narration: select saved clips and audio (or upload files), choose
   timing and combine. The editor replaces existing audio with a voiceover.
   If narration is longer, choose final-frame hold or trim to video length.
   No lip synchronization or new frames are generated. Limits: 24 MB input
   video, 12 MB audio, 2 minutes per input, 32 MB output.
7. Saved media lives inside this browser's persistent IndexedDB storage.
   Reopening the site in the same browser preserves the saved copies.
   Clearing site data or using another browser/device may remove/access none.
   Download backups. Cross-device cloud storage is not implemented yet.
8. Actual owner GPU cost stays available inside a collapsed private estimate;
   no subscriber billing or subscriptions are being changed. Existing payment
   consent stays checked after render submission. A separate confirmation
   remains required for each paid render.

Tests: python -m unittest -v test_studio test_cloud_video test_popup test_production
Local results: 30 passed, including real FFmpeg media combination with both
timing modes, authentication/CSRF, mocked transcription and prompting.
Existing Realtime WebSocket wire test was not run because websocket-client
isn't installed locally; it remains in requirements.txt for deployment.
JavaScript syntax checked with node --check. Live OpenAI, GPU, microphone,
browser persistence and Render deployment still need owner verification.
No paid calls were made during development.
