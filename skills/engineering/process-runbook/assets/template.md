<!--
  Markdown twin of assets/template.html. Same content, same order, same callouts.
  This is the copy to paste into your tracker or wiki.

  Callouts are plain blockquotes with a bold label rather than GitHub `> [!WARNING]` alerts,
  because many trackers and wikis do not render the alert syntax and it degrades to literal text.
  Blockquotes render everywhere.

  Keep the two files in sync. If a step, an Expect value, or a gotcha changes in one, change it
  in the other. An operator following the HTML and a reviewer reading the markdown need to be
  looking at the same procedure.
-->

# {{WHAT_THIS_DOES}}

{{SUBJECT}} · {{TICKET_ID}} · {{NATURE_OF_OPERATION}}

| | |
|---|---|
| **Target** | {{CUSTOMER_OR_SYSTEM}} |
| **{{ID_LABEL}}** | `{{ID_VALUE}}` |
| **Changing** | {{WHAT_AND_HOW_MANY}} |
| **Comes back free** | {{SIDE_EFFECTS_THAT_RESOLVE_THEMSELVES}} |
| **Not doing** | {{DELIBERATE_EXCLUSION}}, {{WHY_EXCLUDED}} |
| **Est. time** | {{MINUTES}} |

---

## 1. {{OPEN_ACCESS}}

{{ONE_LINE_ON_WHAT_THIS_DOES}}

```
{{COMMAND}}
```

> **Note:** {{ACCESS_PREREQS_AND_SILENT_FAILURE_MODES}}

## 2. {{BUILD_THE_SELECTION}}

Paste the whole block. It only builds the query, it changes nothing.

```
{{SELECTION_COMMAND}}
```

> **Expect:** `{{EXACT_COUNT}}`

> **STOP if it isn't {{EXACT_COUNT}}.** {{THE_TEMPTING_WRONG_MOVE_NAMED}}

> **Note:** {{WHY_A_NON_OBVIOUS_FILTER_IS_THERE_AND_WHAT_BREAKS_WITHOUT_IT}}

## 3. Save the undo list

This is your rollback and your evidence. Do not skip it.

```
{{SNAPSHOT_COMMAND}}
```

> **Expect:** `{{EXPECTED_SNAPSHOT_OUTPUT}}`

> **Warning:** copy that output somewhere durable before going further. {{WHERE_STATE_DIES}}

> **Why it matters:** {{WHY_THIS_SNAPSHOT_IS_THE_ONLY_COPY}}

## 4. {{THE_MUTATION}}

{{BATCHING_AND_HOW_LONG_IT_TAKES}}

```
{{MUTATION_COMMAND}}
```

> **Expect:** `{{EXPECTED_PROGRESS_OUTPUT}}`

> **Warning: {{THE_TRAP}}** {{THE_MECHANISM_BEHIND_IT}}

## 5. Verify

```
{{VERIFY_COMMAND_1}}
```

> **Expect:** `{{VALUE}}`, {{WHAT_THAT_PROVES}}

```
{{VERIFY_COMMAND_2}}
```

> **Expect:** `{{VALUE}}`, {{WHAT_THAT_PROVES}}

## 6. Eyeball it

{{WHAT_TO_LOOK_AT_AND_WHAT_GOOD_LOOKS_LIKE}}

```
{{URL_OR_CHECK}}
```

---

## If you need to undo it

{{HOW_TO_FEED_THE_SNAPSHOT_BACK_IN}}

```
{{ROLLBACK_COMMAND}}
```

---

## Worth knowing

<!--
  Side effects, what resolves itself, and specifically what will NOT so nobody hunts for it.
  Time-boxed follow-ups go here too, with the expiry date attached.

  Nothing about updating tickets or notifying people. The runbook is the procedure; comms vary per
  operation and belong to whoever is running it.
-->

- **{{GOOD_SIDE_EFFECT}}** {{WHY_IT_HAPPENS}}
- **{{REASSURANCE_ABOUT_A_FEARED_SIDE_EFFECT}}** {{WHY_IT_WONT_HAPPEN}}
- **{{WHAT_WILL_NOT_SELF_HEAL}}** {{AND_WHETHER_TO_BOTHER_FIXING_IT}}
- **{{TIME_BOXED_FOLLOW_UP}}** {{EXPIRES_ON_DATE_AND_WHETHER_IT_MATTERS}}
