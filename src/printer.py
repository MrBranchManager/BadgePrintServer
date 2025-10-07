import socket
import logging
import io
from PIL import Image
from escpos.printer import Network
from typing import Optional

logger = logging.getLogger(__name__)


class ThermalPrinter:
    def __init__(self, host: str, port: int = 9100, timeout: int = 10):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.printer: Optional[Network] = None

    def connect(self):
        try:
            self.printer = Network(self.host, self.port, self.timeout)
            logger.info(f"Connected to printer at {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to printer: {e}")
            raise

    def print_image(self, image: Image.Image) -> bool:
        if not self.printer:
            try:
                logger.info("Printer not connected, attempting connection...")
                self.connect()
            except Exception as e:
                logger.error(f"Failed to connect to printer: {e}")
                return False
        
        try:
            self.printer.image(image, high_density_vertical=True, high_density_horizontal=True)
            
            self.printer.cut()
            
            logger.info("Badge printed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to print badge: {e}")
            self.printer = None
            return False

    def print_raw(self, image: Image.Image) -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            sock.connect((self.host, self.port))
            
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr = img_byte_arr.getvalue()
            
            sock.sendall(img_byte_arr)
            
            sock.close()
            logger.info("Badge sent to printer via raw socket")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send badge via raw socket: {e}")
            return False

    def test_connection(self) -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            result = sock.connect_ex((self.host, self.port))
            sock.close()
            
            if result == 0:
                logger.info(f"Printer at {self.host}:{self.port} is reachable")
                return True
            else:
                logger.warning(f"Printer at {self.host}:{self.port} is not reachable")
                return False
                
        except Exception as e:
            logger.error(f"Error testing printer connection: {e}")
            return False

    def close(self):
        if self.printer:
            self.printer.close()
            logger.info("Printer connection closed")
