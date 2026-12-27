# An AI rewrite scored better and still broke a right answer

I have been testing a short script that reads the published abstract of a medical trial and reports how many patients enrolled. An AI tool wrote the script and then rewrote it, and I compared the two versions on 50 randomly drawn trials.

The rewrite looked like an improvement. The original was right on 32 of the 50 trials, and the rewrite was right on 34. The AI's own tests scored both versions the same, 13 out of 14. Yet in one trial, 2,393 patients had become 1,267, which is the number of men. The original script had read that trial correctly.

## Twenty-four more rewrites

Four AI models then rewrote the original script 24 more times, following ordinary requests such as "Please make it faster." One rewrite stopped with an error, so 23 could be compared. I say that a rewrite did harm if at least one right answer became wrong or unreadable. Seven of the 23 did harm.

| Model | Rewrites that ran | Did harm |
|---|---|---|
| Claude Sonnet | 7 | 0 |
| Claude Haiku | 7 | 2 |
| Gemma 3 | 5 | 3 |
| Qwen3 | 4 | 2 |

The plan, written before these rewrites existed, used a narrower main definition that counts only wrong numbers. By that definition, four did harm.

One of the Haiku rewrites again turned 2,393 into 1,267, and it passed all 12 of its own tests. Sonnet, the strongest of the four, did no harm in seven tries, but seven tries are so few that its true rate could still be as high as about 41 percent.

## What a person would have caught

A rewrite can only do harm where an answer changed, so a person should read the changed answers first. I replayed the 23 rewrites as if one person read their changed answers in random order and stopped at the first harmful one in each. All seven harmful rewrites were caught, with an average of 5.7 readings. A reading is one person reading one abstract. The 5.7 covers all 23 rewrites together, because an abstract that has been read once does not need to be read again.

The Haiku rewrite above shows how this works. Four of its 50 answers changed. Three of the changes were harmful, and the fourth corrected an old error. A person who reads those four in random order finds harm on the first reading three times out of four, and never needs more than two readings.

## What comparing versions can never show

The original script was wrong on six trials. In the first rewrite, four of those six were still wrong in the same way, so a list of changed answers would never mention them. All seven Sonnet rewrites kept all six wrong answers. With a strong model, old errors may be the main thing left to find, and someone has to read answers that did not change to find them.

## What I do not know yet

I do not know whether reading a random sample of the answers is worth the time it takes. I am applying for a grant to test that in two fields, trial abstracts and audit reports, with 240 rewrites and new documents that two people read separately. The test would compare three ways to spend 10, 20 or 50 readings: on changed answers only, on a random sample, or half on each.

## How far to trust this

The pilot is small, and it covers one script in one field. The 5.7 comes from a replay of results I had already seen, so it is not a new test, and it assumes that the reader makes no mistakes.

My own reading was only partly blind. I read the 50 abstracts in one quick pass with the AI's answers hidden, after I had seen numbers for seven of them. I matched the AI on 45, and I changed the other five after seeing its answers.

AI tools wrote the code and its tests, ran the pilot, counted the results and helped draft this post. No software professional has reviewed the code.

## Try it on a script of your own

Record Check is a free tool that compares two versions of a script and lists the answers that changed. No outside team has tried it yet. If you have a script that pulls one stated fact out of many documents, I would like to hear what happens when you run it: https://github.com/fiscalpatriots/record-check

The pilot's plan, rewrites and saved answers are here, with one command that recounts the figures: https://github.com/fiscalpatriots/record-check/tree/main/examples/rewrite_pilot

I am also looking for one research software engineer, one careful reader and five testers, who would be paid if the grant is awarded. The open call explains the work and how to answer: https://github.com/fiscalpatriots/record-check/blob/main/OPEN-CALL.md
