# Gamer Type Quiz (playnxt.io/gamer): Design

Date: 2026-12-16. Status: draft for Tom's approval. Builder check done.

## Intent and the why

PlayNxt has about 150 monthly users. Tom needs levers that bring in people who have never heard of the app. The quiz is a front door: a silly, shareable "what type of gamer are you" quiz on playnxt.io that anyone can take in a browser, with no install and no account. The result is a gamer type plus three real games picked by the PlayNxt engine, so the quiz doubles as a free taste of the product. From there, people install the app to get picks every night.

Tom will post it himself, mostly on Reddit and TikTok.

## Goals

- Bring new people to PlayNxt through Reddit and TikTok posts and the shares they spark.
- Be fun enough that people retake it and share their result without being asked twice.
- Show the product working: every result ends with three real picks from the live engine.
- Hand off to the app cleanly: store buttons carry the quiz as the install source, and an installed app can open straight to picks for the person's type.

## Non-goals

- Replacing or adding steps to the app's first launch. The core app experience stays as it is.
- Accounts, saved results, leaderboards or comments.
- Personalized share images with the person's own game covers. That is version 2 (see Approaches).
- Making anything premium. The quiz and its picks are free.

## Anti-goals (failure even if it works)

- It reads like an ad. Reddit gamer communities will bury it. The app pitch comes only after the result, never before.
- An install wall or email gate anywhere before the result.
- Roasts that are mean about who someone is, or anything that would embarrass PlayNxt in a store review or a screenshot.
- Same answers in, same boring result out: retakes must feel different.
- Slow on a phone over cellular. Most people arrive from a TikTok bio link or the Reddit app.

## Constraints

- Tone (Tom's call): outrageous and bombastic. Absurd confidence, wild exaggeration, fake stats said like facts, ALL CAPS where it counts. Roast the player's habits, never the player; nothing mean about identity. PG. No real people and no political catchphrases or impressions, so the comments don't turn into a politics fight.
- Copy rules: plain and warm, sounds like a real person, no em dashes or en dashes.
- Lives in the existing `playnxt-web` repo (Vite + React SPA, Vercel serverless functions in `api/`, GA4 via `src/analytics.js`, Vercel Analytics).
- Picks come from the existing public engine endpoint the site already calls (`getRecommendations` in `src/api.js`). Engine rules hold: three picks with explanations, never empty, works anonymously.
- Short, memorable address for TikTok bios: `playnxt.io/gamer`. (`/quiz` is already the site's "What should I play tonight?" picker, and scenario pages link into it, so the gamer quiz takes `/gamer`.)
- iOS gives no install referrer. A result can only follow a brand-new iPhone user into the app if they come back and tap an "Open in PlayNxt" link after installing. Android passes it through the Play install referrer, which the app already reads (`mobile-app/src/services/attributionService.ts`).

## Approaches

1. **Custom quiz on playnxt.io with one image per type. Chosen.** Content in one file, scoring in the browser, picks from the existing engine endpoint. Each type gets two pre-made share images (wide for Reddit link previews, tall for TikTok). About the size of one 1.8.0 feature. Chosen because it is fast on a phone, the images can be polished since there are only about 18 of them, and Tom can make his first TikToks from them.
2. **Same quiz, but a share image generated per result** showing the person's own three game covers. More personal and more shareable, but a server-rendered image per result is more to build and more to break on launch day. Planned as version 2 once the quiz shows it spreads.
3. **Off-the-shelf quiz tool (Typeform, Interact, Outgrow).** Live in a day, but it can't use the PlayNxt engine for picks or hand off to the app, looks generic, and costs a monthly fee. Dropped because the real picks are the hook.

## The design

### How it plays

1. Landing at `/gamer`: a one-line hook ("What kind of gamer are you, really?") and a Start button. Nothing about the app yet.
2. One platform question first ("What do you play on?", multi-select: PC, PlayStation, Xbox, Switch, Mobile). Not scored; it only filters the picks. "A bit of everything" is allowed.
3. Eight scored questions, one per screen, each an absurd situation with four answers. Tap an answer and it moves on. A thin progress bar, no back button needed (allowed if cheap).
4. A short reveal moment, then the result.

### Traits and types

- Five trait axes, each scored from answers: **chill vs chaos**, **solo vs squad**, **story vs skill**, **quick hit vs marathon**, **cozy vs spooky**.
- Every answer adds small amounts to one or more axes.
- About 16 regular types, each defined by a target trait profile (for example "The Side Quest Goblin": chill, solo, story, marathon). The result is the nearest type to the player's final trait profile.
- Two rare types triggered by extreme profiles (for example maxed chaos plus maxed squad), so people have something to brag about. Target: each rare type lands for roughly 1 to 3 percent of random runs.
- Each type has: a name, a one-line roast, a two or three sentence description that feels true, and two or three "you probably..." lines.

### Getting different results on retakes

- A pool of about 25 scored questions. Each run draws 8, with every axis covered at least once and no axis more than three times.
- The answer order within each question is shuffled.
- The three picks come from the exact trait profile, not just the type, so two people with the same type usually get different games.

### Content

All types, roasts, descriptions, icons and the 25 questions are in `docs/quiz/gamer-quiz-content-draft.md` (draft 2). That file is the source the builder turns into the quiz's content file.

### Picks

The final trait profile maps onto the inputs the site's engine call already takes:

- quick hit vs marathon → time available (15, 30, 60, 90 or 120 minutes)
- chill vs chaos → energy and mood (`wind_down`, `casual`, `focused`, `intense`)
- solo vs squad → session type
- story vs skill, plus cozy vs spooky → a short genre list (spooky leans in the `horror` tag)
- the platform answer → platforms

No API change is needed. The engine treats `genres` as a filter on `play_style` and `genre_tags` and silently drops it when nothing matches, so the builder first pulls the catalog's real tag vocabulary and maps cozy, spooky, story and skill onto tags that exist (spooky to `horror` is confirmed). To keep the reveal fast despite Cloud Run cold starts, the site pings the API when the quiz starts and requests picks as soon as the last answer is tapped, with the reveal animation covering the wait. Each pick shows its cover and the engine's "why this fits" line, using the site's existing pick card. A "Show me three more" button rerolls using the same inputs.

### The result screen

```
┌─────────────────────────┐
│  YOU ARE                │
│  THE SIDE QUEST GOBLIN  │
│  "You have 41 hours in  │
│  a game and have never  │
│  seen the main story."  │
│                         │
│  Your 3 games tonight:  │
│  [cover] [cover] [cover]│
│                         │
│  [Share my type]        │
│  [Get picks every night]│
│  Retake                 │
└─────────────────────────┘
```

- **Share my type:** uses the phone's share sheet where available, otherwise copies the link. A "Save image" option downloads the tall image for TikTok and Instagram.
- **Get picks every night:** goes to the App Store or Play Store with the source and the type attached (`utm_source=gamer-quiz&utm_campaign=<type-slug>` on Android, which the app's existing referrer parser already reads). On a phone with the app installed, an "Open in PlayNxt" link opens the app straight to picks for that type.
- **Retake** starts a new run with freshly drawn questions.

### Shared links

- A shared link is `playnxt.io/gamer/r/<type-slug>`. It is server-rendered (like the existing `/pick/` pages) so Reddit, Discord and iMessage previews show the type's wide image and a title like "I'm The Side Quest Goblin. What are you?"
- The page shows the type and its roast, and the main button is "Take the quiz". It does not show the sharer's three picks, so the link is the same for everyone with that type and caches well.

### Images

- Two static images per type (about 18 types): wide 1200x630 for link previews and tall 1080x1920 for TikTok and Instagram.
- Tom's call: bold typography plus one big icon per type (starting icons are in the content draft), in the PlayNxt brand colors, with `playnxt.io/gamer` on the image. Generated from one shared template by a render script in the repo, so changing copy regenerates all of them. Tom approves the look before launch. Custom illustrations for the most shared types can come later.

### App hand-off (small, rides the next app build)

- **Android:** when the install referrer has `utm_source=gamer-quiz` and a known type, the first Play tab visit shows one card: "Your picks as The Side Quest Goblin", which starts a session with the same mapped inputs. It shows once and can be dismissed.
- **iOS and installed apps:** the "Open in PlayNxt" link on the result page points at a separate path, `playnxt.io/gamer/open/<type-slug>`, which opens the app to the same card. Only `/gamer/open/*` is added to the app link paths (`api/aasa.js`, `api/assetlinks.js` and the app's `linking.js`). `/gamer` and the shared `/gamer/r/*` pages stay in the browser, so a shared link always shows the web page and its preview, even on a phone with the app installed. If the app isn't installed, `/gamer/open/<slug>` falls back to the store.
- The "Open in PlayNxt" button stays hidden behind a site flag until the app build with the hand-off is live in both stores.
- This is not folded into 1.8.0. The web quiz ships first on its own, since it needs no app release. The hand-off joins the next app build after 1.8.0. Until then, store buttons still carry the quiz as the install source.

### Measuring it

- Site (GA4): `quiz_start`, `quiz_answer` (question id only), `quiz_complete` (type), `quiz_share` (method), `quiz_store_click` (store, type), `quiz_open_app`, `quiz_retake`, `quiz_reroll`.
- App: installs with `install_source=gamer-quiz` (Android), and `quiz_handoff_opened` when the hand-off card is used.
- What success looks like: completion rate from start, share rate, store clicks per completion, and quiz installs on Android, checked about two weeks after Tom's first posts. Tom sets the targets once there is a baseline.

## Decided by Tom

- The quiz's job is bringing in new people, not changing the app's first launch.
- Reddit and TikTok, posted by Tom.
- Silly and outrageous, with results that change based on answers. The roast level in this doc is right.
- Approach 1 now, approach 2 later.
- Turn the outrageousness up: the bombastic voice in content draft 2.
- Share images are bold type plus a big icon per type.

## Calls I made (Tom can override)

- I write the first draft of every type, question and roast; Tom edits for voice. Draft 2 is in `docs/quiz/gamer-quiz-content-draft.md`. The content check (no dashes, image text length limits) gates it in tests.
- The quiz asks what you play on, unscored, so picks fit the player's platforms.
- No new API endpoint: traits map onto the engine inputs the site already sends. (Earlier I said there'd be a new endpoint. Looking at the site, it isn't needed.)
- Shared links show the type, not the sharer's picks.
- Correction to what I said earlier about iPhone: the app can't tell a brand-new iPhone install came from the quiz, so there is no "tap your type" row for everyone. iPhone users get to their type's picks through the "Open in PlayNxt" link after installing.
- The hand-off waits for the next app build; 1.8.0 is not held for it.
- The quiz is free. Vibe search is the one real premium candidate in 1.8.0 (a free daily allowance, unlimited for premium), decided after launch usage is known.

## Left to the builder

- Visual design within the PlayNxt brand, layout, animation and the reveal moment.
- Exact trait weights, type profiles and the question draw, tuned so a simulation of random runs gives no regular type more than about 12 percent and each rare type 1 to 3 percent.
- The trait-to-engine-input mapping thresholds.
- Tests: scoring (every type reachable, distribution check by simulation), the mapping, a content check (no dashes, length limits for image text), and the shared-link page.
