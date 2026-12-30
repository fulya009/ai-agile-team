# AI Agile Team — extension (TypeScript + React)

The production build of the side panel: **TypeScript + React 19** on a
**Vite + CRXJS** Manifest V3 pipeline. Same UI as the zero-build `../extension`
version, but typed, componentised, and bundled.

## Stack
- Manifest V3 (CRXJS `defineManifest`, typed)
- React 19 + TypeScript (strict)
- Vite build, `@crxjs/vite-plugin` for the MV3 glue + HMR
- `fetch` + `EventSource` to the FastAPI backend

## Develop / build
```bash
npm install
npm run dev      # HMR dev build -> load the printed dist/ folder unpacked
npm run build    # typecheck + production build into dist/
npm run typecheck
```

## Load in Chrome
1. `npm run build`
2. `chrome://extensions` → enable **Developer mode**
3. **Load unpacked** → select this folder's **`dist/`**
4. Make sure the backend is running on `http://localhost:8000`, click the icon,
   open the side panel, and run the team.

## Layout
```
manifest.config.ts     typed MV3 manifest
vite.config.ts         vite + react + crx
index.html             side-panel entry
src/
  main.tsx             React mount
  SidePanel.tsx        form + live transcript (hooks, auto-scroll, cleanup)
  api.ts               startRun() + openStream() SSE client
  types.ts             shared types
  components/
    MessageCard.tsx    one agent message + its structured detail
  styles.css
  background.ts        opens the side panel on icon click
```
