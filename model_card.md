# Model Card: PawPal+ Care Advisor

## System overview

- **What it is:** a retrieval-augmented assistant inside my PawPal+ pet care planner. It suggests care tasks for a pet and checks them before a person approves them.
- **Model:** Google Gemini (`gemini-3.5-flash-lite` by default), called through the `google-genai` SDK.
- **Intended use:** helping a pet owner draft a routine for common pets (dogs, cats, rabbits, hamsters, guinea pigs). It is a scheduling helper, not a veterinary tool.

## Limitations and biases

- **The knowledge base is small and not expert-reviewed.** It is 7 short notes of general care guidance. They were drafted with AI help and I have not had a veterinarian check them. The system is only as accurate as those notes, and any error in them will be repeated confidently with a citation attached.
- **Coverage is uneven.** Dogs get three files (puppy, adult, senior), cats get one, and rabbits and small pets get one each. Reptiles, birds, fish and other pets are not covered, so those requests get refused. The notes are also general and don't account for breed, size, health conditions or local climate.
- **Keyword retrieval is brittle.** It matches words, not meaning. A request phrased in unusual words can miss the right note, and a common word can pull in a wrong one (this happened once with "old"). I patched the cases I found, but others likely exist.
- **The confidence score is a heuristic.** It averages the model's self-reported confidence with how strongly the cited note matched the query. It is useful for ranking suggestions, but it is not a calibrated probability, and models tend to report high confidence.
- **Suggestions are generic.** They assume a typical pet, schedule everything for today, and pick times by convention rather than around the owner's real day. English only.
- **Guardrails are pattern-based.** The prompt-injection filter uses a short list of phrases, so a determined attacker could word something around it. The prompt itself also tells the model to treat the request as data, and all output is validated, so injection mostly can't do harm. I would not call it solved.

## Potential for misuse and how I limit it

- **Medical advice.** Someone could treat the advisor as a vet. To limit this, the prompt forbids diagnoses and dosages, the medication note says it gives scheduling reminders only, and the emergency note tells people to call a vet. A better version would detect emergencies in the request and redirect right away, which I have not built.
- **Prompt injection or abuse of the model.** Input is length-limited and screened for instruction-override phrases, off-topic requests are refused before any model call, and suggestions can only cite retrieved notes. The system cannot take actions beyond proposing tasks, and nothing is saved without a human click.
- **Cost and key exposure.** The API key lives in a git-ignored `.env` file, calls have a 30-second timeout, and each request makes at most 3 model calls.

## What surprised me while testing reliability

- **The larger Gemini models were unusable for me, and the smallest was best.** Every call to the bigger flash models timed out, even a one-word prompt, while the flash-lite models replied in about half a second. I had assumed bigger would be safer.
- **The model returns broken JSON more often than I expected.** Even with JSON mode on, it sometimes added stray brackets. One retry wasn't enough: it failed twice in a row on one of my demo runs. This is why the validator and retry loop are doing real work rather than being decoration.
- **My own bug was hiding in the logs.** The output for the puppy query looked fine, but the log showed the query had been expanded to include "senior". I only found the bad alias because I read the log.
- **The refusal cases were the easiest to get right,** because they are decided in plain Python before the model is involved. That is a good argument for putting as many checks as possible outside the model.

## AI collaboration

I used Claude (via Claude Code) throughout this project for ideation, writing code, debugging, and drafting documentation. I picked the idea from a short proposal, gave it the project requirements, and reviewed and committed each stage myself. The code, knowledge-base notes and drafts of the docs were AI-generated, and I directed the work and tested the results.

**One suggestion I accepted: keyword retrieval instead of a vector database.** The proposal was to retrieve with simple keyword scoring over a handful of markdown files rather than set up embeddings and a vector store. I accepted it because the knowledge base is tiny, the project needed to be fast to build, and keyword scoring is easy to test and to explain. It worked: queries for puppies, kittens, rabbits and senior dogs all retrieved the right notes. The cost is the brittleness described above.

**Suggestions I revised after testing.** Three parts of the AI's first draft did not hold up, and I changed them:
- **Alias map.** The first version mapped "old" to "senior" so that "old dog" would find the senior notes. Testing showed "10-week-old puppy" then retrieved senior-dog notes. I removed that alias and kept only unambiguous ones.
- **No timeout on the model call.** The first version of the client had none, and a call hung long enough that I had to stop it. We added a 30-second timeout so the app reports "AI service unavailable" instead of freezing.
- **A single retry for bad JSON.** The first draft retried once. A real run failed on two malformed replies in a row, so I raised it to 3 attempts.

I also had to fix the default model: the AI's first choice (`gemini-2.5-flash`) returned an error for my key, and the replacement it suggested from the error message was too slow to use. I picked the working one by testing which models actually answered.

## Future improvements

- Have the knowledge base reviewed by a veterinarian and expand it to more species and breeds.
- Replace keyword retrieval with embeddings, and measure retrieval accuracy on a labelled set of queries.
- Detect medical emergencies in the request and show an "contact a vet now" message instead of a schedule.
- Use constrained JSON output (a response schema) to cut down on malformed replies.
- Let suggestions pick times around the owner's actual availability, and check for overlapping durations, not just identical start times.
- Add automated tests for the Streamlit UI.
