"""Community hints: download, search and explicit DIS-preset import. No drive access."""
from __future__ import annotations

from datetime import datetime, timezone
import http.client
import json
import re
from pathlib import Path

from . import i18n, news, presets
from .community_feed import CommunityError, LIMIT, read_feed

DEFAULT_SOURCES=tuple(s.replace('/news/news.json','/news/community.json') for s in news.DEFAULT_SOURCES)
BUNDLED=news.BUNDLED/'community.json'
BUNDLED_SOURCE='bundled:faxnews/community.json'
WARNING='不是 DP 测的，这批盘还没确认，只当起点。'

RING_LABELS = {
    'mid_and_ring': 'Same MID and ring-code prefix',
    'ring_only': 'Same ring-code prefix',
    'uncertain_ring': 'The ring codes only partly match. These may be the same kind of disc. Check the markings, then confirm with a short measurement.',
    'mid_without_ring': 'Same MID, no reported ring code. The spiral may be completely different.',
    'different_ring': 'Different ring code. The spiral may be completely different. Do not use these settings.',
}
RING_CHECK = 'Before using these settings, run a short geo measurement on an ordinary data disc already recorded from your batch and compare the spiral.'
RING_SKIP = 'If the code is missing or hard to read, leave out --ring-code. Discs with the same MID can have completely different spirals.'

# Only discard suffixes supported by the measured groups. Some very similar
# codes (even with the same stem) describe measurably different spirals.
_RING_FAMILIES = {
    'DR5F6O-PW104': r'L610S|17E',
    'CPDR47G-CSMWP03-1239': r'393T(?:1317|1411|1501)|39M00005|V601|AS114',
    'CPDR47G-CSMWP03-6849': r'49B00013|49CA(?:0108|0304|0308|0316)',
    'CPDR47G-CSMWP03-6813': r'13AA0578',
    'ZE5788-DVR-J47F4': r'88AA0806',
    'CMDR47G-CFMWM03-0237': r'M424|L110',
    'CMDR47G-CFMWM03-5001': r'651BH603',
    'OPTODISC-516S 010': r'010220|011004',
    'RFD80M-79243': r'80W1',
}
_RING_SEPARATORS = re.compile(r'[\s\ufeff\-‐‑‒–—―−﹣－]+')
_RING_CONFUSABLES = ('0O', '1IL', '2Z', '5S', '6G', '8B')


def _ring_key(value):
    key = _RING_SEPARATORS.sub('', value or '')
    return key.upper() if re.fullmatch(r'[A-Za-z0-9.]*[A-Za-z0-9][A-Za-z0-9.]*', key) else ''


_RING_PATTERNS = [(prefix, re.compile(_ring_key(prefix) + f'(?:{suffix})?'))
                  for prefix, suffix in _RING_FAMILIES.items()]
_RING_STEMS = tuple(_ring_key(prefix) for prefix in _RING_FAMILIES)


def ring_code_prefix(value):
    """Return the readable prefix, keeping the full code when its boundary is uncertain."""
    key = _ring_key(value)
    # The same marking was reported with inner radii more than 0.0001 mm apart.
    if key in ('ZE6778CDRA80A', 'ZE6778CDRA80AAZO'):
        return ''
    if value == 'UL0505100 (next serial digit varies)':
        return 'UL0505100'
    if key == 'DVDR111102S1':
        return '111102-S1'
    for prefix, pattern in _RING_PATTERNS:
        if pattern.fullmatch(key):
            return prefix
    return value.strip() if key else ''


def same_ring_code(left, right):
    key = _ring_key(ring_code_prefix(left))
    return bool(key) and key == _ring_key(ring_code_prefix(right))


def _ring_alternatives(raw, key):
    alternatives = set()
    for i, char in enumerate(raw):
        group = next((group for group in _RING_CONFUSABLES if char in group), '')
        for other in group:
            if other != char:
                variant = raw[:i] + other + raw[i+1:]
                alternatives.add(_ring_key(ring_code_prefix(variant)) or variant)
    alternatives.discard(key)
    return alternatives


def _uncertain_ring(raw, value, alternatives):
    key = _ring_key(ring_code_prefix(value))
    other = _ring_key(value) or key
    return (min(len(raw), len(other)) >= 5 and (raw.startswith(other) or other.startswith(raw))
            or any(raw.startswith(stem) and other.startswith(stem) for stem in _RING_STEMS)
            or (key or other) in alternatives)


def _discs(entry):
    return [entry['disc'], *(source['disc'] for source in entry['also'] if 'disc' in source)]


def _ring_entries(feed, media, include_failed):
    if media is not None and media not in ('cd', 'dvd', 'bd'):
        raise ValueError('media must be cd, dvd or bd')
    return (entry for entry in feed['entries'] if (not media or entry['media'] == media)
            and (include_failed or entry['result'] != 'failed'))


def list_ring_codes(feed, *, media=None, mid=None, include_failed=False):
    """Count entries for each known prefix, once per entry even with repeated reports."""
    code = mid_code(mid)
    choices = {}
    for entry in _ring_entries(feed, media, include_failed):
        prefixes = {}
        for disc in _discs(entry):
            if code and mid_code(disc.get('mid')) != code:
                continue
            prefix = ring_code_prefix(disc.get('ring_code'))
            if prefix:
                prefixes.setdefault(_ring_key(prefix), prefix)
        for key, prefix in prefixes.items():
            choice = choices.setdefault(key, dict(prefix=prefix, count=0))
            choice['count'] += 1
    return [choices[key] for key in sorted(choices)]


def ring_code_results(feed, *, ring_code, media=None, mid=None, include_failed=False):
    """Group entries by ring-code agreement and MID."""
    key = _ring_key(ring_code_prefix(ring_code))
    raw = _ring_key(ring_code) or key
    code = mid_code(mid)
    groups = {group: [] for group in RING_LABELS}
    if not raw:
        return groups
    alternatives = _ring_alternatives(raw, key)
    for entry in sorted(_ring_entries(feed, media, include_failed), key=lambda e: e['id']):
        discs = _discs(entry)
        same_mid = [d for d in discs if code and mid_code(d.get('mid')) == code]
        if key and any(key == _ring_key(ring_code_prefix(d.get('ring_code'))) for d in same_mid):
            groups['mid_and_ring'].append(entry)
        elif any(_uncertain_ring(raw, d.get('ring_code'), alternatives) for d in same_mid):
            groups['uncertain_ring'].append(entry)
        elif any(str(d.get('ring_code') or '').strip() for d in same_mid):
            groups['different_ring'].append(entry)
        elif key and any(key == _ring_key(ring_code_prefix(d.get('ring_code'))) for d in discs):
            groups['ring_only'].append(entry)
        elif same_mid:
            groups['mid_without_ring'].append(entry)
    return groups


def suggest_ring_codes(feed, *, ring_code, media=None, mid=None, include_failed=False):
    """Offer single-character lookalikes for the caller to confirm."""
    key = _ring_key(ring_code_prefix(ring_code))
    alternatives = _ring_alternatives(_ring_key(ring_code) or key, key)
    choices = list_ring_codes(feed, media=media, mid=mid, include_failed=include_failed)
    return [choice for choice in choices if _ring_key(choice['prefix']) in alternatives]


def get_community(sources=None, *, cache=None, _test_http=False):
    """Use the fax downloader, including pinned public DNS, redirect checks and timeout."""
    root=Path(cache) if cache is not None else news.cache_dir()
    errors=[]
    def result(feed, origin, source, fetched):
        return dict(feed=feed,source=source,fetched_at=fetched,date=feed['date'],count=feed['count'],
                    errors=errors,**{'from':origin})
    for source in DEFAULT_SOURCES if sources is None else sources:
        try:
            raw, final=news._download(source,LIMIT,test_http=_test_http)
            feed=read_feed(raw)
            got=result(feed,'network',final,datetime.now(timezone.utc).isoformat())
            try:
                news._write(root/'community.json',json.dumps(got,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'))
            except OSError:
                pass
            return got
        except (ValueError,OSError,http.client.HTTPException,UnicodeError,RecursionError) as exc:
            errors.append(dict(source=source,error=str(exc)))
    try:
        with (root/'community.json').open('rb') as stream:
            raw=stream.read(LIMIT*2+1)
        if len(raw)>LIMIT*2: raise CommunityError('cached community too large')
        saved=news._json(raw); feed=read_feed(saved['feed'])
        news._url(saved['source'],_test_http)
        if not isinstance(saved['fetched_at'],str) or len(saved['fetched_at'])>100:
            raise CommunityError('invalid cached time')
        return result(feed,'cache',saved['source'],saved['fetched_at'])
    except (ValueError,OSError,KeyError,TypeError,RecursionError,UnicodeError):
        with BUNDLED.open('rb') as stream:
            feed=read_feed(stream.read(LIMIT+1))
        return result(feed,'bundled',BUNDLED_SOURCE,None)


def mid_code(value):
    """A MID without the dye note drives and posts add after a middle dot ('MCC 004 · AZO')."""
    return ' '.join(re.split('[·•]', value or '')[0].split()).casefold()


def search(feed, *, media=None, mid=None, sectors=None, search=None, include_failed=False, ring_code=None):
    """Identity queries match MID OR capacity OR text; type is a hard filter.

    This makes capacity-only fallback visible while ranking an exact MID first.
    Also search alternate products sharing the exact numeric set. A ring code
    takes precedence over capacity and text. Use ring_code_results to include
    the same-MID entries whose reported ring code differs.
    """
    if media is not None and media not in ('cd','dvd','bd'): raise ValueError('media must be cd, dvd or bd')
    if sectors is not None and (type(sectors) is not int or sectors<=0): raise ValueError('sectors must be positive')
    if ring_code and ring_code.strip():
        groups = ring_code_results(feed, ring_code=ring_code, media=media, mid=mid, include_failed=include_failed)
        return groups['mid_and_ring'] + groups['ring_only'] + groups['uncertain_ring'] + groups['mid_without_ring']
    mid=mid_code(mid); query=(search or '').strip().casefold()
    rows=[]
    for e in feed['entries']:
        if media and media!=e['media'] or (not include_failed and e['result']=='failed'): continue
        discs=_discs(e)
        same_mid=bool(mid) and any(mid==mid_code(d.get('mid')) for d in discs)
        same_sectors=sectors is not None and any(sectors==d.get('capacity_sectors') for d in discs)
        same_text=bool(query) and any(query in ' '.join(str(d.get(k) or '') for k in ('brand','type','ring_code')).casefold() for d in discs)
        if (mid or sectors is not None or query) and not (same_mid or same_sectors or same_text): continue
        rows.append(((not same_mid,not same_sectors,not same_text,e['id']),e))
    return [e for _,e in sorted(rows,key=lambda row:row[0])]


def notice(entry, zh=True):
    s=entry['source']; who='DIS 内置 '+str(s['version']) if s['kind']=='dis_builtin' else 'DIS 社区 '+str(s['author'] or '')
    span=entry['measured_span_mm']
    measured=f'{span[0]}–{span[1]} mm' if span else ('没有实测范围' if zh else 'no measured range')
    return f'来自 {who}，不是 DP 测的；{measured}；这批盘还没确认。' if zh else f'From {who}; not measured by DP; {measured}; this batch is unconfirmed.'


def import_entry(entry, directory='presets'):
    # Always use the existing importer and its numerical/image-compatibility gates.
    p=dict(entry['parameters'])
    if entry['media']!='cd' and 'sectors' in p:
        p['totalSectors']=p.pop('sectors')
    p.update(id='community-'+entry['id'],displayName=entry['disc'].get('brand') or entry['id'],
             description=notice(entry)+' '+entry['result_notes'])
    provenance=dict(id=entry['id'],url=entry['source']['url'],author=entry['source']['author'],
        date=entry['source']['date'],result=entry['result'],result_notes=entry['result_notes'],
        confidence=entry['confidence'],source=entry['source'],also=entry['also'],
        measured_span_mm=entry['measured_span_mm'],note=WARNING)
    report=presets.import_file(json.dumps(p,ensure_ascii=False),entry['source']['url'],directory,
                               media=entry['media'],community_source=provenance)
    if not report['entries'][0]['valid']:
        raise CommunityError('community import refused: '+'; '.join(report['entries'][0]['issues']))
    return report


def add_parser(sub):
    p=sub.add_parser('community',help='browse community hints; import only when explicitly requested')
    p.add_argument('--media',choices=('cd','dvd','bd'),help='filter community hints by disc type')
    p.add_argument('--mid',help='find community hints with this exact MID')
    p.add_argument('--sectors',type=int,help='find community hints with this sector count')
    p.add_argument('--search',help='search community disc brands and models')
    p.add_argument('--include-failed',action='store_true',help='include reports where these parameters failed')
    p.add_argument('--json',action='store_true',help='print community hints as JSON')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--import',dest='import_id',metavar='ID',help='explicitly import one community hint into the preset library')
    mode.add_argument('--ring-code', metavar='CODE', help='find settings by the code near the centre of the disc')
    mode.add_argument('--list-ring-codes', action='store_true', help='list known ring-code prefixes and counts for this disc type and MID')
    p.add_argument('--directory',default='presets',help='directory for explicitly imported community presets')
    p.set_defaults(func=run)


def run(args):
    tr=i18n.tr
    ring_code=args.ring_code
    if args.list_ring_codes and (not args.media or not mid_code(args.mid)):
        raise SystemExit(tr('--list-ring-codes needs both --media and --mid.'))
    if ring_code and ring_code.strip() and not (_ring_key(ring_code) or ring_code_prefix(ring_code)):
        raise SystemExit(tr('This ring code cannot be matched reliably. Check it or search by MID.'))
    got=get_community(); feed=got['feed']
    filters=dict(media=args.media, mid=args.mid, include_failed=args.include_failed)
    if args.list_ring_codes:
        got['ring_codes']=list_ring_codes(feed, **filters)
        got['hint']=tr(RING_SKIP)
    elif ring_code and ring_code.strip():
        groups=ring_code_results(feed, ring_code=ring_code, **filters)
        got['matches']=groups
        got['labels']={key:tr(label) for key,label in RING_LABELS.items()}
        got['suggestions']=suggest_ring_codes(feed, ring_code=ring_code, **filters)
        if groups['mid_and_ring'] or groups['ring_only'] or groups['uncertain_ring']:
            got['hint']=tr(RING_CHECK)
    else:
        return _run_legacy(args, got, filters)
    got.pop('feed')
    if args.json:
        print(json.dumps(got,ensure_ascii=False,allow_nan=False)); return 0
    zh=_print_source(got)
    if args.list_ring_codes:
        print(tr('Known ring-code prefixes'))
        for choice in got['ring_codes']:
            print(tr('{prefix} · {count} records').format(**choice))
        if not got['ring_codes']:
            print(tr('No ring codes are known for this MID.'))
    else:
        for choice in got['suggestions']:
            print(tr('Could the code be {prefix}? Check it on the disc.').format(**choice))
        for key, entries in got['matches'].items():
            if entries:
                print(got['labels'][key])
                _print_entries(entries, zh)
        if not any(got['matches'].values()):
            print(tr('No matching community records.'))
    if 'hint' in got:
        print(got['hint'])
    return 0


def _run_legacy(args, got, filters):
    feed=got.pop('feed')
    if args.import_id:
        row=next((e for e in feed['entries'] if e['id']==args.import_id),None)
        if row is None: raise SystemExit('unknown community ID: '+args.import_id)
        got['import']=import_entry(row,args.directory)
    got['entries']=[row] if args.import_id else search(feed,sectors=args.sectors,search=args.search,**filters)
    if args.json:
        print(json.dumps(got,ensure_ascii=False,allow_nan=False)); return 0
    _print_entries(got['entries'], _print_source(got))
    if args.import_id: print(json.dumps(got['import'],ensure_ascii=False))
    return 0


def _print_source(got):
    zh=i18n.active()=='zh'
    origins={'network':'联网','cache':'上次的','bundled':'程序自带'}
    print(f"{'社区提示' if zh else 'Community hints'} · {got['date']} · {got['count']} · {origins[got['from']] if zh else got['from']}")
    print(got['source'])
    return zh


def _print_entries(entries, zh):
    labels={'worked':'有人报告有效','partly':'有人报告部分有效','failed':'有人用这组失败了','unknown':'结果未确认'}
    for e in entries:
        print(f"{e['id']} · {e['media'].upper()} · {e['disc'].get('brand') or ''} · {labels[e['result']] if zh else e['result']}")
        print(notice(e,zh)); print(e['source']['url'])
