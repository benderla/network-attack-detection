# Pocock skills source

- Upstream: https://github.com/mattpocock/skills
- Revision: `558baad362af1352fb24c7998d758ba15ed8d581`
- License: MIT, included in `.agents/skills/POCOCK-LICENSE.md`.

Keep only frequently used skills locally. Read other skills from the pinned upstream revision when needed, including their supporting files. Engineering skills live under `skills/engineering/<name>/` and productivity skills under `skills/productivity/<name>/`.

Review upstream changes before updating the pin and refresh matching files together. Automatic skill discovery depends on the runtime. Record manual use and any unavailable steps.

CI runs `python scripts/check_skills.py` to verify the pinned Git blobs.
When updating the pin, compare each file with upstream and update
`pocock-skill-hashes.json` in the same change. This check verifies files.
Record native invocation only when the runtime provides an invocation trace.
Otherwise record the skill as applied manually.
