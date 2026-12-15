"""At night every sheet of paper is dark, from one set of values: the page variables and the pictures of paper."""
from pathlib import Path
import re

import pytest

np = pytest.importorskip('numpy')
Image = pytest.importorskip('PIL.Image')
HOME = Path(__file__).resolve().parents[1] / 'discprobe/web/home'
PAGES = ('index.html', 'photocal-preview.html', 'pastworks-preview.html', 'kit/kit-preview.html')
PAPERS = ('newplan/paper_dark.webp', 'presetio/desk/desk_doc_paper_dark.webp', 'presetio/desk/desk_sheets_dark.webp')


def values(page):
    text = (HOME / page).read_text(encoding='utf-8')
    return dict(re.findall(r'(--sheet[\w-]*): ([^;]+);', text[text.index('--sheet: '):])), text


def rgb(value):
    return [int(value[i:i + 2], 16) for i in (1, 3, 5)]


def contrast(a, b):
    def light(c):
        v = [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
        return v[0] * .2126 + v[1] * .7152 + v[2] * .0722
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + .05) / (low + .05)


def test_one_set_of_values_and_readable_words():
    sheet, text = values('index.html')
    for page in PAGES[1:]:
        assert values(page)[0] == sheet, page
    ground = rgb(sheet['--sheet'])
    assert max(ground) < 60
    copper = re.search(r'data-theme="dark"\] \{.*?--copper: (#\w{6})', text, re.S)[1]
    for words in (sheet['--sheet-ink'], sheet['--sheet-ink-2'], sheet['--sheet-ink-3'], copper):
        assert contrast(rgb(words), ground) >= 4.5, words


def test_no_page_keeps_the_light_paper():
    for path in HOME.parent.rglob('*'):
        if path.suffix in ('.css', '.html', '.js', '.mjs') and path.is_file():
            text = path.read_text(encoding='utf-8')
            assert '--lit-' not in text and '#ece6d8' not in text.lower(), path


@pytest.mark.parametrize('name', PAPERS)
def test_pictures_of_paper_match_the_variable(name):
    pixels = np.asarray(Image.open(HOME / name).convert('RGBA')).astype(float)
    paper = pixels[pixels[..., 3] > 250][:, :3]
    sheet = np.array(rgb(values('index.html')[0]['--sheet']))
    assert np.abs(np.median(paper, axis=0) - sheet).max() <= 2
    assert contrast(rgb('#8f9a9e'), np.percentile(paper, 98, axis=0)) >= 4.5 or 'sheets' in name
