# Third-party code

Parts of this repository are adapted from **Sellbird** (https://github.com/ethanplusai/sellbird),
licensed under the GNU Affero General Public License v3.0 (AGPL-3.0).

| Here | Adapted from (Sellbird) | How closely |
|---|---|---|
| `scripts/sslib/ats.py` | `sellbird/collectors/ats.py` | Board-detection patterns and feed parsers follow the original closely |
| `scripts/sslib/form_lead.py` | `sellbird/form_mail.py` | Field reading and sender rules follow the original closely |
| `scripts/sslib/email_verify.py` | `sellbird/integrations/email_finder.py` | Pattern names and rules reused; the grading logic is new |
| `scripts/sslib/deliverability.py` | `sellbird/deliverability.py` | Check rules reused; it now grades nslookup answers instead of querying DNS |
| `scripts/sslib/gate.py` | `sellbird/gate.py`, `sellbird/send_window.py` | Ideas only; rewritten for this funnel |
| `scripts/sslib/lessons.py` | `sellbird/agents/analyst.py` | Ideas only; rewritten |
| `skills/handle-replies/objections.md`, parts of `skills/write-email/SKILL.md` | `skills/objection_handling.md`, `skills/email_frameworks.md` | Rewritten for recruitment outreach |

AGPL-3.0 applies to code derived from Sellbird: if this repository, or a service built on it, is given or offered
to other people, its source must be made available to them under the same licence.
