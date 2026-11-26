"""Build an offline report site; no third-party dependencies or server required."""
import argparse
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

PROJECT = Path(__file__).resolve().parents[1]
REPORT = PROJECT.parents[1]
DIST = PROJECT.parent
TRAINING_SUFFIXES = {'.pt', '.pth', '.ckpt', '.safetensors', '.onnx', '.bin', '.sqlite', '.sqlite3',
                     '.db', '.mdb', '.h5', '.hdf5', '.joblib', '.pkl', '.npy', '.npz', '.parquet', '.arrow'}
STAGES_BY_GROUP = {
    '模型 1': '阶段 1 · DOS 与磁性预测',
    '模型 2': '阶段 1 · DOS 与磁性预测',
    'DOS 预处理与能区': '阶段 1 · DOS 与磁性预测',
    '历史方法': '阶段 1 · DOS 与磁性预测',
    '模型 3': '阶段 2 · 晶体生成',
    '第一部分 · 目标 DOS': '阶段 3 · 候选晶体获取',
    '第二部分 · 筛选与评分': '阶段 3 · 候选晶体获取',
    '课题组协作': '共同维护报告',
}


def redirect(target):
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta http-equiv="refresh" content="0;url={target}"><title>实验报告入口</title>'
            f'<p><a href="{target}">打开统一实验报告</a></p></html>')


class Dependencies(HTMLParser):
    def __init__(self):
        super().__init__(); self.paths = []

    def handle_starttag(self, tag, attrs):
        self.paths.extend(v for k, v in attrs if k in ('src', 'href') and v)


def build():
    forbidden = [str(p.relative_to(DIST)) for p in DIST.rglob('*')
                 if p.is_file() and p.suffix.lower() in TRAINING_SUFFIXES]
    if forbidden:
        raise ValueError(f'Training databases/weights/arrays must not be placed in the report directory: {forbidden}')
    chapters = json.loads((PROJECT / 'content/chapters.json').read_text('utf-8'))
    assert len({c['id'] for c in chapters}) == len(chapters)
    for folder in ('chapters', 'assets', 'data'):
        (DIST / folder).mkdir(parents=True, exist_ok=True)
    shutil.copytree(PROJECT / 'assets', DIST / 'assets', dirs_exist_ok=True)
    shutil.copytree(PROJECT / 'data', DIST / 'data', dirs_exist_ok=True)
    aliases = {c['original']: c['id'] for c in chapters if c.get('original')}
    for chapter in chapters:
        if chapter.get('legacy'):
            body = (PROJECT / chapter['source']).read_text('utf-8-sig')
            # Keep each historical document isolated, including its own scripts/styles.
            for name, route in {'index.html':'model1-v789', **aliases}.items():
                for quote in ('"', "'"):
                    body = body.replace('href=' + quote + name + quote,
                                        'target="_top" href=' + quote + 'index.html#' + route + quote)
            content = {'legacy': True, 'html': body}
        else:
            body = '\n'.join((PROJECT / source).read_text('utf-8') for source in chapter['sections'])
            if chapter['id'] == 'collaboration':
                guide = (PROJECT / 'data/collaboration-guide.txt').read_text('utf-8')
                body = body.replace('<!-- GPT_GUIDE -->', escape(guide))
            content = {'legacy': False, 'html': body}
        (DIST / 'chapters' / (chapter['id'] + '.js')).write_text(
            'window.REPORT_CONTENT[' + json.dumps(chapter['id']) + ']=' +
            json.dumps(content, ensure_ascii=False) + ';\n', encoding='utf-8')
    manifest = [dict(id=c['id'], title=c['title'], group=c['group'], stage=STAGES_BY_GROUP.get(c['group']))
                for c in chapters]
    (DIST / 'manifest.js').write_text('window.REPORT_MANIFEST=' + json.dumps(manifest, ensure_ascii=False) + ';', encoding='utf-8')
    for name in ('app.js', 'style.css'):
        shutil.copy2(PROJECT / 'src' / name, DIST / name)
    shutil.copy2(PROJECT / 'README.md', DIST / 'README.md')
    (DIST / 'index.html').write_text('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>磁体 DOS 实验报告</title>
<link rel="stylesheet" href="style.css"><script defer src="manifest.js"></script><script defer src="app.js"></script></head>
<body><div class="layout"><aside id="sidebar" class="sidebar"><a class="brand" href="#model1-v789">磁体 DOS<br>实验报告</a>
<p>模型结构、实验依据与预测结果</p><nav id="navigation" aria-label="报告章节"></nav></aside>
<main class="main"><div class="toolbar"><button id="menu" class="menu" aria-controls="sidebar" aria-expanded="false">章节目录</button>
<span id="current-group"></span><div class="toolbar-links"><a href="#collaboration">协作教程</a><a href="README.md" target="_blank" rel="noopener">撰写与维护说明</a></div></div>
<article id="chapter" aria-live="polite"><p>正在读取报告…</p></article><noscript>请启用 JavaScript 查看完整离线章节。</noscript></main></div></body></html>''', encoding='utf-8')
    # All visible source assets must resolve before replacing legacy entry points.
    problems = []
    for chapter in chapters:
        paths = [PROJECT / chapter['source']] if chapter.get('legacy') else [PROJECT / p for p in chapter['sections']]
        for path in paths:
            parser = Dependencies(); parser.feed(path.read_text('utf-8-sig'))
            for link in parser.paths:
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path or url.path in aliases or url.path == 'index.html':
                    continue
                target = DIST / unquote(url.path)
                if not target.exists():
                    problems.append((chapter['id'], link))
    if problems:
        raise ValueError(f'Unresolved local links: {problems}')
    # Publish exclusively inside DOS实验报告; do not recreate obsolete root entries.
    print(f'Built {len(chapters)} chapters; all local references resolved. No archive created.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DIST)
    DIST = parser.parse_args().output.resolve()
    build()
