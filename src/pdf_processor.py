import io
import logging
from PIL import Image
from pdf2image import convert_from_bytes

logger = logging.getLogger(__name__)


class PDFProcessor:
    def __init__(self, dpi: int = 203):
        self.dpi = dpi

    def pdf_to_image(self, pdf_data: bytes) -> Image.Image:
        try:
            images = convert_from_bytes(
                pdf_data,
                dpi=self.dpi,
                fmt='png'
            )
            
            if not images:
                raise ValueError("No images generated from PDF")
            
            if len(images) > 1:
                logger.warning(f"PDF contains {len(images)} pages, using only the first page")
            
            image = images[0]
            logger.info(f"PDF converted to image: {image.size[0]}x{image.size[1]}")
            
            return image
            
        except Exception as e:
            logger.error(f"Failed to convert PDF to image: {e}")
            raise

    def resize_for_printer(self, image: Image.Image, max_width: int = 576) -> Image.Image:
        width, height = image.size
        
        if width > max_width:
            ratio = max_width / width
            new_height = int(height * ratio)
            image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
            logger.info(f"Image resized to: {image.size[0]}x{image.size[1]}")
        
        return image

    def convert_to_monochrome(self, image: Image.Image) -> Image.Image:
        image = image.convert('L')
        def threshold_func(x):
            return 0 if x < 128 else 255
        image = image.point(threshold_func, '1')
        logger.info("Image converted to monochrome")
        return image
