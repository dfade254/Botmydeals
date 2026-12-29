# Hushbox: private AI chat for phones

An Android and iPhone app that runs AI models on the phone itself. Chats need no account and no
internet once a model is downloaded. "Hushbox" is a working name.

| | |
|---|---|
| Chat | Any GGUF model, through llama.cpp (`llama.rn`). Streams, can be stopped and retried |
| Models | Checks the phone's memory and suggests one; searches Hugging Face and says what fits |
| Downloads | Continue in the background, can be paused, and are checked before use |
| Pictures | One 512 × 512 picture at a time, on the phone (`react-native-executorch`) |
| Privacy | Chats are saved only on the phone. No analytics. Left out of Android backups |

## Rename it

Edit `brand.json` (name, tagline, app ID, support email, privacy page). Colours are in `src/theme.ts`
and the icon is in `assets/`. **Choose `appId` before the first store release: it can never change.**

## Get it on an Android phone

On GitHub: **Actions → Mobile app → the latest run → Artifacts → `hushbox-android`**. Unzip it, open the
`.apk` on the phone and allow the install. This build is signed with a test key, so it's for trying
out, not for the Play Store.

## Work on it

```bash
npm install
npm test                 # core logic
npm run test:live        # the model links, against the real Hugging Face
npm run typecheck
npm run web              # the screens in a browser, with sample answers (no AI runs there)
npm run android          # on a phone or emulator (needs Android Studio)
npm run ios              # needs a Mac; use a real iPhone for AI
```

`android/` and `ios/` are generated from `app.config.ts`, so don't edit them by hand.

## Where things are

- `src/lib/`: plain logic, no phone needed. Which models fit, search, trimming long chats, Markdown.
- `src/platform/`: everything that touches the phone. Each `*.web.ts` is a stand-in for the browser.
- `src/store.ts`: the app's state and actions. `src/screens/`: what you see.

## Before a store release

- [ ] Final name, checked for trademarks and in both stores; final `appId`.
- [ ] `supportEmail`: turns on the "Report answer" button. Google Play requires a way to report AI content.
- [ ] `privacyUrl`: both stores require a privacy policy.
- [ ] A release signing key, and store developer accounts.
- [ ] Test on real phones: a low-memory one, a recent one and an iPhone.
- [ ] Picture prompts are only screened for sexual words. Decide whether that's enough for your audience.
- [ ] iPhone: keep model files out of iCloud backup.

## Licences

The app's own code is new. It uses llama.cpp, llama.rn, React Native ExecuTorch and Expo (all MIT).
Suggested chat models are Apache 2.0 or MIT. The picture model is OpenRAIL++: commercial use is
allowed, and its list of banned uses must be passed on to your users in your terms.

Not used: the code of Off Grid (`off-grid-ai/OGAM`), the app that inspired this one. Its current
version needs private packages to build, and the Android picture engine it credits (`local-dream`)
is licensed for non-commercial use only.
