// Default backend URL baked into the build. After you deploy to Render, set
// this to your service URL (or override it in the extension's Settings).
// The Render Blueprint names the service "ai-agile-team-api", so the URL is
// usually https://ai-agile-team-api.onrender.com — adjust if Render added a
// random suffix.
export const DEFAULT_BACKEND = "https://ai-agile-team-api.onrender.com";

// Sensible default model for bring-your-own-key users.
export const DEFAULT_MODEL = "claude-sonnet-4-5";
