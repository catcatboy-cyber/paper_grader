"""
Image cleaner: remove handwriting from test paper images.
Strategy: detect thin, colored strokes (handwriting) and inpaint with paper background.
"""
import cv2
import numpy as np
from PIL import Image


def clean_handwriting(image_path: str, output_path: str = None) -> str:
    """
    Remove handwriting from a test paper image.
    Preserves printed text, fills handwriting regions with matched paper background.

    Returns path to cleaned image.
    """
    if output_path is None:
        import os
        base = os.path.splitext(image_path)[0]
        output_path = f"{base}_cleaned.jpg"

    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Cannot read image: {image_path}")

    h, w = img.shape[:2]

    # --- Step 1: Sample paper background color ---
    # Take samples from edges (usually blank paper)
    edge_width = min(20, w // 10)
    samples = []
    for region in [
        img[10:30, 10:30],           # top-left
        img[10:30, w-30:w-10],       # top-right
        img[h-30:h-10, 10:30],       # bottom-left
        img[h-30:h-10, w-30:w-10],   # bottom-right
        img[10:30, w//2-10:w//2+10], # top-center
    ]:
        if region.size > 0:
            samples.append(region.reshape(-1, 3))

    if not samples:
        paper_color = np.array([245, 245, 245], dtype=np.uint8)
    else:
        all_samples = np.vstack(samples)
        paper_color = np.median(all_samples, axis=0).astype(np.uint8)

    # --- Step 2: Create handwriting mask ---
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)

    # Method A: High-pass filter for thin strokes (handwriting is thinner than printed text)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    detail = cv2.absdiff(gray, blurred)

    # Adaptive threshold on detail image to find fine strokes
    detail_thresh = cv2.adaptiveThreshold(
        detail, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 11, 2
    )

    # Method B: Color-based detection of blue/red pen
    # Blue pen has low L, high b* in LAB
    l_channel = lab[:, :, 0]
    a_channel = lab[:, :, 1]
    b_channel = lab[:, :, 2]

    # Blue ink: b* channel significantly negative, L darker than background
    blue_mask = np.zeros((h, w), dtype=np.uint8)
    darker_than_paper = l_channel < (np.median(l_channel) * 0.85)
    blue_ink = b_channel < 110  # Lower b* = more blue

    # Red ink: a* channel positive
    red_ink = a_channel > 138

    # Combine color masks
    color_mask = ((blue_ink & darker_than_paper) | red_ink).astype(np.uint8) * 255

    # Method C: Thin dark lines that aren't thick (printed) characters
    # Printed text tends to be thicker
    thin_edges = cv2.Canny(gray, 30, 80)
    thick_edges = cv2.Canny(gray, 30, 120)
    thin_only = cv2.subtract(thin_edges, thick_edges)

    # Combine all masks
    mask = cv2.bitwise_or(detail_thresh, color_mask)
    mask = cv2.bitwise_or(mask, thin_only)

    # Morphological cleanup: remove tiny noise, connect nearby strokes
    kernel_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_small)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))

    # Dilate slightly to cover full stroke width
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)

    # --- Step 3: Inpaint masked regions ---
    # Use Navier-Stokes inpainting
    cleaned = cv2.inpaint(img, mask, inpaintRadius=3, flags=cv2.INPAINT_NS)

    # --- Step 4: Post-processing - blend to match paper color ---
    # For inpainted regions, nudge color toward paper_color
    cleaned_f = cleaned.astype(np.float32)
    paper_f = paper_color.astype(np.float32)
    mask_3ch = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR).astype(np.float32) / 255.0

    # Blend: inpainted region gets paper color influence
    blend_strength = 0.3
    cleaned_f = cleaned_f * (1 - mask_3ch * blend_strength) + paper_f * (mask_3ch * blend_strength)
    cleaned = cleaned_f.astype(np.uint8)

    # --- Step 5: Feather edges of masked regions ---
    mask_blur = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 2)
    mask_blur_3ch = cv2.cvtColor(mask_blur.astype(np.uint8), cv2.COLOR_GRAY2BGR).astype(np.float32) / 255.0
    cleaned_f = cleaned.astype(np.float32)

    # Soft blend at edges
    edge_softness = 0.15
    cleaned_f = cleaned_f * (1 - mask_blur_3ch * edge_softness) + paper_f * (mask_blur_3ch * edge_softness)
    cleaned = cleaned_f.astype(np.uint8)

    cv2.imwrite(output_path, cleaned, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return output_path


def clean_handwriting_pil(image_path: str) -> Image.Image:
    """Return cleaned image as PIL Image (for PDF generation)."""
    # Use simple PIL-based approach
    import io
    cleaned_path = clean_handwriting(image_path)
    return Image.open(cleaned_path)
