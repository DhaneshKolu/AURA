"""One policy for the API, form login and the local account diagnostic."""

from unicodedata import normalize


def email_key(email: str) -> str:
    # The product treats case variants as one identifier. Neither dots nor
    # plus aliases are stripped. EmailStr already validates the mailbox.
    return normalize("NFC", email.strip()).lower()
