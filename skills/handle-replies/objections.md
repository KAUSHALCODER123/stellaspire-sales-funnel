# Reply playbook: answering objections and questions

Adapted for Stellaspire from Sellbird's objection-handling and cold-email playbooks. `handle-replies` uses it to
write the **suggested reply** Nikita reads: in the alert for `interested`, and under Needs Nikita for `other`.
Nothing here is sent by itself. Every rule in `handle-replies` and `write-email` still applies, and wins on any conflict.

## Hard rules (these override everything below)
1. **Opt-outs are final.** "Unsubscribe", "remove me", "stop", "don't email me", in any wording, are not objections.
   No reply, no pitch, no "before you go". Label and record as `handle-replies` says.
2. **Never make things up.** No invented clients, placements, numbers, timelines, case studies or scarcity
   ("only two slots left"). If there's no real proof point, make the point without one.
3. **Be honest about automation.** If they ask whether a bot or AI wrote the email, the suggested reply says plainly
   that Nikita uses software to find roles and draft first emails, and that she reads and answers replies herself.
4. **Never claim a past conversation, referral or relationship** that did not happen.
5. **Anger means stop.** A hostile reply gets no rebuttal and no clever reframe. Suggest at most one short apology
   line, treat it as `unsubscribe`, and list it under Needs Nikita.
6. **Privacy and legal questions end the thread.** "How did you get my email?", "this is spam", "I'm reporting you":
   suggest one factual reply (the address came from a business contact database and their public company role, it has
   been removed, and nothing more will be sent), treat it as `unsubscribe`, and flag it under Needs Nikita.
7. **One answer per objection.** If they push back again, accept it and stop.
8. **No fees or terms in a suggested reply** unless Nikita has written them down somewhere the run can read. Say Nikita
   will share terms herself, and put it under Needs Nikita.

## Read the reply before answering
The stated objection is often not the real one. Decide which kind it is first:
- **Reflex brush-off** ("not interested", a few words sent minutes after our email): they haven't read anything.
  Don't argue with it. Class `not_now` or `other`; no suggested reply.
- **Condition** ("hiring freeze till April", "we close this role next week"): a fact, not an objection. Record the date
  in the report for Nikita. The sequence still stops (`not_now`).
- **Smokescreen** ("too expensive" from someone who never asked the price): the real issue is usually priority or
  trust. If you suggest a reply, answer the real issue with one easy question.
- **Real objection** (specific, about their situation): the only kind worth a full answer. It is also a buying sign:
  someone who didn't care wouldn't explain.

Match their length and tone. A long reply earns a fuller answer. A one-liner gets an even shorter one.

## Shape of a suggested reply
Hear it, answer it, ask one small thing. Plain words, short sentences, the `write-email` voice:
1. One line that shows you read what they said (no "great question", no "I totally understand").
2. The answer, with only facts we really have: the role, how long it has been listed, what we would screen for.
3. One easy question that's cheap to answer. Never ask for a call unless they asked for one.

## Common recruitment objections

**"We hire in-house" / "Our talent team handles this."**
Don't argue that in-house is worse. Offer to support them on the one role that has been open longest, with profiles they
can judge themselves. Example shape: "Makes sense. Your <role> post has been up since <month>. Want <offer_size> profiles
for just that one, to compare with what your team has?"

**"We already work with agencies" / "We have a vendor list."**
Ask what would make a new agency worth adding, or whether the list is open for this role. Never criticise their current
agencies.

**"What are your fees?" / "How does this work?"**
This is `interested`. Don't quote fees (rule 8). Say how we work in one line (we send pre-screened profiles for the role
first), then say Nikita will send terms.

**"No budget" / "Hiring freeze."**
A condition or a smokescreen. If it's a real freeze, accept it (`not_now`) and note the date if they gave one. If the
role is still listed on their own board, mention that once, gently, only if the reply invites it.

**"The role is filled."**
Thank them in a few words and stop. Ask whether any other role is hard to fill only if their reply sounds open.

**"Send me profiles" / "Share CVs."**
`interested`. The suggested reply confirms what they asked for and what Nikita needs from them (for example the must-have
skills or the salary band). Never promise a date or say candidates are ready (the `write-email` facts rules).

**"Wrong person" / "Talk to X."**
`wrong_person`: follow the referral ask in `handle-replies`.

**"Are you a bot?" / "Is this automated?"**
Rule 3: a truthful answer, straight away.

## Before suggesting any reply, check
1. Could a real person have written it?
2. Does it answer what they actually said, and nothing they didn't?
3. Is every claim true and taken from the facts, the thread or the research?
4. Is there exactly one question, and is it easy to answer?
5. Does it break any hard rule above?
