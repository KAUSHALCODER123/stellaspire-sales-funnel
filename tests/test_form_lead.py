from sslib.form_lead import form_lead

BODY = """<table><tr><td>Name</td><td>Ravi Kumar</td></tr><tr><td>Email</td><td>ravi@acme.in</td></tr>
<tr><td>Company</td><td>Acme Robotics</td></tr><tr><td>Hiring for</td><td>Embedded Engineer</td></tr>
<tr><td>Message</td><td>Need 2 firmware folks in Pune.</td></tr></table>"""


def test_reads_a_webflow_notification():
    out = form_lead({"sender": "Webflow <no-reply@webflow.com>", "subject": "New form submission on Contact",
                     "body": BODY, "own_addresses": ["nikita_agrawal@stellaspire.in"]})
    lead = out["lead"]
    assert out["is_form"] and lead["email"] == "ravi@acme.in" and lead["domain"] == "acme.in"
    assert (lead["name"], lead["company"], lead["role"]) == ("Ravi Kumar", "Acme Robotics", "Embedded Engineer")
    assert lead["message"] == "Need 2 firmware folks in Pune." and lead["form_name"] == "Contact"


def test_reply_to_wins_and_own_addresses_are_skipped():
    out = form_lead({"sender": "forms-receipts-noreply@google.com", "subject": "Response", "reply_to": "Meena <meena@x.in>",
                     "body": "Email: nikita_agrawal@stellaspire.in\nFirst name: Meena\nLast name: Iyer",
                     "own_addresses": ["nikita_agrawal@stellaspire.in"]})
    assert out["lead"]["email"] == "meena@x.in" and out["lead"]["name"] == "Meena Iyer"


def test_ordinary_email_is_not_a_form_and_extra_senders_count():
    assert form_lead({"sender": "asha@acme.in", "subject": "hi", "body": "Name: x"}) == {"is_form": False}
    out = form_lead({"sender": "site@stellaspire.com", "subject": "Contact form", "body": "Message:\nhello there",
                     "form_senders": ["site@stellaspire.com"]})
    assert out["is_form"] and out["lead"]["email"] is None and out["lead"]["message"] == "hello there"
