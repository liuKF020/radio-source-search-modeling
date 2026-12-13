"""Paths and Chinese font selection shared by publication figures."""
from pathlib import Path
import os
from matplotlib import font_manager
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/figures'
OUT.mkdir(parents=True,exist_ok=True)
def chinese_font():
    custom=os.environ.get('PAPER_FONT')
    if custom:
        font_manager.fontManager.addfont(custom)
        return font_manager.FontProperties(fname=custom).get_name()
    preferred=['Noto Sans CJK SC','Noto Sans CJK JP','Source Han Sans SC','Microsoft YaHei','SimHei','PingFang SC','WenQuanYi Zen Hei']
    available={f.name for f in font_manager.fontManager.ttflist}
    for name in preferred:
        if name in available:return name
    raise RuntimeError('请安装中文字体，或设置 PAPER_FONT 为中文字体文件路径。')
