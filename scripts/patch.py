import base64
import glob
import hashlib
import os
import re
import urllib.request

UPSTREAM_BASE_URL = 'https://100bcards.com/'


def download_file(url, dest):
    req = urllib.request.Request(url, headers={'User-Agent': '100bcards-mirror-sync/1.0'})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    if not data:
        raise RuntimeError(f'Downloaded empty file from {url}')
    with open(dest, 'wb') as out:
        out.write(data)
    print(f'Downloaded {dest} ({len(data)} bytes)')


def sync_fonts(html):
    # Case 1: 上游已拆分为外部 hash 字体文件，例如 ./archive-c9fbf57f8067.woff
    external_fonts = sorted(set(re.findall(r'\./(archive-[a-f0-9]+\.woff)', html)))
    if external_fonts:
        for fname in external_fonts:
            if not os.path.exists(fname) or os.path.getsize(fname) == 0:
                download_file(UPSTREAM_BASE_URL + fname, fname)

        # 清理不再使用的旧字体文件
        keep = set(external_fonts)
        for existing in glob.glob('archive-*.woff'):
            if existing not in keep:
                os.remove(existing)
                print(f'Removed obsolete font: {existing}')

        return html, external_fonts

    # Case 2: 兼容旧版内联 base64 字体，提取为外部文件
    inline_fonts = re.findall(
        r"@font-face\{font-family:Archive;font-style:normal;font-weight:(\d+);font-display:swap;src:url\((data:[^)]+)\) format\('woff'\)\}",
        html,
    )
    if inline_fonts:
        extracted = []
        for weight, data_uri in inline_fonts:
            fname = f'archive-{weight}.woff'
            b64_data = data_uri.split('base64,')[1]
            with open(fname, 'wb') as out:
                out.write(base64.b64decode(b64_data))
            extracted.append(fname)
            html = re.sub(
                rf"@font-face\{{font-family:Archive;font-style:normal;font-weight:{weight};font-display:swap;src:url\(data:[^)]+\) format\('woff'\)\}}",
                f'@font-face{{font-family:Archive;font-style:normal;font-weight:{weight};font-display:swap;src:url(/{fname}) format("woff")}}',
                html,
            )
        return html, sorted(set(extracted))

    return html, sorted(glob.glob('archive-*.woff'))


def update_service_worker(font_files, sw_path='sw.js'):
    if not os.path.exists(sw_path):
        return

    with open(sw_path, 'r', encoding='utf-8') as f:
        sw = f.read()

    assets = ['/', '/index.html'] + [f'/{fname}' for fname in font_files]
    assets_js = ',\n'.join(f"  '{asset}'" for asset in assets)
    new_precache = f'const PRECACHE_ASSETS = [\n{assets_js}\n];'

    sw = re.sub(
        r'const PRECACHE_ASSETS = \[[\s\S]*?\];',
        new_precache,
        sw,
        count=1,
    )

    cache_ver = hashlib.sha256(','.join(font_files).encode('utf-8')).hexdigest()[:8]
    sw = re.sub(
        r"const CACHE_NAME = '[^']+';",
        f"const CACHE_NAME = '100bcards-cache-{cache_ver}';",
        sw,
        count=1,
    )

    with open(sw_path, 'w', encoding='utf-8') as f:
        f.write(sw)


def patch_html(path):
    with open(path, 'r', encoding='utf-8') as f:
        c = f.read()

    # 1. 移除 GTM（如存在）
    c = re.sub(
        r'<!-- Google Tag Manager -->.*?<!-- End Google Tag Manager -->\s*',
        '',
        c,
        flags=re.DOTALL,
    )

    # 2. 同步或提取字体文件，并更新 Service Worker 预缓存列表
    c, font_files = sync_fonts(c)
    update_service_worker(font_files)

    # 3. 注入字体 Preload 和 Service Worker 注册脚本
    preload_lines = [
        f'<link rel="preload" href="/{fname}" as="font" type="font/woff" crossorigin>'
        for fname in font_files
    ]
    sw_snippet = '\n'.join(preload_lines) + '''
<script>
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  });
}
</script>'''
    if '/sw.js' not in c:
        c = c.replace('<head>', '<head>\n' + sw_snippet, 1)

    # 4. 注明大陆公益镜像站
    mirror_notice_html = (
        '<div style="margin-top:14px;padding:10px 12px;border-radius:10px;'
        'background:#221b2508;box-shadow:inset 0 0 0 1px #221b2514;font-size:12px;'
        'color:var(--muted,#7a7066);line-height:1.6">'
        '<strong>提示：</strong>本站（100bcards.eleost.com）为大陆公益镜像加速站，'
        '所有游戏版权与创意归原作者所有，不含任何商业用途。'
        '<br><a href="https://100bcards.com/" target="_blank" rel="noopener noreferrer" '
        'style="color:inherit;text-decoration:underline">访问原作者官网 (100bcards.com)</a>'
        '</div>'
    )
    if '大陆公益镜像加速站' not in c:
        legacy_target = '</div>\n  </div>\n  <button type="button" class="claim author-note-close"'
        about_target = "openDialog('关于','<p>1000亿分之一</p>');"
        if legacy_target in c:
            c = c.replace(
                legacy_target,
                '    ' + mirror_notice_html + '\n  </div>\n  <button type="button" class="claim author-note-close"',
                1,
            )
        elif about_target in c:
            c = c.replace(
                about_target,
                f"openDialog('关于','<p>1000亿分之一</p>{mirror_notice_html}');",
                1,
            )

    # 5. 「关于」弹窗中隐私政策与联系链接跳转到原作者官网（如存在）
    c = c.replace('href="/privacy"', 'href="https://100bcards.com/privacy" target="_blank" rel="noopener noreferrer"')
    c = c.replace('href="/contact"', 'href="https://100bcards.com/contact" target="_blank" rel="noopener noreferrer"')
    c = c.replace('<span>隐私政策</span>', '<span>隐私政策 (原作者官网)</span>')
    c = c.replace('<span>联系</span>', '<span>联系 (原作者官网)</span>')

    with open(path, 'w', encoding='utf-8') as f:
        f.write(c)
    print(f'Patched successfully! Fonts: {font_files}')


if __name__ == '__main__':
    patch_html('index.html')
