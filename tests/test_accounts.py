"""Accounts for the website: sign-up, sign-in, lock-out, folders and upload safety."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "case desk"))
import accounts  # noqa: E402


@pytest.fixture(autouse=True)
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DB", tmp_path / "accounts.db")
    monkeypatch.setattr(accounts, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(accounts, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(accounts, "ITERATIONS", 1000)  # fast for tests
    return tmp_path


def make(username="asha", email="asha@example.com", pw="longenough1"):
    return accounts.signup(username, "Asha Rao", email, pw)


def test_signup_then_login_remembers_the_account_and_makes_folders(desk):
    make()
    assert (desk / "uploads" / "asha").is_dir() and (desk / "outputs" / "asha").is_dir()
    token, role = accounts.login("asha", "longenough1")
    assert role == "customer" and accounts.user_for(token) == {"username": "asha", "name": "Asha Rao", "role": "customer"}
    assert accounts.login("ASHA@example.com", "longenough1")  # email works too, case does not matter


def test_password_is_not_stored_as_text(desk):
    make()
    raw = (desk / "accounts.db").read_bytes()
    assert b"longenough1" not in raw


@pytest.mark.parametrize("username", ["ab", "Has Space", "../x", "a/b", "-start", "x" * 31, "case 1"])
def test_bad_usernames_are_refused(username):
    with pytest.raises(accounts.Refused):
        make(username=username)


def test_duplicate_username_or_email_and_short_password_refused():
    make()
    with pytest.raises(accounts.Refused):
        make(email="other@example.com")
    with pytest.raises(accounts.Refused):
        make(username="asha2")
    with pytest.raises(accounts.Refused):
        make(username="new", email="n@example.com", pw="short")


def test_wrong_password_refused_and_five_misses_lock_the_account():
    make()
    for _ in range(5):
        with pytest.raises(accounts.Refused):
            accounts.login("asha", "wrong-password")
    with pytest.raises(accounts.Refused, match="Too many"):
        accounts.login("asha", "longenough1")  # even the right password is refused while locked


def test_logout_ends_the_session():
    token = make()
    accounts.logout(token)
    assert accounts.user_for(token) is None


def test_reset_password_signs_out_old_sessions():
    token = make()
    accounts.reset_password("asha", "brand-new-pass")
    assert accounts.user_for(token) is None
    assert accounts.login("asha", "brand-new-pass")


def test_upload_is_saved_in_the_account_folder_only(desk):
    make()
    name = accounts.save_upload("asha", "..\\..\\evil/doc one.pdf", b"%PDF-1.4 hello")
    assert name == "doc one.pdf"
    assert (desk / "uploads" / "asha" / "doc one.pdf").exists()
    assert accounts.list_files("asha", "uploads") == ["doc one.pdf"]


@pytest.mark.parametrize("name,data", [("a.exe", b"MZ"), ("a.pdf", b"not a pdf"), ("a.pdf", b""), ("noext", b"%PDF")])
def test_bad_uploads_refused(name, data):
    make()
    with pytest.raises(accounts.Refused):
        accounts.save_upload("asha", name, data)


def test_one_account_cannot_reach_anothers_files():
    make()
    make("bina", "bina@example.com")
    accounts.save_upload("asha", "secret.pdf", b"%PDF-1")
    assert accounts.file_path("bina", "uploads", "secret.pdf") is None
    assert accounts.file_path("asha", "uploads", "../bina/x") is None
    assert accounts.file_path("asha", "uploads", "secret.pdf").name == "secret.pdf"


def test_staff_and_customers_use_their_own_door():
    make()
    accounts.create_staff("stf-1042", "R Kapoor", "officer", "staffpass1")
    assert accounts.login("stf-1042", "staffpass1", "staff")[1] == "officer"
    for who, pw, door in [("asha", "longenough1", "staff"), ("stf-1042", "staffpass1", "customer")]:
        with pytest.raises(accounts.Refused, match="incorrect"):
            accounts.login(who, pw, door)


def test_staff_accounts_need_a_known_role_and_are_not_made_by_signup():
    with pytest.raises(accounts.Refused):
        accounts.create_staff("stf-1", "X Y", "boss", "staffpass1")
    make()
    assert accounts.user_for(accounts.login("asha", "longenough1")[0])["role"] == "customer"


def test_admin_can_sign_in_through_both_doors_and_others_cannot():
    accounts.create_staff("developer", "Developer", "admin", "test-only-pass-77")
    make()
    for portal in ("customer", "staff"):
        assert accounts.login("developer", "test-only-pass-77", portal)[1] == "admin"
    assert accounts.login("asha", "longenough1", "customer")[1] == "customer"
    with pytest.raises(accounts.Refused):
        accounts.login("asha", "longenough1", "staff")
