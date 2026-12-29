# Meeting Notes AI

Turns a meeting transcript into decisions and action items, each backed by a real quote.

Runs on your own computer with a free local model. No API key, no paid service.

## Set up

Install [Ollama](https://ollama.com) and Python 3.11 or newer, then:

```
ollama create local-ai -f Modelfile
pip install -r requirements.txt
```

If your computer is slow, set the environment variable `OLLAMA_TIMEOUT` to the number of seconds to wait
for a reply. Without it, that is 300.

## Use it

```
python notes.py example/transcript.txt
python notes.py transcript.txt --save notes.md
python notes.py transcript.txt --tasks tasks.csv
python notes.py transcript.txt --for Ali              # only the tasks of one person
python notes.py example/transcript.txt --speakers     # how much each person spoke, no model needed
```

The example meeting is invented. Good notes should give Ali and Hina one task each, and leave the help
page task without an owner, because nobody took it.

Caption files saved by meeting apps (`.vtt` and `.srt`) work too, and so does a WhatsApp chat that you
exported as a `.txt` file without media.

## How it works

1. The model returns a summary, decisions, actions and open questions in a fixed format, each with a quote.
2. Code looks for every quote in the transcript and removes items that have none.
3. Owners and dates that nobody mentioned are cleared instead of guessed.

## Limits

- A long meeting is read in parts of about 40 minutes, so its summary has two sentences for each part.
- A real quote can still be misread, so check important items.
- The automated tests (`pytest`) use a stand-in for the model. Answer quality with a real model
  has not been measured.
