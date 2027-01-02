# Chrome Web Store listing — AI Agile Team

## Name
AI Agile Team

## Summary (132 chars max)
Watch PM, Developer & Tester AI agents collaborate to build and test code — live, in a side panel.

## Description
AI Agile Team turns a one-line feature request into working, tested code by
running a small team of AI agents that talk to each other:

• A Product Manager agent writes a spec (user stories + acceptance criteria).
• A Developer agent implements it.
• A Tester agent writes and actually runs tests against the code.
• Failing tests loop back to the Developer until everything passes.

You watch the whole conversation stream live in the side panel, with per-run
token usage and cost, and a history of your past runs.

Bring your own Anthropic API key to run the real model (your key is stored only
in your browser and used only for your runs), or use the free built-in demo to
see the full workflow at no cost.

Open source — backend and extension code available on GitHub.

## Category
Developer Tools

## Permissions justification
- sidePanel: the app's entire UI lives in the side panel.
- storage: to remember your login, settings, and optional API key locally.
- host access (your backend domain): to send run requests and stream results.

## Privacy policy URL
Host store/PRIVACY.md publicly (e.g. GitHub Pages) and put the URL here.

## Screenshots (1280×800)
1. The agents streaming a run (PM → Dev → Tester → pass).
2. The run history tab.
3. The settings tab (bring-your-own-key).
