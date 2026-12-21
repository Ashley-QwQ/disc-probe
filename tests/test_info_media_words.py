"""`info` capacity words per disc family: the DVD numbers stay on DVDs only (offline, no device)."""

import pytest

from discprobe import i18n, info

DVD_ONLY = ('DVD-R', 'DVD+R', '2295104', '2297888')


def report(**entries):
    return {key: {'parsed': value} for key, value in entries.items()}


def text(r):
    return '\n'.join(info.summarize(r))


def written_bd_re():
    # MATSHITA BD-MLT UJ272, 12-11: a formatted BD-RE without spare areas that already holds a burn.
    return report(configuration={'current_profile': 0x43, 'current_profile_name': 'BD-RE'},
                  disc_information={'disc_status': 'complete', 'sessions': 1, 'erasable': True},
                  track_1={'blank': False, 'track_start': 0, 'free_blocks': 0},
                  capacity={'last_lba': 12219391, 'block_length': 2048})


def test_written_bd_re_gets_no_dvd_numbers_and_its_formatted_space():
    shown = text(written_bd_re())
    for word in DVD_ONLY:
        assert word not in shown
    assert 'Writable capacity: 12219392 sectors (this BD-RE is formatted' in shown
    assert 'Writable capacity of this blank' not in shown
    assert 'Random-mirror length: not measured by info; random --sectors chooses the file length.' in shown


def test_written_bd_re_reads_in_chinese():
    before = i18n.active()
    i18n.use('zh')
    try:
        lines = [i18n.tr(line) for line in info.summarize(written_bd_re())]
    finally:
        i18n.use(before)
    shown = '\n'.join(lines)
    assert '可写容量：12219392 扇区' in shown
    assert '随机镜像长度：info 不测这个数；由 random --sectors 选择文件长度。' in lines
    assert '无法判断' not in shown
    for word in DVD_ONLY:
        assert word not in shown


def test_unformatted_bd_re_keeps_the_blank_line():
    # READ CAPACITY answers 0 on a never-formatted BD-RE; that is not a formatted space to overwrite.
    r = report(configuration={'current_profile': 0x43, 'current_profile_name': 'BD-RE'},
               capacity={'last_lba': 0, 'block_length': 2048},
               format_capacities={'formats': [{'format_type': 0, 'blocks': 11826176}]})
    shown = text(r)
    assert 'Writable capacity of this blank: unknown sectors' in shown
    assert 'Recordable capacity: 11826176' in shown
    for word in DVD_ONLY:
        assert word not in shown


@pytest.mark.parametrize('profile, name, free', [(0x41, 'BD-R SRM', 12219392), (0x09, 'CD-R', 359849)])
def test_blank_bd_r_and_cd_r_get_no_dvd_numbers(profile, name, free):
    shown = text(report(configuration={'current_profile': profile, 'current_profile_name': name},
                        track_1={'blank': True, 'track_start': 0, 'free_blocks': free}))
    assert f'Writable capacity of this blank: {free} sectors' in shown
    for word in DVD_ONLY:
        assert word not in shown


@pytest.mark.parametrize('profile, name', [(0x11, 'DVD-R Sequential recording'), (0x1B, 'DVD+R'), (0x1A, 'DVD+RW')])
def test_dvd_words_are_unchanged(profile, name):
    lines = info.summarize(report(configuration={'current_profile': profile, 'current_profile_name': name},
                                  track_1={'blank': True, 'track_start': 0, 'free_blocks': 2297888}))
    assert lines[:5] == [
        'Geometric total: unknown sectors (whole medium; unknown is not zero)',
        'Writable capacity of this blank: 2297888 sectors (burn limit; unknown is not zero)',
        'Random-mirror length: not measured by info; random --sectors chooses the file length (DVD default 2295104).',
        'disexport --sectors chooses the mapping total to match DiscImageStudio; timing / geo use the readable recorded area.',
        'A blank DVD-R writable count such as 2297888 and a DVD+R random/preset length such as 2295104 can both be correct; they describe different limits.',
    ]
