# Contributing

Thanks for helping. Bug reports, fixes and new skills are all welcome. If you made a film with these skills, please share it in [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Real use is the most useful feedback.

## 🗂️ Repository layout

```text
cutmatic/
├── .claude-plugin/         marketplace.json: one plugin per category (the groups in npx skills)
├── skills/                 ← npx skills scans here: skills/<category>/<skill>/SKILL.md
│   └── media/              25 video-editing skills
├── shared/
│   ├── py/editkit/         shared Python (paths, timeline maths, ffmpeg, locks…)
│   └── schemas/            JSON schemas for every file in the .edit/ workspace
├── studio/                 the page of video-studio (TypeScript); `npm run build` writes it into the skill
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  pytest suite with synthetic footage fixtures
```

Each skill folder stands alone: `SKILL.md`, `scripts/`, `references/`, `assets/`, plus a copy of `shared/` made by `tools/sync_shared.py`. CI checks that the copies match.

Skills never call each other, with one exception: `video-studio` runs the mix, render and check skills when the user presses Export, because no agent is there to do it. They share JSON files in a `.edit/` workspace with published [schemas](shared/schemas), so each one can be used on its own or swapped for your own.

## 🤝 Adding a skill

This repo is for video skills. Skills for anything else belong in [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).

1. Create `skills/<category>/<skill-name>/` with lowercase letters, digits and hyphens. Names must be unique across categories.
2. Add a `SKILL.md` with YAML frontmatter. `name` must match the folder name. `description` should say what the skill does and when to use it, because that is how the agent decides to load it.

   ```markdown
   ---
   name: code-review
   description: What this skill does, and the situations in which the agent should use it.
   ---

   # Code Review

   Instructions for the agent…
   ```

3. Add it to the category's `README.md`.
4. List its path under the `<category>-skills` plugin in `.claude-plugin/marketplace.json` (a new category gets a new plugin). That plugin is the skill's group in `npx skills add`. A skill left out lands in "Other" and fails `tests/test_repo.py`.
5. Add it to the catalog in the main `README.md` and its 9 translations.
6. Check it locally:

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```
