import hashlib
import hmac
import os


def hash_pin(pin, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), 200000).hex()


def new_pin(pin):
    salt = os.urandom(16).hex()
    return salt, hash_pin(pin, salt)


def check_pin(pin, salt_hex, expected):
    return hmac.compare_digest(hash_pin(pin, salt_hex), expected)
