import os
import sys
import logging
import time
from dotenv import load_dotenv
from src.rabbitmq_consumer import RabbitMQConsumer
from src.pdf_processor import PDFProcessor
from src.printer import ThermalPrinter

load_dotenv()

LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


def retry_with_backoff(func, max_retries=5, initial_delay=1, max_delay=60):
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            delay = min(initial_delay * (2 ** attempt), max_delay)
            logger.warning(f"Attempt {attempt + 1}/{max_retries} failed: {e}. Retrying in {delay}s...")
            time.sleep(delay)


class PrintServer:
    def __init__(self):
        self.rabbitmq = RabbitMQConsumer(
            host=os.getenv('RABBITMQ_HOST', 'localhost'),
            port=int(os.getenv('RABBITMQ_PORT', '5672')),
            user=os.getenv('RABBITMQ_USER', 'guest'),
            password=os.getenv('RABBITMQ_PASSWORD', 'guest'),
            queue=os.getenv('RABBITMQ_QUEUE', 'badge_print_queue'),
            vhost=os.getenv('RABBITMQ_VHOST', '/')
        )
        
        self.pdf_processor = PDFProcessor(dpi=203)
        
        self.printer = ThermalPrinter(
            host=os.getenv('PRINTER_HOST', '192.168.1.100'),
            port=int(os.getenv('PRINTER_PORT', '9100')),
            timeout=int(os.getenv('PRINTER_TIMEOUT', '10'))
        )

    def process_print_job(self, pdf_data: bytes, message: dict) -> bool:
        try:
            job_id = message.get('job_id', 'unknown')
            logger.info(f"Processing print job: {job_id}")
            
            image = self.pdf_processor.pdf_to_image(pdf_data)
            
            image = self.pdf_processor.resize_for_printer(image, max_width=576)
            
            image = self.pdf_processor.convert_to_monochrome(image)
            
            success = self.printer.print_image(image)
            
            if success:
                logger.info(f"Print job completed successfully: {job_id}")
            else:
                logger.error(f"Print job failed: {job_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error processing print job: {e}")
            return False

    def start(self):
        logger.info("Starting Print Server...")
        
        while True:
            try:
                if self.printer.test_connection():
                    logger.info("Printer connection test successful")
                    retry_with_backoff(self.printer.connect, max_retries=3, initial_delay=2)
                else:
                    logger.warning("Printer not reachable, will attempt connection on first print job")
                
                retry_with_backoff(self.rabbitmq.connect, max_retries=10, initial_delay=2, max_delay=30)
                
                logger.info("Print Server is ready and listening for print jobs")
                self.rabbitmq.consume(self.process_print_job)
                
            except KeyboardInterrupt:
                logger.info("Shutting down Print Server...")
                self.rabbitmq.stop()
                self.printer.close()
                sys.exit(0)
            except Exception as e:
                logger.error(f"Fatal error: {e}")
                self.rabbitmq.stop()
                self.printer.close()
                logger.info("Restarting in 10 seconds...")
                time.sleep(10)
                logger.info("Attempting restart...")


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("THERMAL BADGE PRINT SERVER")
    logger.info("=" * 60)
    
    server = PrintServer()
    server.start()
