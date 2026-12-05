"""把工作台的算法图 / 流程图渲染成公众号可上传的 PNG 与 GIF。"""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
import io

BASE = Path(r"D:\github\OpenMontage\projects\cello_bench")
OUT = BASE / "wechat_article" / "assets"
OUT.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# 公开发文用：抹掉内部访问信息与内部录音代号，原资产文件不动
SANITIZE = r"""
(() => {
  const pairs = [
    [/rec18/g, '样音'],
    ['32 处术语气泡（悬停 / 轻点）· 全站挂隐蔽前缀，根路径 404 · 隧道外网访问 · 手机单列适配',
     '32 处术语气泡（悬停 / 轻点）· 页面与下载件同源 · 手机单列适配'],
  ];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const ns = []; while (w.nextNode()) ns.push(w.currentNode);
  ns.forEach(n => {
    let s = n.data;
    pairs.forEach(([a, b]) => { s = (a instanceof RegExp) ? s.replace(a, b) : s.split(a).join(b); });
    if (s !== n.data) n.data = s;
  });
  document.querySelectorAll('div.d').forEach(d => {
    if (d.textContent.indexOf('cello-secret-path') >= 0)
      d.textContent = '32 处初学者术语气泡（悬停 / 轻点）· 页面与下载件同源 · 手机单列适配';
  });
})();
"""

PAGES = [
    ("ch01", "01_sheetsage2"),
    ("ch02", "02_pyin"),
    ("ch03", "03_stable_cluster"),
    ("ch04", "04_rms"),
    ("ch05", "05_vibrato"),
    ("ch06", "06_midi"),
    ("ch07", "07_spelling"),
    ("ch08", "08_quantize"),
    ("ch09", "09_legato"),
    ("ch10", "10_clef"),
]

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                args=["--no-sandbox", "--force-color-profile=srgb"])

    # 1) 十张算法图：从 atlas 页按元素截图，用 beforeprint 去掉入场淡入动画
    ctx = browser.new_context(viewport={"width": 760, "height": 1400},
                              device_scale_factor=2, color_scheme="light")
    page = ctx.new_page()
    page.goto((BASE / "algo_atlas.html").as_uri(), wait_until="load")
    page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    page.evaluate(SANITIZE)
    page.add_style_tag(content="#nav,#topbar,#autobar{display:none!important}"
                               ".js .st{opacity:1!important;transform:none!important}")
    for sec, name in PAGES:
        el = page.locator(f"section#{sec} .paper svg")
        el.screenshot(path=str(OUT / f"{name}.png"))
        print("png", name)
    # 全链流程图（atlas 内嵌 SVG 版，静态）
    page.locator("section#ch00 .paper svg").screenshot(path=str(OUT / "00_flow_svg.png"))
    print("png 00_flow_svg")
    ctx.close()

    # 2) 静态流程图整页长图
    ctx2 = browser.new_context(viewport={"width": 980, "height": 1200},
                               device_scale_factor=1.5, color_scheme="light")
    p2 = ctx2.new_page()
    p2.goto((BASE / "pipeline_flowchart.html").as_uri(), wait_until="load")
    p2.evaluate(SANITIZE)
    p2.screenshot(path=str(OUT / "00_flow_full.png"), full_page=True)
    print("png 00_flow_full")
    ctx2.close()

    # 3) 动画流程图：按时间采样 SVG，合成 GIF
    ctx3 = browser.new_context(viewport={"width": 760, "height": 1500},
                               device_scale_factor=1, color_scheme="light")
    p3 = ctx3.new_page()
    p3.goto((BASE / "pipeline_flowchart_anim.html").as_uri(), wait_until="load")
    p3.evaluate(SANITIZE)
    p3.wait_for_timeout(600)
    flow = p3.locator("svg#flow")
    frames = []
    total_ms, step_ms = 22000, 500
    for i in range(total_ms // step_ms):
        raw = flow.screenshot()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width > 640:
            im = im.resize((640, round(im.height * 640 / im.width)), Image.LANCZOS)
        frames.append(im)
        p3.wait_for_timeout(step_ms)
    print("frames", len(frames))
    diffs = [ImageChops.difference(frames[0], f).getbbox() is not None for f in frames[1:]]
    print("moving frames", sum(diffs), "/", len(diffs))
    if sum(diffs) > 3:
        pal = [f.convert("P", palette=Image.ADAPTIVE, colors=96) for f in frames]
        pal[0].save(OUT / "00_flow_anim.gif", save_all=True, append_images=pal[1:],
                    duration=step_ms, loop=0, optimize=True, disposal=2)
        print("gif", (OUT / "00_flow_anim.gif").stat().st_size // 1024, "KB")
    ctx3.close()
    browser.close()
