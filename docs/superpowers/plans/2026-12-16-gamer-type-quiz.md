# Gamer Type Quiz Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A bombastic "what type of gamer are you" quiz at playnxt.io/gamer that gives every player a shareable type and three real PlayNxt picks, then hands off to the app.

**Architecture:** Phase 1 is web only, in `playnxt-web`. The quiz is a new React screen mounted at `/gamer`. Content lives in one JSON file. Scoring runs in the browser. Picks come from the existing `getRecommendations` call. A server-rendered page serves shared links at `/gamer/r/<slug>`, and pre-rendered PNGs supply link previews and TikTok images. Phase 2 starts after 1.8.0 merges: a small app hand-off in `PlayNxt/mobile-app`, then a site flag flip.

**Tech Stack:** Vite + React 18, Vercel serverless functions (`api/*.js`, ESM), Vitest, GA4 via `src/analytics.js`. The image script uses `satori` + `@resvg/resvg-js` (dev only). The app uses Expo SDK 54 / React Native 0.81, with jest.

**Spec:** `docs/superpowers/specs/2026-12-16-gamer-type-quiz-design.md`. Content source: `docs/quiz/gamer-quiz-content-draft.md` (draft 2). Both are in the PlayNxt repo.

## Global Constraints

- Address: `playnxt.io/gamer`. Shared links: `/gamer/r/<slug>`. App open links: `/gamer/open/<slug>`. Leave the existing `/quiz*` picker routes untouched.
- Copy is Tom's. Use the text in content draft 2 exactly; don't rewrite any of it. No em or en dashes anywhere in user-facing text.
- Show no app pitch before the result. Nothing asks for an install, an account or an email before the result.
- The quiz and its picks are free and anonymous.
- Store links:
  - iOS: `https://apps.apple.com/us/app/playnxt-game-recommendations/id6757089064?pt=128357651&ct=gamer-quiz&mt=8`
  - Android: `https://play.google.com/store/apps/details?id=com.playnxt.app&referrer=utm_source%3Dgamer-quiz%26utm_campaign%3D<slug>`
- Engine enums:
  - `energy_mood`: `wind_down|casual|focused|intense`
  - `session_type`: `solo|multiplayer|any`
  - `time_available`: one of `15,30,60,90,120`
  - platform ids: `pc|playstation|xbox|switch|mobile`
  - genre ids (from `mobile-app/src/config/genres.ts`): `narrative, action, puzzle, strategy, sandbox_creative, rpg, fps, simulation, sports, horror, platformer, racing, roguelike, survival, indie`
- The "Open in PlayNxt" button and the `/gamer/open/*` app-link entries stay off until Task 9.
- Branches: web on `feat/gamer-quiz` in `playnxt-web`. App on `feat/gamer-quiz-handoff`, cut from PlayNxt `main` after `feat/1-8-features` merges. No pushes, deploys or merges without Tom.

## Review Focus

1. **The API is cold, slow or down at the reveal.** The type, roast and share buttons must still show. The picks area shows a waiting line after 4s, and a "Try again" on failure. The result is never blocked (Task 4 test).
2. **In-app browsers (TikTok, Reddit) with no `navigator.share` and no clipboard.** Share falls back to a visible, selectable link field. Nothing throws (Task 4 test).
3. **A bad or unknown slug on `/gamer/r/<slug>` or `/gamer/open/<slug>`, including markup in the slug.** It returns a 200 generic page with "Take the quiz". Nothing is reflected unescaped (Task 5 test).
4. **The player picks no platform, or every platform.** `platforms` goes to the engine as `null`, never `[]` (Task 3 test).
5. **A fast double tap on an answer.** It records one answer and never skips a question (Task 4 test).

---

## Phase 1: Web quiz (`playnxt-web`, branch `feat/gamer-quiz`)

### Task 1: Content file and content checks

**Files:**
- Create: `src/gamer/content.json`
- Create: `src/gamer/content.test.js`

**Interfaces:**
- Produces: `content.json` with this shape, used by every later task:
  - `axes`: `["chaos","squad","skill","marathon","spooky"]`. These are the positive poles. The negative poles are `chill, solo, story, quick, cozy`.
  - `tagDeltas`: maps each of the 10 pole tags to `{ axis, delta }`, where delta is +1 for a positive pole and -1 for a negative one.
  - `platformQuestion`: `{ prompt, options: [{ id, label }] }`, where `id` is `pc|playstation|xbox|switch|mobile`.
  - `types`: an array of `{ slug, name, icon, profile: { chaos, squad, skill, marathon, spooky }, rare: false | { min?: {axis: n}, max?: {axis: n} }, roast, description }`.
    - Profile values are -1, 0 or 1.
    - A slug is kebab-case without "the" (for example `side-quest-goblin`).
    - Rare types list their rules and keep a profile anyway, for completeness.
  - `questions`: an array of `{ id, prompt, answers: [{ id, text, tags: string[] }] }`, with exactly 4 answers each.

- [ ] **Step 1: Write the failing tests** in `content.test.js`
  - `has 16 regular and 2 rare types`
  - `has 25 questions with 4 answers each, unique question and answer ids`
  - `every answer tag is one of the 10 pole tags`
  - `slugs are unique kebab-case, matching /^[a-z0-9]+(-[a-z0-9]+)*$/`
  - `no user-facing string contains — or –`. Walk every string in the JSON.
  - `name <= 32 chars and roast <= 170 chars`. These are the image text limits.
  - `the platform options are exactly pc, playstation, xbox, switch, mobile`
  - `rare rules: final-boss requires min chaos/squad/skill; retired-adventurer requires max chaos (chill), max spooky (cozy), min marathon`

- [ ] **Step 2: Run to verify they fail**
  Run `npx vitest run src/gamer/content.test.js`. Expected: FAIL, because the module isn't found.

- [ ] **Step 3: Write `src/gamer/content.json`**
  - Transcribe draft 2 exactly: names, icons, roasts, descriptions, prompts, answer texts and bracket tags.
  - Profiles come from the draft's "Profile" column: a listed pole is ±1, an unlisted axis is 0.
  - Rare rule starting values are 0.75, for example `final-boss: { min: { chaos: 0.75, squad: 0.75, skill: 0.75 } }`. Task 2 may tune these numbers.

- [ ] **Step 4: Run to verify they pass.** Expected: PASS.

- [ ] **Step 5: Commit** `feat(gamer): quiz content from draft 2`

### Task 2: Question draw, scoring and type pick

**Files:**
- Create: `src/gamer/scoring.js`
- Create: `src/gamer/scoring.test.js`

**Interfaces:**
- Consumes: `content.json` (Task 1).
- Produces:
  - `drawQuestions(questions, rng = Math.random, n = 8) -> Question[]`. Returns the drawn questions, each with its answers shuffled.
  - `scoreAnswers(answers: {tags: string[]}[], tagDeltas) -> Traits`, where `Traits` is `{ chaos, squad, skill, marathon, spooky }`, each in [-1, 1].
  - `pickType(traits, types) -> Type`.
  - `makeRng(seed: number) -> () => number`, a seeded mulberry32 generator for tests and the simulation.

Rules the tests pin:
- A question touches an axis when any of its answers has a tag on that axis.
- `drawQuestions` returns n distinct questions in which every axis is touched by at least 3 of them. It uses rejection sampling, up to 200 tries, then falls back to the last draw.
  - This replaces the spec's "no axis more than three times", which can't apply because every question touches several axes.
  - It shuffles each question's answers with the same rng.
- `scoreAnswers`: for each axis, sum the deltas on that axis, then divide by the number of answers that touched it. An untouched axis is 0.
- `pickType` checks rare types first:
  - A rare type matches when every `min` axis is at or above its value and every `max` axis is at or below its negated value. For example, `max: { chaos: 0.75 }` means chaos ≤ -0.75.
  - Otherwise it returns the regular type with the smallest squared distance between `traits` and `profile * PROFILE_SCALE`. `PROFILE_SCALE` starts at 0.6.
  - Ties go to the earlier type in the list.

- [ ] **Step 1: Write the failing tests**
  - `drawQuestions returns 8 distinct questions, every axis touched by >= 3, answers shuffled but same set`, with seed 1.
  - `drawQuestions is deterministic for a seed`.
  - `scoreAnswers averages per touched axis`: tags `[["chill","cozy"],["chaos"],["solo"]]` give chaos 0, spooky -1, squad -1, skill 0, marathon 0.
  - `pickType returns final-boss for {chaos:1,squad:1,skill:1,marathon:0,spooky:0}`.
  - `pickType returns retired-adventurer for {chaos:-1,squad:0,skill:0,marathon:1,spooky:-1}`.
  - `pickType returns backlog-dragon for all zeros`.
  - `pickType returns side-quest-goblin for its own scaled profile`, and the same for every regular type.
  - `simulation: 20000 seeded runs with random answers`:
    - every regular type gets between 1% and 12% of runs;
    - each rare type gets between 1% and 3%.

- [ ] **Step 2: Run to verify they fail.** Run `npx vitest run src/gamer/scoring.test.js`. Expected: FAIL.

- [ ] **Step 3: Implement the four functions in `src/gamer/scoring.js`**
  - If the simulation is out of range, tune `PROFILE_SCALE`, the rare thresholds in `content.json`, and answer tags only where a tag is clearly off.
  - Never edit copy text.
  - Put the final distribution table in the commit message.

- [ ] **Step 4: Run to verify they pass.** Expected: PASS.

- [ ] **Step 5: Commit** `feat(gamer): question draw, scoring and type pick`

### Task 3: Traits to engine inputs, plus a live sample check

**Files:**
- Create: `src/gamer/engineInputs.js`
- Create: `src/gamer/engineInputs.test.js`
- Create: `scripts/check-gamer-picks.mjs`

**Interfaces:**
- Consumes: `Traits` (Task 2).
- Produces: `traitsToRequest(traits, platformIds: string[]) -> { timeAvailable, energyMood, genres, platforms, sessionType, discoveryMode }`. Its output feeds `getRecommendations` and `rerollRecommendations` in `src/api.js` unchanged.

Mapping (exact values):

- **timeAvailable**, from marathon `m`:

  | m | minutes |
  |---|---|
  | < -0.6 | 15 |
  | < -0.2 | 30 |
  | < 0.2 | 60 |
  | < 0.6 | 90 |
  | otherwise | 120 |

- **energyMood**, from chaos `x`:

  | x | mood |
  |---|---|
  | < -0.5 | `wind_down` |
  | < 0 | `casual` |
  | < 0.5 | `focused` |
  | otherwise | `intense` |

- **sessionType**, from squad `q`: ≥ 0.34 is `multiplayer`, ≤ -0.34 is `solo`, otherwise `any`.
- **genres**: an ordered list, capped at 2, with no duplicates. Add them in this order:
  1. spooky ≥ 0.34 → `horror`
  2. skill ≤ -0.34 → `narrative`
  3. skill ≥ 0.34: if marathon ≥ 0.34 and chaos ≤ 0, add `strategy`; else if marathon < 0, add `roguelike`; else add `action`
  4. spooky ≤ -0.34 → `simulation`

  Return `null` when the list is empty.
- **platforms**: `null` when `platformIds` is empty or has all 5 ids. Otherwise pass the ids through.
- **discoveryMode**: always `familiar`.

- [ ] **Step 1: Write the failing tests**
  - Exact outputs for:
    - the Side Quest Goblin profile ×0.6: 120 minutes, `wind_down`, solo, `["narrative"]`;
    - the Jump Scare Collector profile ×0.6: `["horror"]`;
    - the Factory Philosopher profile ×0.6: `["strategy","simulation"]`;
    - all zeros: 60 minutes, focused, any, `null`.
  - A boundary test at each threshold.
  - `platforms null for [] and for all five`; `["pc","switch"] passes through`.

- [ ] **Step 2: Run to verify they fail.** Expected: FAIL.

- [ ] **Step 3: Implement `traitsToRequest` in `src/gamer/engineInputs.js`.**

- [ ] **Step 4: Run to verify they pass.** Expected: PASS.

- [ ] **Step 5: Write `scripts/check-gamer-picks.mjs`**
  - For each type, build `traitsToRequest(profile × 0.6, [])`.
  - POST each to the live `/api/recommend`.
  - Print the type, the inputs, the three titles, and whether `fallback_applied` came back.
  - Run it with `node scripts/check-gamer-picks.mjs`. This only reads the API; it never writes anything.
  - Paste the output into the PR description.
  - If a type's genres trigger the fallback for most runs, adjust that type's mapping inputs (not the copy), then re-run.

- [ ] **Step 6: Commit** `feat(gamer): map traits to engine inputs, live picks check`

### Task 4: The quiz screen

**Files:**
- Create: `src/gamer/GamerQuiz.jsx`, `src/gamer/gamer.css`, `src/gamer/links.js`, `src/gamer/GamerQuiz.test.jsx`
- Modify: `src/main.jsx` (mount `GamerQuiz` when `window.location.pathname` starts with `/gamer`, otherwise `App`)
- Modify: `src/App.jsx` (add `export` to the existing `GameCard`; nothing else)
- Modify: `package.json` (devDependencies `@testing-library/react` and `jsdom` if they're missing)

**Interfaces:**
- Consumes:
  - `drawQuestions`, `scoreAnswers`, `pickType`, `traitsToRequest`
  - `getRecommendations` and `rerollRecommendations` from `src/api.js`
  - `trackEvent` from `src/analytics.js`
  - `GameCard` from `src/App.jsx` (props `{ game, index, entrance }`)
- Produces, in `links.js`:
  - `typeShareUrl(slug) -> 'https://playnxt.io/gamer/r/<slug>?utm_source=share'`
  - `storeUrl(store: 'ios'|'android', slug) -> string` (exact URLs from Global Constraints)
  - `openInAppUrl(slug) -> 'https://playnxt.io/gamer/open/<slug>'`
  - `OPEN_IN_APP_ENABLED = import.meta.env.VITE_GAMER_OPEN_IN_APP === 'true'`

Behavior:
- **Stages:** `intro → platform → question 1..8 → reveal → result`. Everything stays at `/gamer`, and a refresh returns to the intro.
- **Warm-up:** on mount, fire `fetch(<API origin>/health)` and ignore the result. The API origin is the API base with a trailing `/api` removed.
- **Picks timing:** when the 8th answer is tapped, call `getRecommendations(traitsToRequest(...))` straight away. Reveal for 1.6s (or 0s with `prefers-reduced-motion`), then show the result whether or not the picks have arrived.
- **Result screen**, top to bottom:
  - the icon, "YOU ARE", the name, the roast and the description;
  - "Your 3 games tonight", with picks shown through `GameCard`;
  - "Show me three more", using `rerollRecommendations` with `sessionId` and `excludedGameIds`;
  - Share my type, Save image, Get picks every night (both store buttons), "Open in PlayNxt" (only when `OPEN_IN_APP_ENABLED`), and Retake.
- **Share:**
  - Text: `I'm ${name}. What are you?` plus `typeShareUrl(slug)`.
  - Use `navigator.share`, then `navigator.clipboard.writeText`, then a visible read-only input showing the link, selected.
  - Save image is a link to `/gamer/<slug>-tall.png` with a `download` attribute.
- **Events** (`trackEvent`; params are flat strings or numbers, never answer text):
  - `quiz_start`
  - `quiz_answer { question_id, index }`
  - `quiz_complete { type }`
  - `quiz_share { method: 'native'|'clipboard'|'manual', type }`
  - `quiz_store_click { store, type }`
  - `quiz_open_app { type }`
  - `quiz_retake { type }`
  - `quiz_reroll { type }`

- [ ] **Step 1: Write the failing tests** (Vitest + Testing Library; mock `src/api.js` and `src/analytics.js`)
  - `plays intro → platform → 8 questions → result shows name and roast`, with a seeded rng injected through the `rng` prop. `GamerQuiz` takes `{ rng = Math.random }`.
  - `double tap on an answer records one answer`. Fire two clicks synchronously, then expect question 2 of 8 showing and one `quiz_answer`.
  - `result renders even when getRecommendations rejects; shows "Try again"`, and tapping it retries.
  - `shows the waiting line after 4s while picks are pending`. Use fake timers. The line is "Waking up the game engine. Worth the wait."
  - `share falls back to clipboard, then to a visible link field when both are missing`, with `quiz_share` methods `clipboard` and `manual`.
  - `Open in PlayNxt hidden when flag is off`.
  - `store buttons use storeUrl with the type slug`, plus `quiz_store_click`.
  - `no app pitch before the result`: no store link appears in the DOM until the result stage.

- [ ] **Step 2: Run to verify they fail.** Run `npx vitest run src/gamer`. Expected: FAIL.

- [ ] **Step 3: Build `GamerQuiz.jsx`, `gamer.css` and `links.js`**
  - The look is the builder's, within the site's existing palette in `src/styles.css`.
  - Tap targets are at least 44px. It must read well at 360px wide.
  - Lock answer buttons after the first tap until the next question renders.

- [ ] **Step 4: Run to verify they pass.** Run `npx vitest run`, the whole suite, since `App.jsx` changed. Expected: PASS.

- [ ] **Step 5: Check it in the browser.**
  - Run `npm run dev` and open `/gamer` at 375×812.
  - Play to a result and confirm the three picks load from the live API.
  - Confirm `/`, `/quiz` and `/quiz/mood` still behave as before.

- [ ] **Step 6: Commit** `feat(gamer): quiz screen at /gamer`

### Task 5: Shared result pages and the open fallback

**Files:**
- Create: `api/gamer.js`, `api/gamer.test.js`
- Modify: `vercel.json` (add two rewrites before the catch-all: `/gamer/r/:slug → /api/gamer?slug=:slug` and `/gamer/open/:slug → /api/gamer?slug=:slug&open=1`)
- Modify: `api/sitemap.js` (add `${SITE_ORIGIN}/gamer`)

**Interfaces:**
- Consumes: `content.json`, loaded with `createRequire(import.meta.url)('../src/gamer/content.json')`. Also `pageShell` and `esc` from `api/_shell.js`.
- Produces: `export function renderGamerPage({ slug, open }) -> { status: 200, html }` and a default `handler(req, res)`.

Page content:
- **Known slug:**
  - title `I'm ${name}. What are you?`
  - description: the roast
  - `og:image` `${SITE_ORIGIN}/gamer/${slug}-wide.png`
  - body: the icon, name, roast and description; the main button "Take the quiz" → `/gamer?utm_source=share_page`; small store buttons below.
- **`open=1`:** the same page, with "Get PlayNxt" store buttons first. This is what people see when the app isn't installed.
- **Unknown slug:** status 200, title "What kind of gamer are you, really?", generic image `/gamer/og-wide.png`, and only the "Take the quiz" button.
- Set `Cache-Control: public, s-maxage=86400`.

- [ ] **Step 1: Write the failing tests**
  - `known slug renders name, roast, og:image wide png, Take the quiz link`.
  - `unknown slug renders the generic page with status 200`.
  - `slug '<script>alert(1)</script>' is never reflected raw`. Assert the HTML doesn't contain `<script>alert`.
  - `open=1 puts store buttons first`.
  - `vercel.json has both gamer rewrites before the catch-all`.
  - `sitemap lists /gamer`.

- [ ] **Step 2: Run to verify they fail.** Run `npx vitest run api/gamer.test.js`. Expected: FAIL.

- [ ] **Step 3: Implement `api/gamer.js`.** Validate the slug against the content slugs; never put the raw query into the page. Update `vercel.json` and `api/sitemap.js`.

- [ ] **Step 4: Run to verify they pass.** Expected: PASS (full suite).

- [ ] **Step 5: Commit** `feat(gamer): shared type pages and open fallback`

### Task 6: Share images

**Files:**
- Create: `scripts/render-gamer-images.mjs`, `scripts/fonts/` (one heavy display TTF under the OFL licence, such as Inter ExtraBold, with its licence file)
- Create: `public/gamer/<slug>-wide.png` and `public/gamer/<slug>-tall.png` for all 18 types, plus `public/gamer/og-wide.png` and `public/gamer/og-tall.png` (generic)
- Modify: `package.json` (devDependencies `satori`, `@resvg/resvg-js`; script `"gamer:images": "node scripts/render-gamer-images.mjs"`)

**Interfaces:**
- Consumes: `content.json`.
- Produces: the PNG paths Tasks 4 and 5 already reference.

**Template (Tom's call: bold type plus one big icon):**
- Dark site background with the PlayNxt pink gradient `#f857a6 → #ff5858` as an accent.
- The icon is large, rendered from the Twemoji SVG for its codepoint (fetched at render time from `https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/svg/<codepoint>.svg`).
- Text: "YOU ARE", then the name, then the roast.
- `playnxt.io/gamer` sits at the bottom.
- Wide images are 1200×630. Tall images are 1080×1920, with text kept inside the middle 1080×1420 so TikTok's on-screen buttons don't cover it.
- The generic pair says "What kind of gamer are you, really?"

- [ ] **Step 1: Write the script and run** `npm run gamer:images`. Expected: 38 PNGs written; the script prints each path and size.
- [ ] **Step 2: Build a contact sheet.** Make `scripts/out/gamer-contact-sheet.png` (gitignored) showing every image, and send it to Tom.
- [ ] **Step 3: Tom approves the look.** Iterate the template until he says yes. Copy changes go back through `content.json`, then re-render.
- [ ] **Step 4: Commit** `feat(gamer): share images for every type`, with the PNGs.

### Task 7: Launch check

- [ ] **Step 1:** Run `npm test` and `npm run build`. Expected: all tests pass and the build succeeds.
- [ ] **Step 2: Vercel preview.** Push `feat/gamer-quiz` and open a PR. This needs Tom's OK to push. On the Vercel preview URL:
  - play the quiz on a phone-sized viewport;
  - open `/gamer/r/side-quest-goblin` and `/gamer/r/nonsense`;
  - check the link preview with a preview checker such as opengraph.xyz.
- [ ] **Step 3:** Confirm GA4 DebugView shows `quiz_start` through `quiz_complete` from the preview.
- [ ] **Step 4:** Tom merges. Vercel auto-deploys `main`.

---

## Phase 2: App hand-off (after `feat/1-8-features` merges)

### Task 8: Hand-off card in the app (`PlayNxt/mobile-app`, branch `feat/gamer-quiz-handoff`)

**Files:**
- Create: `src/config/gamerTypes.ts`, `src/components/GamerTypeCard.tsx`, `__tests__/gamerHandoff.test.js`
- Create (web repo): `playnxt-web/scripts/export-gamer-types.mjs`. It prints `gamerTypes.ts` from `content.json` + `traitsToRequest(profile × 0.6, [])`, so the app and the site agree.
- Modify:
  - `src/services/attributionService.ts`: after attribution loads, if `source === 'gamer-quiz'` and `campaign` is a known slug, store it once under `@playnxt_gamer_type_pending`.
  - `src/navigation/linking.js`: handle `https://playnxt.io/gamer/open/<slug>` with exact match `^/gamer/open/([a-z0-9-]{1,40})/?$` and a known slug. Store it as pending and navigate to the Play tab. Never pass the URL to React Navigation.
  - `app.config.js`: add an Android intent filter for `https://playnxt.io` with pathPrefix `/gamer/open/` and autoVerify, next to the `/s/` one.
  - `src/context/RecommendationContext.js`: `startGamerTypeSession(slug)`. It sets `sessionSource` to `'gamer_quiz'`, uses the type's request, and resets the collection, vibe and tonight state like the other starters.
  - `src/screens/PlayScreen.js`: render `GamerTypeCard` above the seasonal cards when a pending type exists.
  - `docs/ACTIVATION-TRACKING.md`: document the new events.

**Interfaces:**
- Produces:
  - `GAMER_TYPES: Record<string, { name: string; icon: string; request: { timeAvailable: number; energyMood: string; genres: string[] | null; sessionType: string } }>`
  - `getPendingGamerType(): Promise<string | null>`
  - `clearPendingGamerType(): Promise<void>`

**Card:**
- Copy: `${icon} Your picks as ${name}`, with a "See them" button and a dismiss ×.
- Tapping it calls `startGamerTypeSession`, then goes to Results.
- Either tapping or dismissing clears the pending type, so the card shows once.
- It uses theme tokens and a 44pt minimum target.
- Events: `quiz_handoff_shown { type }`, `quiz_handoff_opened { type }`, `quiz_handoff_dismissed { type }`.

- [ ] **Step 1: Write the failing tests**
  - `referrer utm_source=gamer-quiz&utm_campaign=side-quest-goblin stores the pending type once`.
  - `unknown campaign stores nothing`.
  - `/gamer/open/side-quest-goblin sets pending and navigates to Play`.
  - `/gamer/open/../x, /gamer/open/UNKNOWN, /gamer/r/side-quest-goblin are ignored`.
  - `card renders only with a pending type; tap starts a gamer_quiz session with the table's request and clears it; dismiss clears it`.
  - `startGamerTypeSession resets seasonal collection and vibe state`.
- [ ] **Step 2: Run to verify they fail.** Run `npx jest __tests__/gamerHandoff.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement.** Generate `gamerTypes.ts` with the web script, then make the changes listed above.
- [ ] **Step 4: Run the full suite.** Run `npx jest` and `npx tsc --noEmit -p .`. Expected: PASS and clean.
- [ ] **Step 5: Commit** `feat(app): gamer quiz hand-off card`. It ships in the next app build after 1.8.0.

### Task 9: Turn on "Open in PlayNxt" (`playnxt-web`)

Do this only after the Task 8 build is live in both stores.

**Files:**
- Modify: `api/aasa.js` (components: `[{ '/': '/s/*' }, { '/': '/gamer/open/*' }]`), `api/wellKnown.test.js`

- [ ] **Step 1: Write the failing test** `aasa includes /gamer/open/* and not /gamer or /gamer/r/*`.
- [ ] **Step 2: Run to verify it fails.** Run `npx vitest run api/wellKnown.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement it.** Then set `VITE_GAMER_OPEN_IN_APP=true` in Vercel production (Tom's OK).
- [ ] **Step 4: Run to verify it passes**, then commit `feat(gamer): open type picks in the app`.
- [ ] **Step 5: On a real iPhone and Android phone with the new build**, tap "Open in PlayNxt" and confirm the card appears. Then confirm a shared `/gamer/r/` link still opens in the browser.
