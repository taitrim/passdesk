# scripts/migrate_security_argon2.py
import os
import json
import secrets
import hashlib
from argon2 import PasswordHasher
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USERS_FILE = os.path.join(BASE_DIR, "config", "users.json")
VAULT_CONFIG_FILE = os.path.join(BASE_DIR, "config", "vault_config.json")

ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32)

def hash_password(pwd: str) -> str:
    return ph.hash(pwd)

def wrap_vault_key(master_key: str, user_pwd: str) -> dict:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    kek = hashlib.pbkdf2_hmac('sha256', user_pwd.encode('utf-8'), salt, 100000, dklen=32)
    aesgcm = AESGCM(kek)
    ciphertext = aesgcm.encrypt(nonce, master_key.encode('utf-8'), None)
    return {
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "ciphertext": ciphertext.hex()
    }

def unwrap_vault_key(envelope: dict, user_pwd: str) -> str:
    salt = bytes.fromhex(envelope["salt"])
    nonce = bytes.fromhex(envelope["nonce"])
    ct = bytes.fromhex(envelope["ciphertext"])
    kek = hashlib.pbkdf2_hmac('sha256', user_pwd.encode('utf-8'), salt, 100000, dklen=32)
    aesgcm = AESGCM(kek)
    return aesgcm.decrypt(nonce, ct, None).decode('utf-8')

# Passwords to migrate
passwords = {
    "admin": "Admin@Company2026!",
    "kythuat_ha_tang": "Tech@2026!",
    "kiem_toan_vien": "Audit@2026!"
}
master_vault_key = "Admin@Company2026!"

with open(USERS_FILE, "r", encoding="utf-8") as f:
    users = json.load(f)

migrated_users = []
for u in users:
    uname = u["username"].lower()
    raw_pwd = passwords.get(uname, u.get("password_hash"))
    new_hash = hash_password(raw_pwd)
    envelope = wrap_vault_key(master_vault_key, raw_pwd)

    # Verify immediately
    assert ph.verify(new_hash, raw_pwd)
    assert unwrap_vault_key(envelope, raw_pwd) == master_vault_key

    u["password_hash"] = new_hash
    u["key_envelope"] = envelope
    migrated_users.append(u)

with open(USERS_FILE, "w", encoding="utf-8") as f:
    json.dump(migrated_users, f, ensure_ascii=False, indent=2)

print(f"[OK] Migrated {len(migrated_users)} users to Argon2id + AES-256-GCM Envelope Encryption!")

# Clean vault_config.json
with open(VAULT_CONFIG_FILE, "r", encoding="utf-8") as f:
    vcfg = json.load(f)

if "vault_secret" in vcfg:
    del vcfg["vault_secret"]
    print("[OK] Removed plaintext 'vault_secret' from vault_config.json!")

with open(VAULT_CONFIG_FILE, "w", encoding="utf-8") as f:
    json.dump(vcfg, f, ensure_ascii=False, indent=2)

print("\nAll config files securely migrated!")
