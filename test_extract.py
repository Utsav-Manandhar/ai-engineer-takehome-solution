"""Unit tests for the deterministic steps. Run: python -m pytest -q  (or python test_extract.py)

Cases marked HELD-OUT are not in conversations.jsonl: they check the rules generalise
beyond the 60 messages they were written against.
"""
import json
from pathlib import Path

from extract import extract_branch, extract_lead, extract_name, extract_phone, script_of
from grounding import ungrounded
from judge import perturb


def test_labels_match_except_known_label_error():
    rows = [json.loads(l) for l in (Path(__file__).parent / "conversations.corrected.jsonl").read_text(encoding="utf-8").splitlines()]
    misses = [(r["id"], k) for r in rows for k, v in extract_lead(r["message"]).items() if v != r["expected_lead_fields"][k]]
    assert misses == [], misses


def test_phone_forms():
    assert extract_phone("९८४१२३४५६७") == "9841234567"
    assert extract_phone("98-41-22-33-44") == "9841223344"
    assert extract_phone("984 - 102 - 3344") == "9841023344"
    assert extract_phone("nau aath char ek do teen char panch chha sat") == "9841234567"
    # HELD-OUT
    assert extract_phone("call 98📞41📞234567") == "9841234567"
    assert extract_phone("+977 9812345678") == "9812345678"
    assert extract_phone("नौ आठ चार एक दुई तीन चार पाँच छ सात") == "9841234567"
    assert extract_phone("landline 01-4433221") == "014433221"


def test_phone_rejects():
    assert extract_phone("Order id 7781920334") is None        # not a 97/98 mobile
    assert extract_phone("my number is 1234567890") is None
    assert extract_phone("I'll message 9801122334") is None    # business's own WhatsApp
    assert extract_phone("01-4512300") is None                 # business landline
    assert extract_phone("membership PF-20481") is None
    assert extract_phone("student discount kati chha? ek do") is None  # digit words, too short a run


def test_branch():
    assert extract_branch("aaitabar thamel khulcha?") == "Thamel"
    assert extract_branch("झम्सिखेल शाखामा") == "Jhamsikhel"
    assert extract_branch("Thamel or Baluwatar, which is bigger?") is None  # HELD-OUT: comparison
    assert extract_branch("jhamshikhel ma") == "Jhamsikhel"                 # HELD-OUT spelling


def test_name():
    assert extract_name("I'm moving to Pokhara") is None
    assert extract_name("Hi, I'm Dipesh Shrestha. I'm looking") == "Dipesh Shrestha"
    assert extract_name("mero naam Rojina ho") == "Rojina"
    assert extract_name("मेरो नाम अनिता गुरुङ।") == "अनिता गुरुङ"
    assert extract_name("My name is Hari") == "Hari"  # HELD-OUT


def test_script():
    assert script_of("सौना कुन शाखामा छ?") == "devanagari"
    assert script_of("sauna thamel ma cha ki chhaina?") == "latin"


def test_perturb_changes_a_number():
    assert perturb("Plus is NPR 5,200") != "Plus is NPR 5,200"
    assert perturb("रु. ३,५०० हो") != "रु. ३,५०० हो"


def test_grounding():
    kb = (Path(__file__).parent / "kb" / "04-membership-pricing.md").read_text(encoding="utf-8")
    hours = (Path(__file__).parent / "kb" / "03-opening-hours.md").read_text(encoding="utf-8")
    assert ungrounded("Plus is NPR 4,500 per month.", kb) == ["4,500"]          # invented price
    assert ungrounded("Premium is NPR 8,500 + NPR 500 = NPR 9,000.", kb) == []   # derived sum
    assert ungrounded("प्लस मासिक रु. ५,२०० हो।", kb) == []                      # Devanagari digits
    assert ungrounded("Last entry at Thamel is 20:45.", hours) == []              # 21:30 - 45 min
    assert ungrounded("Thamel opens at 04:00.", hours) == ["04:00"]               # invented time
    assert ungrounded("We will call 9841023344.", "984 - 102 - 3344") == []       # customer's own phone
    assert ungrounded("Plus has 2 sessions.", kb) == []                           # single digits not checked


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
