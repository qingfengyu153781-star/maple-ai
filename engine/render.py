"""Strict data-only adapter for the packaged Illustrator renderer."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

OUTPUTS = ('result.ai', 'result_full.png', 'result_native.png', 'result_art.png',
           'result.tsv', 'report.json')
CANVAS = '00  画布'
PAPER = '纸色'
ALIGN = {'left': 0, 'center': .5, 'right': 1}
LIMIT = 8 * 1024 * 1024


def need(test, reason):
    if not test:
        raise ValueError(reason)


def keys(o, required, optional=''):
    need(type(o) is dict, 'expected object')
    missing = set(required.split()) - o.keys()
    extra = o.keys() - set((required + ' ' + optional).split())
    need(not missing and not extra, f'missing={sorted(missing)}, unknown={sorted(extra)}')


def array(v, minimum=1, maximum=20000):
    need(type(v) is list and minimum <= len(v) <= maximum, 'invalid array length/type')
    return v


def string(v, limit=120):
    need(type(v) is str and v.strip() and len(v) <= limit and not re.search(
        r'[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufeff]', v), 'invalid single-line string')
    return v


def number(v, low, high):
    need(type(v) in (int, float) and low <= v <= high, f'expected number in [{low},{high}]')
    return v


def color(v):
    need(type(v) is str and re.fullmatch('#[0-9a-fA-F]{6}', v), 'expected #RRGGBB')


def unique_text(seen, value, x, y, size):
    for px, py, ps in seen[value]:
        m = min(size, ps)
        need(abs(px-x) >= .5*m or abs(py-y) >= .7*m, '重复活字 ' + value)
    seen[value].append((x, y, size))


def item(q, w, h, seen, art):
    need(type(q) is dict and q.get('t') in ('rect', 'ellipse', 'path', 'text'), 'invalid item type')
    t = q['t']
    common = 'name opacity fill'
    if 'name' in q:
        string(q['name'])
    need(number(q.get('opacity', 100), 0, 100) > 0, 'zero opacity')
    for key in ('fill', 'stroke'):
        if key in q:
            color(q[key])
    if t == 'text':
        need(not art, 'art layers accept paths and shapes only')
        keys(q, 't x y size text', common+' align targetWidth bold light mono')
        x, y = number(q['x'], 0, w), number(q['y'], 0, h)
        size = number(q['size'], .1, 1296)
        value = string(q['text'], 2048)
        align = string(q.get('align', 'left'))
        need(align in ALIGN, 'invalid alignment')
        flags = [q.get(k, False) for k in ('bold', 'light', 'mono')]
        need(all(type(v) is bool for v in flags) and sum(flags) <= 1, 'invalid font flags')
        width = number(q['targetWidth'], .01, w) if 'targetWidth' in q else 0
        left = x - ALIGN[align]*width
        need(y > 0 and left >= 0 and left+width <= w and not (
            (x == 0 and align != 'left') or (x == w and align != 'right')), '文字越界')
        unique_text(seen, value, x, y, size)
        return
    style = common+' stroke sw gradient angle'
    need(any(k in q for k in ('fill','stroke','gradient')), 'missing paint')
    need('sw' not in q or 'stroke' in q, 'sw requires stroke')
    pad = number(q.get('sw', 1), .01, 1000)/2 if 'stroke' in q else 0
    need('angle' not in q or 'gradient' in q, 'angle requires gradient')
    if 'gradient' in q:
        need('fill' not in q, 'choose fill or gradient')
        for c in array(q['gradient'], 2, 32):
            color(c)
        number(q.get('angle', 0), -360, 360)
    if t == 'path':
        keys(q, 't points', style+' closed')
        need(type(q.get('closed', False)) is bool, 'closed must be boolean')
        for pt in array(q['points'], 2, 1000):
            need(len(array(pt, 2, 6)) in (2,6), 'expected anchor pair or six coordinates')
            for i, coord in enumerate(pt):
                number(coord, pad, (h if i%2 else w)-pad)
    else:
        keys(q, 't x y w h', style+(' r' if t=='rect' else ''))
        x, y = number(q['x'], pad, w-pad), number(q['y'], pad, h-pad)
        number(q['w'], .01, w-pad-x+1e-9)
        number(q['h'], .01, h-pad-y+1e-9)
        if 'r' in q:
            number(q['r'], 0, 16000)


def validate(p):
    keys(p, 'w h background source sections required notes')
    w, h = p['w'], p['h']
    for v in (w, h):
        need(type(v) is int and 1 <= v <= 16000, 'invalid artboard size')
    color(p['background'])
    string(p['source'])
    required = [string(v) for v in array(p['required'])]
    need(len(set(required)) == len(required), 'duplicate required name')
    for v in array(p['notes'], 0):
        string(v, 2048)
    names, groups, texts, count = {CANVAS}, set(), defaultdict(list), Counter()
    total = 0
    for s in array(p['sections'], 1, 500):
        keys(s, 'name groups', 'art')
        name = string(s['name'])
        need(name not in names, 'duplicate layer: '+name)
        names.add(name)
        art = s.get('art', False)
        need(type(art) is bool, 'art must be boolean')
        for g in array(s['groups']):
            keys(g, 'name items')
            gn = string(g['name'])
            need(gn not in groups and gn != PAPER, 'duplicate/reserved group: '+gn)
            groups.add(gn)
            for i, q in enumerate(array(g['items'])):
                total += 1
                need(total <= 20000, 'too many items')
                try:
                    item(q, w, h, texts, art)
                except ValueError as e:
                    raise ValueError(f'{name}/{gn}/{i}: {e}') from e
                count[q['t']] += 1
    missing = set(required)-groups
    need(not missing, '缺少组件 '+str(sorted(missing)))
    need(0 < count['text'] < total, '缺活字或原生几何')
    return dict(items=total, texts=count['text'], groups=len(groups),
                artLayers=[s['name'] for s in p['sections'] if s.get('art')])


def object_pairs(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), 'duplicate JSON key')
    return obj


def invalid_constant(v):
    raise ValueError('invalid JSON number '+v)


def load(job):
    need(job.is_absolute() and job.is_dir(), 'expected absolute job directory')
    path = job/'plan.json'
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and not getattr(st,'st_file_attributes',0) & 1024
         and st.st_nlink == 1 and st.st_size <= LIMIT, 'expected local regular plan.json <=8 MiB')
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=object_pairs,
                      parse_constant=invalid_constant)


def check(p, base):
    """Compare reopened Illustrator data against plan, independently of JSX."""
    groups, actual = Counter(), Counter()
    boxes, actual_boxes = Counter(), Counter()
    texts, seen, issues = defaultdict(list), defaultdict(list), []
    groups[CANVAS, PAPER, 1, 0, 0] = 1
    boxes[PAPER, 'PathItem'] = 1
    paths, labels = 1, 0
    for s in p['sections']:
        for g in s['groups']:
            name = g['name']
            n = 0
            for q in g['items']:
                if q['t']=='text':
                    texts[name, q['text']].append(q)
                    n += 1
            m = len(g['items']) - n
            groups[s['name'], name, m, n, 0] += 1
            if m:
                boxes[name, 'PathItem'] += m
            if n:
                boxes[name, 'TextFrame'] += n
            paths += m
            labels += n
    data = base.with_suffix('.tsv').read_text(encoding='utf-8-sig').splitlines()
    header, *fields = data[0].split('\t')
    doc = list(map(int, fields))
    w, h = p['w'], p['h']
    if header != 'DOC' or doc != [len(p['sections'])+1, sum(groups.values()), paths, labels, 0, 0, w, h]:
        issues.append('文档计数不符')
    for row in data[1:-1]:
        tag, *f = row.split('\t')
        if tag == 'GROUP':
            actual[f[0], f[1], *map(int, f[2:])] += 1
        elif tag == 'BOX':
            actual_boxes[f[0], f[1]] += 1
            x, y, right, bottom = map(float, f[2:])
            if not (-.01 <= x <= right <= w+.01 and -.01 <= y <= bottom <= h+.01):
                issues.append('对象越界 '+f[0])
        elif tag == 'TEXT':
            name, value, left, y, width, font = f
            left, y, width = map(float, (left, y, width))
            if not (0 < width <= w+.5 and -.5 <= left <= w+.5-width and 0 < y <= h):
                issues.append('文字越界 '+value)
            matches = texts[name, value]
            if not matches:
                issues.append('额外文字 '+value)
                continue
            def distance(q):
                return abs(q['x']-left-width*ALIGN[q.get('align','left')])+abs(q['y']-y)
            q = min(matches, key=distance)
            matches.remove(q)
            if not distance(q) <= 1 or not abs(q.get('targetWidth', width)-width) <= 1:
                issues.append('文字锚点或宽度失配 '+value)
            try:
                unique_text(seen, value, left, y, q['size'])
            except ValueError as e:
                issues.append(str(e))
        else:
            issues.append('未知记录 '+tag)
    if any(texts.values()):
        issues.append('缺少活字')
    if groups != actual or boxes != actual_boxes:
        issues.append('分组或对象数量不符')
    if not data[-1].startswith('EDIT_OK '):
        issues.append('缺少改字和移动验证')
    with base.with_suffix('.ai').open('rb') as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1048576), b''):
            digest.update(chunk)
    return dict(count=doc[:6], edit=data[-1], issues=issues, sha256=digest.hexdigest())


def script_for(p, base):
    # Only whitelisted keys and JSON literals reach the trusted, fixed function.
    # Escape slashes too, so labels cannot introduce ExtendScript directives.
    src = Path(__file__).resolve().with_suffix('.jsx').read_text(encoding='utf-8')
    payload = json.dumps(dict(p, base=base.as_posix()), ensure_ascii=True, allow_nan=False,
                         separators=(',', ':')).replace('/', r'\/').replace('#', r'\u0023')
    return src+'('+payload+')'


def invoke(p, base):
    import win32com.client
    app = win32com.client.Dispatch('Illustrator.Application')
    result = app.DoJavaScript(script_for(p, base), [], 1)
    need(isinstance(result, str) and result.startswith('DOC\t'), str(result))


def render(job, p, summary):
    # Illustrator interprets percent escapes in File paths. Use a private fresh
    # staging directory and publish only with atomic no-replace hard links.
    job = job.resolve(strict=True)
    need('%' not in str(job), 'percent not supported in job path')
    lock = job/'.maple-render.lock'
    lock.mkdir()
    try:
        for name in OUTPUTS:
            need(not os.path.lexists(job/name), 'refusing to overwrite '+name)
        with tempfile.TemporaryDirectory(dir=job, prefix='maple-') as temp:
            folder = Path(temp)
            base = folder/'result'
            invoke(p, base)
            for name in OUTPUTS[:-1]:
                path = folder/name
                need(path.is_file() and not path.is_symlink() and path.stat().st_size, 'missing '+name)
            report = dict(summary, **check(p, base), notes=p['notes'], required=p['required'])
            report['ok'] = not report['issues']
            (folder/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                              encoding='utf-8')
            for name in OUTPUTS:
                os.link(folder/name, job/name)
            return report
    finally:
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('job', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        p = load(args.job)
        summary = validate(p)
        report = dict(summary, ok=True, check=True) if args.check else render(args.job, p, summary)
        print(json.dumps(report))
        return 0 if report['ok'] else 1
    except Exception as e:
        print(json.dumps(dict(ok=False, issues=[str(e)])), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
