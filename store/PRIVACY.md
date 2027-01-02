# Privacy Policy — AI Agile Team

_Last updated: 2027-01-02_

AI Agile Team is a Chrome extension that talks to a backend you (the developer)
host. This policy describes what the extension does with data.

## What we collect and store

- **Account:** your email and a securely hashed password, to let you log in and
  see your own run history. Passwords are hashed with bcrypt and never stored in
  plain text.
- **Run history:** the feature requests you submit and their results (including
  token counts and estimated cost) are stored against your account so you can
  review past runs.

## What stays in your browser only

- **Your Anthropic API key** (if you choose to provide one) is stored locally in
  the browser's extension storage. It is sent to the backend only to execute
  your own runs and is **never stored server-side or logged**. Leave it blank to
  use the free demo mode, which makes no external AI calls.
- **Your login token** is stored locally to keep you signed in.

## What we do not do

- We do not sell or share your data with third parties.
- We do not track your browsing activity or the contents of pages you visit.
- We do not use your data for advertising.

## Third parties

If you provide an Anthropic API key, your feature requests are sent to Anthropic
to generate responses, under Anthropic's own privacy terms.

## Data deletion

Contact the developer to delete your account and associated run history.

## Contact

Open an issue at the project's GitHub repository.
