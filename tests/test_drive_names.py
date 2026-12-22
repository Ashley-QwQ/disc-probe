"""The web page's drive list names each drive, and asks the system only once per connected drive."""
import struct

import pytest

from discprobe import drive_names


def descriptor(vendor, product, header=36):
    text = vendor + b"\0" + product + b"\0"
    return struct.pack("<II4sII", header, header + len(text), bytes(4), header if vendor else 0,
                       header + len(vendor) + 1).ljust(header, b"\0") + text


@pytest.mark.parametrize("data, words", [
    (descriptor(b"HL-DT-ST", b"DVDRAM GH70N    "), "HL-DT-ST DVDRAM GH70N"),
    (descriptor(b"", b"SLIM"), "SLIM"),
    (b"\0" * 8, ""),
    (struct.pack("<IIIII", 20, 20, 0, 4000, 4000), ""),
])
def test_descriptor_words(data, words):
    assert " ".join(drive_names.parse_descriptor(data).split()) == words


def test_a_drive_the_system_will_not_name_keeps_its_letter(monkeypatch):
    def refuse(_):
        raise OSError(5, "denied")
    monkeypatch.setattr(drive_names, "_windows", refuse)
    monkeypatch.setattr(drive_names, "_linux", refuse)
    assert drive_names.model("Q:") is None
    assert drive_names.DriveNames()(["Q:"]) == [dict(id="Q:", name="Q:", disc=None)]


def test_each_drive_is_asked_once_until_it_is_unplugged():
    asked = []
    names = drive_names.DriveNames(lambda d: asked.append(d) or f"model {len(asked)}")
    assert [d["name"] for d in names(["G:", "H:"])] == ["model 1", "model 2"]
    assert [d["name"] for d in names(["G:", "H:"])] == ["model 1", "model 2"]
    names(["H:"])
    assert [d["name"] for d in names(["G:", "H:"])] == ["model 3", "model 2"]
    assert asked == ["G:", "H:", "G:"]
