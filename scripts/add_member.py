"""설계사 초대코드 만들기.

사용법: python scripts/add_member.py "이름"
- 새 초대코드를 만들어 화면에 보여 준다.
- docs/data/codes.json 에는 코드의 해시와, 그 코드로만 풀 수 있게 암호화한 이름만 저장한다
  (공개 웹사이트라서 이름을 그대로 두지 않는다).
"""
import base64
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

P = Path(__file__).resolve().parent.parent / "docs" / "data" / "codes.json"
ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def norm(code: str) -> str:
    return code.strip().upper().replace(" ", "")


def lookup_key(salt: str, code: str) -> str:
    return hashlib.sha256(("id:" + salt + norm(code)).encode()).hexdigest()


def enc_name(salt: str, code: str, name: str) -> str:
    key = hashlib.sha256(("name:" + salt + norm(code)).encode()).digest()
    iv = os.urandom(12)
    ct = AESGCM(key).encrypt(iv, name.encode("utf-8"), None)
    return base64.b64encode(iv + ct).decode()


def main() -> None:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        sys.exit("이름을 넣어 주세요")
    name = sys.argv[1].strip()
    data = json.loads(P.read_text(encoding="utf-8")) if P.exists() else {}
    if "salt" not in data or "members" not in data or any(not isinstance(v, str) or len(v) < 30 for v in data["members"].values()):
        data = {"salt": "GOLD-" + secrets.token_hex(6), "members": {}}
    code = "GOLD-" + "".join(secrets.choice(ALPHA) for _ in range(6))
    data["members"][lookup_key(data["salt"], code)] = enc_name(data["salt"], code, name)
    P.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{name}: {code}")


if __name__ == "__main__":
    main()
