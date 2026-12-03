import re
import base64

def patch_html(path):
    with open(path, 'r', encoding='utf-8') as f:
        c = f.read()

    # 1. 移除 GTM
    c = re.sub(r'<!-- Google Tag Manager -->.*?<!-- End Google Tag Manager -->\s*', '', c, flags=re.DOTALL)

    # 2. 提取并替换字体为外部链接
    fonts = re.findall(r'@font-face\{font-family:Archive;font-style:normal;font-weight:(\d+);font-display:swap;src:url\((data:[^)]+)\) format\(\'woff\'\)\}', c)
    for weight, data_uri in fonts:
        b64_data = data_uri.split('base64,')[1]
        raw_bytes = base64.b64decode(b64_data)
        with open(f'archive-{weight}.woff', 'wb') as out:
            out.write(raw_bytes)

    c = re.sub(
        r'@font-face\{font-family:Archive;font-style:normal;font-weight:400;font-display:swap;src:url\(data:[^)]+\) format\(\'woff\'\)\}',
        '@font-face{font-family:Archive;font-style:normal;font-weight:400;font-display:swap;src:url(/archive-400.woff) format(\"woff\")}',
        c
    )
    c = re.sub(
        r'@font-face\{font-family:Archive;font-style:normal;font-weight:750;font-display:swap;src:url\(data:[^)]+\) format\(\'woff\'\)\}',
        '@font-face{font-family:Archive;font-style:normal;font-weight:750;font-display:swap;src:url(/archive-750.woff) format(\"woff\")}',
        c
    )

    # 3. 注入 Preload 和 Service Worker
    sw_snippet = '''<link rel="preload" href="/archive-400.woff" as="font" type="font/woff" crossorigin>
<link rel="preload" href="/archive-750.woff" as="font" type="font/woff" crossorigin>
<script>
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  });
}
</script>'''
    if '/sw.js' not in c:
        c = c.replace('<head>', '<head>\n' + sw_snippet, 1)

    # 4. 「给玩家的一封信」弹窗注明镜像站
    mirror_notice = '''    <div style="margin-top:14px;padding:10px 12px;border-radius:10px;background:#221b2508;box-shadow:inset 0 0 0 1px #221b2514;font-size:12px;color:var(--muted,#7a7066);line-height:1.6">
      <strong>提示：</strong>本站（100bcards.eleost.com）为大陆公益镜像加速站，所有游戏版权与创意归原作者所有，不含任何商业用途。
    </div>'''
    if '大陆公益镜像加速站' not in c:
        c = c.replace('</div>\n  </div>\n  <button type="button" class="claim author-note-close"', mirror_notice + '\n  </div>\n  <button type="button" class="claim author-note-close"')

    # 5. 「关于」弹窗中关于隐私政策与联系链接跳转到原作者官网
    c = c.replace('href="/privacy"', 'href="https://100bcards.com/privacy" target="_blank" rel="noopener noreferrer"')
    c = c.replace('href="/contact"', 'href="https://100bcards.com/contact" target="_blank" rel="noopener noreferrer"')
    c = c.replace('<span>隐私政策</span>', '<span>隐私政策 (原作者官网)</span>')
    c = c.replace('<span>联系</span>', '<span>联系 (原作者官网)</span>')

    with open(path, 'w', encoding='utf-8') as f:
        f.write(c)
    print("Patched successfully!")

if __name__ == '__main__':
    patch_html('index.html')
