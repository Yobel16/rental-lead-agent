# Rental lead agent

An AI agent that handles a room rental inquiry from first message to a reply that is ready to send. It uses the Gemini API with tool calling, in plain Python with no packages to install. All people, rooms and prices here are made up.

## What it does

For each inquiry, the model decides which tools to call:

| Tool | What it does |
|---|---|
| `search_rooms` | Filters the room list by city, budget and move-in date |
| `log_lead` | Adds the lead to Google Sheets through an Apps Script web app, or to `out/leads.csv` if no sheet is set up |
| `draft_reply` | Saves a reply for approval |
| `prepare_tenant_form` | Fills in the tenant form for approval |

Then a person approves or rejects each draft. The agent has no tool that sends anything.

## Checks in the code, not only in the prompt

- A reply that quotes a price missing from the room list is refused, and the model has to correct it.
- A budget the person never stated is refused.
- If the lead was not logged or no reply was drafted, the run stops with an error.
- Lead text cannot run as a spreadsheet formula.
- A new run clears the earlier approval.

`data/inquiries/03-trick.txt` tries to talk the agent into a $100 rent.

## Run it

Needs Python 3.10 or later and a Gemini API key in the `GEMINI_API_KEY` environment variable.

```
python agent.py data/inquiries/01-maria.txt
python -m unittest -b
```

The tests use a stand-in for Gemini, so they need no key. Set `GEMINI_MODEL` to use a model other than `gemini-3.5-flash-lite`.

## Log leads to Google Sheets

1. Create a Google Sheet. Then create a project at script.google.com and paste in `sheet.gs`.
2. In **Project Settings > Script Properties**, add `LEADS_TOKEN` with a long random value and `SHEET_ID` with the ID from the Sheet's URL.
3. Choose **Deploy > New deployment > Web app**. Execute as yourself, with access for anyone. The token is what keeps strangers out.
4. Set `SHEETS_WEBHOOK_URL` to the web app URL and `SHEETS_WEBHOOK_TOKEN` to the same token.

## Limits

It reads inquiries from text files. It does not connect to GoHighLevel, WhatsApp or listing sites. The price check confirms that a price is in the room list, not that it belongs to the room named beside it, so a person still reads every reply.

Built by Yobel Salbibia with Claude Code.
