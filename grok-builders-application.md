# Korean script-to-video workflow

## What I’m building

I’m building a workflow for turning Korean scripts into short narrated videos. On a recent 61-second vertical video, I generated motion clips in Google Vids, recorded the Korean narration with ElevenLabs, and assembled the clips, captions, and music locally with Python and FFmpeg. One editing decision mattered throughout the piece: each visual change had to land on the phrase it illustrated, even when a Korean sentence ran across two shots.

## How I would use Grok

My pipeline already prepares a Grok video prompt for each scene and can assemble the resulting clips by scene number. I’d use Grok to test a specific production problem: when a character makes the wrong gesture, can I regenerate just that shot while keeping the character, framing, and narration timing consistent? I’d start with the same script and reference images, compare the replacement shots in the finished edit, and share the prompts and examples that show where continuity holds or breaks.
