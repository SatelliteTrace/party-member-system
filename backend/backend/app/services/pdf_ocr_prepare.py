"""Prepare a disposable left-to-right PDF copy; never overwrite the source."""
from pathlib import Path


def prepare_pdf(path: str, directory: str, *, enabled: bool = True,
                min_width_px: int = 2400, min_ratio: float = 1.25,
                max_source_pages: int = 50, max_output_pages: int = 100):
    import fitz

    with fitz.open(path) as src:
        if not 1 <= len(src) <= max_source_pages:
            raise ValueError(f'原文页数应为1至{max_source_pages}页')
        if not src.is_pdf:
            return path, [f'原文件第{i+1}页' for i in range(len(src))], []
        if src.needs_pass:
            raise ValueError('加密PDF需先解密后识别')
        plan, labels, notes = [], [], []
        for i, page in enumerate(src):
            # Normalize display rotation in memory, so left/right means what the reader sees.
            if page.rotation:
                page.remove_rotation()
            rect = page.rect
            width_px = 0
            height_px = 0
            for info in page.get_image_info():
                box = fitz.Rect(info['bbox']) & rect
                if box.get_area() < rect.get_area() * .6:
                    continue
                # A rotated scan may have its embedded width/height swapped.
                a, b = info['width'], info['height']
                display_w, display_h = (max(a, b), min(a, b)) if rect.width > rect.height else (min(a, b), max(a, b))
                if display_w > width_px:
                    width_px, height_px = display_w, display_h
            split = enabled and rect.width / rect.height >= min_ratio and width_px >= min_width_px
            clips = [rect]
            if split:
                middle = (rect.x0 + rect.x1) / 2
                clips = [fitz.Rect(rect.x0, rect.y0, middle, rect.y1),
                         fitz.Rect(middle, rect.y0, rect.x1, rect.y1)]
                notes.append(f'原PDF第{i+1}页扫描图约{width_px}×{height_px}像素，按左、右拆分')
            for j, clip in enumerate(clips):
                plan.append((i, clip))
                labels.append(f'原PDF第{i+1}页' + ('左半页' if j == 0 else '右半页') if split else f'原PDF第{i+1}页')
        if len(plan) > max_output_pages:
            raise ValueError(f'拆分后共{len(plan)}页，超过{max_output_pages}页上限，请拆分文件；不会截断内容')
        if not notes:
            return path, labels, notes
        # Preserve visible annotation/widget appearances in the OCR-only derivative.
        src.bake()
        target = str(Path(directory) / 'paddle-prepared.pdf')
        with fitz.open() as out:
            for i, clip in plan:
                page = out.new_page(width=clip.width, height=clip.height)
                if src[i].get_contents():
                    page.show_pdf_page(page.rect, src, i, clip=clip)
            out.save(target, garbage=3, deflate=True)
        return target, labels, notes
