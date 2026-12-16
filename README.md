# Sabi

[Open Sabi](https://sabi-qk5n.onrender.com/) · [Watch demo video](https://drive.google.com/drive/folders/1dQ41j8ITLmzcu2PY4idZlpBlqccpUxEe)

Sabi helps people at Obafemi Awolowo University in Ile-Ife find nearby workers for tasks like printing, laundry and food pickup. Choose **Explore Sabi** to try both roles in a private demo, or create a contractor or worker account.

## Features

- Contractors post jobs with a location, deadline and fixed or negotiable price. Workers browse by area and status, sort jobs and choose a list or grid view.
- Both sides can chat and agree on a price. The worker enters the contractor’s arrival code to lock the price. The contractor can then add a one-time tip.
- Contractors can verify a Novac sandbox payment, confirm completion and rate the worker. Workers can track paid and unpaid jobs, net earnings, reviews and achievements.
- The illustrative map supports private location pins and shared meeting points. It does not track GPS.

## Tech stack

Python 3.13 serves HTML and CSS using the standard library. SQLite stores accounts and job data. A small JavaScript file provides optional touch feedback.

## Run locally

From the repository root, use Python 3.13 with the standard library. On Windows you can replace `python` with `py -3.13`.

```sh
cd Sabi_Render
python -m unittest discover
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) using that exact address for form submissions. Startup creates or updates `sabi.db`. Demo sessions use separate in-memory databases and expire after an hour of inactivity.

## Optional test checkout

Stop the server and run `python novac_test.py` from `Sabi_Render`. The Tkinter launcher prompts for Novac test keys and opens [http://127.0.0.1:8001](http://127.0.0.1:8001). Keep credentials out of Git.

Checkout is disabled without payment configuration. Sabi records test balances internally and does not send bank payouts.
