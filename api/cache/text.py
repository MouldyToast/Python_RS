"""Revision 243 text shared by JS5 definitions and native packets."""

from codecs import charmap_decode
import re

# nk.ao with the five undefined entries replaced as in go.ac. The charmap
# decoder treats U+FFFE as undefined, so only byte zero is skipped.
_DECODE = (
    "\ufffe" + bytes(range(1, 128)).decode("ascii")
    + "€?‚ƒ„…†‡ˆ‰Š‹Œ?Ž??‘’“”•–—˜™š›œ?žŸ"
    + bytes(range(160, 256)).decode("latin-1")
)
_SUPPLEMENTARY = re.compile(r"[\U00010000-\U0010ffff]")


def decode_cp1252(data: bytes | bytearray) -> str:
    """Decode a counted field, omitting zero bytes even inside the data."""
    return charmap_decode(data, "ignore", _DECODE)[0]


def replace_supplementary(text: str) -> str:
    """Expand unsupported surrogate pairs before byte-counted message splits."""
    return text if text.isascii() else _SUPPLEMENTARY.sub("??", text)


def encode_cp1252(text: str) -> bytes:
    """Convert each Java char to one byte (an.ao, dh.aj and ix.ax)."""
    if text.isascii():
        return text.encode("ascii").replace(b"\0", b"?")
    text = replace_supplementary(text)
    return text.encode("cp1252", "replace").replace(b"\0", b"?")


def encode_string(text: str) -> bytes:
    """Write a terminated field. Reject embedded delimiters before writing."""
    if "\0" in text:
        raise ValueError("Embedded null in string")
    return (text.encode("ascii") if text.isascii() else encode_cp1252(text)) + b"\0"


def skip_string(data: bytes | bytearray, pos: int) -> int:
    if pos < 0:
        raise ValueError("negative string offset")
    return data.index(0, pos) + 1


def read_string(data: bytes | bytearray, pos: int) -> tuple[str, int]:
    """Read one terminated field and return the position after its NUL."""
    end = skip_string(data, pos)
    raw = data[pos:end - 1]
    return (raw.decode("ascii") if raw.isascii() else decode_cp1252(raw)), end
