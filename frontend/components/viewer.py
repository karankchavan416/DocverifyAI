#!/usr/bin/env python3
"""
DocVerify - Forensic Image & Heatmap Visualization Utilities
"""

from PIL import Image
import numpy as np
import matplotlib


def overlay_cam_map(pil_img: Image.Image, cam_map: np.ndarray, alpha: float = 0.55) -> Image.Image:
    """Overlays normalized heatmap on PIL image with jet colormap."""
    w, h = pil_img.size
    cam_arr = np.asarray(cam_map, dtype=np.float32)
    cam_arr = np.nan_to_num(cam_arr, nan=0.0, posinf=1.0, neginf=0.0)
    cam_arr = np.clip(cam_arr, 0.0, 1.0)
    colormap = matplotlib.colormaps["jet"]
    colored_cam = colormap(cam_arr)
    cam_uint8 = (colored_cam[:, :, :3] * 255).astype(np.uint8)
    cam_pil = Image.fromarray(cam_uint8).resize((w, h), Image.Resampling.BILINEAR)
    return Image.blend(pil_img.convert("RGB"), cam_pil, alpha=alpha)
