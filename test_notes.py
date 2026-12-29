import sys

import pytest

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


def test_curly_quotes_do_not_hide_a_real_quote(monkeypatch):
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(summary="", actions=[], decisions=[
        Decision(text="Launch Monday", quote="Let's launch on Monday - all of it")]))
    result, removed = make_notes("Sara: Let\u2019s launch on Monday \u2014 all of it.")
    assert len(result.decisions) == 1 and removed == 0


def test_empty_transcript_is_refused_before_the_model_runs(monkeypatch):
    monkeypatch.setattr(app, "ask_json", lambda *a: pytest.fail("the model should not be called"))
    with pytest.raises(ValueError, match="empty"):
        make_notes(" \n ")


def test_timings_are_removed_from_caption_files():
    vtt = "\ufeffWEBVTT\n\n1\n00:01.000 --> 00:03.500 align:start\n<v Sara Khan>We need 2 vans.</v>\n\n00:00:04.000 --> 00:00:05.000\nAli: <i>Agreed</i>\n"
    assert app.spoken(vtt) == "Sara Khan: We need 2 vans.\nAli: Agreed"
    srt = "1\n00:00:01,000 --> 00:00:02,000\nHello\n12\n\n2\n00:00:03,000 --> 00:00:04,000\nBye"
    assert app.spoken(srt) == "Hello\n12\nBye"
    assert app.spoken(TRANSCRIPT) == TRANSCRIPT


def test_notes_are_saved_but_never_replace_a_file(tmp_path, monkeypatch):
    source, output = tmp_path / "t.txt", tmp_path / "notes.md"
    source.write_text(TRANSCRIPT, encoding="utf-8")
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(summary="\u0645\u06cc\u0679\u0646\u06af", decisions=[], actions=[]))
    monkeypatch.setattr(sys, "argv", ["notes.py", str(source), "--save", str(output)])
    app.main()
    assert "\u0645\u06cc\u0679\u0646\u06af" in output.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="already exists"):
        app.main()


def test_tasks_can_be_saved_for_other_apps(tmp_path, monkeypatch, capsys):
    (tmp_path / "t.txt").write_text("Ali: I'll write the email.\nSara: =cmd", encoding="utf-8")
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(summary="", decisions=[], actions=[
        Action(task="Write email", owner="Ali", due="", quote="I'll write the email"), Action(task="=1+1", owner="Sara", due="", quote="=cmd")]))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["notes.py", "t.txt", "--tasks", "tasks.csv", "--save", "notes.md"])
    app.main()
    assert (tmp_path / "tasks.csv").read_text(encoding="utf-8-sig").splitlines() == [
        "Task,Owner,Due,Quote", "Write email,Ali,,I'll write the email", "'=1+1,Sara,,'=cmd"]
    assert "Write email" in (tmp_path / "notes.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="already exists"):
        app.main()


def test_speaking_time_is_counted_in_code():
    text = "Sara: one two\nthree\n[00:01:05] Ali Khan: four\nNote this 10:30 meeting\n00:02 Sara: five six"
    assert app.speakers(text) == [("Sara", 5, 50), ("Ali Khan", 5, 50)]
    with pytest.raises(ValueError, match="No speakers"):
        app.speakers("just a text without names")


def test_utf16_and_utf8_transcripts_are_read(tmp_path):
    for encoding in ("utf-16", "utf-8", "utf-8-sig"):
        (tmp_path / "t.txt").write_bytes("Sara: سلام".encode(encoding))
        assert app.read(tmp_path / "t.txt") == "Sara: سلام"


def test_a_long_meeting_is_read_in_parts(monkeypatch):
    monkeypatch.setattr(app, "MAX_CHARS", 40)
    seen = []

    def fake(prompt, text, shape):
        seen.append(text)
        return Notes(summary=f"Part {len(seen)}.", decisions=[Decision(text=text, quote=text.strip())], actions=[])
    monkeypatch.setattr(app, "ask_json", fake)
    text = "Sara: one two three\nAli: four five six\nSara: seven\n"
    result, removed = make_notes(text)
    assert "".join(seen) == text and len(seen) == 2
    assert result.summary == "Part 1. Part 2." and len(result.decisions) == 2 and not removed


def test_repeated_items_are_listed_once(monkeypatch):
    action = lambda task, owner: Action(task=task, owner=owner, quote="Agreed.")
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(
        summary="", decisions=[Decision(text=t, quote="Agreed.") for t in ("Launch", "launch ", "Wait")],
        actions=[action("Email", "Ali"), action("email", "Ali"), action("Email", "Sara")]))
    result, removed = make_notes(TRANSCRIPT)
    assert [d.text for d in result.decisions] == ["Launch", "Wait"] and removed == 0
    assert [a.owner for a in result.actions] == ["Ali", "Sara"]


def test_open_questions_need_a_real_quote(monkeypatch):
    from notes import Question
    monkeypatch.setattr(app, "ask_json", lambda *a: Notes(summary="", decisions=[], actions=[], questions=[
        Question(text="Who writes the email?", quote="write the email"), Question(text="Budget?", quote="what about money")]))
    result, removed = make_notes(TRANSCRIPT)
    text = to_markdown(result, removed)
    assert "## Open questions\n\n- Who writes the email?" in text and "Budget" not in text and removed == 1
    assert "Open questions" not in to_markdown(Notes(summary="", decisions=[], actions=[]), 0)


def test_only_the_tasks_of_one_person(tmp_path, monkeypatch, capsys):
    (tmp_path / "t.txt").write_text(TRANSCRIPT)
    monkeypatch.setattr(app, "make_notes", lambda text: (Notes(summary="", decisions=[], actions=[
        Action(task=t, owner=o, quote="") for t, o in (("Email", "Ali Khan"), ("Call", "Alina"), ("Print", ""))]), 0))
    monkeypatch.setattr(sys, "argv", ["notes.py", str(tmp_path / "t.txt"), "--for", "ali"])
    app.main()
    out = capsys.readouterr().out
    assert "Email" in out and "Call" not in out and "Print" not in out


def test_tasks_without_owner_or_date_are_counted():
    actions = [Action(task="a", owner="Ali", due="Friday", quote=""), Action(task="b", owner="Ali", quote=""), Action(task="c", quote="")]
    assert "2 of 3 task(s) have no owner or no date" in to_markdown(Notes(summary="", decisions=[], actions=actions), 0)
    assert "no owner or no date" not in to_markdown(Notes(summary="", decisions=[], actions=actions[:1]), 0)


def test_a_transcript_on_one_line_is_split_after_a_sentence():
    text = "Ali: We talked about it. " * 1500
    split = app.parts(text)
    assert "".join(split) == text and len(split) > 1
    assert all(len(p) <= app.MAX_CHARS and p.endswith(". ") for p in split)
    assert "".join(app.parts("x" * 30_000)) == "x" * 30_000


def test_whatsapp_chat():
    android = "12/05/2026, 9:41\u202fpm - Ali added Hina\n12/05/2026, 9:42\u202fpm - Ali: Shall we meet?\nOn Monday\n12/05/2026, 9:43\u202fpm - Hina: <Media omitted>\n12/05/2026, 9:44\u202fpm - Hina: Yes"
    assert app.spoken(android) == "Ali: Shall we meet?\nOn Monday\nHina: Yes"
    assert app.spoken("[12/05/2026, 21:41:05] Ali: Hello") == "Ali: Hello"
    assert app.spoken(TRANSCRIPT) == TRANSCRIPT
