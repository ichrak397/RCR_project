try:
    import pymupdf as fitz
except ImportError:
    import fitz

doc = fitz.open("data/raw/foreign/enalapril_ema_2026.pdf")
for i, p in enumerate(doc):
    t = p.get_text().strip()
    print(i + 1, len(t), repr(t[:70]))
    if i >= 40:
        break