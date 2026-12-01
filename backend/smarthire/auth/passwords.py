from functools import lru_cache

from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


@lru_cache
def hash_for_unknown_accounts() -> str:
    return password_hasher.hash("password-for-accounts-that-do-not-exist")


def spend_equivalent_verification_time(password: str) -> None:
    password_hasher.verify(password, hash_for_unknown_accounts())
