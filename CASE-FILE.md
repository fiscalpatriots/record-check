# The case file

A case file is one JSON file that you can write in any text editor. This one has a single case:

```json
{
  "format": "record-check cases 1",
  "name": "my papers",
  "cases": [
    {
      "id": "paper-01",
      "document": {"id": "PMID:00000000", "url": "https://example.org/paper", "file": "paper-01.txt"},
      "question": "How many people were enrolled?",
      "answer": 120,
      "page": 3,
      "supporting_words": ["A total of 120 patients were enrolled"],
      "status": "confirmed by two people",
      "read_by": [
        {"who": "Reader A", "person": true, "how": "read page 3 without seeing the other answer", "date": "2027-01-15"},
        {"who": "Reader B", "person": true, "how": "read page 3 without seeing the other answer", "date": "2027-01-16"}
      ]
    }
  ]
}
```

Copy the status and the two readers only if they are true for your case. If one person has read the document, leave out Reader B and write "confirmed by one person".

| Field | Needed | What to write |
|---|---|---|
| `id` | yes | A short name used once in the file. |
| `document` | yes | `id`: the public number or name of the document. `file`: its name in the documents folder, or `subfolder/name`. `url`: where to find it. `sha256`: its fingerprint, which `freeze` adds. Several cases may use the same document. |
| `question` | yes | What the program must answer. |
| `answer` | yes, unless nobody has read it | A number such as `1250`, without quotes, commas or a unit; a short text such as `"yes"`; or `null` if the document does not state it. |
| `page` | no | The page that holds the answer. |
| `supporting_words` | if there is an answer | A list of short quotes that hold the answer. `verify` checks that they are in the document. A quote may not begin or end inside a number: `40 patients` is not found in `640 patients`. |
| `status` | yes | `"not confirmed by a person"`, `"confirmed by one person after seeing another answer"`, `"confirmed by one person"` or `"confirmed by two people"`. If nobody has read the document yet: `"no answer on file"`. |
| `read_by` | yes, unless nobody has read it | One entry for each reading: `who`, `person` (`true` or `false`), `how`, and a `date` if you have it. A name or a short code is enough for `who`. |
| `other_record` | no | `source` and `answer`: what another public record says. It is compared and never used as the right answer. |
| `note` | no | Anything a later reader should know. |

At the top, `about` and `how_to_get_documents` are optional. If you cannot share the documents, say there how to fetch them.

**The status must match the readings.** A case may say "confirmed by two people" only if `read_by` names two different people. An answer read by a program or an AI tool has `"person": false` and stays "not confirmed by a person."

**If the person had seen another answer first,** such as an AI tool's, write "confirmed by one person after seeing another answer". Use it also when a person first answered differently and then changed. In that case add a second entry for that person under `read_by`, and give the first answer. Every report counts these cases on a line of their own, because they are not independent agreement.

**If nobody has read the document yet,** write the status "no answer on file" and leave out `answer`, `supporting_words` and `read_by`:

```
{
  "id": "paper-02",
  "document": {"id": "PMID:00000001", "file": "paper-02.txt"},
  "question": "How many people were enrolled?",
  "status": "no answer on file"
}
```

This is not the same as an answer of `null`, which says that somebody read the document and it states none. A case that says "no answer on file" and still holds an answer is refused. So is a case that has neither an answer nor this status.

**Recording what a person read.** `record-check confirm` writes the answer, the quote, who read it, when and how. It asks whether the person had seen another answer first, and sets the status by these rules:

| What happened | Status it writes |
|---|---|
| One person read it and had seen no other answer | confirmed by one person |
| One person read it after seeing another answer | confirmed by one person after seeing another answer |
| A second person gave the same answer and had seen no other | confirmed by two people |
| A second person gave the same answer after seeing another | unchanged |
| The same person read it again and gave the same answer | unchanged |
| Someone gave a different answer | nothing is written, unless you add `--replace` |
| With `--replace`, a person who had read it before | confirmed by one person after seeing another answer |
| With `--replace`, a person new to the document who had seen no other answer | confirmed by one person |

The command adds two fields to an entry in `read_by`: `saw_another_answer`, and after `--replace` also `replaced_answer` with `replaced_status`. The earlier entries stay, and every report names a confirmed answer that was replaced. The command cannot know what a person really saw. It writes down what it is told.

**A random sample.** `record-check sample` adds a `samples` list at the top of the file: the seed, the number of documents, how many it was drawn from, the date, the method and the documents drawn. It draws documents, not cases. The order is that of the SHA-256 of the seed, a line feed and the file name, so anyone can repeat the draw without this program. A second draw is added beside the first, never in its place.

**How answers are compared.** Numbers must be equal; `2,393` and `2393` are the same. For text, capitals and extra spaces do not matter. If the answer is `null`, "cannot read" is the right response and any answer from the program is wrong. The report counts these cases in a line of their own.

**Units and dates.** Put the unit in the question, as in "What is the rated load, in kilograms?" A program that answers `1250 kg` is marked wrong. Write a date as text in one form, such as `"2027-03-03"`, and ask for that form in the question, because `3 March 2027` is a different text.

**The documents.** They must be plain UTF-8 text files. A file that is empty or in another encoding stops the check, so that it never looks like "cannot read".

**The fingerprint.** `record-check freeze cases.json` writes a `fingerprint` line made from everything else in the file. If anything changes later, the next run stops and says so. If the change is right, freeze again. `confirm` and `sample` check the fingerprint first and then write a new one. The saved run keeps the earlier answers, so a changed answer still fails the check until someone saves a new run.
