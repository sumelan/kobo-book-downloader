import base64
import binascii
import hashlib
import zipfile
from typing import Dict, Optional

from Crypto.Cipher import AES
from Crypto.Util import Padding

_SIGNATURES = (
    b"%PDF",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF8",
    b"PK\x03\x04",
    b"OTTO",
    b"\x00\x01\x00\x00",
    b"wOFF",
    b"wOF2",
)


# Based on obok.py by Physisticated.
class KoboDrmRemover:
    def __init__(self, deviceId: str, userId: str):
        self.DeviceIdUserIdKey = KoboDrmRemover.__MakeDeviceIdUserIdKey(deviceId, userId)

    @staticmethod
    def __MakeDeviceIdUserIdKey(deviceId: str, userId: str) -> bytes:
        deviceIdUserId = (deviceId + userId).encode()
        key = hashlib.sha256(deviceIdUserId).hexdigest()
        return binascii.a2b_hex(key[32:])

    def __DecryptContents(self, contents: bytes, contentKeyBase64: str) -> bytes:
        contentKey = base64.b64decode(contentKeyBase64)
        keyAes = AES.new(self.DeviceIdUserIdKey, AES.MODE_ECB)
        decryptedContentKey = keyAes.decrypt(contentKey)

        contentAes = AES.new(decryptedContentKey, AES.MODE_ECB)
        decryptedContents = contentAes.decrypt(contents)
        return Padding.unpad(decryptedContents, AES.block_size, "pkcs7")

    @staticmethod
    def __LooksLikeFile(contents: bytes) -> bool:
        if not contents:
            return False
        head = contents[:1024]
        for sig in _SIGNATURES:
            if head.startswith(sig):
                return True
        if b"\x00" in head:
            return False
        body = head[3:] if head.startswith(b"\xef\xbb\xbf") else head
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError as err:
            if err.start < len(body) - 4:
                return False
            try:
                text = body[: err.start].decode("utf-8")
            except UnicodeDecodeError:
                return False
        if not text:
            return False
        return not any(ord(c) < 32 and c not in "\t\n\r\f" for c in text)

    def __TryDecrypt(self, contents: bytes, contentKeyBase64: str) -> Optional[bytes]:
        if len(contents) == 0 or len(contents) % AES.block_size != 0:
            return None
        try:
            plain = self.__DecryptContents(contents, contentKeyBase64)
        except (ValueError, binascii.Error):
            return None
        return plain if KoboDrmRemover.__LooksLikeFile(plain) else None

    def RemoveDrm(self, inputPath: str, outputPath: str, contentKeys: Dict[str, str]) -> None:

        allKeys = list(dict.fromkeys(contentKeys.values()))
        decrypted = 0
        plaintext = 0
        repaired = []
        failed = []

        with zipfile.ZipFile(inputPath, "r") as inputZip:
            with zipfile.ZipFile(outputPath, "w", zipfile.ZIP_DEFLATED) as outputZip:
                for filename in inputZip.namelist():
                    contents = inputZip.read(filename)
                    contentKeyBase64 = contentKeys.get(filename, None)

                    if contentKeyBase64 is not None:
                        if KoboDrmRemover.__LooksLikeFile(contents):
                            plaintext += 1
                        else:
                            plain = self.__TryDecrypt(contents, contentKeyBase64)
                            if plain is not None:
                                contents = plain
                                decrypted += 1
                            else:
                                for candidate in allKeys:
                                    if candidate == contentKeyBase64:
                                        continue
                                    plain = self.__TryDecrypt(contents, candidate)
                                    if plain is not None:
                                        contents = plain
                                        repaired.append(filename)
                                        break
                                else:
                                    failed.append((filename, len(contents)))

                    if filename == "mimetype":
                        outputZip.writestr(filename, contents, compress_type=zipfile.ZIP_STORED)
                    else:
                        outputZip.writestr(filename, contents)

        print(
            f"DRM: {decrypted} decrypted, {plaintext} already plaintext, "
            f"{len(repaired)} repaired with another key, {len(failed)} undecryptable"
        )
        for name in repaired:
            print(f"  repaired: {name}")
        for name, size in failed:
            print(f"  left encrypted: {name} ({size} bytes)")

        if decrypted == 0 and failed:
            raise ValueError(
                f"none of the {len(contentKeys)} content keys decrypted anything "
                f"({len(failed)} entries affected): the keys do not match this file"
            )
        if failed:
            print(
                "warning: entries above were copied still encrypted; a blank or "
                "garbled page is one of them"
            )
