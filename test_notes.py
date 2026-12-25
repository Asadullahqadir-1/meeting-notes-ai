import notes as app
from notes import Action, Decision, Notes, make_notes, to_markdown

TRANSCRIPT = """Sara: Let's launch on Monday.
Ali: Agreed. I'll write the email by Friday."""


def test_unsupported_items_and_guessed_details_are_removed(monkeypatch):
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(
        summary="They planned a launch.",
        decisions=[Decision(text="Launch Monday", quote="let's launch on  monday"),
                   Decision(text="Hire staff", quote="we should hire two people")],
        actions=[Action(task="Write email", owner="Ali", due="Friday", quote="I'll write the email"),
                 Action(task="Announce", owner="Omar", due="March", quote="launch on Monday")]))
    result, removed = make_notes(TRANSCRIPT)
    assert [d.text for d in result.decisions] == ["Launch Monday"] and removed == 1
    assert (result.actions[0].owner, result.actions[0].due) == ("Ali", "Friday")
    assert (result.actions[1].owner, result.actions[1].due) == ("", "")
    text = to_markdown(result, removed)
    assert "owner: not assigned" in text and "1 item(s)" in text


def test_a_name_inside_another_word_is_still_a_guess(monkeypatch):
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(summary="", decisions=[], actions=[
        Action(task="Write email", owner="Al", due="Mon", quote="I'll write the email"),
        Action(task="Write email", owner="ali", due="by  Friday", quote="I'll write the email")]))
    guessed, real = make_notes(TRANSCRIPT)[0].actions
    assert (guessed.owner, guessed.due) == ("", "")
    assert (real.owner, real.due) == ("ali", "by  Friday")
