"""Package the two oversized experiment-2 assets for ModelScope's 10 MiB limit."""
import base64
import gzip
import json

CSV = 'data/moment-design/laws/多对象-全部14079项猜想与判定.csv'
LIMIT = 10 * 1024 ** 2


def encoded(data):
    return json.dumps(base64.b64encode(gzip.compress(data, compresslevel=6, mtime=0)).decode('ascii'))


def pack_study(content, dist):
    # The report loader resolves REPORT_CONTENT[id] as a Promise. Files stay
    # local to the chapter, including the original downloadable CSV bytes.
    target = dist / CSV
    html = content['html']
    link = 'href="' + CSV + '"'
    if html.count(link) != 1 or not content.get('allowDownloads'):
        raise ValueError('Check the experiment-2 download link before publishing')
    if not target.resolve().is_relative_to(dist.resolve()) or target.is_symlink():
        raise ValueError('Invalid generated CSV path')
    info = {k: v for k, v in content.items() if k != 'html'}
    js = """(async () => {
  if (!globalThis.DecompressionStream) throw Error('请用新版浏览器打开本章，以便读取完整的 14,079 条比较。');
  const unpack = data => {
    const bytes = Uint8Array.from(atob(data), c => c.charCodeAt(0));
    return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')));
  };
  const page = await unpack(%s).text();
  const csv = await unpack(%s).arrayBuffer();
  const href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}));
  const result = %s;
  result.html = page.replace(%s, 'href="' + href + '"');
  return result;
})()""" % (encoded(html.encode('utf8')), encoded(target.read_bytes()), json.dumps(info), json.dumps(link))
    if len(js.encode('utf8')) + 256 >= LIMIT:
        raise ValueError('Compressed chapter exceeds the Studio size limit')
    return js


def check_studio(dist):
    # Only the disposable Studio build omits the duplicate, uncompressed CSV.
    # Run after validation, including a check for links from other chapters.
    other = [p for p in (dist / 'chapters').glob('*.js')
             if p.name != 'moment-laws-2-expanded.js' and CSV.encode() in p.read_bytes()]
    if other:
        raise ValueError(f'Update shared CSV references before packing: {other}')
    (dist / CSV).unlink()
    large = [p.relative_to(dist) for p in dist.rglob('*') if p.is_file() and p.stat().st_size >= LIMIT]
    if large:
        raise ValueError(f'Studio assets exceed 10 MiB: {large}')
