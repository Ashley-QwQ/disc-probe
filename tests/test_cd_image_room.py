from discprobe.cd import image_room


def test_cd_image_keeps_existing_cap_without_writable_sectors():
    assert image_room() == 359600
    assert image_room(None) == 359600


def test_cd_image_shrinks_to_writable_sectors_minus_249():
    assert image_room(359549) == 359300
