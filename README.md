# SignalDesk

An offline second opinion for API support triage. A status code alone can be misleading, especially when a customer asks about an invoice while their integration returns 401. The model sees only the message. Python checks the independent HTTP signal and extracts a supporting line verbatim. A mismatch, ambiguous evidence or model failure goes to review. Nothing contacts a customer.

Open demo.html to explore a recorded run. All examples are synthetic. Built with AI assistance.

## Run the sample

Requires a Mac with Apple Intelligence enabled, a downloaded on-device model, Swift 6.4 with FoundationModels and Python 3.10+. No API key or Python packages needed.

    swiftc -parse-as-library Classify.swift -o classify
    python3 -m unittest
    python3 loop.py < sample.jsonl > results.jsonl
    python3 report.py
    open demo.html

For a stream, pipe one JSON object per line into python3 loop.py events.sqlite. Each line triggers a decision. Use unique event IDs. Replayed IDs with identical payloads are skipped. Changed payloads with the same ID go to review. Use a new ID for a corrected event after human review. SQLite stores raw messages locally in plaintext. Use synthetic data only.

## What broke

The initial model paraphrased a customer sentence as “invalid key” and presented it as evidence. A second version that asked for a line number also missed valid tickets. I removed evidence generation entirely. The model proposes a category and the program looks up the actual line. The check still relies on a small English vocabulary. The instruction filter catches obvious phrases only.

## What the numbers mean

The report checks the output against hand-labelled demo expectations, excluding the duplicate. The expected label never enters the classifier. A correct review decision can result from a model error. Inspect A05 in the replay. These are development examples, not an independent accuracy benchmark. Local inference incurs no external API charge. Hardware, electricity and weekly time saved have not been measured. For a real pilot, compare timed manual and assisted triage on unseen anonymized tickets and count corrections and escalations.

## Does skipping retries make a difference?

I replayed eight synthetic events twice per batch, alternating the order of the two paths over three paired runs. With a fresh in-memory SQLite database for each path, the baseline clears history between events and includes that small reset overhead. The optimized path keeps history. Both use the same Apple model, Python checks and inputs.

| Wall time per 16 deliveries | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Reprocess every delivery | 7.031 s | 6.540 s | 6.535 s | 6.540 s |
| Skip identical retries | 3.273 s | 3.268 s | 3.342 s | 3.273 s |

The median difference was 3.267 seconds per batch at a deliberately high 50% retry rate. First-pass decisions matched across all six runs. A queue with no retries would get no benefit from skipping duplicate work. Run `python3 benchmark.py` to reproduce the comparison locally. See [raw measurements](timing.json).

## Try it without a model

Download this repository and open [demo.html](demo.html) in a browser for the decision log or [trial.html](trial.html) for a timed four-ticket comparison with and without recorded suggestions. The trial randomizes which condition goes first. Timing and correctness are calculated locally. The small sets differ in difficulty, so treat the result as an individual exercise. No persistent worker, external API keys, or company records are included.
